import io
from typing import Any, cast
from unittest.mock import Mock, patch

from api_audit.database import Database
from api_audit.proxy import make_application


class MockDatabase:
    def __init__(self) -> None:
        self.add_calls: list[dict[str, Any]] = []

    def add(
        self,
        url: str,
        code: int,
        content: str,
        /,
        *,
        method: str = "GET",
        request_headers: str = "{}",
        request_body: str = "",
        created: str | None = None,
    ) -> None:
        self.add_calls.append(
            {
                "url": url,
                "code": code,
                "content": content,
                "method": method,
                "request_headers": request_headers,
                "request_body": request_body,
            }
        )


def test_proxy_successful_get_request() -> None:
    mock_resp = Mock(
        status=200,
        reason="OK",
        headers=Mock(
            items=Mock(
                return_value=[
                    ("Content-Type", "text/plain"),
                    ("Connection", "keep-alive"),
                ]
            )
        ),
        read=Mock(side_effect=[b"Hello World", b""]),
    )
    mock_conn = Mock(getresponse=Mock(return_value=mock_resp))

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

    with patch("api_audit.proxy.http.client.HTTPConnection", return_value=mock_conn):
        result = list(app(environ, start_response))

    assert result == [b"Hello World"]
    assert start_response_calls[0][0] == "200 OK"
    assert ("Content-Type", "text/plain") in start_response_calls[0][1]
    assert ("Connection", "keep-alive") not in start_response_calls[0][1]
    assert db.add_calls == [
        {
            "url": "http://backend.example.com/api/test?foo=bar",
            "code": 200,
            "content": "Hello World",
            "method": "GET",
            "request_headers": {
                "Host": "backend.example.com",
                "Accept": "application/json",
            },
            "request_body": None,
        }
    ]
    mock_conn.request.assert_called_once()
    call_kwargs = mock_conn.request.call_args[1]
    assert call_kwargs["headers"]["Host"] == "backend.example.com"
    assert call_kwargs["headers"]["Accept"] == "application/json"


def test_proxy_post_request_with_body() -> None:
    mock_resp = Mock(
        status=201,
        reason="Created",
        headers=Mock(items=Mock(return_value=[])),
        read=Mock(side_effect=[b"Success", b""]),
    )
    mock_conn = Mock(getresponse=Mock(return_value=mock_resp))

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

    with patch("api_audit.proxy.http.client.HTTPConnection", return_value=mock_conn):
        result = list(app(environ, start_response))

    assert result == [b"Success"]
    assert start_response_calls[0][0] == "201 Created"
    assert db.add_calls == [
        {
            "url": "http://backend.example.com/submit",
            "code": 201,
            "content": "Success",
            "method": "POST",
            "request_headers": {
                "Host": "backend.example.com",
                "Content-Type": "application/json",
            },
            "request_body": '{"key": "value"}',
        }
    ]
    mock_conn.request.assert_called_once()
    assert mock_conn.request.call_args[1].get("body") == body_data


def test_proxy_backend_unreachable() -> None:
    mock_conn = Mock(
        request=Mock(side_effect=ConnectionError("Network down")),
        read=Mock(side_effect=[b""]),
    )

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

    with patch("api_audit.proxy.http.client.HTTPConnection", return_value=mock_conn):
        result = list(app(environ, start_response))

    assert result == [b"Backend unreachable"]
    assert start_response_calls[0][0] == "502 Bad Gateway"
    assert start_response_calls[0][1] == [("Content-Type", "text/plain")]
    assert db.add_calls == []
    mock_conn.close.assert_called_once()


def test_proxy_invalid_content_length() -> None:
    mock_resp = Mock(
        status=200,
        reason="OK",
        headers=Mock(items=Mock(return_value=[])),
        read=Mock(side_effect=[b"OK", b""]),
    )
    mock_conn = Mock(getresponse=Mock(return_value=mock_resp))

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

    with patch("api_audit.proxy.http.client.HTTPConnection", return_value=mock_conn):
        result = list(app(environ, start_response))

    assert result == [b"OK"]
    mock_conn.request.assert_called_once()
    assert mock_conn.request.call_args[1].get("body") is None
