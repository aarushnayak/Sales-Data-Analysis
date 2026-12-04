import unittest

import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.pool import StaticPool

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR / "python"))

from production_tenant_data import (
    MAX_IMPORT_ROWS,
    ensure_personal_workspace,
    get_sales_for_business_for_user,
    import_sales_for_business,
    initialize_tenant_schema,
)


class ProductionTenantDataTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite+pysqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        initialize_tenant_schema(self.engine)
        self.user_a, self.business_a = ensure_personal_workspace(
            self.engine,
            issuer="https://issuer.example",
            subject="subject-a",
            email="a@example.com",
            display_name="User A",
        )
        self.user_b, self.business_b = ensure_personal_workspace(
            self.engine,
            issuer="https://issuer.example",
            subject="subject-b",
            email="b@example.com",
            display_name="User B",
        )

    def tearDown(self):
        self.engine.dispose()

    @staticmethod
    def sample_sales(order_id="ORD-1", sales=100.0):
        return pd.DataFrame(
            [{
                "Order_ID": order_id,
                "Date": "2026-12-01",
                "Customer": "Customer One",
                "Product": "Keyboard",
                "Category": "Electronics",
                "Region": "North",
                "Quantity": 2,
                "Price": 50,
                "Sales": sales,
                "Profit": 20,
            }]
        )

    def test_schema_initialization_is_repeatable(self):
        initialize_tenant_schema(self.engine)
        rows = get_sales_for_business_for_user(
            self.engine,
            authenticated_user_id=self.user_a,
            business_id=self.business_a,
        )
        self.assertTrue(rows.empty)

    def test_oidc_issuer_and_subject_are_stable_identity_key(self):
        user_id, business_id = ensure_personal_workspace(
            self.engine,
            issuer="https://issuer.example",
            subject="subject-a",
            email="changed@example.com",
            display_name="Updated Name",
        )
        self.assertEqual(user_id, self.user_a)
        self.assertEqual(business_id, self.business_a)

    def test_same_email_with_different_subjects_gets_separate_workspaces(self):
        third_user, third_business = ensure_personal_workspace(
            self.engine,
            issuer="https://issuer.example",
            subject="subject-c",
            email="a@example.com",
            display_name="Different Identity",
        )
        self.assertNotEqual(third_user, self.user_a)
        self.assertNotEqual(third_business, self.business_a)

    def test_personal_workspace_is_created_with_owner_membership(self):
        with self.engine.connect() as connection:
            role = connection.execute(
                text(
                    """SELECT role FROM business_memberships
                       WHERE user_id = :user_id AND business_id = :business_id"""
                ),
                {"user_id": self.user_a, "business_id": self.business_a},
            ).scalar_one()
        self.assertEqual(role, "owner")

    def test_user_reads_only_own_business_records(self):
        import_sales_for_business(
            self.engine,
            authenticated_user_id=self.user_a,
            business_id=self.business_a,
            data=self.sample_sales(),
        )
        import_sales_for_business(
            self.engine,
            authenticated_user_id=self.user_b,
            business_id=self.business_b,
            data=self.sample_sales("ORD-B", 250.0),
        )
        own = get_sales_for_business_for_user(
            self.engine,
            authenticated_user_id=self.user_a,
            business_id=self.business_a,
        )
        other = get_sales_for_business_for_user(
            self.engine,
            authenticated_user_id=self.user_a,
            business_id=self.business_b,
        )
        self.assertEqual(own["Order_ID"].tolist(), ["ORD-1"])
        self.assertTrue(other.empty)

    def test_import_denies_another_users_business(self):
        with self.assertRaises(PermissionError):
            import_sales_for_business(
                self.engine,
                authenticated_user_id=self.user_a,
                business_id=self.business_b,
                data=self.sample_sales(),
            )

    def test_import_updates_existing_order_instead_of_duplicating_it(self):
        import_sales_for_business(
            self.engine,
            authenticated_user_id=self.user_a,
            business_id=self.business_a,
            data=self.sample_sales(sales=100.0),
        )
        import_sales_for_business(
            self.engine,
            authenticated_user_id=self.user_a,
            business_id=self.business_a,
            data=self.sample_sales(sales=180.0),
        )
        result = get_sales_for_business_for_user(
            self.engine,
            authenticated_user_id=self.user_a,
            business_id=self.business_a,
        )
        self.assertEqual(len(result), 1)
        self.assertEqual(result.loc[0, "Sales"], 180.0)

    def test_viewer_cannot_import_sales(self):
        with self.engine.begin() as connection:
            connection.execute(
                text(
                    """UPDATE business_memberships SET role = 'viewer'
                       WHERE user_id = :user_id AND business_id = :business_id"""
                ),
                {"user_id": self.user_a, "business_id": self.business_a},
            )
        with self.assertRaises(PermissionError):
            import_sales_for_business(
                self.engine,
                authenticated_user_id=self.user_a,
                business_id=self.business_a,
                data=self.sample_sales(),
            )

    def test_revoked_membership_is_not_silently_restored_on_login(self):
        with self.engine.begin() as connection:
            connection.execute(
                text(
                    """DELETE FROM business_memberships
                       WHERE user_id = :user_id AND business_id = :business_id"""
                ),
                {"user_id": self.user_a, "business_id": self.business_a},
            )
        with self.assertRaises(PermissionError):
            ensure_personal_workspace(
                self.engine,
                issuer="https://issuer.example",
                subject="subject-a",
            )

    def test_duplicate_order_ids_in_one_upload_are_rejected(self):
        data = pd.concat(
            [self.sample_sales(), self.sample_sales()], ignore_index=True
        )
        with self.assertRaisesRegex(ValueError, "unique"):
            import_sales_for_business(
                self.engine,
                authenticated_user_id=self.user_a,
                business_id=self.business_a,
                data=data,
            )

    def test_import_rejects_rows_over_the_configured_limit(self):
        oversized = pd.DataFrame(
            {"unexpected_column": range(MAX_IMPORT_ROWS + 1)}
        )
        with self.assertRaisesRegex(ValueError, "row import limit"):
            import_sales_for_business(
                self.engine,
                authenticated_user_id=self.user_a,
                business_id=self.business_a,
                data=oversized,
            )

    def test_invalid_date_and_non_finite_amounts_are_rejected(self):
        invalid_date = self.sample_sales()
        invalid_date.loc[0, "Date"] = "not-a-date"
        with self.assertRaisesRegex(ValueError, "valid Date"):
            import_sales_for_business(
                self.engine,
                authenticated_user_id=self.user_a,
                business_id=self.business_a,
                data=invalid_date,
            )

        invalid_amount = self.sample_sales()
        invalid_amount.loc[0, "Sales"] = float("inf")
        with self.assertRaisesRegex(ValueError, "finite numeric"):
            import_sales_for_business(
                self.engine,
                authenticated_user_id=self.user_a,
                business_id=self.business_a,
                data=invalid_amount,
            )

    def test_missing_oidc_issuer_or_subject_is_rejected(self):
        for issuer, subject in (("", "sub"), ("https://issuer.example", "")):
            with self.subTest(issuer=issuer, subject=subject):
                with self.assertRaises(ValueError):
                    ensure_personal_workspace(
                        self.engine, issuer=issuer, subject=subject
                    )


if __name__ == "__main__":
    unittest.main()
