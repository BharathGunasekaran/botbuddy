"""Safety checks around the models: hiding secrets and personal data, and spotting prompt attacks.

  guard.py  redact()         hides card numbers, passwords, API keys, ID numbers… in a message
            looks_like_attack() spots messages trying to get the hidden instructions or change them
            leaks_prompt()   checks an answer for the hidden instructions, so they're never shown
            REFUSAL          what's shown instead of an answer that gave the instructions away

The system prompt (models/base.py) asks the model to follow the same rules; these checks are the
second line, in code, for when a model doesn't.
"""
from .guard import REFUSAL, leaks_prompt, looks_like_attack, redact

__all__ = ['REFUSAL', 'leaks_prompt', 'looks_like_attack', 'redact']
