import json
import re
from datetime import UTC, datetime
from typing import NamedTuple
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import requests
import streamlit as st
from langchain_core.utils.json import parse_partial_json
from streamlit.delta_generator import DeltaGenerator

from omnichat_ai.frontend import session
from omnichat_ai.frontend.api import (
    clear_backend_chat,
    create_session,
    delete_session,
    get_metrics,
    get_session_detail,
    get_sessions,
    stream_backend,
)

QA_CHAT = "qa_chat"
DOCUMENT_QA_CHAT = "document_qa_chat"

FLOWS = {QA_CHAT: "qa_chat", DOCUMENT_QA_CHAT: "document_qa_chat"}
CHAT_HEIGHT_PIXELS = 600
AGENT_PANEL_WIDTH = "24rem"
SIDEBAR_COLOR = "rgb(38, 39, 48)"
SESSION_NAME_MAX_CHARS = 100
TIME_FORMAT = "%d %b %Y, %H:%M"


class ChatContext(NamedTuple):
    """What the sidebar passes on to the page: the open session and the controls used on it."""

    token: str
    session: dict
    flow: str
    clear_screen_clicked: bool
    clear_history_clicked: bool
    metrics_section: DeltaGenerator


def plain_label(text: str) -> str:
    """Escapes Markdown, so a session name like 'my_notes' shows as typed in buttons and headings."""
    return re.sub(r"([\\`*_{}\[\]()<>#+\-.!|~:$])", r"\\\1", text)


def format_time(value: str) -> str:
    # The browser's timezone, so the times match the user's clock
    try:
        zone = ZoneInfo(st.context.timezone) if st.context.timezone else UTC
    except ZoneInfoNotFoundError:
        zone = UTC
    return datetime.fromisoformat(value).astimezone(zone).strftime(TIME_FORMAT)


def render_metrics(token: str):
    st.subheader("LLM Metrics")
    # Login fetches them once; every later run fetches them again so they include new questions
    metrics = st.session_state.pop("metrics", None)
    if metrics is None:
        try:
            metrics = get_metrics(token)
        except requests.RequestException:
            st.caption("Metrics are unavailable.")
            return
    tokens_column, latency_column = st.columns(2)
    calls_column, errors_column = st.columns(2)
    tokens_column.metric("Total Tokens", f"{metrics['total_tokens']:,}")
    latency_column.metric("Avg Latency", f"{metrics['average_latency']:.2f}s")
    calls_column.metric("Total LLM Calls", f"{metrics['total_llm_calls']:,}")
    errors_column.metric("LLM Errors", f"{metrics['llm_errors']:,}")


def render_chat_styles():
    st.html(f"""
    <style>
    .st-key-chat_history {{
        background: rgba(11, 16, 38, 0.65);
        backdrop-filter: blur(6px);
    }}
    [data-testid="stMainBlockContainer"] {{
        padding-right: calc({AGENT_PANEL_WIDTH} + 2rem);
    }}
    .st-key-agent_panel {{
        position: fixed;
        /* Starts below Streamlit's toolbar so entries never slide under it; the shadow fills the gap */
        top: 3.75rem;
        right: 0;
        bottom: 0;
        width: {AGENT_PANEL_WIDTH};
        padding: 1rem;
        display: flex;
        flex-direction: column;
        flex-wrap: nowrap;
        background: {SIDEBAR_COLOR};
        box-shadow: 0 -3.75rem 0 {SIDEBAR_COLOR};
        z-index: 1;
    }}
    /* The session details stay at the top while the agent's updates scroll below them */
    .st-key-agent_state {{
        flex: 1 1 0;
        min-height: 0;
        height: auto !important;
        border: none;
        border-radius: 0;
        padding: 0;
    }}
    </style>
    """)


def render_message(message: dict):
    if "content" in message:
        st.markdown(message["content"])
    elif "error" in message:
        st.error(message["error"])
    elif message["result"] is None:
        st.warning(
            "This question could not be processed. Please rephrase it and try again."
        )
    else:
        st.markdown(message["result"]["description"])
        for point in message["result"]["sub_points"]:
            st.markdown(f"- {point['content']}")
            for source in point.get("sources", []):
                st.caption(source)


def format_partial_answer(text: str):
    # The agent streams its structured response as JSON, so parse what has arrived so far
    try:
        answer = parse_partial_json(text)
    except ValueError:
        return text
    if not isinstance(answer, dict):
        return text
    points = [
        f"- {point['content']}"
        for point in answer.get("sub_points", [])
        if point.get("content")
    ]
    return "\n".join([answer.get("description", ""), "", *points])


def render_agent_event(event: dict):
    if event["type"] == "question":
        st.caption(f"Question: {event['data']}")
        return
    update = event["data"].get("custom-update")
    if update:
        st.markdown(update)


def stream_reply(
    flow: str, token: str, session_id: str, user_query: str, events: list, state_panel
):
    answer_placeholder = st.empty()
    answer_placeholder.caption("Thinking...")
    answer_id = None
    answer_text = ""
    for event in stream_backend(flow, token, session_id, user_query):
        if event["type"] == "messages":
            chunk = event["data"][0]
            # Tool calls and tool results also arrive here, but only model text is the answer
            if chunk["type"] != "AIMessageChunk" or not chunk["content"]:
                continue
            if chunk["id"] != answer_id:
                answer_id = chunk["id"]
                answer_text = ""
            answer_text += chunk["content"]
            answer_placeholder.markdown(format_partial_answer(answer_text))
            continue
        events.append(event)
        with state_panel:
            render_agent_event(event)
    answer_placeholder.empty()
    # The backend no longer streams node updates, so the final answer is the last streamed model message
    try:
        result = parse_partial_json(answer_text) if answer_text else None
    except ValueError:
        return None
    return result if isinstance(result, dict) else None


def select_session(session_id: str):
    st.session_state["selected_session_id"] = session_id
    # Dropping the cached screen makes the page load the session's history from the backend again
    st.session_state.setdefault("session_messages", {}).pop(session_id, None)


def history_message(detail: dict) -> dict:
    """Turns a /get-session-detail entry into the message shape this page renders."""
    if detail["msg_type"] == "human-message":
        return {"role": "user", "content": detail["content"]}
    # The agent's answers are its structured response as JSON; anything else is shown as plain text
    try:
        result = json.loads(detail["content"])
    except ValueError:
        result = None
    if isinstance(result, dict) and "description" in result:
        result.setdefault("sub_points", [])
        return {"role": "assistant", "result": result}
    return {"role": "assistant", "content": detail["content"]}


def load_session_history(flow: str, token: str, session_id: str) -> list[dict]:
    """Returns the session's messages, fetching them from the backend if this page doesn't have them yet."""
    session_messages = st.session_state.setdefault("session_messages", {})
    if session_id not in session_messages:
        details, error = get_session_detail(flow, token, session_id)
        if error:
            st.error(f"Could not load this session's messages: {error}")
            # Not cached, so the next rerun tries again
            return []
        session_messages[session_id] = [history_message(detail) for detail in details]
    return session_messages[session_id]


def forget_session(session_id: str):
    """Drops everything this page keeps for a session that no longer exists."""
    st.session_state["chat_sessions"] = [
        chat_session
        for chat_session in st.session_state["chat_sessions"]
        if chat_session["session_id"] != session_id
    ]
    st.session_state.setdefault("session_messages", {}).pop(session_id, None)
    st.session_state.setdefault("session_agent_events", {}).pop(session_id, None)
    if st.session_state.get("selected_session_id") == session_id:
        del st.session_state["selected_session_id"]


def render_add_session(flow: str, token: str):
    with (
        st.popover("Add session", icon=":material/add:", width="stretch"),
        st.form("add_session_form", clear_on_submit=True, border=False),
    ):
        name = st.text_input("Session name", max_chars=SESSION_NAME_MAX_CHARS).strip()
        if st.form_submit_button("Create", type="primary", width="stretch"):
            if not name:
                st.error("Enter a session name.")
                return
            created, error = create_session(flow, token, name)
            if error:
                st.error(error)
                return
            # The new session goes to the top of the list and opens straight away
            st.session_state["chat_sessions"].insert(0, created)
            select_session(created["session_id"])
            st.rerun()


def request_delete(chat_session: dict):
    st.session_state["pending_delete"] = chat_session


def cancel_delete():
    st.session_state.pop("pending_delete", None)


# Kept open by "pending_delete" rather than by the trash button's click, so it doesn't depend on how Streamlit reruns
@st.dialog("Delete session?", icon=":material/delete:", on_dismiss=cancel_delete)
def confirm_delete_session(flow: str, token: str, chat_session: dict):
    st.markdown(
        f"**{plain_label(chat_session['session_name'])}** will be deleted. This can't be undone."
    )
    cancel_column, delete_column = st.columns(2)
    if cancel_column.button("Cancel", width="stretch"):
        cancel_delete()
        st.rerun()
    if delete_column.button(
        "Delete", type="primary", icon=":material/delete:", width="stretch"
    ):
        error = delete_session(flow, token, chat_session["session_id"])
        if error:
            st.error(f"Could not delete the session: {error}")
            return
        forget_session(chat_session["session_id"])
        cancel_delete()
        # A full rerun closes the dialog and redraws the session list without this session
        st.rerun()


def render_session_list(flow: str, token: str, selected_id: str | None):
    chat_sessions = st.session_state["chat_sessions"]
    if not chat_sessions:
        st.caption("No sessions yet.")
        return
    for chat_session in chat_sessions:
        session_id = chat_session["session_id"]
        name_column, delete_column = st.columns(
            [5, 1], vertical_alignment="center", gap="xsmall"
        )
        name_column.button(
            plain_label(chat_session["session_name"]),
            key=f"select_{session_id}",
            type="primary" if session_id == selected_id else "secondary",
            width="stretch",
            on_click=select_session,
            args=(session_id,),
        )
        delete_column.button(
            "",
            icon=":material/delete:",
            key=f"delete_{session_id}",
            help="Delete this session",
            type="tertiary",
            on_click=request_delete,
            args=(chat_session,),
        )
    if pending_delete := st.session_state.get("pending_delete"):
        confirm_delete_session(flow, token, pending_delete)


def render_session_details(chat_session: dict):
    st.markdown(f"**{plain_label(chat_session['session_name'])}**")
    st.caption(f"Created: {format_time(chat_session['created_at'])}")
    st.caption(f"Updated: {format_time(chat_session['updated_at'])}")
    st.divider()


def chat_mode() -> str:
    return st.session_state.get("chat_mode", QA_CHAT)


def chat_flow() -> str:
    """The backend's name for the current chat mode."""
    return FLOWS[chat_mode()]


def remember_chat_mode():
    # Each mode is its own page and Streamlit drops widget values when the page changes, so keep a copy
    st.session_state["chat_mode"] = st.session_state["chat_mode_select"]
    # Each mode has its own sessions, so close the open one and let the page load the new mode's list
    for key in ("chat_sessions", "selected_session_id", "pending_delete"):
        st.session_state.pop(key, None)


def render_sidebar() -> ChatContext:
    """Draws the sidebar. Without an open session it shows the start screen and ends the run."""
    user_id = st.session_state["user_id"]
    token = st.session_state["access_token"]

    with st.sidebar:
        st.markdown("Signed in as")
        # Plain text, so characters like '_' in the ID aren't treated as Markdown
        st.text(user_id)
        if st.button("Log out", icon=":material/logout:", width="stretch"):
            session.logout()

        # Above the sessions because it decides which ones are listed
        selected_mode = st.selectbox(
            "Chat Mode",
            options=list(FLOWS),
            index=list(FLOWS).index(chat_mode()),
            key="chat_mode_select",
            on_change=remember_chat_mode,
        )
        flow = FLOWS[selected_mode]

        st.subheader("Sessions")
        # Login loads them, but after a page refresh the login comes back from the cookie and this page loads them
        if "chat_sessions" not in st.session_state:
            loaded_sessions, load_error = get_sessions(flow, token)
            if load_error:
                st.error(f"Could not load your sessions: {load_error}")
                st.button("Retry", icon=":material/refresh:", width="stretch")
                st.stop()
            st.session_state["chat_sessions"] = loaded_sessions

        render_add_session(flow, token)
        selected_session_id = st.session_state.get("selected_session_id")
        render_session_list(flow, token, selected_session_id)

    selected_session = next(
        (
            chat_session
            for chat_session in st.session_state["chat_sessions"]
            if chat_session["session_id"] == selected_session_id
        ),
        None,
    )
    if selected_session is None:
        # Shown before any session is opened, so the numbers fetched at login appear straight away
        with st.sidebar:
            st.divider()
            render_metrics(token)
        st.title("OmniChat AI")
        st.info(
            "Create a session or pick one on the left to start chatting.",
            icon=":material/forum:",
        )
        st.stop()

    with st.sidebar:
        st.divider()
        clear_screen_clicked = st.button(
            "Clear Chat Screen",
            width="stretch",
            help="Clears this screen only. The agent still remembers the conversation.",
        )
        # Not tied to the visible messages: after a page refresh they are gone but the agent still remembers them
        clear_history_clicked = st.button(
            "Clear Chat History",
            width="stretch",
            help="Clears this screen and makes the agent forget the conversation.",
        )
        metrics_section = st.container()

    return ChatContext(
        token=token,
        session=selected_session,
        flow=flow,
        clear_screen_clicked=clear_screen_clicked,
        clear_history_clicked=clear_history_clicked,
        metrics_section=metrics_section,
    )


def render_title(context: ChatContext):
    render_chat_styles()
    st.title(plain_label(context.session["session_name"]))


def render_chat(context: ChatContext):
    token = context.token
    selected_session_id = context.session["session_id"]
    clear_screen_clicked = context.clear_screen_clicked

    chat_history = st.container(
        height=CHAT_HEIGHT_PIXELS, autoscroll=True, key="chat_history"
    )
    # Inside the main area instead of pinned to the page, so it stays as wide as the messages above it
    with st.container():
        question = st.chat_input("Ask a question")

    # Each session keeps its own screen, loaded from the backend when the session is selected or the page refreshes
    with chat_history:
        messages = load_session_history(context.flow, token, selected_session_id)
    # Holds every question's events in order, oldest first, with a marker where each question starts
    agent_events = st.session_state.setdefault("session_agent_events", {}).setdefault(
        selected_session_id, []
    )
    if context.clear_history_clicked:
        try:
            clear_backend_chat(context.flow, token, selected_session_id)
            clear_screen_clicked = True
        except requests.RequestException as error:
            st.sidebar.error(f"Could not clear the chat history: {error}")
    if clear_screen_clicked:
        messages.clear()
        agent_events.clear()
    if question:
        agent_events.append({"type": "question", "data": question})

    with st.container(key="agent_panel"):
        render_session_details(context.session)
        state_panel = st.container(
            height=CHAT_HEIGHT_PIXELS, autoscroll=True, border=False, key="agent_state"
        )
    with state_panel:
        for agent_event in agent_events:
            render_agent_event(agent_event)

    with chat_history:
        for message in messages:
            with st.chat_message(message["role"]):
                render_message(message)

        if question:
            user_message = {"role": "user", "content": question}
            messages.append(user_message)
            with st.chat_message("user"):
                render_message(user_message)

            with st.chat_message("assistant"):
                try:
                    result = stream_reply(
                        context.flow,
                        token,
                        selected_session_id,
                        question,
                        agent_events,
                        state_panel,
                    )
                    reply = {"role": "assistant", "result": result}
                except requests.RequestException as error:
                    reply = {
                        "role": "assistant",
                        "error": f"Could not get an answer from the backend: {error}",
                    }
                messages.append(reply)
                render_message(reply)

    # Rendered last so the numbers include the question answered in this run
    with context.metrics_section:
        render_metrics(token)
