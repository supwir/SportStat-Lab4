"""Initial schema baseline, safe for existing SportStat v0.1 databases.

Revision ID: 0001_initial
Revises:

Uses metadata.create_all(checkfirst) intentionally so an existing v0.1
PostgreSQL volume retains its tables and records. Subsequent structural
changes should use explicit Alembic op.* migrations.
"""
from alembic import op
from app.database import Base
from app import models  # noqa: F401

revision = '0001_initial'
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    Base.metadata.create_all(bind=op.get_bind(), checkfirst=True)


def downgrade():
    # Non-destructive by design: database may predate Alembic.
    raise RuntimeError('Baseline downgrade is disabled to prevent data loss')
