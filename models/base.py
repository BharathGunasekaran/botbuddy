"""What every model client shares: the Model type and the system prompt."""
from dataclasses import dataclass

SYSTEM_PROMPT = (
  "You are a helpful assistant. Don't make a very long answer. Keep it concise. "
  "Don't repeat yourself. Don't make up information. If you don't know the answer, confirm that."
)


@dataclass(frozen=True)
class Model:
  provider: str  # 'Ollama' or 'Gemini'
  id: str        # what the provider calls it, e.g. 'mistral:7b'
  name: str      # what the app shows
  live: bool = False  # a live voice model (Gemini Live): talked to in real time, not by text

  @property
  def label(self) -> str:
    """Unique key for the model; chats in memo/history.json are stored under it."""
    return f'{self.provider} · {self.id}'
