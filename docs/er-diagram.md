# Database design

UniShare stores resource metadata, moderation records, accounts and revocable
sessions in a relational database. SQLite is the local demonstration database;
PostgreSQL migrations are available through Alembic.

![Implemented entity relationships](er-diagram.svg)

```mermaid
erDiagram
    COURSE ||--o{ RESOURCE : contains
    CATEGORY ||--o{ RESOURCE : classifies
    COURSE ||--o{ SUBMISSION : receives
    CATEGORY ||--o{ SUBMISSION : classifies
    USER ||--o{ AUTH_SESSION : authenticates
    USER o|--o{ SUBMISSION : contributes
    COURSE {
        int id PK
        string code UK
        string name
        int semester
        float credits
        int display_order
        text description
    }
    CATEGORY {
        int id PK
        string name UK
        text description
    }
    RESOURCE {
        int id PK
        string title
        text description
        int course_id FK
        int category_id FK
        string file_path
        string original_filename
        string mime_type
        int file_size
        datetime created_at
        int download_count
    }
    SUBMISSION {
        int id PK
        string title
        text description
        int course_id FK
        int category_id FK
        string file_path
        string original_filename
        string mime_type
        int file_size
        string contributor_name
        int user_id FK
        string status
        string rejection_reason
        datetime created_at
        datetime reviewed_at
    }
    USER {
        int id PK
        string email UK
        string name
        string password_hash
        string role
        datetime created_at
    }
    AUTH_SESSION {
        string token_hash PK
        int user_id FK
        int expires_at
    }
```

- One course / category can have many resources and submissions.
- One registered user can have many sessions. Session tokens are revocable and
  expire after eight hours; only SHA-256 digests are stored.
- The user role controls access to administration routes; registration always
  creates a student. The maintainer grants admin access from a trusted terminal.
- A submission optionally references its signed-in user via nullable user_id
  (ON DELETE SET NULL); guest and legacy submissions retain no owner.
  Account history is private. No direct resource owner foreign key is needed.
  Pending PDFs are staged privately; approval publishes a resource and rejection
  saves a reason.
- Resource file paths are internal; public responses omit them. New administrator
  uploads validate PDF structure and have a 10 MiB limit. Deletes remove the record
  and clean the stored file only when no other resource references it.
- SQLite foreign keys are enabled. Course deletion cascades at the database
  level; category deletion is restricted by foreign keys. Course/category
  deletion is intentionally not exposed through the admin resource UI.
- Download counts count initiated responses, not unique users.
- The legacy JPEG is retained as a historical design artifact, not the current schema.
