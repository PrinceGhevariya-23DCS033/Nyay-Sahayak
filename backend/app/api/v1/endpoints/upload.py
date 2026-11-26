from __future__ import annotations

import re
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.api.v1.endpoints.auth import decode_token, oauth2_scheme
from app.background_tasks import process_document_background
from app.db.base import get_db
from app.models.document import Document
from app.storage.local_storage import upload_file

router = APIRouter()


def _sanitize_filename(filename: str) -> str:
	name = Path(filename).name.strip()
	name = re.sub(r"[^A-Za-z0-9._-]+", "_", name)
	return name or "upload.bin"


@router.post("/")
async def create_upload(
	background_tasks: BackgroundTasks,
	file: UploadFile = File(...),
	token: str = Depends(oauth2_scheme),
	db: Session = Depends(get_db),
):
	payload = decode_token(token)
	if not payload:
		raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")

	user_id = int(payload["sub"])
	filename = _sanitize_filename(file.filename or "upload.bin")
	file_bytes = await file.read()
	if not file_bytes:
		raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Empty file upload")

	storage_key = f"{user_id}/{uuid4().hex}_{filename}"

	document = Document(
		user_id=user_id,
		filename=filename,
		storage_key=storage_key,
		status="uploaded",
		processing_stage="uploading",
	)
	db.add(document)
	db.commit()
	db.refresh(document)

	upload_file(storage_key, file_bytes, file.content_type)

	background_tasks.add_task(
		process_document_background,
		document.id,
		user_id,
		storage_key,
		filename,
	)

	return {
		"document_id": document.id,
		"filename": filename,
		"status": document.status,
		"celery_available": False,
	}
