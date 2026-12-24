"""Authenticated submission queue; no public access to staged documents."""
from typing import Literal
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.auth import require_admin
from backend.app.database import get_db
from backend.app.models import Submission
from backend.app.moderation import list_submissions, review
from backend.app.schemas import PaginatedSubmissions, SubmissionRead
from backend.app.storage import get_storage_backend
from backend.app.pdf_utils import MAX_UPLOAD_SIZE_BYTES

router = APIRouter(prefix="/admin/submissions", tags=["Administration"], dependencies=[Depends(require_admin)])


class ReviewRequest(BaseModel):
    decision: Literal["approved", "rejected"]
    reason: str | None = Field(None, max_length=500)


@router.get("", response_model=PaginatedSubmissions)
def queue(response: Response, status: Literal["pending", "approved", "rejected", "all"] = "pending",
          offset: int = 0, limit: int = 25, db: Session = Depends(get_db)):
    response.headers["Cache-Control"] = "no-store"
    return list_submissions(db, offset, limit, status=status)


@router.get("/{submission_id}/document")
def document(submission_id: int, db: Session = Depends(get_db)):
    sub = db.get(Submission, submission_id)
    if not sub or sub.status != "pending":
        raise HTTPException(404, "Pending submission not found.")
    try:
        data = get_storage_backend().read_staged_file(sub.file_path)
    except FileNotFoundError:
        raise HTTPException(404, "Staged PDF not found.")
    except Exception:
        raise HTTPException(503, "Unable to read the staged PDF.")
    if len(data) > MAX_UPLOAD_SIZE_BYTES:
        raise HTTPException(413, "Staged PDF exceeds 10 MB.")
    return Response(data, media_type="application/pdf", headers={
        "Content-Disposition": "attachment; filename*=UTF-8''" + quote(sub.original_filename, safe=""),
        "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff",
    })


@router.post("/{submission_id}/review", response_model=SubmissionRead)
def decide(submission_id: int, body: ReviewRequest, response: Response, db: Session = Depends(get_db)):
    response.headers["Cache-Control"] = "no-store"
    sub, _ = review(db, submission_id, body.decision, body.reason)
    return sub
