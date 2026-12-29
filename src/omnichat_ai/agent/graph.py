from langgraph.graph import END, START, StateGraph

from omnichat_ai.agent.nodes.conditions import sanity_check
from omnichat_ai.agent.nodes.qa_chat_node import qa_chat_node
from omnichat_ai.agent.nodes.sanity_node import sanity_node
from omnichat_ai.agent.nodes.doc_chat_node import doc_chat_node
from omnichat_ai.agent.state.agent_state import MessagesState
from omnichat_ai.backend.database import checkpointer
from omnichat_ai.frontend.chat_ui import DOCUMENT_QA_CHAT, QA_CHAT

graph = StateGraph(MessagesState)

graph.add_node("sanity_node", sanity_node)
graph.add_node("qa_chat_node", qa_chat_node)
graph.add_node("doc_chat_node", doc_chat_node)


graph.set_entry_point("sanity_node")
graph.add_conditional_edges(
    "sanity_node", sanity_check, {
        QA_CHAT: "qa_chat_node",
        DOCUMENT_QA_CHAT : "doc_chat_node",
        "blocked": END}
)

agent = graph.compile(checkpointer=checkpointer)

agent.get_graph().draw_mermaid_png(output_file_path="omnichat_graph.png")
