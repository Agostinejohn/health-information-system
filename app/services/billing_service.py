from datetime import datetime, timezone
from app.db import db
from app.models.billing import SubscriptionPlan, OrganizationSubscription, Invoice, UsageRecord, BillingEvent
from app.models.organization import Organization


def utc_now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def create_plan(data):
    if SubscriptionPlan.query.filter_by(code=data['code']).first():
        return None, 'Plan code already exists'
    plan = SubscriptionPlan(**data)
    db.session.add(plan)
    db.session.commit()
    return plan, None


def ensure_subscription(organization_id, plan_code='starter'):
    subscription = OrganizationSubscription.query.filter_by(organization_id=organization_id).first()
    if subscription:
        return subscription
    plan = SubscriptionPlan.query.filter_by(code=plan_code, is_active=True).first()
    if not plan:
        return None
    subscription = OrganizationSubscription(organization_id=organization_id, plan_id=plan.id, status='trialing', trial_end=None)
    db.session.add(subscription)
    db.session.commit()
    return subscription


class BillingError(Exception):
    def __init__(self, message, status_code):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def change_plan(organization_id, plan_code, actor_id=None, operator=False):
    """Switch an organization's plan.

    Organizations may only self-select free plans: there is no payment
    provider, so a paid plan must be assigned by a platform operator
    (``flask billing assign-plan``) once payment is arranged.
    """
    plan = SubscriptionPlan.query.filter_by(code=plan_code, is_active=True).first()
    if not plan:
        return None, 'Plan not found'
    subscription = OrganizationSubscription.query.filter_by(organization_id=organization_id).first()
    if not operator:
        if plan.monthly_price and plan.monthly_price > 0:
            raise BillingError('Paid plans must be activated by the platform operator', 402)
        if subscription and subscription.status == 'suspended':
            raise BillingError('Subscription is suspended; contact the platform operator', 403)
    if not subscription:
        subscription = OrganizationSubscription(organization_id=organization_id, plan_id=plan.id, status='trialing')
        db.session.add(subscription)
        db.session.flush()
    else:
        subscription.plan_id = plan.id
        if subscription.status == 'cancelled':
            subscription.status = 'active'
            subscription.cancelled_at = None
    db.session.add(BillingEvent(organization_id=organization_id, subscription_id=subscription.id,
                                event_type='subscription.plan_changed',
                                details={'plan_code': plan.code}, actor_id=actor_id))
    db.session.commit()
    return subscription, None


TENANT_LIFECYCLE_ACTIONS = {'cancel', 'restore'}


def change_subscription_lifecycle(organization_id, action, reason=None, actor_id=None, operator=False):
    """Change subscription state.

    Organizations may cancel, and may restore only a subscription they
    cancelled. Suspending, and lifting a suspension, is operator-only.
    """
    subscription = OrganizationSubscription.query.filter_by(organization_id=organization_id).first()
    if not subscription:
        return None, 'Subscription not found'
    if not operator:
        if action not in TENANT_LIFECYCLE_ACTIONS:
            raise BillingError('Only the platform operator can suspend subscriptions', 403)
        if action == 'restore' and subscription.status != 'cancelled':
            raise BillingError('Only a cancelled subscription can be restored', 409)
    now = utc_now()
    if action == 'cancel':
        subscription.status = 'cancelled'
        subscription.cancelled_at = now
    elif action == 'restore':
        subscription.status = 'active'
        subscription.cancelled_at = None
        subscription.suspended_at = None
    elif action == 'suspend':
        subscription.status = 'suspended'
        subscription.suspended_at = now
    db.session.add(BillingEvent(organization_id=organization_id, subscription_id=subscription.id,
                                event_type=f'subscription.{action}', details={'reason': reason}, actor_id=actor_id))
    db.session.commit()
    return subscription, None


def subscription_entitlements(organization_id):
    subscription = OrganizationSubscription.query.filter_by(organization_id=organization_id).first()
    if not subscription or subscription.status in {'cancelled', 'suspended'}:
        return None, 'Subscription is not active'
    return subscription.plan.entitlements or {}, None


def record_invoice(organization_id, subscription, amount, currency='USD', provider_invoice_id=None):
    invoice = Invoice(organization_id=organization_id, subscription_id=subscription.id, amount=amount,
                      currency=currency, provider_invoice_id=provider_invoice_id, status='open')
    db.session.add(invoice)
    db.session.commit()
    return invoice


def update_invoice_status(invoice, status, provider_invoice_id=None):
    invoice.status = status
    if provider_invoice_id:
        invoice.provider_invoice_id = provider_invoice_id
    if status == 'paid':
        invoice.paid_at = utc_now()
    db.session.commit()
    return invoice


def record_usage(organization_id, metric, quantity, period_start, period_end):
    usage = UsageRecord(organization_id=organization_id, metric=metric, quantity=quantity,
                        period_start=period_start, period_end=period_end)
    db.session.add(usage)
    db.session.commit()
    return usage
