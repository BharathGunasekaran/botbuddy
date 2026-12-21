"""Load and save chats in memo/history.json.

A chat is {'id': str, 'model': model label, 'title': str (optional), 'messages': [...]}.
A message is {'role': 'user' | 'assistant', 'content': str, 'sources': [...] (optional)}.
"""
import json
import os
import uuid
from datetime import datetime
from pathlib import Path

HISTORY_FILE = Path(__file__).resolve().parent / 'history.json'


def load_chats(path: Path) -> tuple[list[dict], str | None]:
  """Return (chats, problem). If the file is unreadable it's kept aside and problem says where."""
  if not path.exists():
    return [], None
  try:
    data = json.loads(path.read_text())
  except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
    return [], _set_aside(path, f'could not be read ({e})')

  if isinstance(data, dict):  # older format: one chat per model
    data = [{'model': label, 'messages': messages} for label, messages in data.items() if messages]
  if not isinstance(data, list):
    return [], _set_aside(path, 'is not a list of chats')

  chats = [c for c in data if _is_valid_chat(c)]
  for chat in chats:
    chat.setdefault('id', uuid.uuid4().hex)
  skipped = len(data) - len(chats)
  return chats, (f'⚠ skipped {skipped} broken chat(s) in {path.name}' if skipped else None)


def save_chats(path: Path, chats: list[dict]) -> None:
  """Write all chats. Writes a temporary file first, so a crash never leaves a half-written file."""
  tmp = path.with_name(path.name + '.tmp')
  tmp.write_text(json.dumps(chats, indent=2))
  os.replace(tmp, path)


def new_chat(model_label: str) -> dict:
  return {'id': uuid.uuid4().hex, 'model': model_label, 'messages': []}


def find_chat(chats: list[dict], chat_id: str | None) -> dict | None:
  return next((c for c in chats if c['id'] == chat_id), None)


def chat_title(chat: dict) -> str:
  return chat.get('title') or chat['messages'][0]['content'][:40]


def _is_valid_chat(chat) -> bool:
  return (
    isinstance(chat, dict)
    and isinstance(chat.get('model'), str)
    and isinstance(chat.get('messages'), list)
    and len(chat['messages']) > 0
    and all(isinstance(m, dict) and 'role' in m and 'content' in m for m in chat['messages'])
  )


def _set_aside(path: Path, reason: str) -> str:
  backup = path.with_name(f'{path.stem}.broken-{datetime.now():%Y%m%d-%H%M%S}{path.suffix}')
  path.rename(backup)
  return f'⚠ {path.name} {reason}; moved it to {backup.name} and started a new history'
