"""Ollama: local models, served by the Ollama app on this computer.

Named ollama_client.py, not ollama.py, so it can never hide the ollama library it imports.
"""
from collections.abc import Iterator

import ollama

from .base import SYSTEM_PROMPT, Model

PROVIDER = 'Ollama'
TIMEOUT_SECONDS = 120  # give up if Ollama sends nothing for this long

_client = ollama.Client(timeout=TIMEOUT_SECONDS)


def list_models() -> list[Model]:
  """Every model pulled into Ollama; [] if Ollama isn't running."""
  try:
    return [Model(PROVIDER, m.model, m.model) for m in _client.list().models]
  except Exception:
    return []


def ask(model_id: str, messages: list[dict], usage: dict) -> Iterator[str]:
  sent = [{'role': 'system', 'content': SYSTEM_PROMPT}] + messages
  for chunk in _client.chat(model=model_id, messages=sent, stream=True):
    if chunk.done:
      usage['tokens'] = (chunk.prompt_eval_count, chunk.eval_count)
    yield chunk.message.content or ''
