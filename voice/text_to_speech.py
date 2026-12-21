"""Reading text aloud with the browser's built-in voices (the Web Speech API).

Nothing is installed and nothing is sent anywhere: the browser speaks with the voices of the
operating system. This module only prepares the text and the small script that speaks it.
"""
import json
import re

CHUNK_LENGTH = 200  # browsers can stop part-way through long utterances, so text is spoken in pieces


def speakable_text(markdown: str) -> str:
  """Markdown turned into plain text that sounds right when read aloud."""
  text = re.sub(r'```.*?```', ' (code omitted) ', markdown, flags=re.S)  # code blocks
  text = re.sub(r'`([^`]*)`', r'\1', text)                                # inline code
  text = re.sub(r'!\[[^\]]*\]\([^)]*\)', ' ', text)                       # images
  text = re.sub(r'\[([^\]]+)\]\([^)]*\)', r'\1', text)                    # links: keep the words
  text = re.sub(r'\[\d+\]', '', text)                                     # citations like [1]
  text = re.sub(r'https?://\S+', ' ', text)                               # bare links
  text = re.sub(r'^\s{0,3}(#{1,6}|>|[-*+]|\d+\.)\s+', '', text, flags=re.M)  # headings, quotes, lists
  text = re.sub(r'(\*\*|__|\*|_|~~)(.+?)\1', r'\2', text)                 # bold, italic, strikethrough
  text = re.sub(r'\|', ' ', text)                                         # table borders
  return re.sub(r'\s+', ' ', text).strip()


def chunks(text: str, limit: int = CHUNK_LENGTH) -> list[str]:
  """Split text into pieces of at most `limit` characters, at sentence ends where possible."""
  pieces, current = [], ''
  for sentence in re.split(r'(?<=[.!?])\s+', text):
    while len(sentence) > limit:  # one very long sentence: split at the last space before the limit
      cut = sentence.rfind(' ', 0, limit)
      cut = cut if cut > 0 else limit
      if current:
        pieces.append(current)
        current = ''
      pieces.append(sentence[:cut].strip())
      sentence = sentence[cut:].strip()
    if current and len(current) + 1 + len(sentence) > limit:
      pieces.append(current)
      current = sentence
    else:
      current = f'{current} {sentence}'.strip()
  if current:
    pieces.append(current)
  return [p for p in pieces if p]


def speak_script(markdown: str, voice: str | None = None, rate: float = 1.0, pitch: float = 1.0) -> str:
  """An HTML <script> that stops anything being read and reads this text aloud.

  voice is the name of a browser voice (None for the default); rate and pitch go from 0.5 to 2.
  """
  def js(value) -> str:  # '<\/' stops text such as "</script>" in an answer from ending the script early
    return json.dumps(value).replace('</', '<\\/')

  pieces = chunks(speakable_text(markdown))
  rate, pitch = _clamp(rate), _clamp(pitch)
  return (
    '<script>(() => {'
    ' const s = window.speechSynthesis; if (!s) return; s.cancel();'
    f' const pieces = {js(pieces)}, name = {js(voice)}, rate = {rate}, pitch = {pitch};'
    ' const go = () => {'
    '  const v = name ? s.getVoices().find(v => v.name === name) : null;'
    '  for (const piece of pieces) {'
    '   const u = new SpeechSynthesisUtterance(piece);'
    '   if (v) { u.voice = v; u.lang = v.lang; }'
    '   u.rate = rate; u.pitch = pitch; s.speak(u);'
    '  }'
    ' };'
    # Some browsers load their voice list a moment after the page; wait for it if a voice was chosen
    ' if (name && !s.getVoices().length) {'
    '  s.addEventListener("voiceschanged", go, { once: true });'
    '  setTimeout(() => { if (!s.speaking && !s.pending) go(); }, 1000);'
    ' } else go();'
    '})();</script>'
  )


def _clamp(value: float) -> float:
  return round(min(2.0, max(0.5, float(value))), 2)


# How good a browser voice sounds. On a Mac the browser lists many voices, but most of them are
# sound effects (Bells, Bubbles, Zarvox...) or old robotic voices (Fred, Grandpa, Reed...).
NOVELTY_VOICES = {
  'Albert', 'Bad News', 'Bahh', 'Bells', 'Boing', 'Bubbles', 'Cellos', 'Good News', 'Jester', 'Organ',
  'Superstar', 'Trinoids', 'Whisper', 'Wobble', 'Zarvox',
}
ROBOTIC_VOICES = {'Fred', 'Junior', 'Kathy', 'Ralph'}
ROBOTIC_FAMILIES = ('Eddy', 'Flo', 'Grandma', 'Grandpa', 'Reed', 'Rocko', 'Sandy', 'Shelley')

QUALITY_ORDER = ('premium', 'enhanced', 'online', 'standard', 'robotic', 'novelty')  # best first


def voice_quality(name: str, local: bool = True) -> str:
  """One of QUALITY_ORDER for a browser voice, from its name.

  premium / enhanced  the natural-sounding voices you can download in the Mac's settings
  online              voices read by a provider over the internet, such as Chrome's Google voices
  standard            ordinary voices such as Samantha or Daniel
  robotic / novelty   old robotic voices and sound-effect voices
  """
  if '(Premium)' in name:
    return 'premium'
  if '(Enhanced)' in name:
    return 'enhanced'
  if not local:
    return 'online'
  base = name.split(' (')[0]
  if base in NOVELTY_VOICES:
    return 'novelty'
  if base in ROBOTIC_VOICES or base in ROBOTIC_FAMILIES:
    return 'robotic'
  return 'standard'


def is_good_voice(name: str, local: bool = True) -> bool:
  return voice_quality(name, local) not in ('robotic', 'novelty')


# Whether a voice sounds female or male. Browsers don't say, so this goes by the voice's name.
# Taken from the Mac's own voice details, plus the downloadable Enhanced / Premium voices.
FEMALE_VOICES = {
  # Mac voices
  'Alice', 'Alva', 'Amélie', 'Amira', 'Anna', 'Aru', 'Carmit', 'Damayanti', 'Daria', 'Ellen', 'Flo', 'Geeta',
  'Grandma', 'Ioana', 'Joana', 'Kanya', 'Karen', 'Kathy', 'Kyoko', 'Lana', 'Laura', 'Lekha', 'Lesya', 'Linh',
  'Luciana', 'Meijia', 'Melina', 'Milena', 'Moira', 'Montse', 'Mónica', 'Nora', 'Ona', 'Paulina', 'Piya',
  'Samantha', 'Sandy', 'Sara', 'Satu', 'Shelley', 'Sinji', 'Soumya', 'Tara', 'Tessa', 'Tina', 'Tingting',
  'Tünde', 'Vani', 'Yelda', 'Yuna', 'Zosia', 'Zuzana',
  # downloadable Enhanced / Premium voices
  'Allison', 'Ava', 'Catherine', 'Fiona', 'Isha', 'Joelle', 'Kate', 'Matilda', 'Nicky', 'Noelle', 'Serena',
  'Susan', 'Veena', 'Zoe',
  # novelty voices that sound female
  'Superstar', 'Whisper',
}
MALE_VOICES = {
  # Mac voices
  'Albert', 'Aman', 'Daniel', 'Eddy', 'Fred', 'Grandpa', 'Jacques', 'Junior', 'Majed', 'Ralph', 'Reed', 'Rishi',
  'Rocko', 'Thomas', 'Xander',
  # downloadable Enhanced / Premium voices
  'Aaron', 'Arthur', 'Evan', 'Gordon', 'Jamie', 'Lee', 'Nathan', 'Oliver', 'Tom',
  # novelty voices that sound male
  'Bad News', 'Boing', 'Good News', 'Jester',
}


def voice_gender(name: str) -> str | None:
  """'female', 'male', or None when it isn't known (sound effects, voices this table doesn't know)."""
  if name.startswith('Google'):  # Chrome's online voices: all female except "Google UK English Male"
    return 'male' if name.endswith('Male') else 'female'
  base = name.split(' (')[0]
  if base in FEMALE_VOICES:
    return 'female'
  if base in MALE_VOICES:
    return 'male'
  return None
