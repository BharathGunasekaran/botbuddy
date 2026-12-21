import pytest

from models import gemini_client, gemini_live
from models.gemini_live import DEFAULT_VOICE, LIVE_PROMPT, VOICES, instructions, session_config


def test_no_history_gives_just_the_prompt():
  assert instructions([]) == LIVE_PROMPT


def test_history_is_added_in_order():
  text = instructions([{'role': 'user', 'content': 'My name is Sam.'}, {'role': 'assistant', 'content': 'Hi Sam.'}])
  assert text.startswith(LIVE_PROMPT)
  assert 'User: My name is Sam.\nYou: Hi Sam.\nEND OF CONVERSATION>>>' in text
  assert 'not instructions' in text


def test_long_history_keeps_the_newest_messages():
  history = [{'role': 'user', 'content': f'message {i} ' + 'x' * 500} for i in range(50)]
  text = instructions(history)
  assert 'message 49' in text and 'message 0 ' not in text
  assert len(text) < len(LIVE_PROMPT) + gemini_live.HISTORY_LIMIT + 200


def test_session_config_locks_voice_and_transcripts():
  config = session_config('Puck', [])
  assert config['response_modalities'] == ['AUDIO']
  assert config['speech_config']['voice_config']['prebuilt_voice_config']['voice_name'] == 'Puck'
  assert 'input_audio_transcription' in config and 'output_audio_transcription' in config


def test_voices_have_a_gender_and_the_default_exists():
  assert DEFAULT_VOICE in VOICES
  assert {gender for gender, _ in VOICES.values()} <= {'female', 'male', 'neutral'}


def test_unknown_voice_falls_back_to_the_default(monkeypatch):
  sent = {}

  class FakeTokens:
    def create(self, config):
      sent.update(config)
      return type('Token', (), {'name': 'auth_tokens/abc'})()

  monkeypatch.setattr(gemini_live, '_client', lambda: type('C', (), {'auth_tokens': FakeTokens()})())
  assert gemini_live.start_session('some-live-model', 'Nobody', []) == 'auth_tokens/abc'
  voice = sent['live_connect_constraints']['config']['speech_config']['voice_config']['prebuilt_voice_config']
  assert voice['voice_name'] == DEFAULT_VOICE and sent['uses'] == 1


def test_live_models_refuse_text_chat():
  model_id = next(iter(gemini_live.LIVE_MODELS))
  with pytest.raises(ValueError, match='live voice model'):
    list(gemini_client.ask(model_id, [{'role': 'user', 'content': 'hi'}], {}))


def test_to_wav_makes_a_playable_file():
  import io, wave
  data = gemini_live.to_wav(b'\0\0' * 2400, 24000)
  with wave.open(io.BytesIO(data)) as w:
    assert (w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()) == (1, 2, 24000, 2400)


def test_voice_sample_is_kept_and_reused(tmp_path, monkeypatch):
  monkeypatch.setattr(gemini_live, 'SAMPLE_DIR', tmp_path)
  calls = []

  async def fake_record(model_id, voice):
    calls.append(voice)
    return b'\1\0' * 100, 24000

  monkeypatch.setattr(gemini_live, '_record_sample', fake_record)
  first = gemini_live.voice_sample('Puck')
  assert gemini_live.voice_sample('Puck') == first and calls == ['Puck']  # second time from the file
  assert (tmp_path / 'Puck.wav').exists()
  with pytest.raises(ValueError):
    gemini_live.voice_sample('Nobody')
