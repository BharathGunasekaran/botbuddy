"""Voice: talking to the app and having answers read aloud. Both run on this computer.

  speech_to_text.py  your recording → text, with Whisper running locally
  text_to_speech.py  answer → speech, with the browser's built-in voices
"""
from .speech_to_text import is_model_downloaded, transcribe
from .text_to_speech import QUALITY_ORDER, is_good_voice, speak_script, speakable_text, voice_gender, voice_quality

__all__ = [
  'QUALITY_ORDER', 'is_good_voice', 'is_model_downloaded', 'speak_script', 'speakable_text', 'transcribe',
  'voice_gender', 'voice_quality',
]
