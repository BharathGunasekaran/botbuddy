"""The Streamlit screens. The models, memory and tools they use live at the project root.

  state       what the app keeps between reruns, plus logging and saving
  sidebar     model picker, web search and read-aloud toggles, voice settings, chat history list
  chat_view   the chat: messages, sending a question (typed or spoken), retry
  speech      reading answers aloud, the voice settings, turning recordings into text
  live        live chat with Gemini (live.js and live.css are the bar shown in the page)
  logs_panel  the logs panel on the right
  icons       icons used across the app
"""
