import json
import re
import unicodedata
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import APIRouter, Header, Path, Request
from fastapi.responses import StreamingResponse
from langchain_core.messages import HumanMessage
from pydantic import BaseModel

from omnichat_ai.agent.graph import agent
from omnichat_ai.agent.utils.callback import callback
from omnichat_ai.backend.dto import QARequest
from omnichat_ai.backend.util import util

chat_router = APIRouter()


def to_jsonable(value):
    return value.model_dump() if isinstance(value, BaseModel) else str(value)


@chat_router.post("/{flow}/")
async def root(
    req: QARequest,
    flow: Annotated[str, Path(title="Agent Flow selected")],
    user_id: util.token_dependency,
    request: Request,
    session_id : Annotated[str | None, Header()]
):
    config = {
        "configurable": {"thread_id": str(session_id)},
        "metadata": {"user_id": user_id},
        "callbacks": [callback],
    }

    # Sync generator so Starlette runs it in a threadpool instead of blocking the event loop
    def event_stream():
        # subgraphs=True because the LLM calls happen inside qa_agent, a nested graph
        for part in request.app.state.agent.stream(
            {"messages": [HumanMessage(content=req.user_query)]},
            config=config,
            stream_mode=["custom", "messages"],
            version="v2",
            subgraphs=True,
        ):
            event = {
                "type": part["type"],
                "namespace": part["ns"],
                "data": part["data"],
            }
            yield f"data: {json.dumps(event, default=to_jsonable)}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")


@chat_router.delete("/", status_code=204)
async def clear_chat(user_id: util.token_dependency
                     , request: Request
                     ,session_id : Annotated[str | None, Header()]):
    # Removes the conversation the agent remembers for this user, including the nested qa_agent's
    request.app.state.agent.checkpointer.delete_thread(str(session_id))


# user metrics
@chat_router.get("/metrics/")
async def metrics(user_id: util.token_dependency):
    return callback.get_metrics(user_id)
