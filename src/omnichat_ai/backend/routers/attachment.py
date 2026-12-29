
from fastapi import APIRouter
from fastapi import UploadFile
from fastapi import UploadFile
from omnichat_ai.backend.dto import AttachmentResponse
from omnichat_ai.backend.model.model import Attachment
from omnichat_ai.backend.service.upload_service import upload_depedency
from omnichat_ai.backend.dependencies import token_dependency

attachment_router = APIRouter()


@attachment_router.post("/upload")
async def upload_file(file: UploadFile
                      ,user_id: token_dependency
                       ,upload_dep : upload_depedency  ):
    attachment : Attachment = upload_dep.upload_file(file,user_id=user_id)
    return AttachmentResponse(file_name=attachment.file_name, file_id= attachment.id)

@attachment_router.get("/get-all")
async def upload_file(user_id: token_dependency ,upload_dep : upload_depedency ):
    return upload_dep.get_all_files_per_user(user_id=user_id)
