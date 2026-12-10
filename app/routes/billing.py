import json
from flask import Blueprint, current_app, request, jsonify
from marshmallow import ValidationError
from app.authorization import organization_member_required
from app.models.billing import SubscriptionPlan, OrganizationSubscription, Invoice, UsageRecord
from app.schemas.billing import SubscriptionChangeSchema, SubscriptionLifecycleSchema, CheckoutSchema
from app.services import paystack
from app.services.billing_service import (
    BillingError, RetryLater, change_plan, change_subscription_lifecycle, subscription_entitlements,
    start_checkout, handle_paystack_event
)

# Plans are global and invoices reflect real payments. Paid plans are bought
# through Paystack checkout and applied only by the signed Paystack webhook.
# Creating plans, assigning plans manually, suspending subscriptions and
# changing invoice status are platform-operator actions exposed only through
# `flask billing ...` (see app/cli.py), never through the tenant API.
billing_bp = Blueprint('billing', __name__)
change_schema = SubscriptionChangeSchema()
lifecycle_schema = SubscriptionLifecycleSchema()
checkout_schema = CheckoutSchema()


def _subscription_json(subscription):
    return {'id': subscription.id, 'organization_id': subscription.organization_id,
            'status': subscription.status, 'plan': {'code': subscription.plan.code, 'name': subscription.plan.name},
            'trial_end': subscription.trial_end.isoformat() if subscription.trial_end else None,
            'cancelled_at': subscription.cancelled_at.isoformat() if subscription.cancelled_at else None,
            'suspended_at': subscription.suspended_at.isoformat() if subscription.suspended_at else None,
            'billing_provider': subscription.billing_provider,
            'auto_renews': bool(subscription.provider_subscription_id) and subscription.status != 'cancelled',
            'current_period_end': subscription.current_period_end.isoformat() if subscription.current_period_end else None}


@billing_bp.get('/billing/plans')
@organization_member_required()
def list_plans(user, membership):
    plans = SubscriptionPlan.query.filter_by(is_active=True).order_by(SubscriptionPlan.monthly_price).all()
    return jsonify([{'id': item.id, 'code': item.code, 'name': item.name, 'monthly_price': str(item.monthly_price),
                     'currency': item.currency, 'max_users': item.max_users, 'max_clients': item.max_clients,
                     'entitlements': item.entitlements} for item in plans]), 200


@billing_bp.get('/billing/subscription')
@organization_member_required()
def get_subscription(user, membership):
    subscription = OrganizationSubscription.query.filter_by(organization_id=request.organization_id).first()
    if not subscription:
        return jsonify({'error': 'Subscription not found'}), 404
    return jsonify(_subscription_json(subscription)), 200


@billing_bp.post('/billing/subscription/change-plan')
@organization_member_required({'owner', 'admin'})
def change_subscription_plan(user, membership):
    try:
        data = change_schema.load(request.get_json() or {})
    except ValidationError as error:
        return jsonify({'errors': error.messages}), 400
    try:
        subscription, error = change_plan(request.organization_id, data['plan_code'], user.id)
    except BillingError as billing_error:
        return jsonify({'error': billing_error.message}), billing_error.status_code
    if error:
        return jsonify({'error': error}), 404
    return jsonify(_subscription_json(subscription)), 200


@billing_bp.post('/billing/checkout')
@organization_member_required({'owner', 'admin'})
def checkout(user, membership):
    try:
        data = checkout_schema.load(request.get_json() or {})
    except ValidationError as error:
        return jsonify({'errors': error.messages}), 400
    try:
        result = start_checkout(request.organization_id, user, data['plan_code'], data['channel'])
    except BillingError as billing_error:
        return jsonify({'error': billing_error.message}), billing_error.status_code
    return jsonify(result), 201


@billing_bp.post('/billing/paystack/webhook')
def paystack_webhook():
    # Public endpoint: authenticity comes only from Paystack's HMAC-SHA512
    # signature over the raw body. Non-2xx responses make Paystack retry.
    if not paystack.is_configured():
        return jsonify({'error': 'Payment provider not configured'}), 503
    raw_body = request.get_data(cache=False)
    if not paystack.valid_webhook_signature(raw_body, request.headers.get('X-Paystack-Signature')):
        return jsonify({'error': 'Invalid signature'}), 401
    try:
        event = json.loads(raw_body)
    except ValueError:
        return jsonify({'error': 'Invalid JSON'}), 400
    try:
        outcome = handle_paystack_event(event)
    except RetryLater as error:
        current_app.logger.info('Deferring Paystack event %s: %s', event.get('event'), error)
        return jsonify({'status': 'retry'}), 503
    return jsonify({'status': outcome}), 200


@billing_bp.post('/billing/subscription/lifecycle')
@organization_member_required({'owner', 'admin'})
def subscription_lifecycle(user, membership):
    try:
        data = lifecycle_schema.load(request.get_json() or {})
    except ValidationError as error:
        return jsonify({'errors': error.messages}), 400
    try:
        subscription, error = change_subscription_lifecycle(request.organization_id, data['action'], data.get('reason'), user.id)
    except BillingError as billing_error:
        return jsonify({'error': billing_error.message}), billing_error.status_code
    if error:
        return jsonify({'error': error}), 404
    return jsonify(_subscription_json(subscription)), 200


@billing_bp.get('/billing/entitlements')
@organization_member_required()
def entitlements(user, membership):
    entitlements, error = subscription_entitlements(request.organization_id)
    if error:
        return jsonify({'error': error}), 402
    return jsonify(entitlements), 200


@billing_bp.get('/billing/invoices')
@organization_member_required({'owner', 'admin'})
def list_invoices(user, membership):
    invoices = Invoice.query.filter_by(organization_id=request.organization_id).order_by(Invoice.issued_at.desc()).all()
    return jsonify([{'id': item.id, 'status': item.status, 'amount': str(item.amount), 'currency': item.currency,
                     'provider_invoice_id': item.provider_invoice_id, 'issued_at': item.issued_at.isoformat()} for item in invoices]), 200


@billing_bp.get('/billing/usage')
@organization_member_required({'owner', 'admin', 'manager'})
def usage(user, membership):
    records = UsageRecord.query.filter_by(organization_id=request.organization_id).order_by(UsageRecord.recorded_at.desc()).all()
    return jsonify([{'id': item.id, 'metric': item.metric, 'quantity': item.quantity,
                     'period_start': item.period_start.isoformat(), 'period_end': item.period_end.isoformat()} for item in records]), 200
