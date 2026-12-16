"""Privacy consent records and coach display name.

Revision ID: 0002_privacy
Revises: 0001_initial
Compatible with v0.1 databases and new installations whose baseline
uses current SQLAlchemy metadata.create_all(checkfirst=True).
"""
from alembic import op
import sqlalchemy as sa

revision = '0002_privacy'
down_revision = '0001_initial'
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    ins = sa.inspect(bind)
    if 'display_name' not in {col['name'] for col in ins.get_columns('users')}:
        op.add_column('users', sa.Column('display_name', sa.String(length=150), nullable=False, server_default=''))
    if not ins.has_table('user_consents'):
        op.create_table('user_consents',
            sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column('user_id', sa.Uuid(as_uuid=True), sa.ForeignKey('users.id',ondelete='CASCADE'), nullable=False),
            sa.Column('consent_type', sa.String(length=32), nullable=False),
            sa.Column('document_version', sa.String(length=32), nullable=False),
            sa.Column('document_hash', sa.String(length=64), nullable=False),
            sa.Column('accepted_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        )
    idx = {i['name'] for i in sa.inspect(bind).get_indexes('user_consents')}
    if 'ix_user_consents_user_id' not in idx:
        op.create_index('ix_user_consents_user_id','user_consents',['user_id'])
    if 'ix_user_consents_consent_type' not in idx:
        op.create_index('ix_user_consents_consent_type','user_consents',['consent_type'])


def downgrade():
    # The 0001 baseline reuses the actual application schema and may
    # already contain these objects. Do not silently drop user consents.
    raise RuntimeError('Privacy migration downgrade is intentionally disabled to protect consent records')
