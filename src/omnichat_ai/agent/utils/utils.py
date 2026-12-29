import re
import unicodedata

from langchain_core.messages import AIMessage, BaseMessage
from pydantic import BaseModel

from omnichat_ai.agent.utils.dto import AgentRunMetrics

MAX_LENGTH = 5000
QA_CHAT = "qa_chat"
DOCUMENT_QA_CHAT = "document_qa_chat"

def basic_sanitize(query: str):
    if not isinstance(query, str):
        return None

    query = unicodedata.normalize("NFKC", query)
    query = query.strip()

    if not query:
        return None

    if len(query) > MAX_LENGTH:
        return None

    if re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", query):
        return None

    return query


def get_run_metrics(message: list[BaseMessage], latency: int) -> int:
    input_tokens = output_tokens = total_tokens = llm_calls = 0
    for msg in message:
        if isinstance(msg, AIMessage) and msg.usage_metadata:
            input_tokens += msg.usage_metadata.get("input_tokens", 0)
            output_tokens += msg.usage_metadata.get("output_tokens", 0)
            total_tokens += msg.usage_metadata.get("total_tokens", 0)
            llm_calls += 1

    return AgentRunMetrics(
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        total_tokens=total_tokens,
        llm_calls=llm_calls,
        latency_seconds=round(latency, 3),
    )