"""webhook signing secrets and delivery retries

Revision ID: h1a2b3c4d5e6
Revises: g9d5e2f6a3b4
Create Date: 2026-12-10 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


revision = 'h1a2b3c4d5e6'
down_revision = 'g9d5e2f6a3b4'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('webhook_endpoints') as batch_op:
        batch_op.add_column(sa.Column('secret_nonce', sa.String(64), nullable=True))
    with op.batch_alter_table('webhook_deliveries') as batch_op:
        batch_op.add_column(sa.Column('next_attempt_at', sa.DateTime(), nullable=True))
        batch_op.create_index('ix_webhook_deliveries_next_attempt_at', ['next_attempt_at'])


def downgrade():
    with op.batch_alter_table('webhook_deliveries') as batch_op:
        batch_op.drop_index('ix_webhook_deliveries_next_attempt_at')
        batch_op.drop_column('next_attempt_at')
    with op.batch_alter_table('webhook_endpoints') as batch_op:
        batch_op.drop_column('secret_nonce')
