# CareConnect Frontend

The Next.js web application for the Health Information System API.

## Technology

- Next.js 16 App Router
- React 19
- TypeScript
- Tailwind CSS
- Lucide React

## Setup

Requirements:

- Node.js 22
- npm
- The Flask backend running on port 5000

```bash
npm install
cp .env.example .env.local
npm run dev
```

Open `http://localhost:3000`.

## API Proxy

The frontend sends browser requests to `/api/*`. `next.config.ts` rewrites those requests to the Flask backend configured by `BACKEND_API_URL`.

```dotenv
NEXT_PUBLIC_API_URL=/api
BACKEND_API_URL=http://localhost:5000
```

## Main Routes

| Route | Purpose |
|---|---|
| `/login` | Authenticate |
| `/register` | Create an account |
| `/organizations` | Create and select organizations |
| `/dashboard` | Operational overview |
| `/clients` | Search and register clients |
| `/clients/<id>` | Client profile and timeline |
| `/programs` | Manage health programs |
| `/care` | Appointments and follow-ups |
| `/service-delivery` | Record services and assessments |
| `/reports` | Metrics and CSV exports |
| `/team` | Organization invitations |

## Validation

```bash
npm run lint
npm run build
```
