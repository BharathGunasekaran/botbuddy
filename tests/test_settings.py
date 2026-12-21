import json

from memo.settings import DEFAULTS, load_settings, save_settings


def test_missing_file_gives_defaults(tmp_path):
  assert load_settings(tmp_path / 'settings.json') == DEFAULTS


def test_save_then_load(tmp_path):
  path = tmp_path / 'settings.json'
  save_settings({'voice': 'Samantha', 'rate': 1.3, 'pitch': 0.9, 'live_voice': 'Puck'}, path)
  assert load_settings(path) == {'voice': 'Samantha', 'rate': 1.3, 'pitch': 0.9, 'live_voice': 'Puck'}
  assert not (tmp_path / 'settings.json.tmp').exists()


def test_broken_or_partial_file_falls_back_to_defaults(tmp_path):
  path = tmp_path / 'settings.json'
  path.write_text('{ broken')
  assert load_settings(path) == DEFAULTS
  path.write_text(json.dumps({'rate': 1.5, 'unknown': 1}))
  assert load_settings(path) == {**DEFAULTS, 'rate': 1.5}
