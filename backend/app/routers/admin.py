"""Authenticated resource management. Public browsing remains read-only."""
import logging
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.auth import require_admin
from backend.app.database import get_db
from backend.app.models import Category, Course, Resource
from backend.app.pdf_utils import MAX_UPLOAD_SIZE_BYTES, sanitize_filename, validate_pdf_content
from backend.app.schemas import ResourceRead
from backend.app.storage import get_storage_backend

router = APIRouter(prefix="/admin/resources", tags=["Administration"], dependencies=[Depends(require_admin)])
logger = logging.getLogger(__name__)


def validate_metadata(db, title, course_id, category_id, description):
    title = title.strip()
    if len(title) < 3:
        raise HTTPException(422, "Title must contain at least 3 characters.")
    if not db.get(Course, course_id) or not db.get(Category, category_id):
        raise HTTPException(422, "Select a valid course and category.")
    return {"title": title, "course_id": course_id, "category_id": category_id,
            "description": description.strip() if description else None}


def read_pdf(file: UploadFile):
    try:
        if Path(file.filename or "").suffix.lower() != ".pdf":
            raise HTTPException(422, "Choose a PDF document.")
        data = file.file.read(MAX_UPLOAD_SIZE_BYTES + 1)
        if len(data) > MAX_UPLOAD_SIZE_BYTES:
            raise HTTPException(413, "PDF exceeds 10 MB.")
        name = sanitize_filename(file.filename)
        try:
            validate_pdf_content(data, name)
        except ValueError:
            raise HTTPException(422, "Invalid, encrypted, empty or corrupted PDF.")
        return data, name
    finally:
        file.file.close()


def remove_unreferenced(storage, db, key):
    # Never delete a file still referenced by another resource.
    try:
        if db.scalar(select(Resource.id).where(Resource.file_path == key).limit(1)) is None:
            storage.delete_public_file(key)
    except Exception:
        logger.warning("Could not clean an unreferenced resource file.", exc_info=True)


def save_pdf(storage, db, file):
    data, name = read_pdf(file)
    key = f"{uuid.uuid4().hex}.pdf"
    try:
        storage.save_public_file(key, data)
    except Exception:
        remove_unreferenced(storage, db, key)
        raise HTTPException(503, "Unable to store the document.")
    return {"file_path": key, "original_filename": name, "mime_type": "application/pdf", "file_size": len(data)}


def get_record(db, resource_id):
    resource = db.scalar(select(Resource).where(Resource.id == resource_id).with_for_update())
    if resource is None:
        raise HTTPException(404, "Resource not found.")
    return resource


def commit(db, storage, fresh_key=None):
    try:
        db.commit()
    except Exception:
        db.rollback()
        # Recheck references; a commit failure may have an uncertain outcome.
        if fresh_key:
            remove_unreferenced(storage, db, fresh_key)
        raise HTTPException(500, "Unable to save resource changes.")


@router.post("", response_model=ResourceRead, status_code=201)
def create(
    title: str = Form(..., min_length=3, max_length=255),
    course_id: int = Form(..., gt=0),
    category_id: int = Form(..., gt=0),
    description: str | None = Form(None, max_length=1000),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    fields = validate_metadata(db, title, course_id, category_id, description)
    storage = get_storage_backend()
    file_fields = save_pdf(storage, db, file)
    resource = Resource(**fields, **file_fields)
    db.add(resource)
    commit(db, storage, file_fields["file_path"])
    db.refresh(resource)
    return resource


@router.put("/{resource_id}", response_model=ResourceRead)
def update(
    resource_id: int,
    title: str = Form(..., min_length=3, max_length=255),
    course_id: int = Form(..., gt=0),
    category_id: int = Form(..., gt=0),
    description: str | None = Form(None, max_length=1000),
    file: UploadFile | None = File(None),
    db: Session = Depends(get_db),
):
    resource = get_record(db, resource_id)
    fields = validate_metadata(db, title, course_id, category_id, description)
    old_key = resource.file_path
    storage = get_storage_backend()
    fresh = save_pdf(storage, db, file) if file else {}
    for key, value in {**fields, **fresh}.items():
        setattr(resource, key, value)
    commit(db, storage, fresh.get("file_path"))
    if fresh:
        remove_unreferenced(storage, db, old_key)
    db.refresh(resource)
    return resource


@router.delete("/{resource_id}")
def delete(resource_id: int, db: Session = Depends(get_db)):
    resource = get_record(db, resource_id)
    key = resource.file_path
    storage = get_storage_backend()
    db.delete(resource)
    commit(db, storage)
    remove_unreferenced(storage, db, key)
    return {"message": "Resource deleted."}
