"""All chat models, one client file per provider.

  base.py           Model type and the system prompt shared by every model
  ollama_client.py  local models through Ollama
  gemini_client.py  Google's models through the Gemini API
  gemini_live.py    Gemini Live: real-time voice sessions (tokens, voices, instructions)
  errors.py         friendly_error(): errors turned into plain messages that say what to do

To add a provider: write a <name>_client.py with PROVIDER, list_models() and ask(),
then add it to CLIENTS below.

Messages are always [{'role': 'user' | 'assistant', 'content': str}, ...].
"""
from collections.abc import Iterator

from . import gemini_client, gemini_live, ollama_client
from .base import SYSTEM_PROMPT, Model
from .errors import friendly_error

CLIENTS = {client.PROVIDER: client for client in (ollama_client, gemini_client)}
PROVIDERS = tuple(CLIENTS)

__all__ = ['CLIENTS', 'PROVIDERS', 'SYSTEM_PROMPT', 'Model', 'ask', 'friendly_error', 'gemini_live', 'list_models']


def list_models() -> list[Model]:
  return [model for client in CLIENTS.values() for model in client.list_models()]


def ask(model: Model, messages: list[dict], usage: dict) -> Iterator[str]:
  """Yield the model's reply piece by piece. Sets usage['tokens'] = (in, out) when known."""
  client = CLIENTS.get(model.provider)
  if client is None:
    raise ValueError(f'Unknown provider: {model.provider}')
  yield from client.ask(model.id, messages, usage)
