from pydantic import BaseModel, Field


class SubPoint(BaseModel):
    """A single point supporting the response description"""

    content: str = Field(description="The text of the sub point")
    sources: list[str] = Field(
        default_factory=list,
        description="URLs or document references backing this sub point, empty if there are none",
    )


class QAChatAgentResponse(BaseModel):
    """Conversation response of the QA chat agent"""

    description: str = Field(description="The main answer to the user's question")
    sub_points: list[SubPoint] = Field(
        default_factory=list,
        description="Supporting points that expand on the description",
    )


class AgentRunMetrics(BaseModel):
    """Token usage and timing for one agent turn"""

    input_tokens: int = 0
    output_tokens: int = 0
    total_tokens: int = 0
    llm_calls: int = 0  # AIMessages in this turn
    latency_seconds: float = 0.0

    def summary(self) -> str:
        return (
            f"Tokens: {self.total_tokens} (in {self.input_tokens} / out {self.output_tokens})"
            f" · LLM calls: {self.llm_calls} · Latency: {self.latency_seconds:.2f}s"
        )
