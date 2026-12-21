"""BotBuddy: chat with AI models by text, voice and live talk. Run from this folder: streamlit run app.py

Screens are in ui/. The models, memory and tools live at the project root:
  models/  one client per provider (Ollama, Gemini), and Gemini Live for live chat
  memo/    saved chats, preferences and Gemini voice samples
  safety/  hiding secrets, spotting prompt attacks, catching leaked instructions
  tools/   web search
  voice/   speech to text and reading aloud
"""
import sys
from pathlib import Path

# The project root is the nearest folder above this file that has models/ in it.
# Found by looking, not by counting folders, so moving the app doesn't break the imports.
PROJECT_ROOT = next(p for p in Path(__file__).resolve().parents if (p / 'models' / '__init__.py').is_file())
sys.path.insert(0, str(PROJECT_ROOT))  # so models, memo, tools and voice can be imported

import streamlit as st  # noqa: E402

from models import list_models  # noqa: E402
from ui import chat_view, logs_panel, sidebar, speech, state  # noqa: E402

st.set_page_config(page_title='BotBuddy', page_icon=':material/smart_toy:', layout='wide')
state.init()
speech.init()

model = sidebar.pick_model(list_models())
if model is None:
  st.stop()
use_web = sidebar.web_search_toggle()
read_aloud = sidebar.voice_controls()

chat_col, log_col = st.columns([2, 1])
chat = chat_view.render(chat_col, model, state.open_chat(model.label), use_web, read_aloud)
logs_panel.render(log_col)
sidebar.history(model, chat)  # drawn last, so a chat started just now is already in the list
speech.bridge()  # lists the browser's voices and shows a Stop reading button while reading
