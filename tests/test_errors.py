import pytest
from google.genai import errors as genai_errors

from models import friendly_error, gemini_client


def gemini_error(code):
  return genai_errors.APIError(code, {'error': {'code': code, 'message': 'boom', 'status': 'X'}})


@pytest.mark.parametrize('code, words', [
  (429, 'quota'), (403, 'API key'), (404, "isn't available"), (503, 'busy'), (400, 'rejected'),
])
def test_gemini_errors_say_what_to_do(code, words):
  assert words in friendly_error(gemini_error(code))


def test_ollama_not_running():
  assert 'Ollama app running' in friendly_error(ConnectionError('refused'))


def test_unknown_errors_keep_their_details():
  assert friendly_error(KeyError('x')) == "KeyError: 'x'"


def test_a_busy_gemini_model_is_tried_again(monkeypatch):
  calls = []

  class Chunk:
    text, usage_metadata, prompt_feedback = 'Paris', None, None

  class Models:
    def generate_content_stream(self, **kwargs):
      calls.append(1)
      if len(calls) == 1:
        raise genai_errors.ServerError(503, {'error': {'code': 503, 'message': 'busy', 'status': 'UNAVAILABLE'}})
      return iter([Chunk()])

  class Client:
    models = Models()

  monkeypatch.setattr(gemini_client, '_client', lambda: Client())
  monkeypatch.setattr(gemini_client, 'RETRY_WAIT', 0)
  usage = {}
  assert ''.join(gemini_client.ask('gemini-3.5-flash-lite', [{'role': 'user', 'content': 'hi'}], usage)) == 'Paris'
  assert len(calls) == 2 and usage['retried']
