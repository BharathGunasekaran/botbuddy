"""Memory: saved chats and preferences.

  history.py     load and save chats (safe writes, broken files are set aside)
  history.json   the saved chats (created on the first answer)
  settings.py    load and save preferences, such as the reading voice
  settings.json  the saved preferences (created when one is changed)
  voice_samples/ samples of Gemini's live chat voices (made by models/gemini_live.py when first played)
"""
from .history import HISTORY_FILE, chat_title, find_chat, load_chats, new_chat, save_chats
from .settings import SETTINGS_FILE, load_settings, save_settings

__all__ = [
  'HISTORY_FILE', 'SETTINGS_FILE', 'chat_title', 'find_chat', 'load_chats', 'load_settings',
  'new_chat', 'save_chats', 'save_settings',
]
