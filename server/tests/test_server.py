"""Run the shared cases of tests/cases.json through the HTTP API, and test the API's own rules."""
import http.client
import json
import socket
import threading
import urllib.error
from pathlib import Path

import openhalal_server as srv
import pytest
from openhalal import check

CASES = json.loads((Path(__file__).resolve().parents[2] / "tests" / "cases.json").read_text(encoding="utf-8"))

PRODUCTS = {
    "3103220009208": {
        "product_name": "Test sweets",
        "ingredients_text": "sugar, pork gelatin",
        "labels_tags": [],
        "additives_tags": [],
        "ingredients_tags": [],
    },
    "3017620422003": {
        "product_name": "Certified sweets",
        "ingredients_text": "sugar, salt",
        "labels_tags": ["en:halal"],
    },
    "5000112637922": {"product_name": "Odd data", "ingredients_text": None, "labels_tags": "en:halal", "additives_tags": [1, "en:e120"]},
}


def fake_fetch(code):
    if code == "99999999":
        raise srv.ApiError(srv.HTTPStatus.BAD_GATEWAY, "Open Food Facts could not be reached.")
    return PRODUCTS.get(code)


@pytest.fixture(scope="module")
def base():
    server = srv.make_server("127.0.0.1", 0, fake_fetch)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield server.server_address[1]
    server.shutdown()
    server.server_close()
    thread.join(timeout=5)


@pytest.fixture(scope="module")
def conn(base):
    connection = http.client.HTTPConnection("127.0.0.1", base, timeout=10)
    yield connection
    connection.close()


def call(conn, method, path, body=None, headers=None):
    """Send a request on the shared keep-alive connection; return (status, headers, parsed JSON)."""
    if isinstance(body, (dict, list, str)) and not isinstance(body, bytes):
        body = json.dumps(body).encode("utf-8")
    conn.request(method, path, body=body, headers=headers or {})
    response = conn.getresponse()
    raw = response.read()
    return response.status, response, json.loads(raw.decode("utf-8"))


def post(conn, payload):
    return call(conn, "POST", "/check", payload, {"Content-Type": "application/json"})


@pytest.mark.parametrize("case", CASES, ids=[c["name"] for c in CASES])
def test_shared_case_through_the_api(conn, case):
    status, _, data = post(
        conn,
        {
            "ingredients": case.get("ingredients", ""),
            "labels": case.get("labels", []),
            "additives": case.get("additives", []),
            "tags": case.get("tags", []),
        },
    )
    assert status == 200
    assert data["verdict"] == case["expect"], data
    if "reasons" in case:
        assert len(data["reasons"]) == case["reasons"], data
    if "found" in case:
        assert sorted(r["found"] for r in data["reasons"]) == sorted(case["found"]), data
    if "rules" in case:
        assert sorted(r["rule"] for r in data["reasons"]) == sorted(case["rules"]), data


def test_response_is_result_to_dict(conn):
    status, response, data = post(conn, {"ingredients": "sugar, pork gelatin, E120", "lang": "fr"})
    assert status == 200
    assert data == check("sugar, pork gelatin, E120").to_dict("fr")
    assert response.getheader("Content-Type") == "application/json; charset=utf-8"
    assert data["reasons"][0]["explanation"] != check("sugar, pork gelatin").to_dict("en")["reasons"][0]["explanation"]


def test_every_field_is_optional(conn):
    status, _, data = post(conn, {})
    assert (status, data) == (200, check("").to_dict("en"))
    assert data["verdict"] == "unknown"


def test_non_ascii_ingredients_round_trip(conn):
    status, _, data = post(conn, {"ingredients": "سكر، جيلاتين الخنزير"})
    assert status == 200
    assert data == check("سكر، جيلاتين الخنزير").to_dict("en")
    assert data["verdict"] == "haram"


def test_halal_label_is_passed_on(conn):
    _, _, plain = post(conn, {"ingredients": "sugar, salt"})
    _, _, certified = post(conn, {"ingredients": "sugar, salt", "labels": ["en:halal"]})
    assert plain["verdict"] == "no_forbidden"
    assert certified["verdict"] == "halal_certified"


@pytest.mark.parametrize(
    "payload, fragment",
    [
        ([], "JSON object"),
        ("text", "JSON object"),
        ({"ingredients": 5}, "ingredients"),
        ({"labels": "en:halal"}, "labels"),
        ({"additives": [1]}, "additives"),
        ({"tags": {"a": "b"}}, "tags"),
        ({"labels": ["x"] * 1001}, "labels"),
        ({"lang": 3}, "lang"),
        ({"lang": "english please"}, "lang"),
    ],
)
def test_bad_fields_are_refused_with_400(conn, payload, fragment):
    status, _, data = post(conn, payload)
    assert status == 400
    assert fragment in data["error"]


@pytest.mark.parametrize("raw", [b"", b"{not json", b"\xff\xfe\x00", b'{"ingredients": "a",}'])
def test_invalid_json_is_refused_with_400(conn, raw):
    status, _, data = call(conn, "POST", "/check", raw)
    assert status == 400
    assert "JSON" in data["error"]


def test_too_large_body_is_refused_and_the_connection_closed(base):
    connection = http.client.HTTPConnection("127.0.0.1", base, timeout=10)
    try:
        connection.putrequest("POST", "/check")
        connection.putheader("Content-Length", str(srv.MAX_BODY_BYTES + 1))
        connection.endheaders()
        response = connection.getresponse()
        assert response.status == 413
        assert "larger" in json.loads(response.read())["error"]
        assert response.getheader("Connection") == "close"
    finally:
        connection.close()


def test_body_at_the_limit_is_accepted(conn):
    filler = "sugar, " * 100
    status, _, data = post(conn, {"ingredients": filler})
    assert status == 200 and data["verdict"] == "no_forbidden"


def test_missing_content_length_is_refused(base):
    connection = http.client.HTTPConnection("127.0.0.1", base, timeout=10)
    try:
        connection.putrequest("POST", "/check")
        connection.endheaders()
        response = connection.getresponse()
        assert response.status == 411
        assert response.getheader("Connection") == "close"
    finally:
        connection.close()


def test_health(conn):
    status, _, data = call(conn, "GET", "/health")
    assert status == 200
    assert data["status"] == "ok"


@pytest.mark.parametrize("method, path", [("GET", "/"), ("GET", "/nothing"), ("POST", "/check/123"), ("POST", "/health"), ("GET", "/check")])
def test_unknown_routes_are_404(conn, method, path):
    status, _, data = call(conn, method, path, b"" if method == "POST" else None, {"Content-Length": "0"} if method == "POST" else None)
    assert status == 404, (method, path, data)
    assert "error" in data


def test_barcode_lookup(conn):
    status, _, data = call(conn, "GET", "/check/3103220009208")
    assert status == 200
    assert data == check("sugar, pork gelatin").to_dict("en")
    assert data["verdict"] == "haram"


def test_barcode_lookup_uses_labels_and_language(conn):
    status, _, data = call(conn, "GET", "/check/3017620422003?lang=fr")
    assert status == 200
    assert data == check("sugar, salt", labels=["en:halal"]).to_dict("fr")
    assert data["verdict"] == "halal_certified"


def test_barcode_lookup_ignores_odd_product_data(conn):
    status, _, data = call(conn, "GET", "/check/5000112637922")
    assert status == 200
    assert data == check("", additives=["en:e120"]).to_dict("en")


def test_unknown_barcode_is_404(conn):
    status, _, data = call(conn, "GET", "/check/12345678")
    assert status == 404
    assert "12345678" in data["error"]


@pytest.mark.parametrize("code", ["abc", "1234567", "123456789012345", "1234567a", "%2e%2e%2fetc"])
def test_bad_barcode_is_400_and_never_looked_up(conn, code):
    status, _, data = call(conn, "GET", f"/check/{code}")
    assert status == 400
    assert "digits" in data["error"]


def test_bad_language_in_a_lookup_is_400(conn):
    status, _, _ = call(conn, "GET", "/check/3103220009208?lang=../x")
    assert status == 400


def test_upstream_failure_is_502(conn):
    status, _, data = call(conn, "GET", "/check/99999999")
    assert status == 502
    assert "Open Food Facts" in data["error"]


def test_unexpected_error_is_500_without_details(base, monkeypatch):
    def boom(*args, **kwargs):
        raise RuntimeError("secret internal detail")

    monkeypatch.setattr(srv, "check", boom)
    connection = http.client.HTTPConnection("127.0.0.1", base, timeout=10)
    try:
        status, _, data = post(connection, {"ingredients": "sugar"})
    finally:
        connection.close()
    assert status == 500
    assert data == {"error": "Internal error."}


def test_fetch_product_reuses_from_barcode(monkeypatch):
    seen = []

    def fake_from_barcode(code):
        seen.append(code)
        return {"ingredients_text": "sugar"}

    monkeypatch.setattr(srv, "from_barcode", fake_from_barcode)
    assert srv.fetch_product("3017620422003") == {"ingredients_text": "sugar"}
    assert seen == ["3017620422003"]


def test_fetch_product_unknown_product_is_none(monkeypatch):
    def not_found(code):
        raise SystemExit(f"Product {code} not found on Open Food Facts.")  # what the command line does

    monkeypatch.setattr(srv, "from_barcode", not_found)
    assert srv.fetch_product("3017620422003") is None


@pytest.mark.parametrize(
    "error, expected",
    [
        (urllib.error.HTTPError("u", 404, "nf", {}, None), None),
        (urllib.error.HTTPError("u", 500, "boom", {}, None), srv.HTTPStatus.BAD_GATEWAY),
        (urllib.error.URLError("no network"), srv.HTTPStatus.BAD_GATEWAY),
        (TimeoutError(), srv.HTTPStatus.BAD_GATEWAY),
        (json.JSONDecodeError("bad", "x", 0), srv.HTTPStatus.BAD_GATEWAY),
        (KeyError("product"), srv.HTTPStatus.BAD_GATEWAY),
    ],
)
def test_fetch_product_errors(monkeypatch, error, expected):
    def fail(code):
        raise error

    monkeypatch.setattr(srv, "from_barcode", fail)
    if expected is None:
        assert srv.fetch_product("3017620422003") is None
    else:
        with pytest.raises(srv.ApiError) as raised:
            srv.fetch_product("3017620422003")
        assert raised.value.status == expected


def test_default_lookup_never_leaves_the_machine_in_the_tests(monkeypatch):
    """A route built with the real lookup still ends in from_barcode, which is stubbed here."""
    monkeypatch.setattr(srv, "from_barcode", lambda code: {"ingredients_text": "pork", "labels_tags": []})
    server = srv.make_server("127.0.0.1", 0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    connection = http.client.HTTPConnection("127.0.0.1", server.server_address[1], timeout=10)
    try:
        status, _, data = call(connection, "GET", "/check/3017620422003")
    finally:
        connection.close()
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
    assert status == 200 and data["verdict"] == "haram"


def test_server_listens_on_localhost_by_default(monkeypatch):
    seen = {}

    def capture(host, port, *args):
        seen.update(host=host, port=port)
        raise SystemExit

    monkeypatch.setattr(srv, "make_server", capture)
    with pytest.raises(SystemExit):
        srv.main([])
    assert seen == {"host": "127.0.0.1", "port": 8000}


def raw_exchange(port, data):
    """Send raw bytes and return everything the server answers until it closes the connection."""
    received = b""
    with socket.create_connection(("127.0.0.1", port), timeout=10) as connection:
        connection.sendall(data)
        while chunk := connection.recv(65536):
            received += chunk
    return received


HIDDEN = b"GET /health HTTP/1.1\r\nHost: x\r\n\r\n"


@pytest.mark.parametrize(
    "first",
    [
        b"POST /nope HTTP/1.1\r\nHost: x\r\nContent-Length: %d\r\n\r\n" % len(HIDDEN),
        b"GET /check/123 HTTP/1.1\r\nHost: x\r\nContent-Length: %d\r\n\r\n" % len(HIDDEN),
        b"POST /check HTTP/1.1\r\nHost: x\r\nContent-Length: 2\r\nTransfer-Encoding: chunked\r\n\r\n",
    ],
    ids=["unknown route", "GET with a body", "chunked"],
)
def test_a_body_is_never_read_as_the_next_request(base, first):
    answer = raw_exchange(base, first + HIDDEN)
    assert answer.count(b"HTTP/1.1 ") == 1, answer
    assert b'"status": "ok"' not in answer


@pytest.mark.parametrize("length", [b"\xb2", b"-1", b"9" * 5000, b"1e3", b""])
def test_odd_content_length_is_411(base, length):
    answer = raw_exchange(base, b"POST /check HTTP/1.1\r\nHost: x\r\nContent-Length: " + length + b"\r\n\r\n")
    assert answer.startswith(b"HTTP/1.1 411 "), answer


def test_deeply_nested_json_is_400(conn):
    status, _, data = call(conn, "POST", "/check", b"[" * 90_000)
    assert status == 400 and "JSON" in data["error"]


@pytest.mark.parametrize("method", ["PUT", "DELETE", "OPTIONS"])
def test_other_methods_answer_in_json(base, method):
    connection = http.client.HTTPConnection("127.0.0.1", base, timeout=10)
    try:
        status, response, data = call(connection, method, "/check")
    finally:
        connection.close()
    assert status == 501 and method in data["error"]
    assert response.getheader("Content-Type") == "application/json; charset=utf-8"


def test_a_stalled_client_gives_its_thread_back(monkeypatch):
    monkeypatch.setattr(srv, "CLIENT_TIMEOUT", 0.3)
    server = srv.make_server("127.0.0.1", 0, fake_fetch)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        answer = raw_exchange(
            server.server_address[1],
            b"POST /check HTTP/1.1\r\nHost: x\r\nContent-Length: 50\r\n\r\n{",
        )
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
    assert answer.startswith(b"HTTP/1.1 408 "), answer
