from typing import Any, Callable

from click import Command
from langchain.agents.middleware import (AgentMiddleware, AgentState,
                                         ModelRequest, ModelResponse, Runtime,
                                         ToolCallRequest, after_agent,
                                         after_model, before_agent,
                                         before_model, wrap_model_call,
                                         wrap_tool_call)
from langchain_core.messages import AIMessage, ToolMessage
from langgraph.config import get_stream_writer


@before_agent
def write_before_agent(state: AgentState, runtime: Runtime) -> dict[str, Any] | None:
    writer = get_stream_writer()

    writer({"custom-update": "Agent is Planning ..."})
    return None


@after_agent
def write_after_agent(state: AgentState, runtime: Runtime) -> dict[str, Any] | None:
    writer = get_stream_writer()

    writer({"custom-update": "Agent Action Completed"})
    return None


@wrap_model_call
def retry_model(
    request: ModelRequest,
    handler: Callable[[ModelRequest], ModelResponse],
) -> ModelResponse:
    for attempt in range(3):
        try:
            return handler(request)
        except Exception as e:
            if attempt == 2:
                raise
            print(f"Retry {attempt + 1}/3 after error: {e}")


class ModelWriterMiddleware(AgentMiddleware):
    def wrap_model_call(
        self, request: ModelRequest, handler: Callable[[ModelRequest], ModelResponse]
    ) -> ModelResponse:
        writer = get_stream_writer()
        writer({"custom-update": "Executing a LLM call ..."})
        response = handler(request)
        tool_calls = [
            tc
            for msg in response.result
            if isinstance(msg, AIMessage)
            for tc in msg.tool_calls
        ]
        if tool_calls:
            names = ", ".join(tc["name"] for tc in tool_calls)
            writer({"custom-update": f"Requested tool Execution: {names}"})
        print("LLM execution Round completed...")
        return response


@wrap_tool_call
def monitor_tool(
    request: ToolCallRequest,
    handler: Callable[[ToolCallRequest], ToolMessage | Command],
) -> ToolMessage | Command:
    writer = get_stream_writer()

    print(f"Executing tool: {request.tool_call['name']}")
    writer(
        {
            "custom-update": f"Executing tool: {request.tool_call['name']} with  {request.tool_call['args']}"
        }
    )
    print(f"Arguments: {request.tool_call['args']}")
    try:
        result = handler(request)
        print("Tool completed successfully")
        writer({"custom-update": "Tool Execution Complete"})

        return result
    except Exception as e:
        print(f"Tool failed: {e}")
        raise


middleware = [
    write_before_agent,
    write_after_agent,
    retry_model,
    monitor_tool,
    ModelWriterMiddleware(),
]
