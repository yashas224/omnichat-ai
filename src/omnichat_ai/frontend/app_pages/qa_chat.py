import requests
import streamlit as st
from langchain_core.utils.json import parse_partial_json

from omnichat_ai.frontend.api import clear_backend_chat, get_metrics, stream_backend

QA_CHAT = "QA Chat"
DOCUMENT_QA_CHAT = "Document QA Chat"

FLOWS = {QA_CHAT: "qa_chat", DOCUMENT_QA_CHAT: "document_qa_chat"}
CHAT_HEIGHT_PIXELS = 600
AGENT_PANEL_WIDTH = "24rem"
SIDEBAR_COLOR = "rgb(38, 39, 48)"


def render_metrics(token: str):
    st.subheader("LLM Metrics")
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
    .st-key-agent_state {{
        position: fixed;
        /* Starts below Streamlit's toolbar so entries never slide under it; the shadow fills the gap */
        top: 3.75rem;
        right: 0;
        bottom: 0;
        width: {AGENT_PANEL_WIDTH};
        height: auto !important;
        padding: 1rem;
        background: {SIDEBAR_COLOR};
        box-shadow: 0 -3.75rem 0 {SIDEBAR_COLOR};
        border: none;
        border-radius: 0;
    }}
    </style>
    """)


def render_message(message: dict):
    if "content" in message:
        st.markdown(message["content"])
    elif "error" in message:
        st.error(message["error"])
    elif message["result"] is None:
        st.warning("This question could not be processed. Please rephrase it and try again.")
    else:
        st.markdown(message["result"]["description"])
        for point in message["result"]["sub_points"]:
            st.markdown(f"- {point['content']}")
            for source in point["sources"]:
                st.caption(source)


def format_partial_answer(text: str):
    # The agent streams its structured response as JSON, so parse what has arrived so far
    try:
        answer = parse_partial_json(text)
    except ValueError:
        return text
    if not isinstance(answer, dict):
        return text
    points = [f"- {point['content']}" for point in answer.get("sub_points", []) if point.get("content")]
    return "\n".join([answer.get("description", ""), "", *points])


def render_agent_event(event: dict):
    if event["type"] == "question":
        st.caption(f"Question: {event['data']}")
        return
    update = event["data"].get("custom-update")
    if update:
        st.markdown(update)


def stream_reply(flow: str, token: str, user_query: str, events: list, state_panel):
    answer_placeholder = st.empty()
    answer_placeholder.caption("Thinking...")
    answer_id = None
    answer_text = ""
    for event in stream_backend(flow, token, user_query):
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


user_id = st.session_state["user_id"]
token = st.session_state["access_token"]
render_chat_styles()
st.title("OmniChat AI")

with st.sidebar:
    st.markdown("Signed in as")
    # Plain text, so characters like '_' in the ID aren't treated as Markdown
    st.text(user_id)
    if st.button("Log out", icon=":material/logout:", width="stretch"):
        # Everything goes, so the next person to log in here can't see this conversation
        st.session_state.clear()
        st.rerun()
    selected_mode = st.selectbox("Chat Mode", options=list(FLOWS))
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

chat_history = st.container(height=CHAT_HEIGHT_PIXELS, autoscroll=True, key="chat_history")
# Inside the main area instead of pinned to the page, so it stays as wide as the messages above it
with st.container():
    question = st.chat_input("Ask a question")

messages = st.session_state.setdefault("messages", [])
# Holds every question's events in order, oldest first, with a marker where each question starts
agent_events = st.session_state.setdefault("agent_events", [])
if clear_history_clicked:
    try:
        clear_backend_chat(token)
        clear_screen_clicked = True
    except requests.RequestException as error:
        st.sidebar.error(f"Could not clear the chat history: {error}")
if clear_screen_clicked:
    messages.clear()
    agent_events.clear()
if question:
    agent_events.append({"type": "question", "data": question})

state_panel = st.container(height=CHAT_HEIGHT_PIXELS, autoscroll=True, key="agent_state")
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
                result = stream_reply(FLOWS[selected_mode], token, question, agent_events, state_panel)
                reply = {"role": "assistant", "result": result}
            except requests.RequestException as error:
                reply = {"role": "assistant", "error": f"Could not get an answer from the backend: {error}"}
            messages.append(reply)
            render_message(reply)

# Rendered last so the numbers include the question answered in this run
with metrics_section:
    render_metrics(token)
