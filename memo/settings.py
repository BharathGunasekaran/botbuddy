"""App preferences saved between visits, in memo/settings.json (for example the reading voice)."""
import json
import os
from pathlib import Path

SETTINGS_FILE = Path(__file__).resolve().parent / 'settings.json'

DEFAULTS = {
  'voice': None,   # browser voice name; None = the browser's default voice
  'rate': 1.0,     # reading speed, 0.5 to 2
  'pitch': 1.0,    # voice pitch, 0.5 to 2
  'live_voice': 'Zephyr',  # Gemini's voice in live chat (models/gemini_live.py, VOICES)
}


def load_settings(path: Path = SETTINGS_FILE) -> dict:
  """The saved settings, with defaults for anything missing or unreadable."""
  try:
    saved = json.loads(path.read_text())
  except (OSError, ValueError):
    saved = {}
  if not isinstance(saved, dict):
    saved = {}
  return {key: saved.get(key, default) for key, default in DEFAULTS.items()}


def save_settings(settings: dict, path: Path = SETTINGS_FILE) -> None:
  """Write the settings; a temporary file is written first so a crash can't leave half a file."""
  tmp = path.with_name(path.name + '.tmp')
  tmp.write_text(json.dumps({key: settings.get(key, default) for key, default in DEFAULTS.items()}, indent=2))
  os.replace(tmp, path)
