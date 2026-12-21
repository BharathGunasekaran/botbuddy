"""Ollama: local models, served by the Ollama app on this computer.

Named ollama_client.py, not ollama.py, so it can never hide the ollama library it imports.
"""
from collections.abc import Iterator

import ollama

from .base import SYSTEM_PROMPT, Model

PROVIDER = 'Ollama'


def list_models() -> list[Model]:
  """Every model pulled into Ollama; [] if Ollama isn't running."""
  try:
    return [Model(PROVIDER, m.model, m.model) for m in ollama.list().models]
  except Exception:
    return []


def ask(model_id: str, messages: list[dict], usage: dict) -> Iterator[str]:
  sent = [{'role': 'system', 'content': SYSTEM_PROMPT}] + messages
  for chunk in ollama.chat(model=model_id, messages=sent, stream=True):
    if chunk.done:
      usage['tokens'] = (chunk.prompt_eval_count, chunk.eval_count)
    yield chunk.message.content or ''
