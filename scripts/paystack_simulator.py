"""Local stand-in for the Paystack API, for development and demos only.

Lets you run the whole billing flow without a Paystack account:
the API calls this simulator instead of api.paystack.co, you "pay" on a
local page, and the simulator sends correctly signed webhooks back to the
API exactly as Paystack would.

    # terminal 1: the simulator
    PAYSTACK_SECRET_KEY=sk_test_local python scripts/paystack_simulator.py

    # terminal 2: the API, pointed at the simulator
    PAYSTACK_SECRET_KEY=sk_test_local PAYSTACK_API_BASE=http://localhost:5099 python run.py

It confirms the application's side (checkout, signature checks, invoices,
plan activation, renewals, cancellation). It cannot confirm Paystack's real
behaviour; test with a Paystack test-mode account before going live.
"""
import hashlib
import hmac
import html
import json
import os
import secrets
import sys
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

SECRET = os.environ.get('PAYSTACK_SECRET_KEY', '')
WEBHOOK_URL = os.environ.get('APP_WEBHOOK_URL', 'http://localhost:5000/billing/paystack/webhook')
PORT = int(os.environ.get('SIMULATOR_PORT', '5099'))

transactions = {}  # reference -> initialize payload


def send_webhook(event):
    body = json.dumps(event).encode('utf-8')
    signature = hmac.new(SECRET.encode('utf-8'), body, hashlib.sha512).hexdigest()
    request = urllib.request.Request(WEBHOOK_URL, data=body, method='POST', headers={
        'Content-Type': 'application/json', 'X-Paystack-Signature': signature})
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            return response.status, response.read().decode('utf-8', 'replace')
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode('utf-8', 'replace')
    except urllib.error.URLError as error:
        return None, f'Could not reach the API at {WEBHOOK_URL}: {error.reason}'


def customer_code(email):
    return 'CUS_sim_' + hashlib.sha1(email.lower().encode()).hexdigest()[:10]


def charge_event(reference, txn, amount):
    channel = 'mobile_money' if txn.get('channels') == ['mobile_money'] else 'card'
    return {'event': 'charge.success', 'data': {
        'reference': reference, 'status': 'success', 'amount': amount, 'currency': txn['currency'],
        'channel': channel, 'customer': {'customer_code': customer_code(txn['email']), 'email': txn['email']},
        'plan': {'plan_code': txn['plan']} if txn.get('plan') else {},
    }}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        sys.stderr.write('simulator: ' + fmt % args + '\n')

    def _send(self, status, content_type, body):
        data = body.encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _json(self, status, payload):
        self._send(status, 'application/json', json.dumps(payload))

    def _page(self, title, inner):
        self._send(200, 'text/html; charset=utf-8',
                   f'<!doctype html><title>{html.escape(title)}</title>'
                   '<body style="font-family:sans-serif;max-width:40rem;margin:2rem auto">'
                   f'<h1>{html.escape(title)}</h1>{inner}</body>')

    # Paystack API endpoints the application calls --------------------------
    def do_POST(self):
        path = urlsplit(self.path).path
        raw = self.rfile.read(int(self.headers.get('Content-Length') or 0))
        if path.startswith('/pay/'):
            outcome = parse_qs(raw.decode('utf-8')).get('outcome', ['success'])[0]
            return self._pay(path[len('/pay/'):], outcome)

        if self.headers.get('Authorization') != f'Bearer {SECRET}':
            return self._json(401, {'status': False, 'message': 'Invalid key'})
        payload = json.loads(raw or b'{}')
        if path == '/plan':
            return self._json(200, {'status': True, 'data': {**payload, 'plan_code': 'PLN_sim_' + secrets.token_hex(4)}})
        if path == '/transaction/initialize':
            reference = payload['reference']
            transactions[reference] = payload
            return self._json(200, {'status': True, 'data': {
                'authorization_url': f'http://localhost:{PORT}/pay/{reference}',
                'access_code': 'sim_' + reference[:8], 'reference': reference}})
        if path in ('/subscription/disable', '/subscription/enable'):
            return self._json(200, {'status': True, 'message': 'Subscription updated', 'data': {}})
        return self._json(404, {'status': False, 'message': f'Simulator does not implement {path}'})

    # Hosted payment page ----------------------------------------------------
    def do_GET(self):
        path = urlsplit(self.path).path
        if not path.startswith('/pay/'):
            return self._page('Paystack simulator', '<p>Running. Payment pages appear at /pay/&lt;reference&gt;.</p>')
        reference = path[len('/pay/'):]
        txn = transactions.get(reference)
        if not txn:
            return self._page('Unknown payment', '<p>No checkout with this reference (was the simulator restarted?).</p>')
        method = 'M-Pesa' if txn.get('channels') == ['mobile_money'] else 'Card'
        renew = ('<button name="outcome" value="renew">Simulate next period\'s automatic card renewal</button>'
                 if txn.get('plan') else '')
        self._page('Simulated Paystack checkout', f'''
            <p><b>{html.escape(method)}</b> payment of <b>{txn["amount"] / 100:.2f} {html.escape(txn["currency"])}</b>
            for {html.escape(txn["email"])}</p>
            <p>Reference: <code>{html.escape(reference)}</code></p>
            <form method="post"><p>
              <button name="outcome" value="success">Pay successfully</button>
              <button name="outcome" value="underpay">Pay the wrong amount</button>
              {renew}
            </p></form>
            <p style="color:#666">Nothing is charged. This page sends signed webhooks to {html.escape(WEBHOOK_URL)}.</p>''')

    def _pay(self, reference, outcome):
        txn = transactions.get(reference)
        if not txn:
            return self._page('Unknown payment', '<p>No checkout with this reference.</p>')
        results = []
        if outcome == 'renew':
            renewal_ref = 'sim_renewal_' + secrets.token_hex(6)
            results.append(('charge.success (renewal)', send_webhook(charge_event(renewal_ref, txn, txn['amount']))))
        else:
            amount = 100 if outcome == 'underpay' else txn['amount']
            results.append(('charge.success', send_webhook(charge_event(reference, txn, amount))))
            if txn.get('plan') and outcome == 'success':
                token = secrets.token_hex(6)
                results.append(('subscription.create', send_webhook({'event': 'subscription.create', 'data': {
                    'subscription_code': 'SUB_sim_' + token, 'email_token': 'tok_sim_' + token,
                    'customer': {'customer_code': customer_code(txn['email'])},
                    'plan': {'plan_code': txn['plan']}}})))
        rows = ''.join(f'<li><code>{html.escape(name)}</code> &rarr; HTTP {status}: <code>{html.escape(body[:300])}</code></li>'
                       for name, (status, body) in results)
        self._page('Webhooks sent', f'<ul>{rows}</ul><p><a href="/pay/{html.escape(reference)}">Back</a></p>')


def main():
    if not SECRET:
        sys.exit('Set PAYSTACK_SECRET_KEY to the same test value the API uses (e.g. sk_test_local).')
    if SECRET.startswith('sk_live'):
        sys.exit('Refusing to run with a live Paystack key.')
    server = ThreadingHTTPServer(('127.0.0.1', PORT), Handler)
    print(f'Paystack simulator on http://localhost:{PORT} -> webhooks to {WEBHOOK_URL}')
    server.serve_forever()


if __name__ == '__main__':
    main()
