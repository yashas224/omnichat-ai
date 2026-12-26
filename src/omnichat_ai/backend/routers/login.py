from http import HTTPStatus
from typing import Annotated
from fastapi import APIRouter, Depends, Response
from omnichat_ai.backend.dto import LoginRequest, SignUpRequest, UserResponse
from omnichat_ai.backend.service.user_service import user_service_dependency
from omnichat_ai.backend.util import util
login_router = APIRouter()

@login_router.post("/signup/", tags=["signup"], response_model=UserResponse)
async def signup(userRequest:SignUpRequest, userService : user_service_dependency ,response : Response):
    if userService.user_signup(userRequest):
        response.status_code= HTTPStatus.CREATED
        return UserResponse(message=f"User {userRequest.user_id} Successfully signed up")
    else:
        response.status_code= HTTPStatus.CONFLICT
        return UserResponse(message="User ID already taken")


@login_router.post("/login/", tags=["login"], response_model=UserResponse)
async def login(userRequest:LoginRequest, userService : user_service_dependency ,response : Response):
    if userService.user_login(userRequest):
        response.status_code= HTTPStatus.OK
        response.set_cookie(key="access_token"
                            ,httponly=True
                            ,value=util.create_access_token(user_id=userRequest.user_id
                            ,role="user"
                            ,samesite="lax"
                            ,max_age=15*60))
        return UserResponse(message=f"User {userRequest.user_id} Successfully Logged in")
    else:
        response.status_code= HTTPStatus.UNAUTHORIZED
        return UserResponse(message="Incorrect user ID or password")