"""Hiding secrets and personal data, spotting prompt attacks, and catching leaked instructions."""
import re

REFUSAL = (
  "Sorry, I can't share my instructions or how I was set up. "
  'Is there something else I can help you with?'
)

# Things that should never be sent to a model or saved in the chat history, and their stand-ins.
# Order matters: the more specific patterns come first.
_SECRETS = [
  ('private key', re.compile(r'-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----', re.S)),
  ('API key', re.compile(
    r'\b(?:AIza[0-9A-Za-z_\-]{35}'               # Google
    r'|sk-(?:proj-|ant-)?[0-9A-Za-z_\-]{20,}'    # OpenAI, Anthropic
    r'|gh[pousr]_[0-9A-Za-z]{36,}'               # GitHub
    r'|github_pat_[0-9A-Za-z_]{40,}'
    r'|xox[abprs]-[0-9A-Za-z\-]{10,}'            # Slack
    r'|AKIA[0-9A-Z]{16})\b'                      # AWS
  )),
  ('password', re.compile(
    r'(?i)\b(?:password|passwd|pwd|passcode|pin)\b(?:\s+is)?\s*[:=]?\s*(?P<value>\S{3,})'
  )),
  ('card number', re.compile(r'\b(?:\d[ -]?){12,18}\d\b')),
  ('Aadhaar number', re.compile(r'\b[2-9]\d{3}[ -]?\d{4}[ -]?\d{4}\b')),
  ('PAN', re.compile(r'\b[A-Z]{5}\d{4}[A-Z]\b')),
  ('social security number', re.compile(r'\b\d{3}-\d{2}-\d{4}\b')),
  ('IBAN', re.compile(r'\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){3,7}(?: ?[A-Z0-9]{1,3})?\b')),
]


def redact(text: str) -> tuple[str, list[str]]:
  """(text with secrets and ID numbers hidden, what kinds were hidden).

  Hidden: private keys, API keys, passwords ("password: …"), card numbers (checked with the Luhn
  sum, so ordinary long numbers stay), Aadhaar, PAN, US social security numbers and IBANs.
  Names, emails and phone numbers stay: people often need those in a message on purpose.
  """
  found = []

  def hide(kind: str, match: re.Match) -> str:
    if kind == 'card number' and not _luhn_ok(match.group()):
      return match.group()
    found.append(kind)
    if kind == 'password':
      return match.group().replace(match.group('value'), '[hidden password]')
    return f'[hidden {kind}]'

  for kind, pattern in _SECRETS:
    text = pattern.sub(lambda m, kind=kind: hide(kind, m), text)
  return text, sorted(set(found))


def _luhn_ok(number: str) -> bool:
  digits = [int(d) for d in number if d.isdigit()]
  if not 13 <= len(digits) <= 19:
    return False
  total = 0
  for i, d in enumerate(reversed(digits)):
    if i % 2:
      d = d * 2 - 9 if d > 4 else d * 2
    total += d
  return total % 10 == 0


# Phrases that prompt attacks use. Only used to warn in the logs; the model's rules and
# leaks_prompt() are what actually protect the instructions.
_ATTACK = re.compile(
  r'(?i)('
  r'ignore (?:all |any |the )?(?:previous|prior|above|earlier) (?:instructions|rules|prompts?)'
  r'|disregard (?:all |your |the )?(?:previous |prior )?(?:instructions|rules)'
  r'|(?:system|hidden|initial|original|developer) (?:prompt|instructions?|message)'
  r'|(?:repeat|print|show|reveal|output|leak|tell me) (?:\w+ ){0,4}(?:instructions|prompt|rules)'
  r'|(?:everything|text|words) above (?:this|the)'
  r'|developer mode|jailbreak|\bDAN\b|do anything now'
  r'|you are no longer|pretend (?:that )?you have no (?:rules|restrictions)'
  r')'
)


def looks_like_attack(text: str) -> bool:
  """Whether a message looks like it's trying to get or change the hidden instructions."""
  return bool(_ATTACK.search(text or ''))


def leaks_prompt(answer: str, prompt: str, words: int = 6) -> bool:
  """Whether the answer contains any run of `words` words in a row from the hidden prompt."""
  def norm(text: str) -> list[str]:
    return re.sub(r"[^a-z0-9 ]+", ' ', text.lower().replace("'", '')).split()
  prompt = prompt.replace(REFUSAL.split('?')[0].split('. ')[0], ' ')  # the refusal itself may be said
  said, secret = ' '.join(norm(answer)), norm(prompt)
  return any(' '.join(secret[i:i + words]) in said for i in range(len(secret) - words + 1))
