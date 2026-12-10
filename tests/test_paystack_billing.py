import hashlib
import hmac
import json
from datetime import timedelta
import pytest
from tests import app, client, auth_headers
from app.db import db
from app.models.billing import Invoice, OrganizationSubscription, SubscriptionPlan
from app.services import paystack
from app.services.billing_service import create_plan, utc_now

SECRET = 'sk_test_unit_secret'


@pytest.fixture
def paystack_api(app, monkeypatch):
    """Configure Paystack and record outgoing API calls instead of sending them."""
    app.config['PAYSTACK_SECRET_KEY'] = SECRET
    calls = []
    failures = {}

    def fake_request(method, path, payload=None):
        calls.append({'method': method, 'path': path, 'payload': payload})
        if path in failures:
            raise paystack.PaystackError(failures[path])
        if path == '/transaction/initialize':
            return {'authorization_url': f"https://checkout.paystack.com/{payload['reference']}", 'access_code': 'ac_1'}
        if path == '/plan':
            return {'plan_code': 'PLN_professional'}
        return {}

    monkeypatch.setattr(paystack, '_request', fake_request)
    return calls, failures


def _plan(code='professional', price='2500.00', currency='KES', provider_plan_code='PLN_professional'):
    plan, _ = create_plan({'code': code, 'name': code.title(), 'monthly_price': price, 'currency': currency,
                           'entitlements': {'reports': True}})
    plan.provider_plan_code = provider_plan_code
    db.session.commit()
    return plan


def _webhook(client, event, secret=SECRET):
    body = json.dumps(event).encode()
    signature = hmac.new(secret.encode(), body, hashlib.sha512).hexdigest()
    return client.post('/billing/paystack/webhook', data=body, content_type='application/json',
                       headers={'X-Paystack-Signature': signature})


def _charge(reference, amount=250000, currency='KES', customer='CUS_1', plan_code=None, channel='card'):
    data = {'reference': reference, 'amount': amount, 'currency': currency, 'channel': channel,
            'customer': {'customer_code': customer}}
    if plan_code:
        data['plan'] = {'plan_code': plan_code}
    return {'event': 'charge.success', 'data': data}


def _checkout(client, auth_headers, plan_code='professional', channel='card'):
    return client.post('/billing/checkout', json={'plan_code': plan_code, 'channel': channel}, headers=auth_headers)


def test_card_checkout_creates_open_invoice_and_paystack_session(client, auth_headers, paystack_api):
    calls, _ = paystack_api
    _plan()
    response = _checkout(client, auth_headers)
    assert response.status_code == 201
    body = response.get_json()
    assert body['authorization_url'].endswith(body['reference'])

    sent = calls[0]['payload']
    assert sent['amount'] == 250000 and sent['currency'] == 'KES'
    assert sent['plan'] == 'PLN_professional' and sent['channels'] == ['card']
    assert sent['reference'] == body['invoice_id']

    invoice = db.session.get(Invoice, body['invoice_id'])
    assert invoice.status == 'open'
    # Nothing is granted until Paystack confirms payment.
    assert client.get('/billing/entitlements', headers=auth_headers).status_code == 402


def test_webhook_rejects_bad_signature(client, auth_headers, paystack_api):
    _plan()
    reference = _checkout(client, auth_headers).get_json()['reference']
    response = _webhook(client, _charge(reference), secret='sk_test_wrong')
    assert response.status_code == 401
    assert db.session.get(Invoice, reference).status == 'open'


def test_successful_card_payment_activates_plan_once(client, auth_headers, paystack_api):
    _plan()
    reference = _checkout(client, auth_headers).get_json()['reference']

    assert _webhook(client, _charge(reference, plan_code='PLN_professional')).get_json()['status'] == 'applied'
    assert _webhook(client, _charge(reference, plan_code='PLN_professional')).get_json()['status'] == 'duplicate'

    invoice = db.session.get(Invoice, reference)
    assert invoice.status == 'paid' and invoice.provider_invoice_id == reference
    subscription = client.get('/billing/subscription', headers=auth_headers).get_json()
    assert subscription['plan']['code'] == 'professional' and subscription['status'] == 'active'
    assert subscription['billing_provider'] == 'paystack'
    assert client.get('/billing/entitlements', headers=auth_headers).get_json()['reports'] is True


def test_underpayment_does_not_activate_plan(client, auth_headers, paystack_api):
    _plan()
    reference = _checkout(client, auth_headers).get_json()['reference']
    assert _webhook(client, _charge(reference, amount=100)).get_json()['status'] == 'mismatch'
    assert db.session.get(Invoice, reference).status == 'open'
    assert client.get('/billing/entitlements', headers=auth_headers).status_code == 402


def test_subscription_create_is_retried_until_payment_recorded(client, auth_headers, paystack_api):
    _plan()
    reference = _checkout(client, auth_headers).get_json()['reference']
    created = {'event': 'subscription.create', 'data': {
        'subscription_code': 'SUB_1', 'email_token': 'tok_1', 'customer': {'customer_code': 'CUS_1'},
        'plan': {'plan_code': 'PLN_professional'}}}

    assert _webhook(client, created).status_code == 503  # Paystack will retry
    _webhook(client, _charge(reference))
    assert _webhook(client, created).status_code == 200

    subscription = OrganizationSubscription.query.filter_by(organization_id=auth_headers['X-Organization-ID']).first()
    assert subscription.provider_subscription_id == 'SUB_1'
    assert subscription.provider_subscription_token == 'tok_1'


def _active_card_subscription(client, auth_headers):
    reference = _checkout(client, auth_headers).get_json()['reference']
    _webhook(client, _charge(reference))
    _webhook(client, {'event': 'subscription.create', 'data': {
        'subscription_code': 'SUB_1', 'email_token': 'tok_1', 'customer': {'customer_code': 'CUS_1'}}})
    return OrganizationSubscription.query.filter_by(organization_id=auth_headers['X-Organization-ID']).first()


def test_automatic_renewal_extends_period(client, auth_headers, paystack_api):
    _plan()
    subscription = _active_card_subscription(client, auth_headers)
    first_end = subscription.current_period_end

    renewal = _charge('paystack-generated-ref', plan_code='PLN_professional')
    assert _webhook(client, renewal).get_json()['status'] == 'applied'
    db.session.refresh(subscription)
    assert subscription.current_period_end == first_end + timedelta(days=30)
    assert Invoice.query.filter_by(provider_invoice_id='paystack-generated-ref', status='paid').count() == 1


def test_cancel_disables_paystack_subscription(client, auth_headers, paystack_api):
    calls, failures = paystack_api
    _plan()
    _active_card_subscription(client, auth_headers)

    failures['/subscription/disable'] = 'Paystack unavailable'
    failed = client.post('/billing/subscription/lifecycle', json={'action': 'cancel'}, headers=auth_headers)
    assert failed.status_code == 502
    assert client.get('/billing/subscription', headers=auth_headers).get_json()['status'] == 'active'

    del failures['/subscription/disable']
    cancelled = client.post('/billing/subscription/lifecycle', json={'action': 'cancel'}, headers=auth_headers)
    assert cancelled.status_code == 200 and cancelled.get_json()['status'] == 'cancelled'
    disable = [call for call in calls if call['path'] == '/subscription/disable'][-1]
    assert disable['payload'] == {'code': 'SUB_1', 'token': 'tok_1'}

    restored = client.post('/billing/subscription/lifecycle', json={'action': 'restore'}, headers=auth_headers)
    assert restored.status_code == 200
    assert calls[-1]['path'] == '/subscription/enable'


def test_second_checkout_blocked_while_card_subscription_active(client, auth_headers, paystack_api):
    _plan()
    _active_card_subscription(client, auth_headers)
    assert _checkout(client, auth_headers).status_code == 409


def test_mpesa_pays_one_period_then_lapses_after_grace(client, auth_headers, paystack_api):
    calls, _ = paystack_api
    _plan()
    reference = _checkout(client, auth_headers, channel='mpesa').get_json()['reference']
    sent = calls[0]['payload']
    assert sent['channels'] == ['mobile_money'] and 'plan' not in sent

    _webhook(client, _charge(reference, channel='mobile_money'))
    assert client.get('/billing/entitlements', headers=auth_headers).status_code == 200

    subscription = OrganizationSubscription.query.filter_by(organization_id=auth_headers['X-Organization-ID']).first()
    subscription.current_period_end = utc_now() - timedelta(days=4)
    db.session.commit()
    assert client.get('/billing/entitlements', headers=auth_headers).status_code == 402

    # Paying again (M-Pesa renewal) restores access.
    renewal = _checkout(client, auth_headers, channel='mpesa').get_json()['reference']
    _webhook(client, _charge(renewal, channel='mobile_money'))
    assert client.get('/billing/entitlements', headers=auth_headers).status_code == 200


def test_checkout_validation(client, auth_headers, paystack_api, app):
    _plan('usd-plan', currency='USD', provider_plan_code='PLN_usd')
    _plan('no-card', provider_plan_code=None)
    assert _checkout(client, auth_headers, 'usd-plan').status_code == 400
    assert _checkout(client, auth_headers, 'no-card', 'card').status_code == 400
    assert _checkout(client, auth_headers, 'no-card', 'mpesa').status_code == 201
    assert _checkout(client, auth_headers, 'missing').status_code == 404

    app.config['PAYSTACK_SECRET_KEY'] = None
    assert _checkout(client, auth_headers, 'no-card', 'mpesa').status_code == 503


def test_cli_syncs_plan_to_paystack(app, paystack_api):
    calls, _ = paystack_api
    result = app.test_cli_runner().invoke(args=[
        'billing', 'create-plan', '--code', 'clinic', '--name', 'Clinic', '--price', '2500.00',
        '--currency', 'KES', '--paystack'])
    assert result.exit_code == 0, result.output
    assert calls[-1]['payload'] == {'name': 'Clinic', 'amount': 250000, 'currency': 'KES', 'interval': 'monthly'}
    assert SubscriptionPlan.query.filter_by(code='clinic').first().provider_plan_code == 'PLN_professional'


def test_production_refuses_non_paystack_api_base(monkeypatch):
    from config import ProductionConfig
    monkeypatch.setattr(ProductionConfig, 'SECRET_KEY', 's' * 40)
    monkeypatch.setattr(ProductionConfig, 'JWT_SECRET_KEY', 'j' * 40)
    monkeypatch.setattr(ProductionConfig, 'SQLALCHEMY_DATABASE_URI', 'postgresql+psycopg2://u:p@db/his')
    ProductionConfig.validate(ProductionConfig)  # real Paystack: accepted

    monkeypatch.setattr(ProductionConfig, 'PAYSTACK_API_BASE', 'http://localhost:5099')
    with pytest.raises(RuntimeError, match='PAYSTACK_API_BASE'):
        ProductionConfig.validate(ProductionConfig)
