
from http import HTTPStatus
from typing import Annotated

from fastapi import APIRouter, Path, Response
from fastapi import UploadFile
from omnichat_ai.backend.background.vector_ingestion import vector_db_ingest
from omnichat_ai.backend.dto import AttachmentResponse
from omnichat_ai.backend.model.model import Attachment
from omnichat_ai.backend.service.upload_service import upload_depedency
from omnichat_ai.backend.dependencies import token_dependency
from fastapi import BackgroundTasks
import uuid

attachment_router = APIRouter()


@attachment_router.post("/upload")
def upload_file(file: UploadFile
                      ,user_id: token_dependency
                       ,upload_dep : upload_depedency 
                    ,background_tasks: BackgroundTasks):
    attachment : Attachment = upload_dep.upload_file(file,user_id=user_id)
    background_tasks.add_task(vector_db_ingest,attachment_id=attachment.id)
    return AttachmentResponse(file_name=attachment.file_name, file_id= attachment.id, status=attachment.vs_ingestion_status)

@attachment_router.get("/get-all")
def get_all_files(user_id: token_dependency ,upload_dep : upload_depedency ):
    return upload_dep.get_all_files_per_user(user_id=user_id)

@attachment_router.put("/retry-ingestion/{attachment_id}")
def retry_vs_ingestion( background_tasks: BackgroundTasks 
                , attachment_id: Annotated[uuid.UUID, Path(title="The ID of the attachment to upload")]
                ,upload_dep : upload_depedency
                ,user_id: token_dependency
                 , response: Response
                    ):
    if upload_dep.user_check(attachment_id,user_id) and upload_dep.is_retryable(attachment_id=attachment_id) :
        # setting to processing before the background runs
        upload_dep.mark_processing(attachment_id=attachment_id)
        background_tasks.add_task(vector_db_ingest,attachment_id=attachment_id)
    else:
        response.status_code=HTTPStatus.CONFLICT

@attachment_router.delete("/{attachment_id}")
def soft_delete_file(attachment_id: Annotated[uuid.UUID, Path(title="The ID of the attachment to upload")]
                 ,upload_dep : upload_depedency 
                 , response: Response
                 ,user_id: token_dependency):
    if upload_dep.user_check(attachment_id,user_id):
        if upload_dep.delete_file(attachment_id=attachment_id):
            response.status_code = HTTPStatus.NO_CONTENT
        else:
            response.status_code = HTTPStatus.CONFLICT
        return
    response.status_code=HTTPStatus.NOT_FOUND
        
