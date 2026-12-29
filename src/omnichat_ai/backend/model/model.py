from typing import Any
import uuid
from datetime import datetime, timezone

from langchain_core.runnables import AddableDict
from sqlalchemy import JSON, Column, DateTime, func, text
from sqlmodel import Field, SQLModel


class User(SQLModel, table=True):
    __tablename__ = "users"

    id: int | None = Field(default=None, primary_key=True)
    user_id: str = Field(index=True, unique=True)
    hashed_password: str


class UserSession(SQLModel, table=True):
    __tablename__ = "user_session"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    user_id: int | None = Field(default=None, foreign_key="users.id")
    name: str
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column=Column(
            DateTime(timezone=True), server_default=func.now(), nullable=False
        ),
    )
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column=Column(
            DateTime(timezone=True),
            server_default=func.now(),
            onupdate=func.now(),
            nullable=False,
        ),
    )
    is_deleted: bool = Field(default=False)
    deleted_at: datetime | None = Field(default=None)
    
    session_metadata: dict[str, Any] = Field(
        default_factory=dict,
        sa_column=Column("metadata", AddableDict.as_mutable(JSON), nullable=False,
                        server_default=text("'{}'::jsonb")),
    )

class Attachment(SQLModel, table=True):
    __tablename__ = "attachment"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    user_id: int | None = Field(default=None, foreign_key="users.id")
    file_name: str = Field(max_length=255)
    s3_key: str = Field(max_length=1024, unique=True)