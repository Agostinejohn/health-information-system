from tests import app, client, auth_headers
from app.db import db
from app.models.billing import Invoice, OrganizationSubscription
from app.services.billing_service import create_plan


def _plan(code, price, entitlements=None):
    plan, _ = create_plan({'code': code, 'name': code.title(), 'monthly_price': price,
                           'currency': 'USD', 'entitlements': entitlements or {}})
    return plan


def _cli(app, *args):
    result = app.test_cli_runner().invoke(args=list(args))
    assert result.exit_code == 0, result.output
    return result.output


def test_tenant_cannot_create_global_plans(client, auth_headers):
    response = client.post('/billing/plans', json={
        'code': 'free-enterprise', 'name': 'Injected', 'monthly_price': '0'
    }, headers=auth_headers)
    assert response.status_code == 405


def test_tenant_can_self_select_free_plan(client, auth_headers):
    _plan('community', '0.00', {'reports': True})
    changed = client.post('/billing/subscription/change-plan', json={'plan_code': 'community'}, headers=auth_headers)
    assert changed.status_code == 200
    assert changed.get_json()['plan']['code'] == 'community'

    entitlements = client.get('/billing/entitlements', headers=auth_headers)
    assert entitlements.status_code == 200
    assert entitlements.get_json()['reports'] is True


def test_tenant_cannot_self_select_paid_plan(client, auth_headers):
    _plan('professional', '49.00')
    response = client.post('/billing/subscription/change-plan', json={'plan_code': 'professional'}, headers=auth_headers)
    assert response.status_code == 402


def test_operator_assigns_paid_plan_via_cli(app, client, auth_headers):
    _cli(app, 'billing', 'create-plan', '--code', 'professional', '--name', 'Professional',
         '--price', '49.00', '--entitlements', '{"reports": true}')
    organization_id = auth_headers['X-Organization-ID']
    _cli(app, 'billing', 'assign-plan', organization_id, 'professional')

    subscription = client.get('/billing/subscription', headers=auth_headers)
    assert subscription.status_code == 200
    assert subscription.get_json()['plan']['code'] == 'professional'


def test_tenant_cannot_suspend_or_lift_suspension(app, client, auth_headers):
    _plan('starter', '0.00', {'reports': True})
    client.post('/billing/subscription/change-plan', json={'plan_code': 'starter'}, headers=auth_headers)

    suspend = client.post('/billing/subscription/lifecycle', json={'action': 'suspend'}, headers=auth_headers)
    assert suspend.status_code == 400

    organization_id = auth_headers['X-Organization-ID']
    _cli(app, 'billing', 'set-status', organization_id, 'suspend', '--reason', 'Payment review')
    assert client.get('/billing/entitlements', headers=auth_headers).status_code == 402

    restore = client.post('/billing/subscription/lifecycle', json={'action': 'restore'}, headers=auth_headers)
    assert restore.status_code == 409
    change = client.post('/billing/subscription/change-plan', json={'plan_code': 'starter'}, headers=auth_headers)
    assert change.status_code == 403

    _cli(app, 'billing', 'set-status', organization_id, 'restore')
    assert client.get('/billing/entitlements', headers=auth_headers).status_code == 200


def test_tenant_can_cancel_and_restore_own_cancellation(client, auth_headers):
    _plan('starter', '0.00')
    client.post('/billing/subscription/change-plan', json={'plan_code': 'starter'}, headers=auth_headers)

    cancelled = client.post('/billing/subscription/lifecycle', json={'action': 'cancel', 'reason': 'Customer request'}, headers=auth_headers)
    assert cancelled.status_code == 200
    assert cancelled.get_json()['status'] == 'cancelled'

    restored = client.post('/billing/subscription/lifecycle', json={'action': 'restore'}, headers=auth_headers)
    assert restored.status_code == 200
    assert restored.get_json()['status'] == 'active'


def test_tenant_cannot_mark_invoice_paid(app, client, auth_headers):
    organization_id = auth_headers['X-Organization-ID']
    _plan('invoice-test', '10.00')
    _cli(app, 'billing', 'assign-plan', organization_id, 'invoice-test')
    subscription = OrganizationSubscription.query.filter_by(organization_id=organization_id).first()
    invoice = Invoice(organization_id=organization_id, subscription_id=subscription.id,
                      status='open', amount=10, currency='USD')
    db.session.add(invoice)
    db.session.commit()

    response = client.post(f'/billing/invoices/{invoice.id}/status', json={'status': 'paid'}, headers=auth_headers)
    assert response.status_code in (404, 405)

    _cli(app, 'billing', 'set-invoice-status', invoice.id, 'paid', '--provider-invoice-id', 'manual-1')
    listed = client.get('/billing/invoices', headers=auth_headers)
    assert listed.status_code == 200
    assert next(item for item in listed.get_json() if item['id'] == invoice.id)['status'] == 'paid'
