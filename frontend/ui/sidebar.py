"""Sidebar: model picker, web search and read-aloud toggles, voice settings, and the chat history
list (new, open, rename, delete)."""
import streamlit as st

from memo import chat_title
from models import PROVIDERS, Model

from . import speech, state
from .icons import PROVIDER_ICONS

TITLE_LENGTH = 28  # longer titles are cut with "…" so the rename and delete icons fit


def pick_model(models: list[Model]) -> Model | None:
  """Provider toggle, then one click on a model. None if that provider has no models."""
  provider = st.sidebar.segmented_control(
    'Provider', PROVIDERS, default=PROVIDERS[0], required=True, key='provider',
    format_func=lambda p: f'{PROVIDER_ICONS[p]} {p}',
  )
  by_label = {m.label: m for m in models if m.provider == provider}
  if not by_label:
    st.sidebar.warning(f'No {provider} models found. Is {provider} running?', icon=':material/warning:')
    return None

  # Each provider remembers the model picked for it, so switching provider back keeps it
  key = f'model-{provider}'
  picked = st.session_state.picked
  if st.session_state.get(key) not in by_label:  # e.g. that Ollama model was removed
    st.session_state.pop(key, None)
    if picked.get(provider) in by_label:
      st.session_state[key] = picked[provider]
  label = st.sidebar.radio(
    'Model', list(by_label), key=key,
    format_func=lambda l: f':material/graphic_eq: {by_label[l].name}' if by_label[l].live else by_label[l].name,
  )
  picked[provider] = label
  return by_label[label]


def web_search_toggle() -> bool:
  return st.sidebar.toggle(
    ':material/travel_explore: Web search', key='web_search',
    help='Search the web for each message and give the results to the model',
  )


def voice_controls() -> bool:
  """Read-aloud toggle and the voice settings. Returns whether every answer should be read aloud."""
  read_aloud = st.sidebar.toggle(
    ':material/volume_up: Read answers aloud', key='read_aloud',
    help="Reads each answer as it arrives. Any answer can also be played with its Listen button.",
  )
  with st.sidebar.expander('Voice settings', icon=':material/record_voice_over:'):
    speech.voice_settings()
  return read_aloud


def history(model: Model, chat: dict | None) -> None:
  """New chat button, search box, and this model's chats (newest first) with rename and delete."""
  st.sidebar.divider()
  st.sidebar.button('New chat', icon=':material/add:', on_click=_open, args=(model.label, None), width='stretch')

  st.sidebar.subheader(':material/history: History')
  model_chats = [c for c in reversed(st.session_state.chats) if c['model'] == model.label]
  find = st.sidebar.text_input(
    'Search chats', placeholder='Search chats', label_visibility='collapsed', icon=':material/search:'
  )
  shown = [c for c in model_chats if find.lower() in chat_title(c).lower()]
  if not shown:
    st.sidebar.caption('No chats yet.' if not model_chats else 'No matching chats.')

  for c in shown:
    _chat_row(model, c, is_open=chat is not None and c['id'] == chat['id'])

  if model_chats and st.sidebar.button('Delete all chats', icon=':material/delete_sweep:', width='stretch'):
    _delete_dialog(
      model.label, [c['id'] for c in model_chats],
      f"Delete all {len(model_chats)} chat(s) for {model.name}? This can't be undone.",
    )


def _chat_row(model: Model, chat: dict, is_open: bool) -> None:
  """One history row: the chat title, then rename and delete icons."""
  title_col, edit_col, del_col = st.sidebar.columns([6, 1, 1], gap='xxsmall', vertical_alignment='center')
  title = chat_title(chat)
  chat_id = chat['id']
  title_col.button(
    title if len(title) <= TITLE_LENGTH else title[:TITLE_LENGTH - 1] + '…', help=title,
    key=f'chat-{chat_id}', width='stretch', icon=':material/chat_bubble:',
    on_click=_open, args=(model.label, chat_id), type='primary' if is_open else 'secondary',
  )
  if edit_col.button('', icon=':material/edit:', type='tertiary', help='Rename', key=f'rename-{chat_id}'):
    _rename_dialog(chat_id)
  if del_col.button('', icon=':material/delete:', type='tertiary', help='Delete', key=f'delete-{chat_id}'):
    _delete_dialog(model.label, [chat_id], f'Delete "{title}"? This can\'t be undone.')


# --- Pop-up dialogs -----------------------------------------------------------

@st.dialog('Rename chat', icon=':material/edit:')
def _rename_dialog(chat_id: str) -> None:
  chat = next((c for c in st.session_state.chats if c['id'] == chat_id), None)
  if chat is None:
    st.rerun()
  with st.form('rename', border=False):
    new_title = st.text_input('New name', value=chat_title(chat), max_chars=100)
    cancel_col, save_col = st.columns(2)
    cancelled = cancel_col.form_submit_button('Cancel', width='stretch')
    saved = save_col.form_submit_button('Save', icon=':material/save:', type='primary', width='stretch')
  if saved and not new_title.strip():
    st.error('The name can\'t be empty.')
  elif saved:
    _rename(chat_id, new_title.strip())
    st.rerun()
  elif cancelled:
    st.rerun()


@st.dialog('Delete', icon=':material/delete:')
def _delete_dialog(model_label: str, chat_ids: list[str], question: str) -> None:
  st.write(question)
  cancel_col, delete_col = st.columns(2)
  if cancel_col.button('Cancel', width='stretch'):
    st.rerun()
  if delete_col.button('Delete', icon=':material/delete_forever:', type='primary', width='stretch'):
    _delete(model_label, chat_ids)
    st.rerun()


# --- Changes to the chats ------------------------------------------------------

def _open(model_label: str, chat_id: str | None) -> None:
  st.session_state.open[model_label] = chat_id


def _rename(chat_id: str, new_title: str) -> None:
  chat = next((c for c in st.session_state.chats if c['id'] == chat_id), None)
  if chat and new_title:
    state.log(f'✎ renamed chat "{chat_title(chat)}" to "{new_title}"')
    chat['title'] = new_title
    state.save()


def _delete(model_label: str, chat_ids: list[str]) -> None:
  st.session_state.chats[:] = [c for c in st.session_state.chats if c['id'] not in chat_ids]
  if st.session_state.open.get(model_label) in chat_ids:
    st.session_state.open.pop(model_label)
  state.log(f'🗑 deleted {len(chat_ids)} chat(s) for {model_label}')
  state.save()
