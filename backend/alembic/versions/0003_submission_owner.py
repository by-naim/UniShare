"""Associate submissions with registered accounts, preserving anonymous history."""
from alembic import op
import sqlalchemy as sa

revision = "0003_submission_owner"
down_revision = "0002_user_sessions"
branch_labels = None
depends_on = None


def upgrade():
    # SQLite may already have been upgraded by the local startup migration.
    if "user_id" in {c["name"] for c in sa.inspect(op.get_bind()).get_columns("submissions")}:
        return
    with op.batch_alter_table("submissions") as batch:
        batch.add_column(sa.Column("user_id", sa.Integer(), nullable=True))
        batch.create_foreign_key("fk_submissions_user", "users", ["user_id"], ["id"], ondelete="SET NULL")
        batch.create_index("ix_submissions_user_id", ["user_id"])


def downgrade():
    with op.batch_alter_table("submissions", naming_convention={"fk": "fk_%(table_name)s_%(referred_table_name)s"}) as batch:
        batch.drop_index("ix_submissions_user_id")
        batch.drop_constraint("fk_submissions_user", type_="foreignkey")
        batch.drop_column("user_id")
