import logging
import socket
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from corporate_ai_sdk import (
    HealthStatus,
    PlatformConnectionError,
    PlatformError,
    PlatformResponseError,
    PlatformTimeoutError,
)
from fastapi.testclient import TestClient

from api.main import app
from api.platform import get_platform_client


class FakePlatformClient:
    def __init__(self, error: PlatformError | None = None) -> None:
        self.error = error
        self.calls = 0

    def health(self) -> HealthStatus:
        self.calls += 1
        if self.error is not None:
            raise self.error
        return HealthStatus(status="ok")


def use_platform_client(fake: FakePlatformClient) -> None:
    app.dependency_overrides[get_platform_client] = lambda: fake


@pytest.fixture
def platform_url() -> Iterator[str]:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            body = b'{"status":"ok"}'
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format: str, *args: object) -> None:
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(
        target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True
    )
    thread.start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()
    server.server_close()
    thread.join()


def closed_port_url() -> str:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port: int = probe.getsockname()[1]
    return f"http://127.0.0.1:{port}"


def test_platform_health_reports_ok(client: TestClient) -> None:
    fake = FakePlatformClient()
    use_platform_client(fake)

    response = client.get("/platform/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert fake.calls == 1


@pytest.mark.parametrize(
    "error",
    [
        PlatformConnectionError(
            "GET http://stand-in/health could not reach the platform: "
            "[Errno 61] Connection refused."
        ),
        PlatformTimeoutError(
            "GET http://stand-in/health did not answer within 5.0 seconds."
        ),
        PlatformResponseError("GET http://stand-in/health answered 500, not 200.", 500),
    ],
)
def test_platform_error_reports_unavailable_and_logs_it(
    client: TestClient, caplog: pytest.LogCaptureFixture, error: PlatformError
) -> None:
    use_platform_client(FakePlatformClient(error))
    caplog.set_level(logging.WARNING, logger="api.platform")

    response = client.get("/platform/health")

    assert response.status_code == 503
    assert response.json() == {"status": "unavailable"}
    assert [
        record.getMessage()
        for record in caplog.records
        if record.name == "api.platform" and record.levelno == logging.WARNING
    ] == [f"Platform health check failed: {error}"]


def test_health_does_not_call_platform(client: TestClient) -> None:
    fake = FakePlatformClient(PlatformConnectionError("stand-in"))
    use_platform_client(fake)

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert fake.calls == 0


def test_platform_health_calls_configured_address(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, platform_url: str
) -> None:
    monkeypatch.setenv("PLATFORM_BASE_URL", platform_url)

    response = client.get("/platform/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_unreachable_configured_address_reports_unavailable(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PLATFORM_BASE_URL", closed_port_url())

    response = client.get("/platform/health")

    assert response.status_code == 503
    assert response.json() == {"status": "unavailable"}


def test_invalid_address_stops_startup(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PLATFORM_BASE_URL", "not-an-address")

    with pytest.raises(ValueError, match="base_url"), TestClient(app):
        pass


def test_openapi_lists_platform_health(client: TestClient) -> None:
    response = client.get("/openapi.json")

    assert response.status_code == 200
    responses = response.json()["paths"]["/platform/health"]["get"]["responses"]
    assert {"200", "503"} <= responses.keys()
