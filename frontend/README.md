# LearnLoop frontend

React app for the student journey. It only ever talks to Spring Boot, never to the Python service.

This first slice covers onboarding (profile, exam date, syllabus upload) and the topic review screen.

## Run it

Needs Node 22.22+ (`.nvmrc` pins 24 LTS).

```bash
cd frontend
cp .env.example .env.local   # VITE_USE_FIXTURES=true works with no backend
npm ci
npm run dev                  # http://localhost:5173
```

| Command | What it does |
|---|---|
| `npm run dev` | Dev server with hot reload |
| `npm run build` | Production build into `dist/` |
| `npm test` | Unit and flow tests (Vitest) |
| `npm run lint` | Lint (oxlint) |

## Talking to the backend

| Variable | Meaning |
|---|---|
| `VITE_USE_FIXTURES` | `true` serves answers from `src/fixtures`, so the UI works before the Spring mocks exist. A "Sample data" badge is shown. |
| `VITE_API_URL` | Leave empty in development: calls go to `/api` and Vite proxies them to `SPRING_URL`, so no CORS is needed locally. Set it to the Spring URL for a deployed build. |
| `SPRING_URL` | Proxy target for `/api` (default `http://localhost:8080`). |

Responses with the `X-Mock-Data: true` header also show the "Sample data" badge.

In sample-data mode, upload a PDF whose name contains `no-text`, `not-syllabus` or `offline` to see those error states.

## Where things are

```
src/
  api/client.js        fetch wrapper: shared error body -> ApiError, timeouts, X-Mock-Data
  api/learnloop.js     the backend calls and their request/response shapes
  api/fixtures.js      sample-data mode
  fixtures/            sample JSON
  lib/                 validation, prerequisite loop check, dates, error messages
  state/session.jsx    onboarding state (kept in sessionStorage)
  components/          layout, alerts, form field, loading panel
  pages/               Onboarding, TopicReview
```

The public request/response shapes are not in `docs/contracts` yet. Until they are, the assumed shapes live only in `src/api/learnloop.js` and `src/fixtures/`, so aligning with the contract is a small change.
