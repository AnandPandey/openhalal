# OpenHalal HTTP API

A small web service around the Python package, for apps that cannot embed the engine (PHP shops, spreadsheets, no-code tools, a phone app that prefers one HTTP call). It uses the Python standard library only, so there is nothing to install.

The verdicts are the engine's verdicts, with the same explanations. The service never says *halal* without a certification label; see the [main README](../README.md).

## Run it

With Docker, from the repository root:

```bash
docker build -f server/Dockerfile -t openhalal-server .
docker run --rm -p 8000:8000 openhalal-server
```

Without Docker (Python 3.10+):

```bash
python server/openhalal_server.py --port 8000
```

By default the program listens on `127.0.0.1` only. The Docker image listens on `0.0.0.0` inside the container, so publish the port the way you want it reachable (`-p 127.0.0.1:8000:8000` keeps it on your machine). The service has no login and no rate limit: put it behind a reverse proxy before you expose it to the internet.

## Endpoints

### `POST /check`

All fields are optional.

```bash
curl -s localhost:8000/check -H 'Content-Type: application/json' \
  -d '{"ingredients": "sugar, pork gelatin", "labels": [], "additives": [], "tags": [], "lang": "en"}'
```

| Field | Type | Meaning |
|---|---|---|
| `ingredients` | string | the ingredient list as printed, in any supported language |
| `labels` | list of strings | Open Food Facts label tags, e.g. `["en:halal"]` |
| `additives` | list of strings | additive tags, e.g. `["en:e471"]` |
| `tags` | list of strings | Open Food Facts ingredient tags, e.g. `["en:pork-gelatin"]` |
| `lang` | string | language of the explanations (`en`, `fr`); default `en` |

### `GET /check/{barcode}`

Looks the product up on [Open Food Facts](https://world.openfoodfacts.org) and screens it. `?lang=fr` picks the language of the explanations.

```bash
curl -s 'localhost:8000/check/9006403011408'
```

This is the only call that leaves the service; it is the same lookup as `openhalal --barcode`. The barcode must be 8 to 14 digits.

### `GET /health`

Returns `{"status": "ok", "version": "..."}`. The Docker image uses it for its `HEALTHCHECK`.

## Response

The same JSON as `Result.to_dict(lang)`:

```json
{
  "verdict": "haram",
  "certified": false,
  "reasons": [
    {"level": "haram", "found": "pork gelatin", "rule": "pork-gelatin", "explanation": "..."}
  ]
}
```

`verdict` is one of `halal_certified`, `no_forbidden`, `doubtful`, `haram`, `unknown`.

## Errors

Every error is JSON, `{"error": "..."}`.

| Status | When |
|---|---|
| 400 | the body is not UTF-8 JSON, a field has the wrong type, a list has more than 1,000 items, `lang` is not a language code, or the barcode is not 8 to 14 digits |
| 404 | unknown route, or the barcode is not on Open Food Facts |
| 411 | `POST` without a valid `Content-Length` (chunked bodies are not supported) |
| 408 | the body did not arrive within 30 seconds |
| 413 | the body is larger than 100,000 bytes |
| 501 | a method other than `GET` and `POST` |
| 502 | Open Food Facts could not be reached |
| 500 | an unexpected error; the response never contains details |

## Tests

```bash
pip install pytest
python -m pytest -q server/tests
```

The tests start the server on a free local port and send every case of the shared [`tests/cases.json`](../tests/cases.json) through `POST /check`, and compare verdicts, findings and rules exactly as the Python tests do. The barcode route is tested with a fake Open Food Facts, so the tests need no network.
