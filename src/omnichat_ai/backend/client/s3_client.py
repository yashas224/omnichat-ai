import os
from typing import Annotated
import uuid
from pathlib import Path

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError
from dotenv import load_dotenv
from fastapi import Depends, UploadFile
from mypy_boto3_s3.client import S3Client

BUCKET = "omni-chat-attachments"

s3 : S3Client= boto3.client(
    "s3",
    endpoint_url=os.getenv("S3_ENDPOINT", "http://localhost:8333"),
    aws_access_key_id=os.environ["S3_ACCESS_KEY"],
    aws_secret_access_key=os.environ["S3_SECRET_KEY"],
    config=Config(s3={"addressing_style": "path"}),
)


def add_file(file:UploadFile) -> str:
    key = f"{uuid.uuid4()}/{Path(file.filename).name}"
    s3.upload_fileobj(file.file, BUCKET, key)
    return key


def get_file(key: str) -> bytes | None:
    try:
        return s3.get_object(Bucket=BUCKET, Key=key)["Body"].read()
    except ClientError as e:
        if e.response["Error"]["Code"] == "NoSuchKey":
            return None
        raise


def download_file(key: str, dest: str) -> None:
    s3.download_file(BUCKET, key, dest)


def delete_file(key: str) -> None:
    s3.delete_object(Bucket=BUCKET,Key=key)