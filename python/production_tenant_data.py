"""PostgreSQL-backed tenant storage for the opt-in authenticated app mode.

Authentication is handled by Streamlit's OIDC implementation. Only the verified
OIDC issuer+subject pair may be passed here; email is profile metadata, not identity.
"""

from __future__ import annotations

import math
from uuid import uuid4

import pandas as pd
from sqlalchemy import Engine, text


SALES_COLUMNS = (
    "Order_ID", "Date", "Customer", "Product", "Category",
    "Region", "Quantity", "Price", "Sales", "Profit",
)

# Keep parsing and database batches bounded for interactive app uploads.
MAX_IMPORT_ROWS = 100_000

_SCHEMA = (
    """CREATE TABLE IF NOT EXISTS users (
        id TEXT PRIMARY KEY,
        issuer TEXT NOT NULL,
        subject TEXT NOT NULL,
        email TEXT,
        display_name TEXT,
        created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
        UNIQUE (issuer, subject)
    )""",
    """CREATE TABLE IF NOT EXISTS businesses (
        id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        personal_owner_user_id TEXT UNIQUE REFERENCES users(id),
        created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
    )""",
    """CREATE TABLE IF NOT EXISTS business_memberships (
        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        business_id TEXT NOT NULL REFERENCES businesses(id) ON DELETE CASCADE,
        role TEXT NOT NULL CHECK (role IN ('owner', 'admin', 'analyst', 'viewer')),
        created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
        PRIMARY KEY (user_id, business_id)
    )""",
    """CREATE TABLE IF NOT EXISTS sales_records (
        id TEXT PRIMARY KEY,
        business_id TEXT NOT NULL REFERENCES businesses(id) ON DELETE CASCADE,
        order_id TEXT NOT NULL,
        order_date TEXT NOT NULL,
        customer TEXT NOT NULL,
        product TEXT NOT NULL,
        category TEXT NOT NULL,
        region TEXT NOT NULL,
        quantity DOUBLE PRECISION NOT NULL,
        price DOUBLE PRECISION NOT NULL,
        sales DOUBLE PRECISION NOT NULL,
        profit DOUBLE PRECISION NOT NULL,
        created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
        UNIQUE (business_id, order_id)
    )""",
    "CREATE INDEX IF NOT EXISTS idx_business_memberships_business_user ON business_memberships (business_id, user_id)",
    "CREATE INDEX IF NOT EXISTS idx_sales_records_business_date ON sales_records (business_id, order_date)",
)


def _require_non_empty(value: str, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be a non-empty value.")
    return value.strip()


def initialize_tenant_schema(engine: Engine) -> None:
    """Create the tenant tables and indexes if they do not already exist."""
    with engine.begin() as connection:
        for statement in _SCHEMA:
            connection.execute(text(statement))


def ensure_personal_workspace(
    engine: Engine,
    *,
    issuer: str,
    subject: str,
    email: str | None = None,
    display_name: str | None = None,
) -> tuple[str, str]:
    """Provision or retrieve the OIDC user's personal workspace.

    The issuer+subject pair is the identity key. A workspace membership is only
    created when the workspace itself is first created; a later revoked
    membership is never silently restored on login.
    """
    issuer = _require_non_empty(issuer, "OIDC issuer")
    subject = _require_non_empty(subject, "OIDC subject")
    user_candidate_id = str(uuid4())
    workspace_candidate_id = str(uuid4())
    workspace_name = "Personal workspace"

    with engine.begin() as connection:
        connection.execute(
            text(
                """INSERT INTO users (id, issuer, subject, email, display_name)
                   VALUES (:id, :issuer, :subject, :email, :display_name)
                   ON CONFLICT (issuer, subject) DO NOTHING"""
            ),
            {
                "id": user_candidate_id,
                "issuer": issuer,
                "subject": subject,
                "email": email,
                "display_name": display_name,
            },
        )
        user_id = connection.execute(
            text("SELECT id FROM users WHERE issuer = :issuer AND subject = :subject"),
            {"issuer": issuer, "subject": subject},
        ).scalar_one()

        new_business_id = connection.execute(
            text(
                """INSERT INTO businesses (id, name, personal_owner_user_id)
                   VALUES (:id, :name, :owner_id)
                   ON CONFLICT (personal_owner_user_id) DO NOTHING
                   RETURNING id"""
            ),
            {
                "id": workspace_candidate_id,
                "name": workspace_name,
                "owner_id": user_id,
            },
        ).scalar_one_or_none()

        if new_business_id is not None:
            connection.execute(
                text(
                    """INSERT INTO business_memberships (user_id, business_id, role)
                       VALUES (:user_id, :business_id, 'owner')"""
                ),
                {"user_id": user_id, "business_id": new_business_id},
            )
            return user_id, new_business_id

        business_id = connection.execute(
            text("SELECT id FROM businesses WHERE personal_owner_user_id = :user_id"),
            {"user_id": user_id},
        ).scalar_one()
        membership_role = connection.execute(
            text(
                """SELECT role FROM business_memberships
                   WHERE user_id = :user_id AND business_id = :business_id"""
            ),
            {"user_id": user_id, "business_id": business_id},
        ).scalar_one_or_none()
        if membership_role != "owner":
            raise PermissionError(
                "Personal workspace owner membership is missing or has been revoked."
            )

    return user_id, business_id


def get_sales_for_business_for_user(
    engine: Engine, *, authenticated_user_id: str, business_id: str
) -> pd.DataFrame:
    """Read sales for one business only when the OIDC user is its current member."""
    authenticated_user_id = _require_non_empty(authenticated_user_id, "Verified user ID")
    business_id = _require_non_empty(business_id, "Business ID")
    query = text(
        """SELECT
               order_id AS "Order_ID",
               order_date AS "Date",
               customer AS "Customer",
               product AS "Product",
               category AS "Category",
               region AS "Region",
               quantity AS "Quantity",
               price AS "Price",
               sales AS "Sales",
               profit AS "Profit"
           FROM sales_records
           WHERE business_id = :business_id
             AND EXISTS (
                 SELECT 1 FROM business_memberships
                 WHERE business_memberships.business_id = sales_records.business_id
                   AND business_memberships.user_id = :user_id
             )
           ORDER BY order_date DESC, order_id"""
    )
    with engine.connect() as connection:
        return pd.read_sql_query(
            query,
            connection,
            params={"business_id": business_id, "user_id": authenticated_user_id},
        )


def import_sales_for_business(
    engine: Engine,
    *,
    authenticated_user_id: str,
    business_id: str,
    data: pd.DataFrame,
) -> int:
    """Merge validated CSV rows into a business after checking write membership.

    Existing (business_id, Order_ID) rows are updated; records not present in an
    uploaded file are retained. Only owner/admin/analyst memberships can import.
    """
    authenticated_user_id = _require_non_empty(authenticated_user_id, "Verified user ID")
    business_id = _require_non_empty(business_id, "Business ID")
    if not isinstance(data, pd.DataFrame):
        raise TypeError("Sales data must be a pandas DataFrame.")
    if len(data) > MAX_IMPORT_ROWS:
        raise ValueError(
            f"Sales CSV exceeds the {MAX_IMPORT_ROWS:,}-row import limit."
        )

    missing = [column for column in SALES_COLUMNS if column not in data.columns]
    if missing:
        raise ValueError(f"Sales CSV is missing required columns: {', '.join(missing)}")
    rows = data.loc[:, SALES_COLUMNS].copy()
    if rows.empty:
        raise ValueError("The sales CSV has no records to import.")
    if rows["Order_ID"].isna().any():
        raise ValueError("Order_ID cannot be empty.")
    rows["Order_ID"] = rows["Order_ID"].astype(str).str.strip()
    if (rows["Order_ID"] == "").any() or rows["Order_ID"].duplicated().any():
        raise ValueError("Order_ID values must be non-empty and unique within the uploaded file.")

    for column in ("Date",):
        rows[column] = pd.to_datetime(rows[column], errors="coerce")
        if rows[column].isna().any():
            raise ValueError("Every sales record must have a valid Date.")
        rows[column] = rows[column].dt.strftime("%Y-%m-%d")

    for column in ("Customer", "Product", "Category", "Region"):
        if rows[column].isna().any() or (rows[column].astype(str).str.strip() == "").any():
            raise ValueError(f"{column} cannot be empty.")
        rows[column] = rows[column].astype(str).str.strip()

    for column in ("Quantity", "Price", "Sales", "Profit"):
        values = pd.to_numeric(rows[column], errors="coerce")
        if values.isna().any() or not values.map(math.isfinite).all():
            raise ValueError(f"{column} must contain only finite numeric values.")
        rows[column] = values.astype(float)

    records = []
    for row in rows.itertuples(index=False, name=None):
        order_id, date, customer, product, category, region, quantity, price, sales, profit = row
        records.append(
            {
                "id": str(uuid4()),
                "business_id": business_id,
                "order_id": order_id,
                "order_date": date,
                "customer": customer,
                "product": product,
                "category": category,
                "region": region,
                "quantity": quantity,
                "price": price,
                "sales": sales,
                "profit": profit,
            }
        )

    upsert = text(
        """INSERT INTO sales_records (
               id, business_id, order_id, order_date, customer, product,
               category, region, quantity, price, sales, profit
           ) VALUES (
               :id, :business_id, :order_id, :order_date, :customer, :product,
               :category, :region, :quantity, :price, :sales, :profit
           )
           ON CONFLICT (business_id, order_id) DO UPDATE SET
               order_date = excluded.order_date,
               customer = excluded.customer,
               product = excluded.product,
               category = excluded.category,
               region = excluded.region,
               quantity = excluded.quantity,
               price = excluded.price,
               sales = excluded.sales,
               profit = excluded.profit"""
    )
    with engine.begin() as connection:
        role = connection.execute(
            text(
                """SELECT role FROM business_memberships
                   WHERE user_id = :user_id AND business_id = :business_id"""
            ),
            {"user_id": authenticated_user_id, "business_id": business_id},
        ).scalar_one_or_none()
        if role not in {"owner", "admin", "analyst"}:
            raise PermissionError("You do not have permission to import sales for this business.")
        connection.execute(upsert, records)

    return len(records)
