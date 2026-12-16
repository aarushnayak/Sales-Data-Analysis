# SalesNex API

FastAPI backend for the React frontend. It uses Google OpenID Connect for authentication and reuses the existing PostgreSQL tenant service in `python/production_tenant_data.py`.

## Local run

1. Install root dependencies: `python -m pip install -r requirements.txt`.
2. Configure the variables in `.env.example` in your shell or hosting secret manager.
3. Register `http://localhost:8000/auth/callback` as an authorized Google OAuth redirect URI.
4. Start: `uvicorn backend.main:app --reload --port 8000`.
5. Start the frontend separately with `cd frontend && npm install && npm run dev`. Copy `frontend/.env.example` to `frontend/.env` and set `VITE_API_BASE_URL=http://localhost:8000` for the Vite process.

## Authentication and data boundaries

- Google OIDC is the identity provider; the API validates the OIDC callback through Authlib's discovery/JWKS flow.
- A signed, HttpOnly, SameSite=Lax session cookie stores only the internal user/workspace IDs and display metadata. The frontend never submits a user ID or business ID.
- Workspace provisioning keys identity by verified OIDC issuer + subject, then calls the existing tenant service.
- Sales reads/imports use the existing membership-checked functions. CSV uploads retain the existing 20 MiB and 100,000-row bounds.
- Configure exact production frontend origins in `FRONTEND_ORIGINS`; browser POST requests that change session state or import data must include a matching `Origin` header (missing and untrusted origins are rejected). Use HTTPS, a long random `SESSION_SECRET`, `COOKIE_SECURE=true`, and `COOKIE_SAMESITE=none` if frontend/API are on different sites.
- Never put OAuth secrets or database credentials in Git. Store them in the backend host's secret manager.

## Endpoints

- `GET /health` — health check
- `GET /auth/login` and `GET /auth/callback` — Google OIDC
- `POST /auth/logout` — clear session
- `GET /api/me` — current profile/workspace
- `GET /api/sales/summary` — tenant-scoped KPIs
- `GET /api/sales/records` — up to 500 tenant-scoped records
- `POST /api/sales/upload` — validated CSV import

This is the first integration slice, not a completed production deployment. Configure and test Google OAuth, managed PostgreSQL, HTTPS cookie behavior, CORS, backups, and account isolation on the hosting platform before using real customer data.
