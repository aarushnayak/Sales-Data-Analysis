import unittest

from fastapi.testclient import TestClient

from backend.main import app


class SalesNexApiTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_health_endpoint_is_public(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ok")

    def test_workspace_requires_verified_session(self):
        response = self.client.get("/api/me")
        self.assertEqual(response.status_code, 401)

    def test_sales_summary_requires_verified_session(self):
        response = self.client.get("/api/sales/summary")
        self.assertEqual(response.status_code, 401)

    def test_sales_upload_requires_verified_session(self):
        response = self.client.post(
            "/api/sales/upload",
            files={"file": ("sales.csv", b"Order_ID\n1\n", "text/csv")},
        )
        self.assertEqual(response.status_code, 401)


if __name__ == "__main__":
    unittest.main()
