"""The logs panel on the right. It stays in view while the page scrolls; the log box scrolls inside."""
import streamlit as st

# Pins the column holding the 'logs' container while the page scrolls
STICKY_CSS = '''<style>
[data-testid="stColumn"]:has(.st-key-logs) {
  position: sticky;
  top: 4rem;
  align-self: flex-start;
}
</style>'''


def render(col) -> None:
  st.html(STICKY_CSS)
  with col.container(key='logs'):
    st.subheader(':material/terminal: Logs')
    with st.container(border=True, height=500, autoscroll=True, key='log_box'):
      st.code('\n'.join(st.session_state.logs) or 'No requests yet.', language=None, wrap_lines=True)
    if st.button('Clear logs', icon=':material/clear_all:'):
      st.session_state.logs.clear()
      st.rerun()
