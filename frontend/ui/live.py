"""Live chat with Gemini: talk, and Gemini answers out loud in real time.

How it works:
  1. You press Start in the live panel (a small component running in the page).
  2. Python makes a one-use token for the session (models/gemini_live.py). The API key stays here.
  3. The page connects straight to Gemini with the token, sends your mic, and plays the answers.
     You can talk over Gemini to interrupt it.
  4. After each turn the page sends the text of what was said back to Python, which saves it in
     the chat like any other message.
"""
import io
import time
import wave
from pathlib import Path

import streamlit as st

from memo import new_chat, save_settings
from models import Model, friendly_error, gemini_live
from safety import REFUSAL, leaks_prompt, looks_like_attack, redact

from . import state

_HERE = Path(__file__).resolve().parent
_live_panel = st.components.v2.component(
  'gemini_live',
  css=(_HERE / 'live.css').read_text(),
  js=(_HERE / 'live.js').read_text(),
)

GENDER_ORDER = {'female': 0, 'male': 1, 'neutral': 2}


def render(col, model: Model, chat: dict | None) -> dict | None:
  """The live panel, fixed at the bottom of the screen (where the chat box usually is) while the
  chat history scrolls above it. Returns the open chat (created by the first turn)."""
  ss = st.session_state
  ss.setdefault('live_token', None)  # {'name', 'model'} for the session being started
  ss.setdefault('live_saved', {})    # session id -> how many of its turns are saved
  ss.setdefault('live_error', None)

  voice = ss.voice_settings['live_voice']
  with st.bottom, st.container(key='live_panel'):
    with st.popover(f'Voice: {voice}', icon=':material/record_voice_over:', width='content',
                    help='Choose and hear Gemini\'s voices'):
      _voice_picker()
    result = _live_panel(
      key='live',
      data={
        'token': ss.live_token,
        'url': gemini_live.WEBSOCKET_URL,
        'model': model.id,
        'chat': chat and chat['id'],
        'error': ss.live_error,
      },
      on_start_change=lambda: None, on_turns_change=lambda: None,
      on_ended_change=lambda: None, on_problem_change=lambda: None,
    )

  if _new(result.start, 'start'):
    _start(model, chat)
    st.rerun()  # draw the panel again, now with the token, so it can connect
  if _new(result.problem, 'problem'):
    state.log(f"✗ live chat: {result.problem['text']}")
  if _new(result.ended, 'ended'):
    state.log(f"🎙 live session ended after {result.ended['seconds']:.0f}s")
  if result.turns:
    chat, added = _save_turns(model, chat, result.turns)
    if added:
      st.rerun()  # show the new messages above the panel
  return chat


def _new(value, name: str) -> bool:
  """Whether the panel sent this value just now (each one carries the time it was sent)."""
  seen = st.session_state.setdefault('live_seen', {})
  at = value.get('at') if isinstance(value, dict) else None
  if at is None or seen.get(name) == at:
    return False
  seen[name] = at
  return True


def _voice_picker() -> None:
  """Gemini's voices, each with a play button to hear a sample and a Use button. Saved for next time."""
  ss = st.session_state
  settings = ss.voice_settings
  current = settings['live_voice'] if settings['live_voice'] in gemini_live.VOICES else gemini_live.DEFAULT_VOICE

  st.markdown('**Gemini voice** · used from the next live chat you start')
  kind = st.segmented_control(
    'Voice type', ['female', 'male'], key='live_voice_kind', label_visibility='collapsed',
    format_func=lambda k: {'female': ':material/female: Female', 'male': ':material/male: Male'}[k],
  )
  _play_sample()

  names = sorted(gemini_live.VOICES, key=lambda n: (GENDER_ORDER[gemini_live.VOICES[n][0]], n))
  with st.container(height=340, border=False):
    for name in names:
      gender, sound = gemini_live.VOICES[name]
      if kind and gender != kind and name != current:
        continue
      with st.container(horizontal=True, vertical_alignment='center', gap='small'):
        st.button('', icon=':material/play_circle:', key=f'play-{name}', type='tertiary',
                  help=f'Hear {name}', on_click=_ask_to_play, args=(name,))
        st.markdown(f'**{name}** · {gender}  \n:gray[{sound}]', width='stretch')
        if name == current:
          st.button('In use', icon=':material/check:', key=f'use-{name}', disabled=True)
        else:
          st.button('Use', key=f'use-{name}', on_click=_use_voice, args=(name,))


def _ask_to_play(name: str) -> None:
  ss = st.session_state
  ss.live_play = {'voice': name, 'n': ss.get('live_play', {}).get('n', 0) + 1}


def _play_sample() -> None:
  """Plays the voice whose play button was just pressed (the sample is made the first time)."""
  play = st.session_state.get('live_play')
  if not play:
    return
  name = play['voice']
  first_time = not (gemini_live.SAMPLE_DIR / f'{name}.wav').exists()
  try:
    with st.spinner(f"Getting a sample of {name}'s voice from Gemini..." if first_time else f'Playing {name}...'):
      sample = gemini_live.voice_sample(name)
  except Exception as e:
    st.session_state.live_play = None
    state.log(f'✗ voice sample for {name} failed: {type(e).__name__}: {e}')
    st.error(f"Couldn't get a sample of {name}. {friendly_error(e)}", icon=':material/error:')
    return
  if first_time:
    state.log(f'🔊 made a voice sample for {name} (kept in memo/voice_samples)')
  # A tiny bit of silence per press makes the player new each time, so pressing again replays it
  st.audio(_with_silence(sample, play['n']), format='audio/wav', autoplay=True)
  st.caption(f':material/volume_up: {name}')


def _with_silence(wav_bytes: bytes, n: int) -> bytes:
  with wave.open(io.BytesIO(wav_bytes)) as w:
    params, frames = w.getparams(), w.readframes(w.getnframes())
  out = io.BytesIO()
  with wave.open(out, 'wb') as w:
    w.setparams(params)
    w.writeframes(frames + b'\0\0' * (n % 50 + 1))
  return out.getvalue()


def _use_voice(name: str) -> None:
  settings = st.session_state.voice_settings
  settings['live_voice'] = name
  try:
    save_settings(settings)
  except OSError as e:
    state.log(f'✗ could not save voice settings: {e}')


def _start(model: Model, chat: dict | None) -> None:
  """Make the token for a new session (or keep the error to show in the panel)."""
  ss = st.session_state
  voice = ss.voice_settings['live_voice']
  history = [{'role': m['role'], 'content': m['content']} for m in (chat['messages'] if chat else [])]
  try:
    token = gemini_live.start_session(model.id, voice, history)
  except Exception as e:
    ss.live_token = None
    ss.live_error = {'text': f'Could not start the live chat. {friendly_error(e)}', 'at': time.time()}
    state.log(f'✗ live chat could not start: {type(e).__name__}: {e}')
    return
  ss.live_token = {'name': token, 'model': model.id}
  ss.live_error = None
  extra = f', continuing {len(history)} earlier message(s)' if history else ''
  state.log(f'🎙 live session starting: {model.label}, voice {voice}{extra}')


def _save_turns(model: Model, chat: dict | None, turns: dict) -> tuple[dict | None, bool]:
  """Save the turns of the session not saved yet. Returns (chat, whether any were added)."""
  ss = st.session_state
  session, done = turns.get('session'), ss.live_saved.get(turns.get('session'), 0)
  new = [t for t in (turns.get('turns') or [])[done:] if isinstance(t, dict)]
  if not session or not new:
    return chat, False

  if chat is None:  # first turn of a new chat
    chat = new_chat(model.label)
    ss.chats.append(chat)
    ss.open[model.label] = chat['id']
  for turn in new:
    user, model_text = str(turn.get('user') or ''), str(turn.get('model') or '')
    if user:
      user, hidden = redact(user)  # secrets aren't kept in the saved chat
      if hidden:
        state.log(f"🔒 hid {', '.join(hidden)} in the saved live chat")
      if looks_like_attack(user):
        state.log('⚠ a live chat message looks like a prompt attack')
      chat['messages'].append({'role': 'user', 'content': user, **({} if turn.get('typed') else {'spoken': True})})
    if model_text:
      if leaks_prompt(model_text, gemini_live.LIVE_PROMPT):
        state.log('🛡 Gemini gave away part of its instructions in live chat: not saved')
        model_text = REFUSAL
      chat['messages'].append({'role': 'assistant', 'content': model_text})
    tokens = turn.get('tokens') or ['?', '?']
    cut = ' (interrupted)' if turn.get('interrupted') else ''
    state.log(f'🎙 live turn{cut}: tokens in {tokens[0]} / out {tokens[1]}')
  ss.live_saved[session] = done + len(new)
  state.save()
  return chat, True
