"""What the app keeps between reruns (st.session_state), plus logging and saving.

  chats   all chats, as saved in memo/history.json
  open    model label -> id of the chat open for that model
  picked  provider -> label of the model last picked for it
  failed  the last question that failed, so it can be retried
  logs    lines shown in the logs panel

Other screens keep their own keys: speech.py (voice_settings, browser_voices) and
live.py (live_token, live_error, live_saved, live_seen, live_play).
"""
from datetime import datetime

import streamlit as st

from memo import HISTORY_FILE, find_chat, load_chats, save_chats


def init() -> None:
  ss = st.session_state
  ss.setdefault('logs', [])
  ss.setdefault('open', {})
  ss.setdefault('picked', {})
  ss.setdefault('failed', None)
  if 'chats' not in ss:
    ss.chats, problem = load_chats(HISTORY_FILE)
    if problem:
      log(problem)


def log(text: str) -> None:
  st.session_state.logs.append(f'{datetime.now():%H:%M:%S}  {text}')


def save() -> None:
  try:
    save_chats(HISTORY_FILE, st.session_state.chats)
  except OSError as e:
    log(f'✗ could not save history: {e}')
    st.toast(f'Could not save history: {e}', icon=':material/error:')


def open_chat(model_label: str) -> dict | None:
  """The chat open for this model, or None for a new chat."""
  return find_chat(st.session_state.chats, st.session_state.open.get(model_label))
