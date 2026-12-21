"""Speech to text on this computer, with Whisper (through the faster-whisper library).

Audio never leaves the machine. The first use downloads the model (about 150 MB for 'base')
into the Hugging Face cache (~/.cache/huggingface); after that it works offline.
"""
import io
import wave
from functools import cache

import numpy as np

# Bigger models are more accurate but slower: tiny, base, small, medium, large-v3
MODEL_SIZE = 'base'
SAMPLE_RATE = 16000  # what Whisper expects


def transcribe(wav_bytes: bytes) -> str:
  """The words spoken in a WAV recording, as text ('' if nothing was said)."""
  segments, _ = _model().transcribe(read_wav(wav_bytes), vad_filter=True)  # vad_filter skips silence
  return ' '.join(segment.text.strip() for segment in segments).strip()


def is_model_downloaded() -> bool:
  """Whether the Whisper model is already on disk (so the first transcription won't download it)."""
  try:
    from huggingface_hub import try_to_load_from_cache
    return isinstance(try_to_load_from_cache(f'Systran/faster-whisper-{MODEL_SIZE}', 'model.bin'), str)
  except Exception:
    return False


def read_wav(wav_bytes: bytes) -> np.ndarray:
  """WAV bytes as Whisper wants them: mono float32 samples between -1 and 1, at 16 kHz.

  Decoded here with the standard library rather than by faster-whisper, whose decoder (PyAV)
  breaks with newer PyAV versions.
  """
  with wave.open(io.BytesIO(wav_bytes)) as wav:
    channels, width, rate = wav.getnchannels(), wav.getsampwidth(), wav.getframerate()
    frames = wav.readframes(wav.getnframes())

  if width == 2:
    audio = np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768
  elif width == 4:
    audio = np.frombuffer(frames, dtype=np.int32).astype(np.float32) / 2147483648
  elif width == 1:
    audio = (np.frombuffer(frames, dtype=np.uint8).astype(np.float32) - 128) / 128
  else:
    raise ValueError(f'Unsupported WAV sample width: {width * 8}-bit')

  if channels > 1:
    audio = audio.reshape(-1, channels).mean(axis=1)
  if rate != SAMPLE_RATE and len(audio):
    duration = len(audio) / rate
    audio = np.interp(
      np.linspace(0, duration, int(duration * SAMPLE_RATE), endpoint=False),
      np.arange(len(audio)) / rate, audio,
    ).astype(np.float32)
  return audio


@cache
def _model():
  from faster_whisper import WhisperModel  # imported here so the app starts fast
  return WhisperModel(MODEL_SIZE, device='cpu', compute_type='int8')
