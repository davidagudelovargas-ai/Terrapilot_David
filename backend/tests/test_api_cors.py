from __future__ import annotations

import unittest

from fastapi.testclient import TestClient

from backend.main import app


class ApiCorsTests(unittest.TestCase):
    def test_allows_current_vite_dev_port(self) -> None:
        client = TestClient(app)

        response = client.options(
            "/api/health",
            headers={
                "Origin": "http://localhost:5175",
                "Access-Control-Request-Method": "GET",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.headers.get("access-control-allow-origin"),
            "http://localhost:5175",
        )


if __name__ == "__main__":
    unittest.main()
