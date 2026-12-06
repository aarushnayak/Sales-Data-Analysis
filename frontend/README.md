# SalesNex frontend

A React + Vite responsive sign-in / account-creation interface for the Sales Analytics project.

## Run locally

```bash
cd frontend
npm install
npm run dev
```

Create a production bundle with `npm run build`.

Copy `.env.example` to `.env` for local frontend development and set `VITE_API_BASE_URL=http://localhost:8000`. On the frontend host, set `VITE_API_BASE_URL` to the deployed API origin before building.\n\n## Current integration status

This is the first frontend UI slice. It provides responsive sign-in and sign-up screens, accessible form labels, password visibility, and client-side required-field checks. **It does not authenticate users, create accounts, store passwords, or send credentials anywhere.** The submit handler explicitly reports that the authentication service is not connected.

The next backend phase must add a FastAPI API and connect it to a verified OIDC flow or another securely implemented identity provider. Reuse the existing PostgreSQL tenant service only through server-side authorization checks; never trust a business ID supplied by the browser. Keep the current Streamlit demo as the default until real deployment credentials and database configuration are owner-managed and tested.
