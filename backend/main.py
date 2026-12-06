"""FastAPI backend for SalesNex.

Google OIDC is the only account authentication mechanism in this first slice.
The browser never supplies a user or workspace ID: both are resolved from the
verified identity stored in the signed, HttpOnly server session.
"""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Annotated

from authlib.integrations.starlette_client import OAuth, OAuthError
from fastapi import Depends, FastAPI, File, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from sqlalchemy import create_engine
from starlette.middleware.sessions import SessionMiddleware

ROOT = Path(__file__).resolve().parents[1]
PYTHON_DIR = ROOT / "python"
import sys
if str(PYTHON_DIR) not in sys.path:
    sys.path.insert(0, str(PYTHON_DIR))

from production_tenant_data import (  # noqa: E402
    ensure_personal_workspace,
    get_sales_for_business_for_user,
    import_sales_for_business,
    initialize_tenant_schema,
)
from sales_csv import MAX_IMPORT_ROWS, MAX_UPLOAD_BYTES, read_bounded_sales_csv  # noqa: E402


def _env(name: str, default: str = "") -> str:
    return os.getenv(name, default).strip()


def _oauth_configured() -> bool:
    return all(_env(key) for key in ("GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET", "GOOGLE_REDIRECT_URI"))


@lru_cache(maxsize=1)
def _engine():
    database_url = _env("DATABASE_URL")
    if not database_url:
        raise HTTPException(status_code=503, detail="Database is not configured.")
    engine = create_engine(database_url, pool_pre_ping=True, pool_recycle=1800)
    initialize_tenant_schema(engine)
    return engine


oauth = OAuth()
if _oauth_configured():
    oauth.register(
        name="google",
        client_id=_env("GOOGLE_CLIENT_ID"),
        client_secret=_env("GOOGLE_CLIENT_SECRET"),
        server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
        client_kwargs={"scope": "openid email profile"},
    )

app = FastAPI(title="SalesNex API", version="0.1.0")
app.add_middleware(
    SessionMiddleware,
    secret_key=_env("SESSION_SECRET", "local-only-change-this-session-secret"),
    session_cookie="salesnex_session",
    max_age=60 * 60 * 8,
    same_site=_env("COOKIE_SAMESITE", "lax").lower(),
    https_only=_env("COOKIE_SECURE", "true").lower() == "true",
)
origins = [item.strip() for item in _env("FRONTEND_ORIGINS", "http://localhost:5173").split(",") if item.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type"],
)


def require_trusted_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    allowed = {item.rstrip("/") for item in origins}
    if origin and origin.rstrip("/") not in allowed:
        raise HTTPException(status_code=403, detail="Request origin is not allowed.")


def current_user(request: Request) -> dict:
    user = request.session.get("user")
    if not isinstance(user, dict) or not user.get("id") or not user.get("business_id"):
        raise HTTPException(status_code=401, detail="Please sign in to continue.")
    return user


@app.get("/health")
def health():
    return {"status": "ok", "service": "salesnex-api"}


@app.get("/auth/login")
async def login(request: Request):
    if not (_oauth_configured() and _env("SESSION_SECRET") and _env("DATABASE_URL")):
        raise HTTPException(status_code=503, detail="Google OAuth, session secret, and database must be configured on the server.")
    redirect_uri = _env("GOOGLE_REDIRECT_URI")
    return await oauth.google.authorize_redirect(request, redirect_uri)


@app.get("/auth/callback")
async def auth_callback(request: Request):
    if not (_oauth_configured() and _env("SESSION_SECRET") and _env("DATABASE_URL")):
        raise HTTPException(status_code=503, detail="Google OAuth, session secret, and database must be configured on the server.")
    try:
        token = await oauth.google.authorize_access_token(request)
    except OAuthError as error:
        raise HTTPException(status_code=401, detail="Google sign-in could not be verified.") from error

    claims = token.get("userinfo")
    if not claims:
        raise HTTPException(status_code=401, detail="The identity provider returned no verified profile.")
    issuer = claims.get("iss")
    subject = claims.get("sub")
    if not issuer or not subject:
        raise HTTPException(status_code=401, detail="The verified identity is missing its issuer or subject.")

    user_id, business_id = ensure_personal_workspace(
        _engine(),
        issuer=str(issuer),
        subject=str(subject),
        email=claims.get("email"),
        display_name=claims.get("name"),
    )
    request.session.clear()
    request.session["user"] = {
        "id": user_id,
        "business_id": business_id,
        "email": claims.get("email"),
        "name": claims.get("name"),
    }
    frontend = _env("FRONTEND_URL", "http://localhost:5173").rstrip("/")
    return RedirectResponse(url=f"{frontend}/?signed_in=1", status_code=303)


@app.post("/auth/logout")
async def logout(request: Request):
    require_trusted_origin(request)
    request.session.clear()
    return {"ok": True}


@app.get("/api/me")
def me(user: Annotated[dict, Depends(current_user)]):
    return {"user": {"email": user.get("email"), "name": user.get("name")}, "workspace": {"name": "Personal workspace"}}


@app.get("/api/sales/summary")
def sales_summary(user: Annotated[dict, Depends(current_user)]):
    data = get_sales_for_business_for_user(
        _engine(),
        authenticated_user_id=user["id"],
        business_id=user["business_id"],
    )
    total_sales = float(data["Sales"].sum()) if not data.empty else 0.0
    total_profit = float(data["Profit"].sum()) if not data.empty else 0.0
    order_count = int(data["Order_ID"].nunique()) if not data.empty else 0
    units_sold = float(data["Quantity"].sum()) if not data.empty else 0.0
    return {
        "total_sales": total_sales,
        "total_profit": total_profit,
        "orders": order_count,
        "units_sold": units_sold,
        "average_order_value": total_sales / order_count if order_count else 0.0,
        "profit_margin_pct": total_profit / total_sales * 100 if total_sales else 0.0,
    }


@app.post("/api/sales/upload")
async def upload_sales(
    request: Request,
    user: Annotated[dict, Depends(current_user)],
    file: UploadFile = File(...),
):
    require_trusted_origin(request)\n    require_trusted_origin(request)
    if file.content_type not in {"text/csv", "application/vnd.ms-excel", "application/octet-stream"}:
        raise HTTPException(status_code=415, detail="Upload a CSV file.")
    try:
        data = read_bounded_sales_csv(file.file, max_bytes=MAX_UPLOAD_BYTES, max_rows=MAX_IMPORT_ROWS)
        imported = import_sales_for_business(
            _engine(),
            authenticated_user_id=user["id"],
            business_id=user["business_id"],
            data=data,
        )
    except (ValueError, TypeError, PermissionError) as error:
        status = 403 if isinstance(error, PermissionError) else 400
        raise HTTPException(status_code=status, detail=str(error)) from error
    finally:
        await file.close()
    return {"imported_rows": imported}


@app.get("/api/sales/records")
def sales_records(user: Annotated[dict, Depends(current_user)]):
    data = get_sales_for_business_for_user(
        _engine(),
        authenticated_user_id=user["id"],
        business_id=user["business_id"],
    )
    return {"records": data.head(500).to_dict(orient="records"), "truncated": len(data) > 500}
