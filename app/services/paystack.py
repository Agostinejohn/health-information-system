"""Minimal Paystack API client (https://paystack.com/docs/api/).

Amounts are sent in the currency's subunit (KES 1.00 == 100). All calls go
through ``_request`` so tests can replace it.
"""
import hashlib
import hmac
import json
import urllib.error
import urllib.request
from decimal import Decimal, ROUND_HALF_UP
from flask import current_app

PAYSTACK_API_BASE = 'https://api.paystack.co'
PAYSTACK_TIMEOUT_SECONDS = 15


class PaystackError(Exception):
    pass


class PaystackNotConfigured(PaystackError):
    pass


def is_configured():
    return bool(current_app.config.get('PAYSTACK_SECRET_KEY'))


def to_subunits(amount):
    return int((Decimal(str(amount)) * 100).quantize(Decimal('1'), rounding=ROUND_HALF_UP))


def _request(method, path, payload=None):
    secret_key = current_app.config.get('PAYSTACK_SECRET_KEY')
    if not secret_key:
        raise PaystackNotConfigured('Paystack is not configured')
    data = json.dumps(payload).encode('utf-8') if payload is not None else None
    base_url = current_app.config.get('PAYSTACK_API_BASE') or PAYSTACK_API_BASE
    request = urllib.request.Request(
        base_url.rstrip('/') + path, data=data, method=method,
        headers={'Authorization': f'Bearer {secret_key}', 'Content-Type': 'application/json'},
    )
    try:
        with urllib.request.urlopen(request, timeout=PAYSTACK_TIMEOUT_SECONDS) as response:
            body = json.loads(response.read().decode('utf-8'))
    except urllib.error.HTTPError as error:
        try:
            message = json.loads(error.read().decode('utf-8')).get('message')
        except (ValueError, AttributeError):
            message = None
        raise PaystackError(message or f'Paystack returned HTTP {error.code}') from error
    except (urllib.error.URLError, OSError, ValueError) as error:
        raise PaystackError(f'Could not reach Paystack: {error}') from error
    if not body.get('status'):
        raise PaystackError(body.get('message') or 'Paystack request failed')
    return body.get('data') or {}


def initialize_transaction(email, amount, currency, reference, channels, metadata, plan_code=None):
    payload = {
        'email': email,
        'amount': amount,
        'currency': currency,
        'reference': reference,
        'channels': channels,
        'metadata': metadata,
    }
    if plan_code:
        payload['plan'] = plan_code
    callback_url = current_app.config.get('PAYSTACK_CALLBACK_URL')
    if callback_url:
        payload['callback_url'] = callback_url
    return _request('POST', '/transaction/initialize', payload)


def create_plan(name, amount, currency, interval='monthly'):
    return _request('POST', '/plan', {'name': name, 'amount': amount, 'currency': currency, 'interval': interval})


def disable_subscription(code, token):
    return _request('POST', '/subscription/disable', {'code': code, 'token': token})


def enable_subscription(code, token):
    return _request('POST', '/subscription/enable', {'code': code, 'token': token})


def valid_webhook_signature(raw_body, signature):
    """Paystack signs the raw request body with HMAC-SHA512 using the secret key."""
    secret_key = current_app.config.get('PAYSTACK_SECRET_KEY')
    if not secret_key or not signature:
        return False
    expected = hmac.new(secret_key.encode('utf-8'), raw_body, hashlib.sha512).hexdigest()
    return hmac.compare_digest(expected, signature)
