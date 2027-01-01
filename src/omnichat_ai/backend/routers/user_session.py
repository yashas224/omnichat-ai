import uuid
from http import HTTPStatus
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Request, Response
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from omnichat_ai.backend.dto import (AttachmentResponse, DocAttachmentAddtionReqyest, DocAttachmentAddtionResponse, LoginRequest, SignUpRequest, UserResponse, UserSessionDetailResponse,
                                     UserSessionRequest, UserSessionResponse)
from omnichat_ai.backend.model.model import Attachment, UserSession
from omnichat_ai.backend.service.user_session_service import \
    user_session_service_dependency
from omnichat_ai.backend.dependencies import token_dependency,valid_session_dependency
from omnichat_ai.backend import database
user_session_router = APIRouter()


@user_session_router.post("/")
async def create_user_session(
    userSessionRes: UserSessionRequest,
    user_session_Service: user_session_service_dependency,
    user_id: token_dependency,
    response: Response,
):
    user_session: UserSession = user_session_Service.add_user_session(
        user_id=user_id, session_req=userSessionRes
    )
    if user_session:
        response.status_code = HTTPStatus.CREATED
        return UserSessionResponse(
            session_id=user_session.id,
            session_name=user_session.name,
            created_at=user_session.created_at,
            updated_at=user_session.updated_at,
        )
    else:
        response.status_code = HTTPStatus.SERVICE_UNAVAILABLE
        return UserResponse(
            message=f"User {userSessionRes.session_name} Failed to Create, Retry"
        )


@user_session_router.get("/{flow}/get-all/")
async def get_user_sessions(
    flow: Annotated[str, Path(title="Agent Flow selected")],
    user_session_Service: user_session_service_dependency,
    user_id: token_dependency,
    response: Response,
):
    user_sessions: list[UserSession] = user_session_Service.get_all_user_sessions(
        user_id=user_id,agent_flow=flow
    )
    if user_sessions:
        response_list = [
            UserSessionResponse(
                session_name=session.name,
                session_id=session.id,
                created_at=session.created_at,
                updated_at=session.updated_at,
            )
            for session in user_sessions
        ]
        response.status_code = HTTPStatus.OK
        return response_list
    return []


@user_session_router.delete("/{flow}")
async def delete_user_session(
    session_id: uuid.UUID,
    user_session_Service: user_session_service_dependency,
    user_id: token_dependency,
    response: Response,
    flow: Annotated[str, Path(title="Agent Flow selected")]

):
    user_session: UserSession = user_session_Service.delete_user_session(
        user_id=user_id, session_id=session_id,agent_flow=flow
    )
    if user_session:
        response.status_code = HTTPStatus.NO_CONTENT
    else:
        response.status_code = HTTPStatus.NOT_FOUND
        return UserResponse(message="User Failed to Delete, Retry")

@user_session_router.get("/{flow}/get-session-detail/")
async def get_session_detail(user_id: token_dependency,
                             session_id: uuid.UUID,
                             user_session_Service: user_session_service_dependency,
                             request: Request,
                             flow: Annotated[str, Path(title="Agent Flow selected")]
):
    user_Session=user_session_Service.get_user_session(user_id,session_id,flow)
    result : list[UserSessionDetailResponse]= []
    if user_Session:
        config = {"configurable": {"thread_id": str(session_id)}}
        state= request.app.state.agent.get_state(config)
        message_list=state.values.get("messages",[])

        for msg in message_list:
            if (isinstance(msg,AIMessage) or isinstance(msg,HumanMessage)) and msg.text:
                msg_type = "ai-message" if  isinstance(msg,AIMessage) else "human-message"
                result.append(UserSessionDetailResponse(msg_type=msg_type,content=msg.text))

    return result


@user_session_router.put("/{flow}/files")
async def set_files(user_id: token_dependency,
                             user_session_Service: user_session_service_dependency,
                             session_id: valid_session_dependency,
                             reqBody:DocAttachmentAddtionReqyest):

    files_set: list[str]=user_session_Service.set_files(session_id=session_id,user_id=user_id,file_ids=reqBody.file_ids)
    if len(files_set) ==0:
        raise HTTPException(HTTPStatus.BAD_REQUEST, "Unable to complete the process")
    else:
        return DocAttachmentAddtionResponse(file_ids=files_set)


@user_session_router.get("/{flow}/files")
async def set_files(user_id: token_dependency,
                             user_session_Service: user_session_service_dependency,
                             session_id: valid_session_dependency,
                             ):
    valid_ttachments : list[Attachment]=user_session_Service.get_session_files(session_id=session_id,
                                                                               user_id=user_id)
    return [AttachmentResponse(
                    file_name=attach.file_name,
                    file_id=attach.id,
                    status=attach.vs_ingestion_status) 
                    for attach in valid_ttachments]

@user_session_router.delete("/{flow}/files")
async def set_files(user_id: token_dependency,
                             user_session_Service: user_session_service_dependency,
                             session_id: valid_session_dependency,
                             reqBody:DocAttachmentAddtionReqyest,
                             response: Response):

    deleted: bool=user_session_Service.delete_file(session_id=session_id,user_id=user_id,file_id=reqBody.file_ids[0])
    if not deleted:
        response.status_code= HTTPStatus.BAD_REQUEST
    else:
        response.status_code = HTTPStatus.NO_CONTENT