import hashlib
import hmac
import ipaddress
import json
import secrets
import socket
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit
from flask import current_app
from sqlalchemy import or_
from app.db import db
from app.models.client import Client
from app.models.integration import IntegrationCredential, IdempotencyRecord, WebhookEndpoint, WebhookDelivery


def preview_client_import(organization_id, rows):
    preview = []
    errors = []
    for index, row in enumerate(rows, start=1):
        name = str(row.get('name', '')).strip()
        try:
            age = int(row.get('age'))
        except (TypeError, ValueError):
            age = None
        item_errors = []
        if not name:
            item_errors.append('name is required')
        if age is None or age < 0 or age > 150:
            item_errors.append('age must be between 0 and 150')
        duplicate = name and Client.query.filter_by(organization_id=organization_id, status='active').filter(db.func.lower(Client.name) == name.lower()).first()
        if duplicate:
            item_errors.append('possible duplicate')
        preview.append({'row': index, 'name': name, 'age': age, 'valid': not item_errors})
        if item_errors:
            errors.append({'row': index, 'errors': item_errors})
    return {'total': len(rows), 'valid': len(rows) - len(errors), 'invalid': len(errors), 'rows': preview, 'errors': errors}


def commit_client_import(organization_id, rows):
    preview = preview_client_import(organization_id, rows)
    created = []
    if preview['invalid']:
        return None, 'Import contains invalid or duplicate rows'
    for row in rows:
        client = Client(name=str(row['name']).strip(), age=int(row['age']), organization_id=organization_id,
                        external_reference=row.get('external_reference') or None,
                        email=row.get('email') or None, phone=row.get('phone') or None,
                        address=row.get('address') or None)
        db.session.add(client)
        db.session.flush()
        created.append(client.id)
    db.session.commit()
    return {'created': len(created), 'client_ids': created}, None


def create_api_credential(organization_id, actor_id, name):
    raw_key = 'his_' + secrets.token_urlsafe(32)
    prefix = raw_key[:12]
    credential = IntegrationCredential(organization_id=organization_id, created_by=actor_id, name=name,
                                       key_prefix=prefix, key_hash=hashlib.sha256(raw_key.encode()).hexdigest())
    db.session.add(credential)
    db.session.commit()
    return credential, raw_key


def revoke_api_credential(credential):
    credential.status = 'revoked'
    credential.revoked_at = datetime.now(timezone.utc).replace(tzinfo=None)
    db.session.commit()


def _derive_webhook_secret(nonce):
    """Signing secret = HMAC(SECRET_KEY, nonce). Rotating SECRET_KEY rotates every webhook secret."""
    key = current_app.config['SECRET_KEY'].encode('utf-8')
    digest = hmac.new(key, b'webhook-signing-secret:' + nonce.encode('utf-8'), hashlib.sha256).hexdigest()
    return 'whsec_' + digest


def _issue_webhook_secret(webhook):
    nonce = secrets.token_urlsafe(32)
    raw_secret = _derive_webhook_secret(nonce)
    webhook.secret_nonce = nonce
    webhook.secret_hash = hashlib.sha256(raw_secret.encode()).hexdigest()
    return raw_secret


def create_webhook(organization_id, name, url):
    webhook = WebhookEndpoint(organization_id=organization_id, name=name, url=url)
    raw_secret = _issue_webhook_secret(webhook)
    db.session.add(webhook)
    db.session.commit()
    return webhook, raw_secret


def rotate_webhook_secret(webhook):
    raw_secret = _issue_webhook_secret(webhook)
    db.session.commit()
    return raw_secret


def sign_webhook_payload(secret, timestamp, body):
    """Receivers verify: HMAC-SHA256(secret, f"{timestamp}.{raw_body}") == X-HIS-Signature."""
    message = timestamp.encode('utf-8') + b'.' + body
    return 'sha256=' + hmac.new(secret.encode('utf-8'), message, hashlib.sha256).hexdigest()


class UnsafeWebhookURL(ValueError):
    pass


def _is_public_ip(value):
    address = ipaddress.ip_address(value)
    if address.version == 6 and address.ipv4_mapped:
        address = address.ipv4_mapped
    return address.is_global


def validate_webhook_url(url):
    """Cheap checks at registration time (no DNS lookup)."""
    parts = urlsplit(url)
    if current_app.config.get('WEBHOOK_REQUIRE_HTTPS') and parts.scheme != 'https':
        raise UnsafeWebhookURL('Webhook URLs must use https')
    host = (parts.hostname or '').lower()
    if not host or host == 'localhost' or host.endswith('.localhost') or host.endswith('.internal'):
        raise UnsafeWebhookURL('Webhook URL must be a public host')
    try:
        if not _is_public_ip(host):
            raise UnsafeWebhookURL('Webhook URL must be a public host')
    except ValueError as error:
        if isinstance(error, UnsafeWebhookURL):
            raise
        # Not an IP literal; resolved and checked at delivery time.


def _resolve(host, port):
    return [info[4][0] for info in socket.getaddrinfo(host, port, proto=socket.IPPROTO_TCP)]


def _check_destination(url):
    """Block delivery to private, loopback, link-local (cloud metadata) and other non-public addresses."""
    validate_webhook_url(url)
    parts = urlsplit(url)
    port = parts.port or (443 if parts.scheme == 'https' else 80)
    try:
        addresses = _resolve(parts.hostname, port)
    except socket.gaierror as error:
        raise UnsafeWebhookURL(f'Could not resolve webhook host: {error}') from error
    if not addresses or not all(_is_public_ip(address) for address in addresses):
        raise UnsafeWebhookURL('Webhook host resolves to a non-public address')


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None  # urllib then raises HTTPError for the 3xx response


_opener = urllib.request.build_opener(_NoRedirect)


def _post(url, body, headers, timeout):
    request = urllib.request.Request(url, data=body, headers=headers, method='POST')
    with _opener.open(request, timeout=timeout) as response:
        return response.status


MAX_WEBHOOK_ATTEMPTS = 5
WEBHOOK_TIMEOUT_SECONDS = 10
WEBHOOK_CLAIM_LEASE = timedelta(minutes=5)


def _utc_now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _fail(delivery, error, now, permanent=False):
    delivery.error = error[:2000]
    if permanent or delivery.attempt_count >= MAX_WEBHOOK_ATTEMPTS:
        delivery.status = 'failed'
        delivery.next_attempt_at = None
    else:
        delivery.status = 'pending'
        delivery.next_attempt_at = now + timedelta(minutes=2 ** delivery.attempt_count)


def _attempt_delivery(delivery, now):
    endpoint = db.session.get(WebhookEndpoint, delivery.endpoint_id)
    delivery.attempt_count += 1
    if not endpoint or endpoint.status != 'active':
        return _fail(delivery, 'Webhook endpoint is not active', now, permanent=True)
    if not endpoint.secret_nonce:
        return _fail(delivery, 'Endpoint predates signed delivery; rotate its signing secret', now, permanent=True)
    try:
        _check_destination(endpoint.url)
    except UnsafeWebhookURL as error:
        return _fail(delivery, str(error), now, permanent=True)

    body = json.dumps({
        'id': delivery.id,
        'event_type': delivery.event_type,
        'organization_id': delivery.organization_id,
        'created_at': delivery.created_at.isoformat() if delivery.created_at else None,
        'data': delivery.payload,
    }, separators=(',', ':'), sort_keys=True).encode('utf-8')
    timestamp = str(int(time.time()))
    headers = {
        'Content-Type': 'application/json',
        'User-Agent': 'HealthInformationSystem-Webhooks/1.0',
        'X-HIS-Event': delivery.event_type,
        'X-HIS-Delivery': delivery.id,
        'X-HIS-Timestamp': timestamp,
        'X-HIS-Signature': sign_webhook_payload(_derive_webhook_secret(endpoint.secret_nonce), timestamp, body),
    }
    try:
        status = _post(endpoint.url, body, headers, WEBHOOK_TIMEOUT_SECONDS)
    except urllib.error.HTTPError as error:
        status = error.code
    except (urllib.error.URLError, OSError) as error:
        delivery.response_status = None
        return _fail(delivery, f'Request failed: {getattr(error, "reason", error)}', now)

    delivery.response_status = status
    if 200 <= status < 300:
        delivery.status = 'delivered'
        delivery.delivered_at = _utc_now()
        delivery.next_attempt_at = None
        delivery.error = None
    else:
        _fail(delivery, f'Receiver responded with HTTP {status}', now)


def deliver_pending_webhooks(limit=50):
    """Send due deliveries. Safe to run from several workers at once.

    Rows are claimed first (lease via next_attempt_at, row-locked with
    SKIP LOCKED on PostgreSQL); a worker that dies mid-batch leaves its
    claims to be retried when the lease expires.
    """
    now = _utc_now()
    query = WebhookDelivery.query.filter(
        WebhookDelivery.status == 'pending',
        or_(WebhookDelivery.next_attempt_at.is_(None), WebhookDelivery.next_attempt_at <= now),
    ).order_by(WebhookDelivery.created_at).limit(limit)
    if db.engine.dialect.name == 'postgresql':
        query = query.with_for_update(skip_locked=True)
    claimed = query.all()
    for delivery in claimed:
        delivery.next_attempt_at = now + WEBHOOK_CLAIM_LEASE
    db.session.commit()

    summary = {'claimed': len(claimed), 'delivered': 0, 'retrying': 0, 'failed': 0}
    for delivery in claimed:
        _attempt_delivery(delivery, _utc_now())
        db.session.commit()
        summary[{'delivered': 'delivered', 'failed': 'failed'}.get(delivery.status, 'retrying')] += 1
    return summary


def enqueue_webhook(organization_id, endpoint_id, event_type, payload):
    endpoint = WebhookEndpoint.query.filter_by(id=endpoint_id, organization_id=organization_id, status='active').first()
    if not endpoint:
        return None
    delivery = WebhookDelivery(endpoint_id=endpoint.id, organization_id=organization_id,
                               event_type=event_type, payload=payload, status='pending')
    db.session.add(delivery)
    db.session.commit()
    return delivery


def get_idempotent_response(organization_id, idempotency_key, request_path, request_hash):
    if not idempotency_key:
        return None
    record = IdempotencyRecord.query.filter_by(organization_id=organization_id,
                                               idempotency_key=idempotency_key,
                                               request_path=request_path).first()
    if record and record.request_hash != request_hash:
        raise ValueError('Idempotency key was already used with a different request')
    return record


def save_idempotent_response(organization_id, idempotency_key, request_path, request_hash, status, body):
    if not idempotency_key:
        return
    record = IdempotencyRecord(organization_id=organization_id, idempotency_key=idempotency_key,
                               request_path=request_path, request_hash=request_hash,
                               response_status=status, response_body=body)
    db.session.add(record)
    db.session.commit()
