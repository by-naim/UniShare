"""Shared moderation service for the administrator API and trusted local CLI."""
import logging

from fastapi import HTTPException
from sqlalchemy import func, select, update
from sqlalchemy.orm import selectinload

from backend.app.models import Resource, Submission, utc_now
from backend.app.storage import get_storage_backend

logger = logging.getLogger(__name__)


def list_submissions(db, offset, limit, *, user_id=None, status=None):
    if offset < 0 or not 1 <= limit <= 100:
        raise HTTPException(422, "Invalid page parameters.")
    filters = []
    if user_id is not None:
        filters.append(Submission.user_id == user_id)
    if status and status != "all":
        filters.append(Submission.status == status)
    stmt = select(Submission).where(*filters)
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    items = db.scalars(stmt.options(selectinload(Submission.course), selectinload(Submission.category))
                       .order_by(Submission.created_at.desc(), Submission.id.desc())
                       .offset(offset).limit(limit)).all()
    return {"items": items, "total": total, "offset": offset, "limit": limit}


def review(db, submission_id, decision, reason=None):
    if decision not in ("approved", "rejected"):
        raise HTTPException(422, "Invalid moderation decision.")
    reason = (reason or "").strip() or "Does not meet academic submission quality guidelines."
    if len(reason) > 500:
        raise HTTPException(422, "Rejection reason must not exceed 500 characters.")
    storage = get_storage_backend()
    published_key = None
    resource = None
    try:
        # Claim a pending row atomically before touching storage. The transaction
        # serializes competing decisions in SQLite and PostgreSQL.
        result = db.execute(update(Submission).where(
            Submission.id == submission_id, Submission.status == "pending"
        ).values(status=decision, reviewed_at=utc_now(),
                 rejection_reason=reason if decision == "rejected" else None))
        if result.rowcount != 1:
            if db.get(Submission, submission_id) is None:
                raise HTTPException(404, "Submission not found.")
            raise HTTPException(409, "Only pending submissions can be reviewed.")
        sub = db.get(Submission, submission_id)
        key = sub.file_path
        if decision == "approved":
            if db.scalar(select(Resource.id).where(
                Resource.course_id == sub.course_id,
                func.lower(Resource.title) == sub.title.lower(),
            ).limit(1)) is not None:
                raise HTTPException(409, "A resource with this title already exists. Reject or rename the existing resource first.")
            if not storage.staged_file_exists(key):
                raise HTTPException(409, "The staged PDF is missing.")
            if storage.public_file_exists(key):
                raise HTTPException(409, "The destination file already exists.")
            published_key = key
            storage.promote_to_public(key)
            resource = Resource(
                title=sub.title, description=sub.description,
                course_id=sub.course_id, category_id=sub.category_id,
                file_path=key, original_filename=sub.original_filename,
                mime_type=sub.mime_type, file_size=sub.file_size,
            )
            db.add(resource)
        db.commit()
    except Exception as exc:
        db.rollback()
        if published_key:
            try:
                if db.scalar(select(Resource.id).where(Resource.file_path == published_key).limit(1)) is None:
                    storage.delete_public_file(published_key)
            except Exception:
                logger.warning("Unable to clean unused published document.", exc_info=True)
        if isinstance(exc, HTTPException):
            raise
        logger.warning("Moderation failed.", exc_info=True)
        raise HTTPException(503, "Unable to complete review. Please check the queue before retrying.") from exc
    # Reject only after the decision is durable; an unsuccessful commit must
    # never remove the only staged copy.
    if decision == "rejected":
        try:
            storage.delete_staged_file(key)
        except Exception:
            logger.warning("Rejected file remains in private staging.", exc_info=True)
    return sub, resource
