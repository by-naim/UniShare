import io
import time

from pypdf import PdfWriter
from sqlalchemy import select

from backend.app.models import AuthSession, Resource, User


def pdf_bytes():
    result = io.BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    writer.write(result)
    return result.getvalue()


def register(client, email="student@example.test"):
    result = client.post("/api/auth/register", json={"name": "Test Student", "email": email, "password": "test-password-123"})
    assert result.status_code == 201, result.text
    assert result.json()["role"] == "student"
    assert "password_hash" not in result.json()
    return result.json()


def login(client, email="student@example.test"):
    result = client.post("/api/auth/login", json={"email": email, "password": "test-password-123"})
    assert result.status_code == 200, result.text
    assert result.headers["Cache-Control"] == "no-store"
    return {"Authorization": "Bearer " + result.json()["token"]}


def admin(client, db_session):
    register(client)
    user = db_session.scalar(select(User))
    user.role = "admin"
    db_session.commit()
    return login(client)


def test_account_and_logout(client, db_session):
    data = register(client, "  Student@Example.test ")
    assert data["email"] == "student@example.test"
    user = db_session.get(User, data["id"])
    assert user.password_hash.startswith("pbkdf2_sha256$")
    assert "test-password-123" not in user.password_hash
    assert client.post("/api/auth/register", json={"name": "Duplicate", "email": data["email"], "password": "test-password-123"}).status_code == 409
    assert client.post("/api/auth/login", json={"email": data["email"], "password": "wrong-password"}).status_code == 401
    headers = login(client)
    assert client.get("/api/auth/me", headers=headers).json() == data
    session = db_session.scalar(select(AuthSession))
    assert session.token_hash not in headers["Authorization"]
    assert client.post("/api/auth/logout", headers=headers).status_code == 200
    assert client.get("/api/auth/me", headers=headers).status_code == 401


def test_no_role_escalation_or_anonymous_write(client):
    payload = {"name": "Test", "email": "x@example.test", "password": "long-password", "role": "admin"}
    assert client.post("/api/auth/register", json=payload).status_code == 422
    assert client.delete("/api/admin/resources/1").status_code == 401
    register(client)
    headers = login(client)
    assert client.delete("/api/admin/resources/1", headers=headers).status_code == 403
    assert client.put("/api/admin/resources/1", headers=headers).status_code == 403
    assert client.post("/api/admin/resources", headers=headers).status_code == 403
    assert client.get("/api/resources").status_code == 200


def test_session_expiry_and_role_change(client, db_session):
    headers = admin(client, db_session)
    session = db_session.scalar(select(AuthSession))
    session.expires_at = int(time.time()) - 1
    db_session.commit()
    assert client.get("/api/auth/me", headers=headers).status_code == 401
    headers = login(client)
    user = db_session.scalar(select(User))
    user.role = "student"
    db_session.commit()
    assert client.delete("/api/admin/resources/1", headers=headers).status_code == 403


def test_crud_real_pdf_and_public_visibility(client, db_session, test_env):
    headers = admin(client, db_session)
    fields = {"title": "New lecture notes", "description": "Sample", "course_id": 1, "category_id": 1}
    result = client.post("/api/admin/resources", headers=headers, data=fields, files={"file": ("notes.pdf", pdf_bytes(), "application/pdf")})
    assert result.status_code == 201, result.text
    rid = result.json()["id"]
    record = db_session.get(Resource, rid)
    old_key = record.file_path
    assert (test_env["storage_dir"] / old_key).exists()
    assert client.get(f"/api/resources/{rid}/preview").status_code == 200
    assert client.get("/api/resources", params={"q": "New lecture notes"}).json()["total"] == 1
    fields["title"] = "Edited notes"
    result = client.put(f"/api/admin/resources/{rid}", headers=headers, data=fields)
    assert result.status_code == 200, result.text
    assert result.json()["title"] == "Edited notes"
    assert result.json()["original_filename"] == "notes.pdf"
    result = client.put(f"/api/admin/resources/{rid}", headers=headers, data=fields, files={"file": ("new.pdf", pdf_bytes(), "application/pdf")})
    assert result.status_code == 200, result.text
    assert not (test_env["storage_dir"] / old_key).exists()
    record = db_session.get(Resource, rid)
    db_session.refresh(record)
    new_key = record.file_path
    assert (test_env["storage_dir"] / new_key).exists()
    assert client.delete(f"/api/admin/resources/{rid}", headers=headers).status_code == 200
    assert client.get(f"/api/resources/{rid}").status_code == 404
    assert not (test_env["storage_dir"] / new_key).exists()


def test_invalid_resource_keeps_existing_metadata_and_file(client, db_session, test_env):
    headers = admin(client, db_session)
    fields = {"title": "Changed", "course_id": 1, "category_id": 1}
    before = client.get("/api/resources/1").json()
    names = set(test_env["storage_dir"].iterdir())
    bad = client.put("/api/admin/resources/1", headers=headers, data=fields, files={"file": ("bad.pdf", b"not a pdf", "application/pdf")})
    assert bad.status_code == 422
    assert client.get("/api/resources/1").json() == before
    assert set(test_env["storage_dir"].iterdir()) == names
    assert client.post("/api/admin/resources", headers=headers, data={**fields, "course_id": 999}, files={"file": ("ok.pdf", pdf_bytes(), "application/pdf")}).status_code == 422
    assert client.delete("/api/admin/resources/9999", headers=headers).status_code == 404


def test_shared_file_is_not_removed(client, db_session, test_env):
    headers = admin(client, db_session)
    original = db_session.get(Resource, 1)
    copy = Resource(title="Shared", course_id=original.course_id, category_id=original.category_id,
                    original_filename=original.original_filename, file_path=original.file_path,
                    mime_type=original.mime_type, file_size=original.file_size)
    path = test_env["storage_dir"] / original.file_path
    db_session.add(copy)
    db_session.commit()
    copy_id = copy.id
    assert client.delete("/api/admin/resources/1", headers=headers).status_code == 200
    assert path.exists()
    assert client.get(f"/api/resources/{copy_id}/download").status_code == 200
