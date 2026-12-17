"""Audit IP, consent IP, token revocation and database integrity.

Revision ID: 0003_security
Revises: 0002_privacy
"""
from alembic import op
import sqlalchemy as sa
revision = '0003_security'
down_revision = '0002_privacy'
branch_labels = None
depends_on = None


def upgrade():
    bind=op.get_bind()
    for table, field, column in [
        ('users','token_version',sa.Column('token_version',sa.Integer(),nullable=False,server_default='0')),
        ('audit_events','ip_address',sa.Column('ip_address',sa.String(45),nullable=False,server_default='')),
        ('user_consents','ip_address',sa.Column('ip_address',sa.String(45),nullable=False,server_default='')),
    ]:
        fields={c['name'] for c in sa.inspect(bind).get_columns(table)}
        if field not in fields:
            op.add_column(table,column)
    if bind.dialect.name=='postgresql':
        # Avoid table rewrites; validate existing values and refuse invalid legacy rows.
        exists=bind.execute(sa.text("SELECT 1 FROM pg_constraint WHERE conname='ck_user_role'")).scalar()
        if not exists:
            op.create_check_constraint('ck_user_role','users',"role IN ('athlete','coach','admin')")


def downgrade():
    raise RuntimeError('Security migration downgrade is intentionally disabled to preserve token revocation data')
