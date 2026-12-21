"""The chat: past messages, sending a question (typed or spoken), web search, reading aloud, and Retry.

For a live model (Gemini Live) the chat box is replaced by the live bar from live.py.
"""
import time

import streamlit as st

from memo import new_chat
from models import SYSTEM_PROMPT, Model, ask, friendly_error
from safety import REFUSAL, leaks_prompt, looks_like_attack, redact
from tools import add_results_to_question, web_search

from . import live, speech, state
from .icons import PROVIDER_ICONS, USER_ICON


def render(col, model: Model, chat: dict | None, use_web: bool, read_aloud: bool) -> dict | None:
  """Draw the chat in col and answer a new question if there is one. Returns the open chat."""
  bot_icon = PROVIDER_ICONS[model.provider]
  col.title(':material/smart_toy: BotBuddy')
  col.caption(f'{bot_icon} {model.name}' + (' · live voice chat' if model.live else ''))

  # The messages are in one container, so whatever comes after it keeps its place as the chat grows
  with col.container():
    for i, message in enumerate(chat['messages'] if chat else []):
      _show_message(message, bot_icon, key=f"{chat['id']}-{i}")

  if model.live:  # a live voice model: a live chat panel instead of the chat box
    return live.render(col, model, chat)

  # The mic button in the chat box records a question; it's turned into text on this computer
  submitted = st.chat_input(f'Ask {model.name}… or tap the mic to talk', accept_audio=True)
  question, spoken = _question_from(col, submitted)
  if not question:
    question, spoken = st.session_state.pop('retry', None), False
  if question:
    chat = _answer(col, model, chat, question, spoken, use_web, read_aloud, bot_icon)

  _show_failed(col, model, chat, bot_icon)
  return chat


def show_sources(sources: list[dict]) -> None:
  with st.expander(f'Sources ({len(sources)})', icon=':material/link:'):
    for i, r in enumerate(sources, 1):
      st.markdown(f"{i}. [{r['title']}]({r['href']})")


def _show_message(message: dict, bot_icon: str, key: str) -> None:
  if message['role'] == 'user':
    _show_question(st, message['content'], message.get('spoken', False))
    return
  with st.chat_message('assistant', avatar=bot_icon):
    st.write(message['content'])
    if message.get('sources'):
      show_sources(message['sources'])
    _listen_button(message['content'], key)


def _show_question(where, text: str, spoken: bool) -> None:
  with where.chat_message('user', avatar=USER_ICON):
    st.write(text)
    if spoken:
      st.caption(':material/mic: Spoken')


def _listen_button(text: str, key: str) -> None:
  """Reads the answer aloud; while reading, a floating Stop reading button appears."""
  if st.button('Listen', icon=':material/volume_up:', type='tertiary', key=f'speak-{key}',
               help='Read this answer aloud'):
    speech.speak(text)


def _question_from(col, submitted) -> tuple[str | None, bool]:
  """(question, spoken) from the chat box: typed text, the words of a recording, or both."""
  if submitted is None:
    return None, False
  if isinstance(submitted, str):
    return submitted.strip() or None, False
  typed = (submitted.text or '').strip()
  if not submitted.audio:
    return typed or None, False
  with col:
    words = speech.recording_to_text(submitted.audio)
  return ' '.join(part for part in (typed, words) if part) or None, bool(words)


def _answer(
  col, model: Model, chat: dict | None, question: str, spoken: bool, use_web: bool, read_aloud: bool,
  bot_icon: str,
) -> dict | None:
  """Send the question and stream the answer. Returns the chat (None if a new chat's first question failed)."""
  st.session_state.failed = None
  # Secrets and ID numbers are hidden before anything is sent or saved
  question, hidden = redact(question)
  if hidden:
    state.log(f"🔒 hid {', '.join(hidden)} before sending")
  if looks_like_attack(question):
    state.log('⚠ this message looks like a prompt attack (asking for or changing the hidden instructions)')
  if chat is None:  # first message: create the chat
    chat = new_chat(model.label)
    st.session_state.chats.append(chat)
    st.session_state.open[model.label] = chat['id']
  messages = chat['messages']

  turn = col.empty()  # holds this question and answer, cleared if it fails
  turn_box = turn.container()
  _show_question(turn_box, question, spoken)
  if hidden:
    turn_box.caption(f":material/lock: Hid your {' and '.join(hidden)} before sending, to keep it private.")
  messages.append({'role': 'user', 'content': question, **({'spoken': True} if spoken else {})})

  with turn_box.chat_message('assistant', avatar=bot_icon):
    # Only role and content go to the model; the last message gets the search results
    sent = [{'role': m['role'], 'content': m['content']} for m in messages]
    results = _search(question) if use_web else []
    if results:
      sent[-1]['content'] = add_results_to_question(question, results)

    try:
      answer = _stream_answer(model, sent)
    except Exception as e:
      turn.empty()  # the question and error are shown again below, with Retry
      messages.pop()  # take the question out; Retry sends it again
      if not messages:  # drop the chat if it's now empty
        st.session_state.chats.remove(chat)
        st.session_state.open.pop(model.label, None)
        chat = None
      st.session_state.failed = {
        'label': model.label, 'chat': chat and chat['id'], 'question': question, 'error': friendly_error(e),
      }
      return chat

    if results:
      show_sources(results)
    messages.append({'role': 'assistant', 'content': answer, **({'sources': results} if results else {})})
    _listen_button(answer, key=f"{chat['id']}-{len(messages) - 1}")
    if read_aloud:
      speech.speak(answer)
  state.save()
  return chat


def _search(question: str) -> list[dict]:
  """Web results for the question, or [] (with a warning) if the search finds nothing or fails."""
  start = time.perf_counter()
  try:
    with st.spinner('Searching the web...'):
      results = web_search(question, on_empty=lambda backend, e: state.log(f'⚠ web search via {backend} got nothing: {e}'))
  except Exception as e:
    state.log(f'⚠ web search failed, answering without it: {type(e).__name__}: {e}')
    print(f'Web search failed: {type(e).__name__}: {e}')  # also shows in the terminal
    st.warning(f'Web search failed, answering without it. ({type(e).__name__}: {e})', icon=':material/wifi_off:')
    return []

  state.log(f'🔍 web search: {len(results)} results in {time.perf_counter() - start:.1f}s')
  if not results:
    st.warning('Web search found nothing (the free search engines may be blocking requests), '
               'answering without it.', icon=':material/search_off:')
  return results


class _Leak(Exception):
  """The answer started giving away the hidden instructions."""


def _stream_answer(model: Model, sent: list[dict]) -> str:
  """Stream the reply into the page and log how long it took. Raises if the model fails.

  If the answer starts repeating the hidden instructions, it's stopped and replaced by REFUSAL.
  """
  usage, timing = {}, {}
  state.log(f'→ {model.label}: sending {len(sent)} message(s)')
  start = time.perf_counter()
  so_far = []

  def timed():
    for piece in ask(model, sent, usage):
      timing.setdefault('first', time.perf_counter() - start)  # time until the first words arrived
      so_far.append(piece)
      if leaks_prompt(''.join(so_far), SYSTEM_PROMPT):
        raise _Leak
      yield piece

  box = st.empty()
  try:
    answer = box.write_stream(timed())
  except _Leak:
    box.markdown(REFUSAL)
    state.log('🛡 the answer started giving away the hidden instructions: stopped and replaced')
    return REFUSAL
  except Exception as e:
    state.log(f'✗ error after {time.perf_counter() - start:.1f}s: {type(e).__name__}: {e}')
    raise

  if not isinstance(answer, str) or not answer.strip():
    state.log('✗ the model sent an empty answer')
    raise RuntimeError('The model sent an empty answer (it may have been blocked by a safety filter). Try again or rephrase.')
  if usage.get('retried'):
    state.log('↻ the model was busy, so it was asked a second time')

  tokens_in, tokens_out = usage.get('tokens', ('?', '?'))
  state.log(
    f"✓ done in {time.perf_counter() - start:.1f}s "
    f"(first words {timing.get('first', 0):.1f}s), tokens in {tokens_in} / out {tokens_out}"
  )
  return answer


def _show_failed(col, model: Model, chat: dict | None, bot_icon: str) -> None:
  """If the last question in this chat failed, show it with the error and a Retry button."""
  failed = st.session_state.failed
  if not failed or failed['label'] != model.label or failed['chat'] != (chat and chat['id']):
    return
  col.chat_message('user', avatar=USER_ICON).write(failed['question'])
  with col.chat_message('assistant', avatar=bot_icon):
    st.error(f"Error: {failed['error']}", icon=':material/error:')
    st.button('Retry', on_click=_retry, icon=':material/refresh:')


def _retry() -> None:
  st.session_state.retry = st.session_state.failed['question']
  st.session_state.failed = None
