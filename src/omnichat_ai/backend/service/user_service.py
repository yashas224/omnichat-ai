from typing import Annotated

from fastapi import Depends

from omnichat_ai.backend.dto import LoginRequest, SignUpRequest, UserResponse
from omnichat_ai.backend.model.model import User
from omnichat_ai.backend.repositories.user_repository import userRepoDependency
from omnichat_ai.backend.util.util import hash_password,verify_password

class UserService:
    def __init__(self,userRepo : userRepoDependency):
        self.userRepo=userRepo

    def user_signup(self,req: SignUpRequest) -> UserResponse:
        try:
            user : User = User(user_id=req.user_id,hashed_password=hash_password(req.password))
            self.userRepo.add(user=user)
            return True
        except Exception as e:
            return False
        
    def user_login(self,req: LoginRequest) -> UserResponse:
        user : User = self.userRepo.get_by_userid(req.user_id)
        return  user is not None and  verify_password(plain=req.password,hashed=user.hashed_password)
        

user_service_dependency=  Annotated[UserService, Depends()]