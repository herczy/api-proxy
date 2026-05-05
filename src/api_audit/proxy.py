import http.client
import urllib.parse
from typing import Any, Callable, Iterable

from api_audit.database import Database

HEADER_NOFORWARD = frozenset(
    (
        "connection",
        "keep-alive",
        "transfer-encoding",
        "te",
        "trailers",
    )
)


def _envname_to_header(s: str) -> str:
    if not s.startswith("HTTP_"):
        raise ValueError("not a HTTP header env")

    s = s[5:]
    return s.replace("_", "-").title()


def make_application(
    target: str, database: Database
) -> Callable[
    [dict[str, Any], Callable[[str, list[tuple[str, str]]], None]], Iterable[bytes]
]:
    def application(
        environ: dict[str, Any],
        start_response: Callable[[str, list[tuple[str, str]]], None],
    ) -> Iterable[bytes]:
        method = environ.get("REQUEST_METHOD", "GET")
        path = environ.get("PATH_INFO", "/")
        query = environ.get("QUERY_STRING", "")
        headers = {
            _envname_to_header(k): v
            for k, v in environ.items()
            if k.startswith("HTTP_")
        }

        target_url = f"{target}{path}"
        target_path = path
        if query:
            target_url += f"?{query}"
            target_path += f"?{query}"

        parsed_url = urllib.parse.urlparse(target_url)
        headers["Host"] = parsed_url.netloc

        # Read request body
        try:
            content_length = int(environ.get("CONTENT_LENGTH", 0))

        except (ValueError, TypeError):
            content_length = 0

        body = (
            environ["wsgi.input"].read(content_length) if content_length > 0 else None
        )

        # Forward to hidden backend
        conn = http.client.HTTPConnection(parsed_url.netloc)

        try:
            conn.request(method, target_path, body=body, headers=headers)
            resp = conn.getresponse()

            status = f"{resp.status} {resp.reason}"
            resp_headers = [
                (k, v)
                for k, v in resp.headers.items()
                if k.lower() not in HEADER_NOFORWARD
            ]

            start_response(status, resp_headers)

            # Stream response body in chunks
            chunks = []
            while True:
                chunk = resp.read(8192)
                if not chunk:
                    break

                chunks.append(chunk)
                yield chunk

            response = b"".join(chunks)
            database.add(
                target_url,
                resp.status,
                response.decode("utf-8", "ignore"),
                method=method,
                request_headers=dict(headers),
                request_body=body.decode("utf-8", "ignore") if body else None,
            )

        except Exception:
            start_response("502 Bad Gateway", [("Content-Type", "text/plain")])
            yield b"Backend unreachable"

        finally:
            conn.close()

    return application
