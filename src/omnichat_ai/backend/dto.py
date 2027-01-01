import re
import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, Field, field_validator

from omnichat_ai.backend.model.model import AttachmentStatus


def _not_blank(v: str) -> str:
    if not v.strip():
        raise ValueError("must not be blank")
    return v


NonBlankStr = Annotated[str, AfterValidator(_not_blank)]

UserId = Annotated[
    NonBlankStr,
    Field(min_length=5, max_length=32, pattern=r"^[A-Za-z][A-Za-z0-9_.-]*$"),
]

Password = Annotated[NonBlankStr, Field(min_length=8, max_length=72)]


class QARequest(BaseModel):
    user_query: str


class LoginRequest(BaseModel):
    user_id: NonBlankStr
    password: NonBlankStr


class SignUpRequest(BaseModel):
    user_id: UserId
    password: Password

    @field_validator("user_id")
    @classmethod
    def user_id_rules(cls, v: str) -> str:
        if v[-1] in "._-":
            raise ValueError("user_id must end with a letter or digit")
        if re.search(r"[._-]{2}", v):
            raise ValueError("user_id must not contain consecutive '.', '_' or '-'")
        return v

    @field_validator("password")
    @classmethod
    def password_strength(cls, v: str) -> str:
        if v.strip() != v:
            raise ValueError("password must not start or end with whitespace")
        missing = [
            name
            for name, pattern in (
                ("a lowercase letter", r"[a-z]"),
                ("an uppercase letter", r"[A-Z]"),
                ("a digit", r"\d"),
                ("a special character", r"[^A-Za-z0-9]"),
            )
            if not re.search(pattern, v)
        ]
        if missing:
            raise ValueError("password must contain " + ", ".join(missing))
        return v


class UserResponse(BaseModel):
    message: str


class UserSessionRequest(BaseModel):
    session_name: str
    flow : Literal["qa_chat", "document_qa_chat"]


class UserSessionResponse(BaseModel):
    session_id: uuid.UUID
    session_name: str
    created_at: datetime
    updated_at: datetime


class UserSessionDetailResponse(BaseModel):
    content: str
    msg_type: str

class AttachmentResponse(BaseModel):
    file_name: str
    file_id : uuid.UUID
    status: AttachmentStatus


class DocAttachmentAddtionReqyest(BaseModel):
    file_ids: list[uuid.UUID] = Field(min_length=1,max_length=5)


class DocAttachmentAddtionResponse(BaseModel):
    file_ids: list[str]