"""A small HTTP service around the openhalal package (standard library only).

    python server/openhalal_server.py --port 8000

    curl -s localhost:8000/check -d '{"ingredients": "sugar, pork gelatin"}'
    curl -s localhost:8000/check/3017620422003?lang=fr

Endpoints
    POST /check            JSON body {"ingredients": str, "labels": [str], "additives": [str],
                           "tags": [str], "lang": str}; every field is optional.
    GET  /check/{barcode}  Looks the product up on Open Food Facts; ``?lang=fr`` picks the language.
    GET  /health           {"status": "ok"}, for container health checks.

A check answers with ``Result.to_dict(lang)``. Nothing is stored and nothing is logged about the
request body. The only network call is the optional Open Food Facts lookup.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.error
import urllib.parse
from collections.abc import Callable
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

try:
    from openhalal import __version__, check
except ImportError:  # run from a source checkout: python server/openhalal_server.py
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python"))
    from openhalal import __version__, check
from openhalal.__main__ import from_barcode

MAX_BODY_BYTES = 100_000  # a printed ingredient list is far shorter; the engine needs about 2 s for this much text
MAX_LIST_ITEMS = 1000
CLIENT_TIMEOUT = 30  # seconds without a byte from the client before its thread is given back
_BARCODE = re.compile(r"[0-9]{8,14}")
_LENGTH = re.compile(r"[0-9]{1,18}")
_LANG = re.compile(r"[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8})?")

Fetch = Callable[[str], "dict[str, Any] | None"]


class ApiError(Exception):
    """An error that is shown to the caller as JSON with an HTTP status."""

    def __init__(self, status: HTTPStatus, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.message = message


def fetch_product(code: str) -> dict[str, Any] | None:
    """Return the Open Food Facts product for ``code``, or ``None`` if there is none.

    The lookup itself is ``from_barcode`` of the command line, so the two share one URL, one
    User-Agent and one timeout. ``code`` is checked by the caller before it reaches the URL.
    """
    try:
        return from_barcode(code)
    except SystemExit:  # from_barcode exits with a message when Open Food Facts has no such product
        return None
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return None
        raise ApiError(HTTPStatus.BAD_GATEWAY, "Open Food Facts could not be reached.") from error
    except (urllib.error.URLError, TimeoutError, ValueError, OSError, KeyError, AttributeError, TypeError) as error:
        raise ApiError(HTTPStatus.BAD_GATEWAY, "Open Food Facts could not be reached.") from error


def _string_list(body: dict, name: str) -> list[str]:
    value = body.get(name, [])
    if not isinstance(value, list) or len(value) > MAX_LIST_ITEMS or not all(isinstance(v, str) for v in value):
        raise ApiError(
            HTTPStatus.BAD_REQUEST,
            f'"{name}" must be a list of at most {MAX_LIST_ITEMS} strings.',
        )
    return value


def _language(value: Any) -> str:
    if value is None:
        return "en"
    if not isinstance(value, str) or not _LANG.fullmatch(value):
        raise ApiError(HTTPStatus.BAD_REQUEST, '"lang" must be a language code such as "en" or "fr".')
    return value.lower()


def check_from_body(body: Any) -> dict:
    """Validate a POST /check body and return the result as a dict."""
    if not isinstance(body, dict):
        raise ApiError(HTTPStatus.BAD_REQUEST, "The body must be a JSON object.")
    ingredients = body.get("ingredients", "")
    if not isinstance(ingredients, str):
        raise ApiError(HTTPStatus.BAD_REQUEST, '"ingredients" must be a string.')
    result = check(
        ingredients,
        labels=_string_list(body, "labels"),
        additives=_string_list(body, "additives"),
        tags=_string_list(body, "tags"),
    )
    return result.to_dict(_language(body.get("lang")))


def _tags(product: dict, key: str) -> list[str]:
    """The string items of an Open Food Facts tag list (anything else is ignored)."""
    value = product.get(key)
    return [v for v in value if isinstance(v, str)] if isinstance(value, list) else []


def check_barcode(code: str, lang: str | None, fetch: Fetch) -> dict:
    """Look ``code`` up with ``fetch`` and return the result as a dict."""
    if not _BARCODE.fullmatch(code):
        raise ApiError(HTTPStatus.BAD_REQUEST, "A barcode is 8 to 14 digits.")
    language = _language(lang)
    product = fetch(code)
    if product is None:
        raise ApiError(HTTPStatus.NOT_FOUND, f"Product {code} was not found on Open Food Facts.")
    ingredients = product.get("ingredients_text")
    result = check(
        ingredients if isinstance(ingredients, str) else "",
        labels=_tags(product, "labels_tags"),
        additives=_tags(product, "additives_tags"),
        tags=_tags(product, "ingredients_tags"),
    )
    return result.to_dict(language)


def make_handler(fetch: Fetch = fetch_product) -> type[BaseHTTPRequestHandler]:
    """Build the request handler class; ``fetch`` looks up a barcode (replaceable in tests)."""

    class Handler(BaseHTTPRequestHandler):
        server_version = f"openhalal-server/{__version__}"
        protocol_version = "HTTP/1.1"
        wbufsize = 65536  # headers and body leave in one write; the server flushes after each request
        disable_nagle_algorithm = True
        timeout = CLIENT_TIMEOUT

        def _send(self, status: HTTPStatus, payload: dict) -> None:
            data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            if self.close_connection:
                self.send_header("Connection", "close")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(data)

        def send_error(self, code: int, message: str | None = None, explain: str | None = None) -> None:
            """Errors of the standard library (unknown method, broken request line) are JSON as well."""
            self.close_connection = True
            status = HTTPStatus(code)
            self._send(status, {"error": message or status.phrase})

        def _drop_body(self) -> None:
            """Close after a request whose body is not read: its bytes must not be taken for the next request."""
            if self.headers.get("Content-Length", "0") != "0" or "Transfer-Encoding" in self.headers:
                self.close_connection = True

        def _read_body(self) -> Any:
            length_text = self.headers.get("Content-Length", "")
            if not _LENGTH.fullmatch(length_text) or "Transfer-Encoding" in self.headers:
                self.close_connection = True
                raise ApiError(HTTPStatus.LENGTH_REQUIRED, "Send a Content-Length header.")
            length = int(length_text)
            if length > MAX_BODY_BYTES:
                self.close_connection = True
                raise ApiError(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, f"The body is larger than {MAX_BODY_BYTES} bytes.")
            try:
                raw = self.rfile.read(length)
            except TimeoutError as error:
                self.close_connection = True
                raise ApiError(HTTPStatus.REQUEST_TIMEOUT, "The body did not arrive in time.") from error
            try:
                return json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, ValueError, RecursionError) as error:
                raise ApiError(HTTPStatus.BAD_REQUEST, "The body is not valid UTF-8 JSON.") from error

        def _handle(self, action: Callable[[], dict]) -> None:
            try:
                self._send(HTTPStatus.OK, action())
            except ApiError as error:
                self._send(error.status, {"error": error.message})
            except Exception as error:  # noqa: BLE001 - never leak internals to the caller
                sys.stderr.write(f"unexpected error: {type(error).__name__}\n")  # the type only: messages may hold request data
                self.close_connection = True
                self._send(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": "Internal error."})

        def do_GET(self) -> None:
            self._drop_body()
            parsed = urllib.parse.urlsplit(self.path)
            if parsed.path == "/health":
                self._handle(lambda: {"status": "ok", "version": __version__})
            elif parsed.path.startswith("/check/"):
                code = urllib.parse.unquote(parsed.path[len("/check/"):])
                lang = urllib.parse.parse_qs(parsed.query).get("lang", [None])[0]
                self._handle(lambda: check_barcode(code, lang, fetch))
            else:
                self._send(HTTPStatus.NOT_FOUND, {"error": "Not found."})

        def do_POST(self) -> None:
            if urllib.parse.urlsplit(self.path).path == "/check":
                self._handle(lambda: check_from_body(self._read_body()))
            else:
                self._drop_body()
                self._send(HTTPStatus.NOT_FOUND, {"error": "Not found."})

        def log_message(self, format: str, *args: Any) -> None:
            sys.stderr.write(f"{self.address_string()} {format % args}\n")  # the request line only, never the body

    return Handler


def make_server(host: str, port: int, fetch: Fetch = fetch_product) -> ThreadingHTTPServer:
    """Create the server without starting it (port 0 picks a free port)."""
    server = ThreadingHTTPServer((host, port), make_handler(fetch))
    server.daemon_threads = True
    return server


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="HTTP service for OpenHalal ingredient screening.")
    parser.add_argument("--host", default="127.0.0.1", help="address to listen on (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8000, help="port to listen on (default: 8000)")
    args = parser.parse_args(argv)
    server = make_server(args.host, args.port)
    print(f"openhalal-server {__version__} listening on http://{args.host}:{server.server_address[1]}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
