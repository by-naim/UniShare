from types import SimpleNamespace

from sqlalchemy import select
from backend.app.models import Submission, User
from backend.tests.test_auth_admin import register, login, pdf_bytes
from backend.scripts.review_submissions import cmd_approve


def submit(client, title, headers=None, **extra):
    return client.post("/api/submissions", headers=headers, data={
        "title": title, "course_id": 1, "category_id": 1, "consent": "true", **extra,
    }, files={"file": ("study.pdf", pdf_bytes(), "application/pdf")})


def test_student_history_isolation(client, db_session):
    a = register(client, "a@example.test")
    b = register(client, "b@example.test")
    auth_a = login(client, a["email"])
    auth_b = login(client, b["email"])
    first = submit(client, "Owned by A", auth_a, user_id=b["id"])
    assert first.status_code == 201
    assert submit(client, "Owned by B", auth_b).status_code == 201
    assert submit(client, "Anonymous submission").status_code == 201
    assert db_session.get(Submission, first.json()["id"]).user_id == a["id"]
    assert client.get("/api/submissions/mine").status_code == 401
    res = client.get("/api/submissions/mine", headers=auth_a)
    assert res.headers["Cache-Control"] == "no-store"
    assert [r["title"] for r in res.json()["items"]] == ["Owned by A"]
    assert "file_path" not in res.json()["items"][0]
    assert [r["title"] for r in client.get("/api/submissions/mine", headers=auth_b).json()["items"]] == ["Owned by B"]
    assert client.get("/api/submissions/mine?limit=0", headers=auth_a).status_code == 422
    assert client.get("/api/submissions/mine?offset=1", headers=auth_a).json()["items"] == []
    assert submit(client, "Invalid token", {"Authorization": "Bearer wrong"}).status_code == 401
    assert submit(client, "Invalid scheme", {"Authorization": "Basic wrong"}).status_code == 401


def test_moderation_permissions_and_review(client, db_session, test_env):
    student = register(client, "student@example.test")
    student_headers = login(client, student["email"])
    admin = register(client, "admin@example.test")
    db_session.get(User, admin["id"]).role = "admin"
    db_session.commit()
    admin_headers = login(client, admin["email"])
    a = submit(client, "Approved note", student_headers).json()["id"]
    b = submit(client, "Rejected note", student_headers).json()["id"]
    sub = db_session.get(Submission, b)
    path = test_env["submissions_dir"] / sub.file_path
    for headers, code in [(None, 401), (student_headers, 403)]:
        assert client.get("/api/admin/submissions", headers=headers).status_code == code
        assert client.get(f"/api/admin/submissions/{a}/document", headers=headers).status_code == code
        assert client.post(f"/api/admin/submissions/{a}/review", headers=headers, json={"decision": "approved"}).status_code == code
    assert client.get("/api/admin/submissions", headers=admin_headers).json()["total"] == 2
    private = client.get(f"/api/admin/submissions/{a}/document", headers=admin_headers)
    assert private.status_code == 200 and private.content.startswith(b"%PDF")
    assert private.headers["Cache-Control"] == "no-store"
    assert client.get("/api/resources?q=Approved+note").json()["total"] == 0
    assert client.post(f"/api/admin/submissions/{a}/review", headers=admin_headers, json={"decision": "approved"}).status_code == 200
    assert client.post(f"/api/admin/submissions/{a}/review", headers=admin_headers, json={"decision": "approved"}).status_code == 409
    assert cmd_approve(SimpleNamespace(id=a)) == 1
    assert client.get("/api/resources?q=Approved+note").json()["total"] == 1
    assert client.post(f"/api/admin/submissions/{b}/review", headers=admin_headers, json={"decision": "rejected", "reason": "Please rescan."}).status_code == 200
    assert not path.exists()
    assert client.get(f"/api/admin/submissions/{b}/document", headers=admin_headers).status_code == 404
    assert client.get("/api/resources?q=Rejected+note").json()["total"] == 0
    items = {x["title"]: x for x in client.get("/api/submissions/mine", headers=student_headers).json()["items"]}
    assert items["Approved note"]["status"] == "approved"
    assert items["Rejected note"]["status"] == "rejected"
    assert items["Rejected note"]["rejection_reason"] == "Please rescan."
    assert client.get("/api/admin/submissions", headers=admin_headers).json()["total"] == 0
    assert client.get("/api/admin/submissions?status=all", headers=admin_headers).json()["total"] == 2
    assert client.get("/api/admin/submissions?status=invalid", headers=admin_headers).status_code == 422
    assert client.post("/api/admin/submissions/99999/review", headers=admin_headers, json={"decision": "approved"}).status_code == 404


def test_missing_file_leaves_pending(client, db_session, test_env):
    user = register(client, "admin@example.test")
    db_session.get(User, user["id"]).role = "admin"
    db_session.commit()
    headers = login(client, user["email"])
    sid = submit(client, "Lost file").json()["id"]
    sub = db_session.get(Submission, sid)
    (test_env["submissions_dir"] / sub.file_path).unlink()
    res = client.post(f"/api/admin/submissions/{sid}/review", headers=headers, json={"decision":"approved"})
    assert res.status_code == 409
    db_session.expire_all()
    assert db_session.get(Submission, sid).status == "pending"


def test_rejection_commit_failure_preserves_staged(client, db_session, test_env, monkeypatch):
    user = register(client, "admin@example.test")
    db_session.get(User, user["id"]).role = "admin"
    db_session.commit()
    headers = login(client, user["email"])
    sid = submit(client, "Keep staged").json()["id"]
    path = test_env["submissions_dir"] / db_session.get(Submission, sid).file_path
    from sqlalchemy.orm import Session
    def broken_commit(self):
        raise RuntimeError("test failure")
    monkeypatch.setattr(Session, "commit", broken_commit)
    assert client.post(f"/api/admin/submissions/{sid}/review", headers=headers, json={"decision":"rejected"}).status_code == 503
    assert path.exists()
    db_session.expire_all()
    assert db_session.get(Submission, sid).status == "pending"


def test_competing_reviews_publish_once(client, test_env):
    from concurrent.futures import ThreadPoolExecutor
    from fastapi import HTTPException
    from backend.app.moderation import review
    from backend.app.models import Resource
    sid = submit(client, "Concurrent review").json()["id"]

    def attempt():
        with test_env["SessionLocal"]() as db:
            try:
                review(db, sid, "approved")
                return 200
            except HTTPException as exc:
                return exc.status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(lambda _: attempt(), range(2)))
    assert sorted(outcomes) == [200, 409]
    with test_env["SessionLocal"]() as db:
        assert len(db.scalars(select(Resource).where(Resource.title == "Concurrent review")).all()) == 1
