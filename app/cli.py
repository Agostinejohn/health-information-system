"""Platform-operator commands.

Run with the production DATABASE_URL and secrets, e.g. as a Cloud Run job:
    flask --app run billing create-plan --code professional --name Professional --price 49.00
    flask --app run webhooks deliver
These actions are intentionally not exposed through the tenant HTTP API.
"""
import json
import click
from flask.cli import AppGroup
from marshmallow import ValidationError
from app.db import db
from app.models.billing import Invoice, SubscriptionPlan
from app.services import paystack
from app.schemas.billing import SubscriptionPlanSchema, InvoiceStatusSchema
from app.services.billing_service import (
    create_plan, change_plan, change_subscription_lifecycle, update_invoice_status, sync_plan_to_paystack
)
from app.services.integration_service import deliver_pending_webhooks

billing_cli = AppGroup('billing', help='Platform billing administration.')
webhooks_cli = AppGroup('webhooks', help='Webhook delivery.')


@billing_cli.command('create-plan')
@click.option('--code', required=True)
@click.option('--name', required=True)
@click.option('--price', 'monthly_price', required=True, help='Monthly price, e.g. 49.00 (0 for a free plan).')
@click.option('--currency', default='USD', show_default=True)
@click.option('--description', default=None)
@click.option('--max-users', type=int, default=None)
@click.option('--max-clients', type=int, default=None)
@click.option('--entitlements', default='{}', help='JSON object, e.g. \'{"reports": true}\'.')
@click.option('--paystack', 'sync_paystack', is_flag=True, help='Also create the plan on Paystack for card renewals.')
def create_plan_command(sync_paystack, **options):
    """Create a global subscription plan."""
    try:
        options['entitlements'] = json.loads(options['entitlements'])
        data = SubscriptionPlanSchema().load(options)
    except (json.JSONDecodeError, ValidationError) as error:
        raise click.ClickException(f'Invalid plan: {error}')
    data['monthly_price'] = str(data['monthly_price'])
    plan, error = create_plan(data)
    if error:
        raise click.ClickException(error)
    click.echo(f'Created plan {plan.code} ({plan.id})')
    if sync_paystack:
        _sync(plan)


def _sync(plan):
    try:
        code = sync_plan_to_paystack(plan)
    except paystack.PaystackError as error:
        raise click.ClickException(f'Paystack: {error}')
    click.echo(f'Plan {plan.code} is linked to Paystack plan {code}')


@billing_cli.command('sync-paystack-plan')
@click.argument('plan_code')
@click.option('--paystack-plan-code', default=None, help='Link an existing Paystack plan (PLN_...) instead of creating one.')
def sync_paystack_plan_command(plan_code, paystack_plan_code):
    """Create (or link) the Paystack plan used for automatic card renewals."""
    plan = SubscriptionPlan.query.filter_by(code=plan_code).first()
    if not plan:
        raise click.ClickException('Plan not found')
    if paystack_plan_code:
        plan.provider_plan_code = paystack_plan_code
        db.session.commit()
        click.echo(f'Plan {plan.code} is linked to Paystack plan {paystack_plan_code}')
        return
    _sync(plan)


@billing_cli.command('assign-plan')
@click.argument('organization_id')
@click.argument('plan_code')
def assign_plan_command(organization_id, plan_code):
    """Assign any plan (including paid plans) to an organization."""
    subscription, error = change_plan(organization_id, plan_code, operator=True)
    if error:
        raise click.ClickException(error)
    click.echo(f'Organization {organization_id} is on {plan_code} ({subscription.status})')


@billing_cli.command('set-status')
@click.argument('organization_id')
@click.argument('action', type=click.Choice(['suspend', 'restore', 'cancel']))
@click.option('--reason', default=None)
def set_status_command(organization_id, action, reason):
    """Suspend, restore or cancel an organization's subscription."""
    subscription, error = change_subscription_lifecycle(organization_id, action, reason, operator=True)
    if error:
        raise click.ClickException(error)
    click.echo(f'Subscription for {organization_id} is now {subscription.status}')


@billing_cli.command('set-invoice-status')
@click.argument('invoice_id')
@click.argument('status', type=click.Choice(['draft', 'open', 'paid', 'void']))
@click.option('--provider-invoice-id', default=None)
def set_invoice_status_command(invoice_id, status, provider_invoice_id):
    """Record an invoice status change (e.g. after confirming payment)."""
    InvoiceStatusSchema().load({'status': status, 'provider_invoice_id': provider_invoice_id})
    invoice = db.session.get(Invoice, invoice_id)
    if not invoice:
        raise click.ClickException('Invoice not found')
    update_invoice_status(invoice, status, provider_invoice_id)
    click.echo(f'Invoice {invoice.id} is now {invoice.status}')


@webhooks_cli.command('deliver')
@click.option('--limit', default=50, show_default=True, help='Maximum deliveries to attempt in this run.')
def deliver_command(limit):
    """Send due webhook deliveries (run on a schedule, e.g. every minute)."""
    summary = deliver_pending_webhooks(limit=limit)
    click.echo(json.dumps(summary))


def register_cli(app):
    app.cli.add_command(billing_cli)
    app.cli.add_command(webhooks_cli)
