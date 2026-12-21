import pytest

import models
from models import SYSTEM_PROMPT, Model, gemini_client, gemini_live, ollama_client

MESSAGES = [
  {'role': 'user', 'content': 'hi'},
  {'role': 'assistant', 'content': 'hello'},
  {'role': 'user', 'content': 'why?'},
]


def test_label_matches_what_history_json_uses():
  assert Model('Ollama', 'mistral:7b', 'mistral:7b').label == 'Ollama · mistral:7b'


def test_every_provider_has_a_client():
  assert models.PROVIDERS == ('Ollama', 'Gemini')
  for client in models.CLIENTS.values():
    assert callable(client.list_models) and callable(client.ask)


def test_gemini_request_maps_roles_and_sets_system_instruction():
  contents, config = gemini_client.to_request('gemini-3.8-flash', MESSAGES)
  assert [c['role'] for c in contents] == ['user', 'model', 'user']
  assert contents[2]['parts'] == [{'text': 'why?'}]
  assert config == {'system_instruction': SYSTEM_PROMPT}


def test_gemma_gets_the_system_prompt_in_its_first_message():
  contents, config = gemini_client.to_request('gemma-4-31b-it', MESSAGES)
  assert config is None
  assert contents[0]['parts'][0]['text'] == f'{SYSTEM_PROMPT}\n\nhi'
  assert MESSAGES[0]['content'] == 'hi'  # the chat itself is not changed


def test_models_list_ollama_first_then_gemini(monkeypatch):
  monkeypatch.setattr(ollama_client, 'list_models', lambda: [Model('Ollama', 'mistral:7b', 'mistral:7b')])
  found = models.list_models()
  assert found[0] == Model('Ollama', 'mistral:7b', 'mistral:7b')
  assert [m.id for m in found[1:]] == list(gemini_client.MODELS) + list(gemini_live.LIVE_MODELS)
  assert [m.live for m in found] == [False] * (1 + len(gemini_client.MODELS)) + [True] * len(gemini_live.LIVE_MODELS)


def test_ollama_not_running_gives_no_ollama_models(monkeypatch):
  def refuse():
    raise ConnectionError('refused')
  monkeypatch.setattr(ollama_client._client, 'list', refuse)
  assert ollama_client.list_models() == []


def test_ask_sends_to_the_right_client(monkeypatch):
  def fake_ask(model_id, messages, usage):
    usage['tokens'] = (1, 2)
    yield f'reply from {model_id}'
  monkeypatch.setattr(ollama_client, 'ask', fake_ask)
  usage = {}
  assert list(models.ask(Model('Ollama', 'mistral:7b', 'm'), MESSAGES, usage)) == ['reply from mistral:7b']
  assert usage == {'tokens': (1, 2)}


def test_unknown_provider_is_an_error():
  with pytest.raises(ValueError, match='Unknown provider'):
    list(models.ask(Model('Nope', 'x', 'x'), MESSAGES, {}))


def test_missing_gemini_key_gives_a_clear_error(monkeypatch):
  monkeypatch.delenv('GEMINI_API_KEY', raising=False)
  monkeypatch.delenv('GOOGLE_API_KEY', raising=False)
  gemini_client._client.cache_clear()
  with pytest.raises(RuntimeError, match='No GEMINI_API_KEY'):
    list(models.ask(Model('Gemini', 'gemini-3.8-flash', 'x'), MESSAGES, {}))
  gemini_client._client.cache_clear()
