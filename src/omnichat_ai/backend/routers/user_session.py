from http import HTTPStatus
from typing import Annotated
from fastapi import APIRouter, Depends, Response
from omnichat_ai.backend.dto import LoginRequest, SignUpRequest, UserResponse, UserSessionRequest, UserSessionResponse
from omnichat_ai.backend.model.model import UserSession
from omnichat_ai.backend.service.user_session_service import user_session_service_dependency
from omnichat_ai.backend.util import util
import uuid
user_session_router = APIRouter()


@user_session_router.post("/")
async def create_user_session(userSessionRes: UserSessionRequest,
                               user_session_Service: user_session_service_dependency,
                                user_id: util.token_dependency ,
                                response: Response):
    user_session: UserSession= user_session_Service.add_user_session(user_id=user_id,session_req=userSessionRes)
    if user_session:
        response.status_code= HTTPStatus.CREATED
        return UserSessionResponse(session_id=user_session.id,session_name=user_session.name
                                   ,created_at=user_session.created_at,updated_at=user_session.updated_at)
    else:
        response.status_code= HTTPStatus.SERVICE_UNAVAILABLE
        return UserResponse(message=f"User {userSessionRes.session_name} Failed to Create, Retry")

@user_session_router.get("/get-all")
async def get_user_sessions(user_session_Service: user_session_service_dependency,
                                user_id: util.token_dependency ,
                                response: Response):
    user_sessions: list[UserSession]= user_session_Service.get_all_user_sessions(user_id=user_id)
    if user_sessions:
        response_list= [UserSessionResponse(session_name=session.name
                             ,session_id=session.id
                             ,created_at=session.created_at
                             ,updated_at=session.updated_at) for session in user_sessions]
        response.status_code= HTTPStatus.OK
        return response_list
    return []
    
@user_session_router.delete("/{session_id}")
async def delete_user_session(session_id: uuid.UUID,
                               user_session_Service: user_session_service_dependency,
                                user_id: util.token_dependency ,
                                response: Response):
    user_session: UserSession= user_session_Service.delete_user_session(user_id=user_id,session_id=session_id)
    if user_session:
        response.status_code= HTTPStatus.NO_CONTENT
    else:
        response.status_code= HTTPStatus.NOT_FOUND
        return UserResponse(message="User Failed to Delete, Retry")

