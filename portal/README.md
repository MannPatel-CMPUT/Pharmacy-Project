# PairWise Rx portal (React)

This folder builds the **splash and sign-in** UI that FastAPI serves from **`http://localhost:8000`** (not a separate Node port in production).

## One-time build (required for auth UI on :8000)

From the **repository root**:

```bash
cd portal
npm install
npm run build
```

Then start the API from `fastapi/` (`uvicorn main:app --reload --port 8000`) and open **http://localhost:8000**.

## Auth API (same server)

The FastAPI app exposes:

- `POST /api/auth/signup`, `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/me`
- `POST /api/auth/demo` signs in to the shared demo account used by the "Try the demo" button

User records live in the same database as the orders. There is no password reset.

## Optional: standalone Node dev server

For React HMR while editing UI only:

```bash
cd portal
npm install
npm run dev
```

That runs **`portal/server/index.mjs`** on port **3000** (or the next free port in development) and proxies pharmacy APIs to FastAPI on **8000**. The integrated experience is still **uvicorn on 8000** after `npm run build`.
