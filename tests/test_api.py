import unittest

from fastapi import HTTPException
from fastapi.testclient import TestClient
from starlette.requests import Request

from backend.main import app, require_trusted_origin


class SalesNexApiTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_health_endpoint_is_public(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ok")

    def test_state_changing_request_requires_origin_header(self):
        request = Request({"type": "http", "method": "POST", "path": "/", "headers": [], "query_string": b"", "server": ("test", 80), "client": ("test", 1234), "scheme": "http"})
        with self.assertRaises(HTTPException) as error:
            require_trusted_origin(request)
        self.assertEqual(error.exception.status_code, 403)

    def test_state_changing_request_rejects_untrusted_origin(self):
        request = Request({"type": "http", "method": "POST", "path": "/", "headers": [(b"origin", b"https://attacker.example")], "query_string": b"", "server": ("test", 80), "client": ("test", 1234), "scheme": "http"})
        with self.assertRaises(HTTPException) as error:
            require_trusted_origin(request)
        self.assertEqual(error.exception.status_code, 403)

    def test_state_changing_request_accepts_configured_origin(self):
        request = Request({"type": "http", "method": "POST", "path": "/", "headers": [(b"origin", b"http://localhost:5173")], "query_string": b"", "server": ("test", 80), "client": ("test", 1234), "scheme": "http"})
        require_trusted_origin(request)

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
