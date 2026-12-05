from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.middleware.security import (
    SecurityHeadersMiddleware,
)


def test_security_headers():

    test_app = FastAPI()

    test_app.add_middleware(
        SecurityHeadersMiddleware
    )

    @test_app.get("/")
    async def root():
        return {"status": "ok"}

    client = TestClient(
        test_app
    )

    response = client.get("/")

    assert response.status_code == 200

    assert (
        response.headers[
            "X-Content-Type-Options"
        ]
        == "nosniff"
    )

    assert (
        response.headers[
            "X-Frame-Options"
        ]
        == "DENY"
    )

    assert (
        response.headers[
            "Referrer-Policy"
        ]
        == "strict-origin-when-cross-origin"
    )

    assert (
        response.headers[
            "Permissions-Policy"
        ]
        == (
            "camera=(), "
            "microphone=(), "
            "geolocation=()"
        )
    )