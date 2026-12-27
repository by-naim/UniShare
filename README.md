# UniShare
**University Academic Resource Sharing Platform**

A dynamic Web Engineering project that helps university students find,
preview, download and contribute organized academic resources. Maintainers
manage the library directly through an authenticated web dashboard.

**Live Demo (Frontend):** [UniShare](https://uni-share-orpin.vercel.app/)

## Features

| Area | Functionality |
| --- | --- |
| Public library | Browse courses by semester, search/filter resources, preview and download documents |
| Authentication | Student registration, login, logout and expiring sessions |
| Administration | Create, read, update and delete resource records; upload or replace PDFs |
| Contributions | Permission-based PDF submissions, private review queue, approval/rejection with reasons |
| Student workspace | Own signed-in submission history and review status |
| Database | Relational metadata, accounts, sessions, courses, categories and submissions |

Public browsing does not require an account. Students cannot modify public
resource records. Administrator access must be explicitly granted by a
maintainer after registration. Signed-in submissions are linked to the current account;
guest submissions are still supported but cannot later be claimed.

## Interface preview

Screenshots from the local demonstration database (not live student data).

![Administrator resource management](docs/screenshots/admin-dashboard.png)

<table>
  <tr>
    <td><img src="docs/screenshots/login.png" alt="UniShare sign-in screen" width="450"></td>
    <td><img src="docs/screenshots/admin-mobile.png" alt="Responsive administrator dashboard" width="200"></td>
  </tr>
</table>

[Registration](docs/screenshots/register.png) · [Add resource form](docs/screenshots/admin-add.png)

![Admin moderation queue](docs/screenshots/admin-moderation.png)

[Student submission history](docs/screenshots/my-submissions.png) · [Mobile history](docs/screenshots/my-submissions-mobile.png)

## Technology stack

- **Frontend:** React, TypeScript, Vite, Tailwind CSS, React Router
- **Backend:** Python, FastAPI, SQLAlchemy, Pydantic
- **Database:** SQLite for the local demonstration; PostgreSQL via Alembic
- **Documents:** Local file storage by default; optional existing Supabase integration
- **Tests:** Pytest and Node's built-in test runner

## Database design

![UniShare database design](docs/er-diagram.svg)

See [ER diagram and schema notes](docs/er-diagram.md) for the implemented tables
and relationships.

## Getting started

Requirements: Python 3.12 (with venv and pip), Node.js 24 and npm.

```bash
git clone https://github.com/by-naim/UniShare.git
cd UniShare
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r backend/requirements.txt
python -m backend.scripts.seed seed
```

Seeding creates demonstration academic metadata and synthetic sample PDFs.
They are not official university documents. Use a disposable database for
demo seeding; do not reset a real library.

**Terminal 1 — backend** (repository root):

```bash
source .venv/bin/activate
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

**Terminal 2 — frontend:**

```bash
cd frontend
npm ci
npm run dev -- --host 127.0.0.1
```

Open [UniShare](http://127.0.0.1:5173). The frontend proxies API requests to
the local backend. API documentation is at
[Swagger UI](http://127.0.0.1:8000/docs).

### Admin dashboard

1. Register an account through the website at `/register`.
2. From the repository root in the activated Python environment, promote **your registered email**:

   ```bash
   python -m backend.scripts.manage_users promote your-email@example.com
   ```

3. Sign in again and select **Admin** in the navigation.
4. Use **Add resource**, **View**, **Edit** and **Delete**. Upload PDF files
   of up to 10 MiB; editing metadata does not require replacing the document.
5. Verify the changes through the public library.
6. Open **Review student submissions** to download pending PDFs privately, approve
   and publish them, or reject with a reason.

### Student submission history

Sign in as a student, open **Contribute**, complete the form and consent
checkbox, and upload a PDF. Open **My submissions** to see pending, approved
or rejected status, including rejection reasons. Students can see only their
own account-linked submissions. Browsing the library and guest contribution
remain available without an account.

Use `demote` instead of `promote` to revoke administration rights. There is
no default password and registration cannot grant admin rights.

## API overview

| Method | Path | Access |
| --- | --- | --- |
| GET | `/api/health`, `/api/courses`, `/api/categories` | Public |
| GET | `/api/resources`, `/api/resources/{id}` | Public |
| GET | `/api/resources/{id}/preview`, `/download` (same prefix) | Public |
| POST | `/api/submissions` | Public, moderated; optionally authenticated |
| GET | `/api/submissions/mine` | Signed in, own records only |
| GET | `/api/admin/submissions` | Administrator |
| GET | `/api/admin/submissions/{id}/document` | Administrator, pending PDF only |
| POST | `/api/admin/submissions/{id}/review` | Administrator |
| POST | `/api/auth/register`, `/api/auth/login` | Public |
| GET | `/api/auth/me` | Signed in |
| POST | `/api/auth/logout` | Signed in |
| POST | `/api/admin/resources` | Administrator |
| PUT | `/api/admin/resources/{id}` | Administrator |
| DELETE | `/api/admin/resources/{id}` | Administrator |

Authentication uses salted PBKDF2-SHA256 password hashes and revocable,
eight-hour bearer sessions; only token digests are stored in the database.
The browser keeps the token in per-tab session storage. Public resource
responses do not expose internal storage paths.

## Data, moderation and deployment

- Default database: `backend/unishare.db`; public and private document
  directories: `backend/storage/uploads` and `backend/storage/submissions`.
  Back up the database and both storage directories together.
- Set `DATABASE_PATH`, `DATABASE_URL`, `STORAGE_DIR`, `SUBMISSIONS_DIR`
  and `CORS_ORIGINS` as appropriate. Never commit database files or credentials.
- SQLite creates missing tables and adds the nullable submission owner at startup without removing existing data.
  Existing PostgreSQL deployments should apply `alembic upgrade head` before
  running the updated backend.
- Use `python -m backend.scripts.review_submissions --help` for the existing
  alternative local moderation workflow; `python -m backend.scripts.seed --help` for local
  imports. Only upload materials you have permission to share.
- The classroom demo is intended for a single local worker. A public
  deployment requires HTTPS, appropriate CORS, resource quotas, stronger
  distributed rate limiting and a review of upload moderation/content safety.

## Test and verify

```bash
python -m pytest backend/tests -q
cd frontend
npm test
npm run lint
npm run build
```

For a classroom demonstration, register and sign in, grant an account admin access,
add a sample PDF, view it in the library, edit it, then delete it.
Also demonstrate that a student account cannot perform administrative actions.
Submit two PDFs from a student account, approve one and reject the other as an
admin, then verify both statuses through the student account.

## Project layout

```text
UniShare/
├── backend/
│   ├── app/          # Models, API, authentication, storage
│   ├── alembic/      # Database migrations
│   ├── scripts/      # Demo seed, account roles, moderation
│   └── tests/        # API and regression tests
├── frontend/
│   └── src/          # React pages, components and API client
└── docs/             # Current ER diagram and schema notes
```

## Developer

**Md Naim Babu**

B.Sc. in Computer Science and Engineering  
Pundra University of Science & Technology, Bangladesh

[GitHub](https://github.com/by-naim) · [LinkedIn](https://www.linkedin.com/in/md-naim-00a164381/)
