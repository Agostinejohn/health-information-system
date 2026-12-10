# Health Information System

A modular, multi-tenant healthcare platform for clinics, community health programs, and service organizations. The repository contains a Flask REST API and a Next.js web application supporting authentication, organizations, client records, health programs, care workflows, service delivery, reporting, integrations, subscriptions, and team management.

**Production URL:** https://health-information-system-6qbudrf53q-ue.a.run.app

## Current Capabilities

- JWT authentication and role-based authorization
- Organization management, memberships, and invitations
- Client registration, search, profiles, records, and program enrollment
- Program lifecycle management
- Appointments, follow-ups, referrals, and care workflows
- Assessment templates, service delivery, and corrections
- Dashboard and program reporting with CSV exports
- Client import (preview and idempotent commit) using a user session or an integration API key
- Signed webhook delivery with retries
- Billing plans and subscriptions paid through Paystack (card subscriptions and M-Pesa)
- Liveness and database-readiness health checks

## Architecture

The repository is a monorepo containing a layered Flask backend and a Next.js frontend:

```text
health-information-system/
├── app/                # Flask routes, services, models, schemas
├── migrations/         # Flask-Migrate/Alembic migrations
├── tests/              # Backend API and business-rule tests
├── frontend/           # Next.js web application
└── run.py              # Flask application entry point
```

Backend layers:

- `app/routes/` — HTTP endpoints and request handling
- `app/services/` — business and workflow logic
- `app/models/` — SQLAlchemy persistence models
- `app/schemas/` — request validation and serialization
- `migrations/` — database migrations
- `tests/` — automated API and business-rule coverage

Frontend layers:

- `frontend/src/app/` — Next.js App Router pages
- `frontend/src/components/` — shared application components
- `frontend/src/lib/` — API and browser session helpers

## Technology Stack

- Python and Flask
- Flask-SQLAlchemy and Flask-Migrate
- Flask-JWT-Extended
- Marshmallow
- bcrypt
- pytest
- PostgreSQL in production; SQLite for local development
- Gunicorn on deployed environments
- Next.js 16 and React 19
- TypeScript and Tailwind CSS
- Lucide React icons

## Local Development

### Prerequisites

- Python 3.11 or 3.12
- Node.js 22
- npm
- Git

### Setup

```bash
git clone https://github.com/Agostinejohn/health-information-system.git
cd health-information-system

python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt

cp .env.example .env
flask --app run db upgrade
python run.py
```

The API starts on `http://localhost:5000`.

### Frontend setup

```bash
cd frontend
npm install
cp .env.example .env.local
npm run dev
```

The web application starts on `http://localhost:3000`. It proxies `/api` requests to the Flask backend running on `http://localhost:5000`.

### Example Environment Variables

```dotenv
FLASK_ENV=development
SECRET_KEY=replace-with-a-long-random-value
JWT_SECRET_KEY=replace-with-another-long-random-value
DATABASE_URL=sqlite:///health.db
```

Production environments must use secure secrets and a PostgreSQL database. Never commit real credentials.

## API Overview

All tenant endpoints require `Authorization: Bearer <access-token>` and an
`X-Organization-ID` header naming an organization you are an active member of.
On routes whose URL contains an organization ID, that ID is used and a
different `X-Organization-ID` is rejected with `400`. The machine-readable
spec is served at `/openapi.json` and Swagger UI at `/docs`.

Roles in the tables are organization membership roles; "member" means any role.

### Health and Authentication

| Method | Endpoint | Access | Description |
|---|---|---|---|
| GET | `/`, `/health/live`, `/health/ready` | public | Landing, liveness, database readiness |
| POST | `/auth/register` | public | Register a user |
| POST | `/auth/login` | public | Authenticate and receive a JWT (1 hour) |

### Organizations

| Method | Endpoint | Access | Description |
|---|---|---|---|
| POST/GET | `/organizations` | signed in | Create an organization (you become owner) / list yours |
| GET | `/organizations/<organization_id>` | member | Organization details |
| POST | `/organizations/<organization_id>/invitations` | owner, admin | Invite a member; returns a one-time invite token |
| POST | `/organizations/invitations/accept` | signed in | Accept an invitation addressed to your email |

### Clients and Programs

| Method | Endpoint | Access | Description |
|---|---|---|---|
| POST | `/clients` | member | Register a client (409 on a possible duplicate) |
| GET | `/clients?name=` | member | Search clients by name |
| GET | `/clients/<client_id>` | member | Client profile with programs |
| POST | `/clients/<client_id>/consents` | owner, admin, manager, doctor | Record consent |
| POST | `/clients/<client_id>/documents` | member | Record document metadata (`storage_key`; no file upload) |
| GET | `/clients/<client_id>/timeline` | member | Client timeline |
| POST | `/clients/<client_id>/enroll` | member | Enroll a client in programs |
| PATCH | `/clients/<client_id>/enrollments/<program_id>` | owner, admin, manager | End or change an enrollment |
| POST/GET | `/programs` | owner, admin / member | Create or list programs |
| GET/PATCH | `/programs/<program_id>` | member / owner, admin | Program details and lifecycle updates |

### Care and Service Delivery

| Method | Endpoint | Access | Description |
|---|---|---|---|
| POST/GET | `/appointments` | owner, admin, manager, doctor / member | Create or list appointments |
| PATCH | `/appointments/<appointment_id>` | owner, admin, manager, doctor | Update appointment status |
| POST/GET | `/follow-ups` | owner, admin, manager, doctor / member | Create or list follow-ups |
| PATCH | `/follow-ups/<follow_up_id>` | owner, admin, manager, doctor | Update follow-up status |
| POST/GET | `/referrals` | owner, admin, manager, doctor / member | Create or list referrals |
| PATCH | `/referrals/<referral_id>` | owner, admin, manager, doctor | Update referral status and outcome |
| POST/GET | `/assessment-templates` | owner, admin, manager / member | Create or list assessment templates |
| POST/GET | `/service-deliveries` | owner, admin, manager, doctor / member | Record or list service deliveries |
| POST | `/service-deliveries/<delivery_id>/corrections` | owner, admin, manager, doctor | Correct a delivery (previous answers are kept) |

### Reporting

| Method | Endpoint | Access | Description |
|---|---|---|---|
| GET | `/reports/dashboard` | member | Dashboard metrics |
| GET | `/reports/programs` | member | Per-program summary |
| POST | `/reports/exports` | owner, admin, manager | Create a CSV export (`clients`, `enrollments`, `service-deliveries`) |
| GET | `/reports/exports/<export_id>/csv` | owner, admin, manager | Download an export |

### Integrations

| Method | Endpoint | Access | Description |
|---|---|---|---|
| POST | `/integrations/imports/clients/preview` | owner, admin, manager, or API key | Validate rows before import |
| POST | `/integrations/imports/clients/commit` | owner, admin, manager, or API key | Import rows; requires an `Idempotency-Key` header |
| POST/GET | `/integrations/credentials` | owner, admin | Create an API key (shown once) or list keys |
| POST | `/integrations/credentials/<credential_id>/revoke` | owner, admin | Revoke an API key |
| POST/GET | `/integrations/webhooks` | owner, admin | Register a webhook (signing secret shown once) or list them |
| POST | `/integrations/webhooks/<endpoint_id>/rotate-secret` | owner, admin | Issue a new signing secret |
| POST/GET | `/integrations/webhooks/<endpoint_id>/deliveries` | owner, admin | Queue a delivery or list delivery attempts |

**API keys.** Send the key as `X-API-Key: his_...` instead of a bearer token.
The organization is taken from the key; an `X-Organization-ID` header, if sent,
must match it. API keys are accepted only by the client import endpoints and
cannot manage keys or webhooks.

**Webhooks.** Queued deliveries are sent by `flask --app run webhooks deliver`,
which must run on a schedule (for example a Cloud Run job triggered every
minute by Cloud Scheduler). Each request is a JSON `POST` with headers
`X-HIS-Event`, `X-HIS-Delivery`, `X-HIS-Timestamp` and
`X-HIS-Signature: sha256=<hex>`, where the signature is
HMAC-SHA256 of `"<timestamp>.<raw body>"` using the endpoint's signing secret.
Receivers should verify the signature, reject old timestamps, and de-duplicate
on `X-HIS-Delivery`. Non-2xx responses and network errors are retried with
exponential backoff, up to 5 attempts. Deliveries to private, loopback or
link-local addresses are refused, redirects are not followed, and production
requires `https`. Signing secrets are derived from `SECRET_KEY`, so rotating
`SECRET_KEY` changes every webhook secret. Endpoints created before signed
delivery was added must call `rotate-secret` before they can receive events.
Only explicitly queued deliveries are sent today; domain events (such as
client registration) are not emitted automatically yet.

### Billing

| Method | Endpoint | Access | Description |
|---|---|---|---|
| GET | `/billing/plans` | member | List available plans |
| GET | `/billing/subscription` | member | Subscription, billing period, and whether it auto-renews |
| POST | `/billing/checkout` | owner, admin | Start a Paystack payment for a paid plan; returns `authorization_url` |
| POST | `/billing/paystack/webhook` | Paystack only (signature) | Payment and subscription events from Paystack |
| POST | `/billing/subscription/change-plan` | owner, admin | Switch to a **free** plan |
| POST | `/billing/subscription/lifecycle` | owner, admin | `cancel`, or `restore` a cancelled subscription |
| GET | `/billing/entitlements` | member | Plan entitlements (402 if cancelled, suspended, or unpaid past the grace period) |
| GET | `/billing/invoices` | owner, admin | List invoices |
| GET | `/billing/usage` | owner, admin, manager | Usage records |

**Payments (Paystack).** `POST /billing/checkout` with
`{"plan_code": "...", "channel": "card" | "mpesa"}` creates an open invoice and
returns a Paystack `authorization_url` to send the user to. The plan is applied
only when Paystack's signed webhook confirms a payment of the exact invoice
amount and currency; the redirect back to `PAYSTACK_CALLBACK_URL` grants nothing
by itself.

- `card` — Paystack charges the card and then renews it automatically every
  period. The plan needs a Paystack plan code (`--paystack` below). Cancelling
  through `lifecycle` also disables the Paystack subscription.
- `mpesa` — pays for one period (`BILLING_PERIOD_DAYS`, default 30). M-Pesa has
  no reusable authorization, so the organization checks out again before the
  period ends. Access continues for `BILLING_GRACE_DAYS` (default 3) after the
  period ends, then entitlements return 402 until the next payment.

Setup:

1. Set `PAYSTACK_SECRET_KEY` (from the Paystack dashboard; `sk_test_...` for
   testing), `PAYSTACK_CALLBACK_URL` (the frontend page users return to), and
   optionally `PAYSTACK_CURRENCIES` (default `KES`). Store the key in Secret Manager.
2. In the Paystack dashboard, set the webhook URL to
   `https://<api-host>/billing/paystack/webhook`. Events are verified with the
   `X-Paystack-Signature` HMAC-SHA512 header; Paystack retries any non-2xx response.
3. Create plans priced in a supported currency and link them to Paystack (commands below).

**Testing payments without a Paystack account.** `scripts/paystack_simulator.py`
stands in for the Paystack API on your machine: checkout links open a local
payment page, and its buttons send correctly signed webhooks to the API
(successful payment, wrong amount, or next period's automatic card renewal).
Nothing is charged. It verifies this application's billing flow, not Paystack
itself, so still test with a Paystack test-mode account before going live.

```bash
# Terminal 1: the simulator
PAYSTACK_SECRET_KEY=sk_test_local python scripts/paystack_simulator.py

# Terminal 2: the API, pointed at the simulator
export FLASK_ENV=development DATABASE_URL=sqlite:///simulator.db
export PAYSTACK_SECRET_KEY=sk_test_local PAYSTACK_API_BASE=http://localhost:5099
flask --app run db upgrade
flask --app run billing create-plan --code clinic --name Clinic --price 2500.00 --currency KES --entitlements '{"reports": true}' --paystack
python run.py
```

Then register, create an organization, call `POST /billing/checkout`, and open
the returned `authorization_url` in a browser. `PAYSTACK_API_BASE` must stay
unset in production; the production configuration refuses any other value.

Platform operators manage plans and exceptions from the command line, run
against the production database:

```bash
flask --app run billing create-plan --code clinic --name Clinic --price 2500.00 --currency KES --paystack
flask --app run billing sync-paystack-plan clinic                       # link an existing plan
flask --app run billing assign-plan <organization_id> clinic            # manual arrangement, no billing period
flask --app run billing set-status <organization_id> suspend --reason "Payment overdue"
flask --app run billing set-invoice-status <invoice_id> paid --provider-invoice-id <reference>
```

## Authentication Example

```bash
curl -X POST http://localhost:5000/auth/register \
  -H 'Content-Type: application/json' \
  -d '{"email":"admin@example.org","password":"a-secure-password","role":"admin"}'

curl -X POST http://localhost:5000/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"email":"admin@example.org","password":"a-secure-password"}'
```

Copy the returned `access_token` and send it with protected requests.

## Roles

Every user has one account and a role in each organization they belong to:

- `owner` — created the organization; full access
- `admin` — same as owner: members, programs, integrations, billing
- `manager` — ending enrollments, report exports, client imports, assessment templates, care work, service delivery
- `doctor` — consents, care work, and service delivery
- `staff` — viewing records, registering clients, recording documents, enrolling clients

The `role` accepted by `/auth/register` is legacy and does not grant permissions;
access is decided by organization membership roles.

## Tests

Backend:

```bash
pytest -q
```

Frontend:

```bash
cd frontend
npm run lint
npm run build
```

The backend suite currently contains 86 passing tests.

## Database Migrations

```bash
flask --app run db upgrade
flask --app run db downgrade
flask --app run db history
```

## Production Deployment

Iteration 10 deployment is hosted on Google Cloud Run:

- Production URL: https://health-information-system-6qbudrf53q-ue.a.run.app
- Platform: Google Cloud Run, `us-east1`
- Container registry: Google Artifact Registry
- Database: Cloud SQL PostgreSQL 16
- Secrets: Google Secret Manager
- Runtime: Gunicorn inside the Docker container

Deployment endpoints:

| Endpoint | Purpose |
|---|---|
| `/` | API landing response |
| `/health/live` | Container liveness check |
| `/health/ready` | Database readiness check |

The landing response only confirms that the API is running. The application features are available under routes documented above, including authentication, organizations, clients, programs, care workflows, service delivery, reporting, integrations, and billing.

Database migrations are applied through a Cloud Run migration job. Google Cloud Run is the current and verified production deployment.

See `Dockerfile`, `Procfile`, and `config.py` for container and runtime configuration.

## Deployment Status

- Production API: Google Cloud Run
- Production database: Cloud SQL PostgreSQL
- Production secrets: Secret Manager
- Container deployments: Artifact Registry and manual Cloud Build
- GitHub Actions backend CI: enabled
- GitHub Actions frontend lint/build CI: enabled
- Swagger UI: `/docs` and OpenAPI document: `/openapi.json` (served once the current `main` is deployed)
- Webhook delivery: requires a scheduled `flask --app run webhooks deliver` job

## Roadmap

- Production custom domain
- Monitoring dashboards and alert policies
- Cloud SQL backup and restore verification
- Automated GitHub Actions production deployment
- Frontend production deployment
- Playwright end-to-end testing
- Billing and subscription frontend pages

## Security

- Keep JWT and application secrets outside source control
- Use HTTPS for all production API traffic
- Rotate integration credentials and revoke unused credentials
- Apply database backups and least-privilege credentials before production rollout
- Review organization membership and role checks before exposing admin operations

## Repository

- GitHub: https://github.com/Agostinejohn/health-information-system
- Live API: https://health-information-system-6qbudrf53q-ue.a.run.app

## License

License information has not yet been added. Do not distribute the project publicly as open source until a license is selected.
