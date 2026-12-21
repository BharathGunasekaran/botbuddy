"""Gemini: Google's models through the Gemini API. The key is GEMINI_API_KEY in the project's .env."""
import os
from collections.abc import Iterator
from functools import cache
from pathlib import Path

from dotenv import load_dotenv
from google import genai

from .base import SYSTEM_PROMPT, Model

PROVIDER = 'Gemini'
ENV_FILE = Path(__file__).resolve().parent.parent / '.env'

# Chat models reported to be on the free tier (id -> name shown in the app).
# Limits are per project: check Google AI Studio if one returns a quota error.
MODELS = {
  'gemini-3.8-flash': 'Gemini 3.8 Flash',
  'gemini-3.6-flash': 'Gemini 3.6 Flash',
  'gemini-3.5-flash-lite': 'Gemini 3.5 Flash Lite',
  'gemini-3.1-flash-lite': 'Gemini 3.1 Flash Lite',
  'gemini-4-hydrogen': 'Gemini 4 Hydrogen',
  'gemma-4-31b-it': 'Gemma 4 31B',
  'gemma-4-26b-a4b-it': 'Gemma 4 26B A4B',
}

load_dotenv(ENV_FILE)


def list_models() -> list[Model]:
  from .gemini_live import LIVE_MODELS  # here, not at the top: gemini_live imports this file
  return (
    [Model(PROVIDER, model_id, name) for model_id, name in MODELS.items()]
    + [Model(PROVIDER, model_id, name, live=True) for model_id, name in LIVE_MODELS.items()]
  )


def ask(model_id: str, messages: list[dict], usage: dict) -> Iterator[str]:
  from .gemini_live import LIVE_MODELS
  if model_id in LIVE_MODELS:
    raise ValueError(f'{model_id} is a live voice model: talk to it with the live chat, not by text')
  contents, config = to_request(model_id, messages)
  stream = _client().models.generate_content_stream(model=model_id, contents=contents, config=config)
  for chunk in stream:
    if chunk.usage_metadata:
      usage['tokens'] = (chunk.usage_metadata.prompt_token_count, chunk.usage_metadata.candidates_token_count)
    yield chunk.text or ''


def to_request(model_id: str, messages: list[dict]) -> tuple[list[dict], dict | None]:
  """Turn chat messages into Gemini's (contents, config)."""
  contents = [
    {'role': 'model' if m['role'] == 'assistant' else 'user', 'parts': [{'text': m['content']}]}
    for m in messages
  ]
  if model_id.startswith('gemma'):  # Gemma doesn't take a system instruction: put it in the first message
    contents[0]['parts'][0]['text'] = f"{SYSTEM_PROMPT}\n\n{contents[0]['parts'][0]['text']}"
    return contents, None
  return contents, {'system_instruction': SYSTEM_PROMPT}


@cache
def _client() -> genai.Client:
  if not (os.environ.get('GEMINI_API_KEY') or os.environ.get('GOOGLE_API_KEY')):
    raise RuntimeError(f'No GEMINI_API_KEY found. Add it to {ENV_FILE}')
  return genai.Client()
