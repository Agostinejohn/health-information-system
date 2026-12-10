from datetime import datetime, timedelta, timezone
from flask import current_app
from app.db import db
from app.services import paystack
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

    Organizations may only self-select free plans here; paid plans are
    bought through ``start_checkout`` and applied when Paystack confirms
    payment. Operators can assign any plan (``flask billing assign-plan``),
    which is treated as a manually arranged plan with no billing period.
    """
    plan = SubscriptionPlan.query.filter_by(code=plan_code, is_active=True).first()
    if not plan:
        return None, 'Plan not found'
    subscription = OrganizationSubscription.query.filter_by(organization_id=organization_id).first()
    if not operator:
        if plan.monthly_price and plan.monthly_price > 0:
            raise BillingError('Paid plans are purchased through POST /billing/checkout', 402)
        if subscription and subscription.status == 'suspended':
            raise BillingError('Subscription is suspended; contact the platform operator', 403)
        if subscription and _has_live_card_subscription(subscription):
            raise BillingError('Cancel the card subscription before switching plans', 409)
    if not subscription:
        subscription = OrganizationSubscription(organization_id=organization_id, plan_id=plan.id, status='trialing')
        db.session.add(subscription)
        db.session.flush()
    else:
        subscription.plan_id = plan.id
        if subscription.status in {'cancelled', 'incomplete'}:
            subscription.status = 'active'
            subscription.cancelled_at = None
    if operator or not plan.monthly_price:
        subscription.current_period_start = None
        subscription.current_period_end = None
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
        if action in TENANT_LIFECYCLE_ACTIONS and _is_paystack_subscription(subscription):
            # Stop or restart automatic card charges before changing local state.
            sync = paystack.disable_subscription if action == 'cancel' else paystack.enable_subscription
            try:
                sync(subscription.provider_subscription_id, subscription.provider_subscription_token)
            except paystack.PaystackError as error:
                raise BillingError(f'Payment provider error: {error}', 502) from error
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


INACTIVE_STATUSES = {'cancelled', 'suspended', 'incomplete'}


def subscription_entitlements(organization_id):
    subscription = OrganizationSubscription.query.filter_by(organization_id=organization_id).first()
    if not subscription or subscription.status in INACTIVE_STATUSES:
        return None, 'Subscription is not active'
    if subscription.current_period_end:
        grace = timedelta(days=current_app.config.get('BILLING_GRACE_DAYS', 3))
        if utc_now() > subscription.current_period_end + grace:
            return None, 'Subscription payment is overdue'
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


# --- Paystack -------------------------------------------------------------

CHECKOUT_CHANNELS = {'card': ['card'], 'mpesa': ['mobile_money']}


def _is_paystack_subscription(subscription):
    return (subscription.billing_provider == 'paystack'
            and bool(subscription.provider_subscription_id and subscription.provider_subscription_token))


def _has_live_card_subscription(subscription):
    return _is_paystack_subscription(subscription) and subscription.status not in {'cancelled'}


def start_checkout(organization_id, user, plan_code, channel):
    """Create an open invoice and a Paystack payment page for a paid plan.

    card: Paystack charges the card now and then renews automatically each
    period (requires the plan to have a Paystack plan code).
    mpesa: one period is paid now; the organization pays again via checkout
    before the period ends (M-Pesa has no reusable authorization).
    Nothing changes on the subscription until the signed webhook arrives.
    """
    if not paystack.is_configured():
        raise BillingError('Online payment is not configured', 503)
    plan = SubscriptionPlan.query.filter_by(code=plan_code, is_active=True).first()
    if not plan:
        raise BillingError('Plan not found', 404)
    if not plan.monthly_price or plan.monthly_price <= 0:
        raise BillingError('Free plans do not need checkout; use change-plan', 400)
    if plan.currency not in current_app.config.get('PAYSTACK_CURRENCIES', {'KES'}):
        raise BillingError(f'Plan currency {plan.currency} is not supported by the payment provider', 400)
    if channel == 'card' and not plan.provider_plan_code:
        raise BillingError('This plan is not set up for card subscriptions', 400)

    subscription = OrganizationSubscription.query.filter_by(organization_id=organization_id).first()
    if subscription and subscription.status == 'suspended':
        raise BillingError('Subscription is suspended; contact the platform operator', 403)
    if subscription and _has_live_card_subscription(subscription):
        raise BillingError('A card subscription is already active and renews automatically', 409)
    if not subscription:
        subscription = OrganizationSubscription(organization_id=organization_id, plan_id=plan.id, status='incomplete')
        db.session.add(subscription)
        db.session.flush()

    invoice = Invoice(organization_id=organization_id, subscription_id=subscription.id, plan_id=plan.id,
                      status='open', amount=plan.monthly_price, currency=plan.currency,
                      due_at=utc_now() + timedelta(days=1))
    db.session.add(invoice)
    db.session.flush()
    try:
        session = paystack.initialize_transaction(
            email=user.email,
            amount=paystack.to_subunits(plan.monthly_price),
            currency=plan.currency,
            reference=invoice.id,
            channels=CHECKOUT_CHANNELS[channel],
            metadata={'organization_id': organization_id, 'invoice_id': invoice.id, 'plan_code': plan.code},
            plan_code=plan.provider_plan_code if channel == 'card' else None,
        )
    except paystack.PaystackError as error:
        db.session.rollback()
        raise BillingError(f'Payment provider error: {error}', 502) from error
    db.session.add(BillingEvent(organization_id=organization_id, subscription_id=subscription.id,
                                event_type='checkout.started', actor_id=user.id,
                                details={'invoice_id': invoice.id, 'plan_code': plan.code, 'channel': channel}))
    db.session.commit()
    return {'invoice_id': invoice.id, 'reference': invoice.id,
            'authorization_url': session.get('authorization_url'), 'access_code': session.get('access_code')}


class RetryLater(Exception):
    """The event cannot be applied yet; Paystack retries on non-2xx responses."""


def _event(subscription, event_type, details):
    db.session.add(BillingEvent(organization_id=subscription.organization_id, subscription_id=subscription.id,
                                event_type=event_type, details=details))


def _extend_period(subscription):
    now = utc_now()
    days = timedelta(days=current_app.config.get('BILLING_PERIOD_DAYS', 30))
    start = subscription.current_period_end if subscription.current_period_end and subscription.current_period_end > now else now
    subscription.current_period_start = start
    subscription.current_period_end = start + days


def _handle_charge_success(data):
    reference = data.get('reference')
    if not reference or Invoice.query.filter_by(provider_invoice_id=reference).first():
        return 'duplicate'
    customer_code = (data.get('customer') or {}).get('customer_code')
    invoice = db.session.get(Invoice, reference)
    if invoice:
        subscription = db.session.get(OrganizationSubscription, invoice.subscription_id)
        plan = invoice.plan
        if invoice.status == 'paid':
            return 'duplicate'
    else:
        # Automatic card renewal: Paystack creates the reference itself.
        plan_code = (data.get('plan') or {}).get('plan_code') if isinstance(data.get('plan'), dict) else None
        subscription = OrganizationSubscription.query.filter_by(
            billing_provider='paystack', provider_customer_id=customer_code).first() if customer_code else None
        plan = SubscriptionPlan.query.filter_by(provider_plan_code=plan_code).first() if plan_code else None
        if not subscription or not plan:
            current_app.logger.warning('Unmatched Paystack charge %s', reference)
            return 'ignored'
        invoice = Invoice(organization_id=subscription.organization_id, subscription_id=subscription.id,
                          plan_id=plan.id, status='open', amount=plan.monthly_price, currency=plan.currency)
        db.session.add(invoice)
        db.session.flush()

    if data.get('amount') != paystack.to_subunits(invoice.amount) or data.get('currency') != invoice.currency:
        _event(subscription, 'payment.amount_mismatch',
               {'reference': reference, 'paid': data.get('amount'), 'currency': data.get('currency'),
                'expected': paystack.to_subunits(invoice.amount), 'expected_currency': invoice.currency})
        db.session.commit()
        return 'mismatch'

    invoice.status = 'paid'
    invoice.paid_at = utc_now()
    invoice.provider_invoice_id = reference
    subscription.plan_id = plan.id
    subscription.status = 'active'
    subscription.cancelled_at = None
    subscription.billing_provider = 'paystack'
    if customer_code:
        subscription.provider_customer_id = customer_code
    _extend_period(subscription)
    _event(subscription, 'payment.succeeded', {'reference': reference, 'plan_code': plan.code,
                                               'channel': data.get('channel')})
    db.session.commit()
    return 'applied'


def _subscription_for(data):
    code = data.get('subscription_code') or (data.get('subscription') or {}).get('subscription_code')
    if code:
        found = OrganizationSubscription.query.filter_by(provider_subscription_id=code).first()
        if found:
            return found
    customer_code = (data.get('customer') or {}).get('customer_code')
    if customer_code:
        return OrganizationSubscription.query.filter_by(
            billing_provider='paystack', provider_customer_id=customer_code).first()
    return None


def handle_paystack_event(event):
    event_type = event.get('event')
    data = event.get('data') or {}
    if event_type == 'charge.success':
        return _handle_charge_success(data)

    if event_type == 'subscription.create':
        subscription = _subscription_for(data)
        if not subscription:
            raise RetryLater('subscription.create arrived before the first payment was recorded')
        subscription.provider_subscription_id = data.get('subscription_code')
        subscription.provider_subscription_token = data.get('email_token')
        _event(subscription, 'subscription.provider_created', {'subscription_code': data.get('subscription_code')})
        db.session.commit()
        return 'applied'

    if event_type in {'subscription.disable', 'subscription.not_renew', 'invoice.payment_failed'}:
        subscription = _subscription_for(data)
        if not subscription:
            return 'ignored'
        if event_type == 'subscription.disable' and subscription.status != 'cancelled':
            subscription.status = 'cancelled'
            subscription.cancelled_at = utc_now()
        elif event_type == 'invoice.payment_failed' and subscription.status == 'active':
            subscription.status = 'past_due'  # access continues until the period and grace end
        _event(subscription, f'provider.{event_type}', {'subscription_code': subscription.provider_subscription_id})
        db.session.commit()
        return 'applied'

    return 'ignored'


def sync_plan_to_paystack(plan):
    """Create the matching Paystack plan so card checkouts renew automatically."""
    if plan.provider_plan_code:
        return plan.provider_plan_code
    data = paystack.create_plan(plan.name, paystack.to_subunits(plan.monthly_price), plan.currency)
    plan.provider_plan_code = data['plan_code']
    db.session.commit()
    return plan.provider_plan_code
