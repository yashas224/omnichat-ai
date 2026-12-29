import os
import uuid
from typing import Annotated

import jwt
from dotenv import load_dotenv
from fastapi import Depends, Header, HTTPException, Path, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from omnichat_ai.backend.service import user_session_service

load_dotenv()
SECRET_KEY = os.getenv("SECRET_KEY")
ALGORITHM = "HS256"


def get_current_user(
    creds: HTTPAuthorizationCredentials = Depends(HTTPBearer()),
) -> dict:
    try:
        payload = jwt.decode(creds.credentials, SECRET_KEY, algorithms=[ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid token")
    return str(payload["sub"])


token_dependency = Annotated[str, Depends(get_current_user)]


def validate_Session(
    user_id: token_dependency,
    session_id: Annotated[uuid.UUID | None, Header()],
    session_service: user_session_service.user_session_service_dependency,
    flow: Annotated[str, Path(title="Agent Flow selected")]
):
    if not session_service.verify_session(user_id, session_id,flow):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Session not found")
    return session_id


valid_session_dependency = Annotated[uuid.UUID, Depends(validate_Session)]
