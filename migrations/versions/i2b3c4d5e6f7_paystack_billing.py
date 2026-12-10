"""paystack billing

Revision ID: i2b3c4d5e6f7
Revises: h1a2b3c4d5e6
Create Date: 2026-12-10 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


revision = 'i2b3c4d5e6f7'
down_revision = 'h1a2b3c4d5e6'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('subscription_plans') as batch_op:
        batch_op.add_column(sa.Column('provider_plan_code', sa.String(100), nullable=True))
        batch_op.create_unique_constraint('uq_subscription_plans_provider_plan_code', ['provider_plan_code'])
    with op.batch_alter_table('organization_subscriptions') as batch_op:
        batch_op.add_column(sa.Column('provider_subscription_token', sa.String(255), nullable=True))
        batch_op.create_index('ix_organization_subscriptions_provider_subscription_id', ['provider_subscription_id'])
        batch_op.create_index('ix_organization_subscriptions_provider_customer_id', ['provider_customer_id'])
    with op.batch_alter_table('invoices') as batch_op:
        batch_op.add_column(sa.Column('plan_id', sa.String(36), nullable=True))
        batch_op.create_foreign_key('fk_invoices_plan_id', 'subscription_plans', ['plan_id'], ['id'])


def downgrade():
    with op.batch_alter_table('invoices') as batch_op:
        batch_op.drop_constraint('fk_invoices_plan_id', type_='foreignkey')
        batch_op.drop_column('plan_id')
    with op.batch_alter_table('organization_subscriptions') as batch_op:
        batch_op.drop_index('ix_organization_subscriptions_provider_customer_id')
        batch_op.drop_index('ix_organization_subscriptions_provider_subscription_id')
        batch_op.drop_column('provider_subscription_token')
    with op.batch_alter_table('subscription_plans') as batch_op:
        batch_op.drop_constraint('uq_subscription_plans_provider_plan_code', type_='unique')
        batch_op.drop_column('provider_plan_code')
