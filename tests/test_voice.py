import io
import json
import re
import wave

import numpy as np

from voice import speech_to_text
from voice.text_to_speech import (
  CHUNK_LENGTH, chunks, is_good_voice, speak_script, speakable_text, voice_gender, voice_quality,
)


def make_wav(samples: np.ndarray, rate: int = 16000, channels: int = 1) -> bytes:
  buffer = io.BytesIO()
  with wave.open(buffer, 'wb') as wav:
    wav.setnchannels(channels)
    wav.setsampwidth(2)
    wav.setframerate(rate)
    wav.writeframes((samples * 32767).astype(np.int16).tobytes())
  return buffer.getvalue()


# --- reading WAV recordings ---------------------------------------------------

def test_mono_16k_wav_is_read_as_floats():
  tone = np.sin(np.linspace(0, 100, 16000)).astype(np.float32) * 0.5
  audio = speech_to_text.read_wav(make_wav(tone))
  assert audio.dtype == np.float32 and len(audio) == 16000
  assert np.allclose(audio, tone, atol=1e-3)


def test_stereo_is_mixed_to_mono():
  left_right = np.array([[0.5, -0.5]] * 1000, dtype=np.float32).ravel()  # cancels out when mixed
  audio = speech_to_text.read_wav(make_wav(left_right, channels=2))
  assert len(audio) == 1000 and np.allclose(audio, 0, atol=1e-3)


def test_other_sample_rates_are_resampled_to_16k():
  audio = speech_to_text.read_wav(make_wav(np.zeros(48000, dtype=np.float32), rate=48000))
  assert len(audio) == 16000


def test_transcribe_joins_the_segments(monkeypatch):
  class Segment:
    def __init__(self, text):
      self.text = text

  class FakeModel:
    def transcribe(self, audio, vad_filter):
      assert audio.dtype == np.float32 and vad_filter
      return iter([Segment(' Why is the sky'), Segment(' blue? ')]), None

  monkeypatch.setattr(speech_to_text, '_model', lambda: FakeModel())
  assert speech_to_text.transcribe(make_wav(np.zeros(1600, dtype=np.float32))) == 'Why is the sky blue?'


# --- preparing text to read aloud ---------------------------------------------

def test_markdown_is_cleaned_for_speaking():
  text = speakable_text(
    '## Answer\n**Rayleigh** scattering [1] makes it *blue*. See [this page](https://x.org).\n'
    '- point one\n```python\nprint(1)\n```\nMore at https://example.com'
  )
  assert text == 'Answer Rayleigh scattering makes it blue. See this page. point one (code omitted) More at'


def test_long_text_is_split_into_short_pieces_at_sentences():
  sentence = 'This sentence is about fifty characters long, yes. '
  pieces = chunks((sentence * 10).strip())
  assert all(len(p) <= CHUNK_LENGTH for p in pieces)
  assert all(p.endswith('.') for p in pieces)
  assert ' '.join(pieces) == (sentence * 10).strip()


def test_a_very_long_sentence_is_split_at_spaces():
  pieces = chunks('word ' * 100)
  assert all(len(p) <= CHUNK_LENGTH for p in pieces)
  assert ' '.join(pieces).split() == ['word'] * 100


def test_speak_script_contains_the_text_safely():
  script = speak_script('Hello </script><b>x</b> world')
  assert script.count('</script>') == 1 and script.endswith('</script>')  # the answer can't end the script
  pieces = json.loads(re.search(r'const pieces = (\[.*?\]), name', script).group(1).replace('<\\/', '</'))
  assert pieces == ['Hello </script><b>x</b> world']


def test_speak_script_uses_the_chosen_voice_speed_and_pitch():
  script = speak_script('Hi', voice='Samantha', rate=1.5, pitch=0.8)
  assert 'name = "Samantha", rate = 1.5, pitch = 0.8' in script
  assert 'name = null' in speak_script('Hi')  # no voice chosen: the browser default


def test_speed_and_pitch_are_kept_in_range():
  assert 'rate = 2.0, pitch = 0.5' in speak_script('Hi', rate=10, pitch=0)


def test_voice_quality():
  assert voice_quality('Samantha') == 'standard'
  assert voice_quality('Ava (Premium)') == 'premium'
  assert voice_quality('Zoe (Enhanced)') == 'enhanced'
  assert voice_quality('Google US English', local=False) == 'online'
  assert voice_quality('Good News') == 'novelty'
  assert voice_quality('Fred') == 'robotic'
  assert voice_quality('Grandpa (English (United States))') == 'robotic'
  assert is_good_voice('Daniel') and not is_good_voice('Bubbles')


def test_voice_gender():
  assert voice_gender('Samantha') == 'female'
  assert voice_gender('Daniel') == 'male'
  assert voice_gender('Ava (Premium)') == 'female'
  assert voice_gender('Grandpa (English (United States))') == 'male'
  assert voice_gender('Google UK English Male') == 'male'
  assert voice_gender('Google US English') == 'female'
  assert voice_gender('Bubbles') is None  # a sound effect
