"""Keep generated lecturer gesture framing with the asset."""

import sqlalchemy as sa
from alembic import op

revision = "20261208_07"
down_revision = "20261201_06"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("digital_course_gestures", sa.Column("half_body", sa.Boolean(), nullable=False, server_default=sa.false()))
    gestures = sa.table("digital_course_gestures", sa.column("id"), sa.column("half_body"))
    jobs = sa.table("digital_course_jobs", sa.column("id"), sa.column("kind"))
    generated = sa.select(jobs.c.id).where(jobs.c.kind == "gesture")
    op.execute(gestures.update().where(gestures.c.id.in_(generated)).values(half_body=True))


def downgrade():
    op.drop_column("digital_course_gestures", "half_body")
