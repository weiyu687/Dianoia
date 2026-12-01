"""Add reusable teaching gesture clips."""

import sqlalchemy as sa
from alembic import op

revision = "20261201_06"
down_revision = "20261126_05"
branch_labels = None
depends_on = None


def upgrade():
    if sa.inspect(op.get_bind()).has_table("digital_course_gestures"):
        return
    op.create_table(
        "digital_course_gestures",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("owner_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("avatar_id", sa.String(64), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("duration_ms", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    for key in ("owner_id", "avatar_id"):
        op.create_index(f"ix_digital_course_gestures_{key}", "digital_course_gestures", [key])


def downgrade():
    op.drop_table("digital_course_gestures")
