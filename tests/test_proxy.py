import io
from typing import Any, cast
from unittest.mock import MagicMock, patch

from api_audit.database import Database
from api_audit.proxy import make_application


class MockDatabase:
    def __init__(self) -> None:
        self.add_calls: list[tuple[str, int, str]] = []

    def add(
        self, url: str, code: int, content: str, /, *, created: str | None = None
    ) -> None:
        self.add_calls.append((url, code, content))


def test_proxy_successful_get_request() -> None:
    db = MockDatabase()
    app = make_application("http://backend.example.com", cast(Database, db))

    environ: dict[str, Any] = {
        "REQUEST_METHOD": "GET",
        "PATH_INFO": "/api/test",
        "QUERY_STRING": "foo=bar",
        "HTTP_ACCEPT": "application/json",
        "wsgi.input": io.BytesIO(b""),
        "CONTENT_LENGTH": "0",
    }

    start_response_calls: list[tuple[str, list[tuple[str, str]]]] = []

    def start_response(status: str, headers: list[tuple[str, str]]) -> None:
        start_response_calls.append((status, headers))

    mock_conn = MagicMock()
    mock_resp = MagicMock()
    mock_resp.status = 200
    mock_resp.reason = "OK"
    mock_resp.headers.items.return_value = [
        ("Content-Type", "text/plain"),
        ("Connection", "keep-alive"),
    ]
    mock_resp.read.return_value = b"Hello World"
    mock_conn.getresponse.return_value = mock_resp

    with patch("api_audit.proxy.http.client.HTTPConnection", return_value=mock_conn):
        result = list(app(environ, start_response))

    assert result == [b"Hello World"]
    assert start_response_calls[0][0] == "200 OK"
    assert ("Content-Type", "text/plain") in start_response_calls[0][1]
    assert ("Connection", "keep-alive") not in start_response_calls[0][1]
    assert db.add_calls == [
        ("http://backend.example.com/api/test?foo=bar", 200, "Hello World")
    ]
    mock_conn.request.assert_called_once()
    call_kwargs = mock_conn.request.call_args[1]
    assert call_kwargs["headers"]["Host"] == "backend.example.com"
    assert call_kwargs["headers"]["Accept"] == "application/json"


def test_proxy_post_request_with_body() -> None:
    db = MockDatabase()
    app = make_application("http://backend.example.com", cast(Database, db))

    body_data = b'{"key": "value"}'
    environ: dict[str, Any] = {
        "REQUEST_METHOD": "POST",
        "PATH_INFO": "/submit",
        "QUERY_STRING": "",
        "HTTP_CONTENT_TYPE": "application/json",
        "wsgi.input": io.BytesIO(body_data),
        "CONTENT_LENGTH": str(len(body_data)),
    }

    start_response_calls: list[tuple[str, list[tuple[str, str]]]] = []

    def start_response(status: str, headers: list[tuple[str, str]]) -> None:
        start_response_calls.append((status, headers))

    mock_conn = MagicMock()
    mock_resp = MagicMock()
    mock_resp.status = 201
    mock_resp.reason = "Created"
    mock_resp.headers.items.return_value = []
    mock_resp.read.return_value = b"Success"
    mock_conn.getresponse.return_value = mock_resp

    with patch("api_audit.proxy.http.client.HTTPConnection", return_value=mock_conn):
        result = list(app(environ, start_response))

    assert result == [b"Success"]
    assert start_response_calls[0][0] == "201 Created"
    assert db.add_calls == [("http://backend.example.com/submit", 201, "Success")]
    mock_conn.request.assert_called_once()
    assert mock_conn.request.call_args[1].get("body") == body_data


def test_proxy_backend_unreachable() -> None:
    db = MockDatabase()
    app = make_application("http://backend.example.com", cast(Database, db))

    environ: dict[str, Any] = {
        "REQUEST_METHOD": "GET",
        "PATH_INFO": "/",
        "QUERY_STRING": "",
        "wsgi.input": io.BytesIO(b""),
        "CONTENT_LENGTH": "0",
    }

    start_response_calls: list[tuple[str, list[tuple[str, str]]]] = []

    def start_response(status: str, headers: list[tuple[str, str]]) -> None:
        start_response_calls.append((status, headers))

    mock_conn = MagicMock()
    mock_conn.request.side_effect = ConnectionError("Network down")

    with patch("api_audit.proxy.http.client.HTTPConnection", return_value=mock_conn):
        result = list(app(environ, start_response))

    assert result == [b"Backend unreachable"]
    assert start_response_calls[0][0] == "502 Bad Gateway"
    assert start_response_calls[0][1] == [("Content-Type", "text/plain")]
    assert db.add_calls == []
    mock_conn.close.assert_called_once()


def test_proxy_invalid_content_length() -> None:
    db = MockDatabase()
    app = make_application("http://backend.example.com", cast(Database, db))

    environ: dict[str, Any] = {
        "REQUEST_METHOD": "GET",
        "PATH_INFO": "/",
        "QUERY_STRING": "",
        "wsgi.input": io.BytesIO(b""),
        "CONTENT_LENGTH": "invalid",
    }

    start_response_calls: list[tuple[str, list[tuple[str, str]]]] = []

    def start_response(status: str, headers: list[tuple[str, str]]) -> None:
        start_response_calls.append((status, headers))

    mock_conn = MagicMock()
    mock_resp = MagicMock()
    mock_resp.status = 200
    mock_resp.reason = "OK"
    mock_resp.headers.items.return_value = []
    mock_resp.read.return_value = b"OK"
    mock_conn.getresponse.return_value = mock_resp

    with patch("api_audit.proxy.http.client.HTTPConnection", return_value=mock_conn):
        result = list(app(environ, start_response))

    assert result == [b"OK"]
    mock_conn.request.assert_called_once()
    assert mock_conn.request.call_args[1].get("body") is None
