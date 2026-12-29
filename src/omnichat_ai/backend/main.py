from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI

from omnichat_ai.agent.graph import agent
from omnichat_ai.backend.database import create_db_and_tables

from .routers import attachment, login, qa_chat, user_session


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.agent = agent
    create_db_and_tables()
    yield


app = FastAPI(lifespan=lifespan)

app.include_router(prefix="/user", router=login.login_router)
app.include_router(prefix="/chat", router=qa_chat.chat_router)
app.include_router(prefix="/session", router=user_session.user_session_router)
app.include_router(prefix="/attachment", router=attachment.attachment_router)


@app.get("/")
async def root():
    return {"message": "Hello OmniChat !!"}
