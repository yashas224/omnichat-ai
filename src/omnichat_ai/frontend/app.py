import base64
from pathlib import Path

import streamlit as st

from omnichat_ai.frontend import chat_ui, session

BACKGROUND_IMAGE = Path(__file__).parent / "assets" / "background.svg"


def render_background():
    image = base64.b64encode(BACKGROUND_IMAGE.read_bytes()).decode()
    st.html(f"""
    <style>
    [data-testid="stApp"] {{
        background: url("data:image/svg+xml;base64,{image}") center / cover fixed;
    }}
    [data-testid="stHeader"], [data-testid="stBottom"], [data-testid="stBottom"] > div {{
        background: transparent;
    }}
    </style>
    """)


session.restore()
logged_in = "access_token" in st.session_state
st.set_page_config(page_title="OmniChat AI", layout="wide" if logged_in else "centered")
render_background()
session.sync_cookie()

# Only the page for the current login state is registered, so the chat page can't be opened while logged out
if logged_in:
    # One page per chat mode; the sidebar's Chat Mode picks which one is registered
    chat_page = (
        "app_pages/document_qa_chat.py"
        if chat_ui.chat_mode() == chat_ui.DOCUMENT_QA_CHAT
        else "app_pages/qa_chat.py"
    )
    page = st.Page(chat_page, title="OmniChat AI", icon=":material/chat:")
else:
    page = st.Page("app_pages/auth.py", title="OmniChat AI", icon=":material/login:")
st.navigation([page]).run()
