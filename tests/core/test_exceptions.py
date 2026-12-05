from fastapi import (
    FastAPI,
    HTTPException,
)
from fastapi.testclient import (
    TestClient,
)

from app.core.exceptions import (
    http_exception_handler,
    starlette_http_exception_handler,
    unhandled_exception_handler,
    validation_exception_handler,
)
from app.core.logging import (
    configure_logging,
)


def create_test_app() -> FastAPI:

    configure_logging()

    test_app = FastAPI()

    test_app.add_exception_handler(
        HTTPException,
        http_exception_handler,
    )

    test_app.add_exception_handler(
        Exception,
        unhandled_exception_handler,
    )

    @test_app.get("/http-error")
    async def http_error():

        raise HTTPException(
            status_code=404,
            detail="Resource not found",
        )

    @test_app.get("/server-error")
    async def server_error():

        raise RuntimeError(
            "internal test failure"
        )

    return test_app


def test_http_exception_handler():

    test_app = create_test_app()

    client = TestClient(
        test_app
    )

    response = client.get(
        "/http-error"
    )

    assert response.status_code == 404

    data = response.json()

    assert data["error"] == "http_error"
    assert (
        data["message"]
        == "Resource not found"
    )
    assert "request_id" in data


def test_unhandled_exception_handler():

    test_app = create_test_app()

    client = TestClient(
        test_app,
        raise_server_exceptions=False,
    )

    response = client.get(
        "/server-error"
    )

    assert response.status_code == 500

    data = response.json()

    assert (
        data["error"]
        == "internal_server_error"
    )

    assert (
        data["message"]
        == "An unexpected error occurred."
    )

    assert "request_id" in data