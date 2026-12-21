"""Voice in the page: reading answers aloud, the voice settings, and turning recordings into text.

The browser does the reading. A small component (voice_bridge) runs in the page to:
  - tell Python which voices the browser has, so they can be listed in the settings
  - show a floating "Stop reading" button while something is being read
"""
import io
import time
import wave

import streamlit as st

from memo import load_settings, save_settings
from voice import (
  QUALITY_ORDER, is_good_voice, is_model_downloaded, speak_script, transcribe, voice_gender, voice_quality,
)

from . import state

GENDER_LABELS = {'female': ':material/female: Female', 'male': ':material/male: Male'}

SAMPLE_SENTENCE = "Hi! This is how I'll sound when I read your answers."

LANGUAGE_NAMES = {
  'ar': 'Arabic', 'bg': 'Bulgarian', 'ca': 'Catalan', 'cs': 'Czech', 'da': 'Danish', 'de': 'German',
  'el': 'Greek', 'en': 'English', 'es': 'Spanish', 'fi': 'Finnish', 'fr': 'French', 'he': 'Hebrew',
  'hi': 'Hindi', 'hr': 'Croatian', 'hu': 'Hungarian', 'id': 'Indonesian', 'it': 'Italian',
  'ja': 'Japanese', 'kn': 'Kannada', 'ko': 'Korean', 'ml': 'Malayalam', 'ms': 'Malay', 'nb': 'Norwegian',
  'nl': 'Dutch', 'pl': 'Polish', 'pt': 'Portuguese', 'ro': 'Romanian', 'ru': 'Russian', 'sk': 'Slovak',
  'sl': 'Slovenian', 'sv': 'Swedish', 'ta': 'Tamil', 'te': 'Telugu', 'th': 'Thai', 'tr': 'Turkish',
  'uk': 'Ukrainian', 'vi': 'Vietnamese', 'zh': 'Chinese',
}

_BRIDGE_CSS = '''
.stop-pill {
  position: fixed; right: 1.5rem; bottom: 7.5rem; z-index: 1000;
  display: inline-flex; align-items: center; gap: 0.5rem;
  padding: 0.55rem 1rem; border-radius: 999px; border: none; cursor: pointer;
  font: 600 0.9rem var(--st-font, sans-serif);
  background: var(--st-primary-color, #ff4b4b); color: #fff;
  box-shadow: 0 4px 14px rgba(0, 0, 0, 0.3);
}
.stop-pill[hidden] { display: none; }
.stop-pill:hover { filter: brightness(1.1); }
.stop-pill svg { width: 1rem; height: 1rem; fill: currentColor; }
'''

_BRIDGE_JS = '''
export default function (component) {
  const { data, setStateValue, parentElement } = component;
  const s = window.speechSynthesis;

  // Tell Python which voices this browser has (only when the list changes). Browsers can load
  // their voices a moment after the page, so the list is sent again when it changes, and an
  // empty list is only sent after waiting a little.
  const report = (allowEmpty) => {
    const voices = s ? s.getVoices().map(v => ({ name: v.name, lang: v.lang, local: v.localService })) : [];
    if ((voices.length || allowEmpty) && JSON.stringify(voices) !== JSON.stringify(data)) {
      setStateValue('voices', voices);
    }
  };
  const onVoicesChanged = () => report(false);
  report(false);
  const waitForVoices = setTimeout(() => report(true), 1500);
  if (s) s.addEventListener('voiceschanged', onVoicesChanged);

  // A floating "Stop reading" button, shown only while something is being read
  const button = document.createElement('button');
  button.className = 'stop-pill';
  button.hidden = true;
  button.title = 'Stop reading aloud';
  button.innerHTML = '<svg viewBox="0 0 24 24"><rect x="6" y="6" width="12" height="12" rx="2"/></svg>Stop reading';
  button.onclick = () => s && s.cancel();
  parentElement.appendChild(button);
  const timer = setInterval(() => { button.hidden = !(s && (s.speaking || s.pending)); }, 250);

  return () => {
    clearInterval(timer);
    clearTimeout(waitForVoices);
    if (s) s.removeEventListener('voiceschanged', onVoicesChanged);
    button.remove();
  };
}
'''

_voice_bridge = st.components.v2.component('voice_bridge', css=_BRIDGE_CSS, js=_BRIDGE_JS)


def init() -> None:
  """Load the saved voice settings once per session."""
  if 'voice_settings' not in st.session_state:
    st.session_state.voice_settings = load_settings()
  st.session_state.setdefault('browser_voices', None)  # None until the browser has said


def speak(text: str) -> None:
  """Read text aloud in the browser with the chosen voice (stops anything already being read)."""
  settings = st.session_state.voice_settings
  script = speak_script(text, voice=settings['voice'], rate=settings['rate'], pitch=settings['pitch'])
  st.html(script, unsafe_allow_javascript=True)


def bridge() -> None:
  """Run the page component that lists the browser's voices and shows the Stop button."""
  result = _voice_bridge(key='voice_bridge', data=st.session_state.browser_voices, on_voices_change=lambda: None)
  voices = getattr(result, 'voices', None)
  if isinstance(voices, list):
    st.session_state.browser_voices = voices


def voice_settings() -> None:
  """Language, voice, speed and pitch, with a button to hear a sample. Saved for next time."""
  settings = st.session_state.voice_settings
  voices = st.session_state.browser_voices
  if voices is None:
    st.caption('Loading the voices from your browser...')
    return
  if not voices:
    st.caption("Your browser didn't offer any voices to choose from, so its default voice is used.")
    _rate_pitch_and_test(settings)
    return

  current = next((v for v in voices if v['name'] == settings['voice']), None)
  languages = sorted({_language(v['lang']) for v in voices}, key=lambda code: (code != 'en', _language_name(code)))
  default_language = _language(current['lang']) if current else 'en' if 'en' in languages else languages[0]
  language = st.selectbox(
    'Language', languages, index=languages.index(default_language), format_func=_language_name,
    key='voice_language', on_change=lambda: st.session_state.pop('voice_name', None),
  )

  # Robotic and sound-effect voices are hidden unless asked for (the one in use always stays listed)
  gender = st.segmented_control(
    'Voice type', ['female', 'male'], format_func=lambda g: GENDER_LABELS[g], key='voice_gender',
    help='Pick one to list only those voices; pick it again to list all.',
  )
  show_all = st.checkbox('Show robotic and fun voices', key='voice_show_all')

  def wanted(v: dict) -> bool:
    if v['name'] == settings['voice']:
      return True
    if gender and voice_gender(v['name']) != gender:
      return False
    return show_all or is_good_voice(v['name'], v.get('local', True))

  shown = [v for v in voices if _language(v['lang']) == language and wanted(v)]
  shown.sort(key=lambda v: (QUALITY_ORDER.index(voice_quality(v['name'], v.get('local', True))), v['name'].lower()))

  # '' stands for the system voice, which the browser uses when no voice is picked (saved as None)
  choices = [''] + [v['name'] for v in shown]
  by_name = {v['name']: v for v in voices}
  st.selectbox(
    'Voice', choices, index=choices.index(settings['voice']) if settings['voice'] in choices else 0,
    format_func=lambda name: _voice_label(by_name[name]) if name else 'System voice (recommended)',
    key='voice_name', on_change=_save, args=('voice', 'voice_name'),
    help="The system voice is your computer's own reading voice, and usually sounds best. "
         "'online' voices send the text to their provider (for example Google) to be read.",
  )
  _rate_pitch_and_test(settings)
  st.caption(
    'For more natural voices on a Mac: System Settings → Accessibility → Spoken Content → '
    'System voice → Manage Voices, download an **Enhanced** or **Premium** voice, then reload this page.'
  )


def _rate_pitch_and_test(settings: dict) -> None:
  st.slider('Speed', 0.5, 2.0, float(settings['rate']), 0.1, format='%.1f×',
            key='voice_rate', on_change=_save, args=('rate', 'voice_rate'))
  st.slider('Pitch', 0.5, 2.0, float(settings['pitch']), 0.1, format='%.1f',
            key='voice_pitch', on_change=_save, args=('pitch', 'voice_pitch'))
  if st.button('Test voice', icon=':material/play_arrow:', width='stretch'):
    speak(SAMPLE_SENTENCE)


def recording_to_text(recording) -> str:
  """The words in a recording from the chat box's mic ('' with a warning if none were found)."""
  audio = recording.getvalue()
  first_time = not is_model_downloaded()
  start = time.perf_counter()
  try:
    message = ('Downloading the speech model (about 150 MB, first time only)...'
               if first_time else 'Turning your speech into text...')
    with st.spinner(message):
      text = transcribe(audio)
  except Exception as e:
    state.log(f'✗ speech to text failed: {type(e).__name__}: {e}')
    st.warning(f'Could not turn the recording into text. ({type(e).__name__}: {e})', icon=':material/mic_off:')
    return ''

  state.log(f'🎤 {_seconds(audio):.1f}s of speech → text in {time.perf_counter() - start:.1f}s')
  if not text:
    st.warning("Didn't catch any words in that recording. Try again, a little closer to the mic.",
               icon=':material/mic_off:')
  return text


def _save(setting: str, widget_key: str) -> None:
  st.session_state.voice_settings[setting] = st.session_state[widget_key] or None
  try:
    save_settings(st.session_state.voice_settings)
  except OSError as e:
    state.log(f'✗ could not save voice settings: {e}')


def _language(lang: str) -> str:
  return lang.replace('_', '-').split('-')[0].lower()


def _language_name(code: str) -> str:
  return LANGUAGE_NAMES.get(code, code)


def _voice_label(voice: dict) -> str:
  lang = voice['lang'].replace('_', '-')
  region = lang.split('-')[1] if '-' in lang else ''
  name = voice['name']
  if region and not name.endswith(')'):  # 'Eddy (English (United States))' already says where it's from
    name += f' ({region})'
  quality = voice_quality(voice['name'], voice.get('local', True))
  tags = [voice_gender(voice['name']) or '', {'online': 'online', 'robotic': 'robotic', 'novelty': 'fun'}.get(quality, '')]
  return ' · '.join([name] + [t for t in tags if t])


def _seconds(wav_bytes: bytes) -> float:
  try:
    with wave.open(io.BytesIO(wav_bytes)) as wav:
      return wav.getnframes() / wav.getframerate()
  except Exception:
    return 0.0
