from tests import app, client, auth_headers


def test_preview_and_commit_client_import(client, auth_headers):
    preview = client.post('/integrations/imports/clients/preview', json={'rows': [
        {'name': 'Imported One', 'age': 31, 'email': 'one@example.com'},
        {'name': '', 'age': 200}
    ]}, headers=auth_headers)
    assert preview.status_code == 200
    assert preview.get_json()['total'] == 2
    assert preview.get_json()['invalid'] == 1

    committed = client.post('/integrations/imports/clients/commit', json={'rows': [
        {'name': 'Imported Two', 'age': 40}
    ]}, headers={**auth_headers, 'Idempotency-Key': 'import-test-one'})
    assert committed.status_code == 201

    replay = client.post('/integrations/imports/clients/commit', json={'rows': [
        {'name': 'Imported Two', 'age': 40}
    ]}, headers={**auth_headers, 'Idempotency-Key': 'import-test-one'})
    assert replay.status_code == 201
    assert replay.get_json()['created'] == 1


def test_create_and_revoke_api_credential(client, auth_headers):
    created = client.post('/integrations/credentials', json={'name': 'Production API'}, headers=auth_headers)
    assert created.status_code == 201
    assert created.get_json()['api_key'].startswith('his_')

    credential_id = created.get_json()['id']
    revoked = client.post(f'/integrations/credentials/{credential_id}/revoke', headers=auth_headers)
    assert revoked.status_code == 200
    assert revoked.get_json()['status'] == 'revoked'


def test_create_webhook_and_delivery(client, auth_headers):
    webhook = client.post('/integrations/webhooks', json={
        'name': 'Operations receiver',
        'url': 'https://example.com/health-events'
    }, headers=auth_headers)
    assert webhook.status_code == 201
    assert webhook.get_json()['signing_secret']

    endpoint_id = webhook.get_json()['id']
    delivery = client.post(f'/integrations/webhooks/{endpoint_id}/deliveries', json={
        'event_type': 'client.created',
        'payload': {'client_id': 'test-client-id'}
    }, headers=auth_headers)
    assert delivery.status_code == 201
    assert delivery.get_json()['status'] == 'pending'


def test_rejected_import_is_not_committed(client, auth_headers):
    response = client.post('/integrations/imports/clients/commit', json={'rows': [
        {'name': '', 'age': 'invalid'}
    ]}, headers={**auth_headers, 'Idempotency-Key': 'rejected-import-test'})
    assert response.status_code == 409


def test_import_commit_requires_idempotency_key(client, auth_headers):
    response = client.post('/integrations/imports/clients/commit', json={'rows': [
        {'name': 'No Idempotency Key', 'age': 30}
    ]}, headers=auth_headers)
    assert response.status_code == 400


def test_idempotency_key_rejects_different_payload(client, auth_headers):
    headers = {**auth_headers, 'Idempotency-Key': 'payload-bound-key'}
    first = client.post('/integrations/imports/clients/commit', json={'rows': [
        {'name': 'Payload A', 'age': 30}
    ]}, headers=headers)
    assert first.status_code == 201

    different = client.post('/integrations/imports/clients/commit', json={'rows': [
        {'name': 'Payload B', 'age': 31}
    ]}, headers=headers)
    assert different.status_code == 409


import hashlib
import hmac
import urllib.error
import pytest
from app.db import db
from app.models.integration import WebhookDelivery, WebhookEndpoint
from app.services import integration_service


def _api_key(client, auth_headers):
    return client.post('/integrations/credentials', json={'name': 'Partner EMR'}, headers=auth_headers).get_json()


def test_api_key_can_import_clients_without_user_token(client, auth_headers):
    key = _api_key(client, auth_headers)['api_key']
    response = client.post('/integrations/imports/clients/commit', json={'rows': [
        {'name': 'Via API Key', 'age': 22}
    ]}, headers={'X-API-Key': key, 'Idempotency-Key': 'api-key-import'})
    assert response.status_code == 201

    found = client.get('/clients?name=Via API Key', headers=auth_headers)
    assert len(found.get_json()) == 1


def test_revoked_or_unknown_api_key_is_rejected(client, auth_headers):
    created = _api_key(client, auth_headers)
    client.post(f"/integrations/credentials/{created['id']}/revoke", headers=auth_headers)
    for key in (created['api_key'], 'his_not-a-real-key'):
        response = client.post('/integrations/imports/clients/preview', json={'rows': [{'name': 'X', 'age': 1}]},
                               headers={'X-API-Key': key})
        assert response.status_code == 401


def test_api_key_cannot_target_another_organization(client, auth_headers):
    key = _api_key(client, auth_headers)['api_key']
    response = client.post('/integrations/imports/clients/preview', json={'rows': [{'name': 'X', 'age': 1}]},
                           headers={'X-API-Key': key, 'X-Organization-ID': 'some-other-organization'})
    assert response.status_code == 400


def test_api_key_cannot_manage_credentials(client, auth_headers):
    key = _api_key(client, auth_headers)['api_key']
    response = client.post('/integrations/credentials', json={'name': 'Escalation'}, headers={'X-API-Key': key})
    assert response.status_code == 401


@pytest.fixture
def public_dns(monkeypatch):
    monkeypatch.setattr(integration_service, '_resolve', lambda host, port: ['93.184.216.34'])


@pytest.fixture
def receiver(monkeypatch):
    calls = []
    responses = []

    def fake_post(url, body, headers, timeout):
        calls.append({'url': url, 'body': body, 'headers': headers})
        outcome = responses.pop(0) if responses else 200
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    monkeypatch.setattr(integration_service, '_post', fake_post)
    return calls, responses


def _webhook_with_delivery(client, auth_headers, url='https://receiver.example.com/hooks'):
    webhook = client.post('/integrations/webhooks', json={'name': 'Receiver', 'url': url}, headers=auth_headers).get_json()
    delivery = client.post(f"/integrations/webhooks/{webhook['id']}/deliveries", json={
        'event_type': 'client.created', 'payload': {'client_id': 'c-1'}
    }, headers=auth_headers).get_json()
    return webhook, delivery


def test_webhook_is_delivered_with_verifiable_signature(client, auth_headers, public_dns, receiver):
    calls, _ = receiver
    webhook, delivery = _webhook_with_delivery(client, auth_headers)

    summary = integration_service.deliver_pending_webhooks()
    assert summary['delivered'] == 1

    sent = calls[0]
    timestamp = sent['headers']['X-HIS-Timestamp']
    expected = 'sha256=' + hmac.new(webhook['signing_secret'].encode(), timestamp.encode() + b'.' + sent['body'],
                                    hashlib.sha256).hexdigest()
    assert hmac.compare_digest(sent['headers']['X-HIS-Signature'], expected)
    assert sent['headers']['X-HIS-Delivery'] == delivery['id']

    stored = db.session.get(WebhookDelivery, delivery['id'])
    assert stored.status == 'delivered' and stored.response_status == 200


def test_failed_webhook_is_retried_then_marked_failed(client, auth_headers, public_dns, receiver):
    calls, responses = receiver
    _, delivery = _webhook_with_delivery(client, auth_headers)
    responses.extend([500, urllib.error.URLError('timed out')] + [503] * 10)

    for _ in range(integration_service.MAX_WEBHOOK_ATTEMPTS):
        integration_service.deliver_pending_webhooks()
        stored = db.session.get(WebhookDelivery, delivery['id'])
        if stored.status == 'pending':
            assert stored.next_attempt_at is not None
            stored.next_attempt_at = None  # make it due now instead of waiting for backoff
            db.session.commit()

    stored = db.session.get(WebhookDelivery, delivery['id'])
    assert stored.status == 'failed'
    assert stored.attempt_count == integration_service.MAX_WEBHOOK_ATTEMPTS
    assert len(calls) == integration_service.MAX_WEBHOOK_ATTEMPTS


def test_webhook_to_private_address_is_blocked(client, auth_headers, receiver, monkeypatch):
    calls, _ = receiver
    monkeypatch.setattr(integration_service, '_resolve', lambda host, port: ['169.254.169.254'])
    _, delivery = _webhook_with_delivery(client, auth_headers, url='https://metadata.example.com/')

    integration_service.deliver_pending_webhooks()
    stored = db.session.get(WebhookDelivery, delivery['id'])
    assert stored.status == 'failed'
    assert 'non-public' in stored.error
    assert calls == []


def test_webhook_creation_rejects_internal_urls(client, auth_headers):
    for url in ('https://127.0.0.1/hook', 'https://10.0.0.5/hook', 'http://localhost:8080/hook'):
        response = client.post('/integrations/webhooks', json={'name': 'Bad', 'url': url}, headers=auth_headers)
        assert response.status_code == 400, url


def test_legacy_endpoint_must_rotate_secret_before_delivery(client, auth_headers, public_dns, receiver):
    calls, _ = receiver
    webhook, delivery = _webhook_with_delivery(client, auth_headers)
    endpoint = db.session.get(WebhookEndpoint, webhook['id'])
    endpoint.secret_nonce = None  # simulate an endpoint created before signed delivery
    db.session.commit()

    integration_service.deliver_pending_webhooks()
    assert db.session.get(WebhookDelivery, delivery['id']).status == 'failed'
    assert calls == []

    rotated = client.post(f"/integrations/webhooks/{webhook['id']}/rotate-secret", headers=auth_headers)
    assert rotated.status_code == 200
    assert rotated.get_json()['signing_secret'] != webhook['signing_secret']

    client.post(f"/integrations/webhooks/{webhook['id']}/deliveries", json={'event_type': 'test'}, headers=auth_headers)
    assert integration_service.deliver_pending_webhooks()['delivered'] == 1
