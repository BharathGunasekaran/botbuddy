"""Turning errors from Ollama and Gemini into short messages that say what to do."""
import httpx
import ollama
from google.genai import errors as genai_errors


def friendly_error(e: Exception) -> str:
  """A plain-language explanation of an error from a model, with what to try next."""
  text = str(e)
  if isinstance(e, genai_errors.APIError):
    code = getattr(e, 'code', None)
    if code == 429:
      return "Gemini's rate limit or free quota for this model was reached. Wait a minute, or pick another model."
    if code in (401, 403) or 'API key not valid' in text or 'API_KEY_INVALID' in text:
      return "Gemini didn't accept the API key. Check GEMINI_API_KEY in .env, then restart the app."
    if code == 404:
      return "This Gemini model isn't available for your API key (it may have been renamed or retired). Pick another model."
    if code == 400:
      return f'Gemini rejected the request: {getattr(e, "message", None) or text}'
    if code and code >= 500:
      return 'Gemini is busy or having trouble right now (server error). Try again in a moment, or pick another model.'
  if isinstance(e, ollama.ResponseError):
    if e.status_code == 404:
      return f'Ollama doesn\'t have this model. Pull it first: ollama pull <model>. ({e.error})'
    return f'Ollama had a problem: {e.error}'
  if isinstance(e, (ConnectionError, httpx.ConnectError)):
    return "Can't reach Ollama. Is the Ollama app running?"
  if isinstance(e, (TimeoutError, httpx.TimeoutException)):
    return 'The model took too long to answer. Try again, or try a smaller model.'
  if isinstance(e, RuntimeError) and 'GEMINI_API_KEY' in text:
    return text
  return f'{type(e).__name__}: {text}'
