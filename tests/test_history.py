import json

from memo import chat_title, find_chat, load_chats, new_chat, save_chats


def chat(model='Ollama · mistral:7b', text='hello', **extra):
  return {'model': model, 'messages': [{'role': 'user', 'content': text}], **extra}


def test_missing_file_gives_empty_history(tmp_path):
  assert load_chats(tmp_path / 'history.json') == ([], None)


def test_save_then_load_keeps_chats(tmp_path):
  path = tmp_path / 'history.json'
  chats = [new_chat('Gemini · gemini-3.8-flash'), new_chat('Ollama · mistral:7b')]
  for c in chats:
    c['messages'].append({'role': 'user', 'content': 'hi'})
  save_chats(path, chats)
  assert load_chats(path) == (chats, None)
  assert not (tmp_path / 'history.json.tmp').exists()


def test_chats_without_id_get_one(tmp_path):
  path = tmp_path / 'history.json'
  path.write_text(json.dumps([chat()]))
  chats, problem = load_chats(path)
  assert problem is None
  assert len(chats[0]['id']) == 32


def test_old_one_chat_per_model_format_is_converted(tmp_path):
  path = tmp_path / 'history.json'
  path.write_text(json.dumps({
    'Ollama · mistral:7b': [{'role': 'user', 'content': 'hi'}],
    'Gemini · gemini-3.8-flash': [],  # empty chats are dropped
  }))
  chats, _ = load_chats(path)
  assert [c['model'] for c in chats] == ['Ollama · mistral:7b']


def test_broken_file_is_set_aside_not_lost(tmp_path):
  path = tmp_path / 'history.json'
  path.write_text('{ not json')
  chats, problem = load_chats(path)
  assert chats == []
  assert 'moved it to history.broken-' in problem
  backups = list(tmp_path.glob('history.broken-*.json'))
  assert len(backups) == 1 and backups[0].read_text() == '{ not json'
  assert not path.exists()


def test_broken_chats_are_skipped(tmp_path):
  path = tmp_path / 'history.json'
  path.write_text(json.dumps([chat(), {'model': 'x'}, 'junk', chat(text='second')]))
  chats, problem = load_chats(path)
  assert [c['messages'][0]['content'] for c in chats] == ['hello', 'second']
  assert 'skipped 2' in problem


def test_title_is_custom_or_first_message():
  assert chat_title(chat(text='x' * 100)) == 'x' * 40
  assert chat_title(chat(title='My chat')) == 'My chat'


def test_find_chat():
  chats = [chat(id='a'), chat(id='b')]
  assert find_chat(chats, 'b') is chats[1]
  assert find_chat(chats, 'nope') is None
  assert find_chat(chats, None) is None
