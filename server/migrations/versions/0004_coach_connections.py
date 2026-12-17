"""Athlete/coach requests, separated sharing grants and advice.

Revision ID: 0004_coach
Revises: 0003_security
"""
from alembic import op
import sqlalchemy as sa

revision = '0004_coach'
down_revision = '0003_security'
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    ins = sa.inspect(bind)
    users_cols = {c['name'] for c in ins.get_columns('users')}
    if 'coach_discoverable' not in users_cols:
        op.add_column('users', sa.Column('coach_discoverable', sa.Boolean(), nullable=False, server_default=sa.false()))
    if not ins.has_table('coach_links'):
        op.create_table('coach_links',
            sa.Column('id', sa.Uuid(as_uuid=True), primary_key=True),
            sa.Column('athlete_user_id', sa.Uuid(as_uuid=True), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
            sa.Column('coach_user_id', sa.Uuid(as_uuid=True), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
            sa.Column('status', sa.String(16), nullable=False, server_default='pending'),
            sa.Column('share_trainings', sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column('share_competitions', sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column('responded_at', sa.DateTime(timezone=True), nullable=True),
            sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.UniqueConstraint('athlete_user_id', 'coach_user_id', name='uq_coach_links_pair'),
            sa.CheckConstraint("status IN ('pending','accepted','declined','revoked')", name='ck_coach_link_status'))
    if not ins.has_table('coach_recommendations'):
        op.create_table('coach_recommendations',
            sa.Column('id', sa.Uuid(as_uuid=True), primary_key=True),
            sa.Column('link_id', sa.Uuid(as_uuid=True), sa.ForeignKey('coach_links.id', ondelete='CASCADE'), nullable=False),
            sa.Column('title', sa.String(120), nullable=False),
            sa.Column('body', sa.Text(), nullable=False),
            sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()))
    if not ins.has_table('coach_permission_events'):
        op.create_table('coach_permission_events',
            sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column('link_id', sa.Uuid(as_uuid=True), sa.ForeignKey('coach_links.id', ondelete='CASCADE'), nullable=False),
            sa.Column('action', sa.String(24), nullable=False),
            sa.Column('share_trainings', sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column('share_competitions', sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column('ip_address', sa.String(45), nullable=False, server_default=''),
            sa.Column('occurred_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()))
    for table, field in [('coach_links','athlete_user_id'),('coach_links','coach_user_id'),
                         ('coach_recommendations','link_id'),('coach_permission_events','link_id')]:
        name=f'ix_{table}_{field}'
        if name not in {i['name'] for i in sa.inspect(bind).get_indexes(table)}:
            op.create_index(name, table, [field])


def downgrade():
    raise RuntimeError('Coach link migration downgrade is disabled to protect existing permission history')
