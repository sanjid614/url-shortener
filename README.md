# url-shortener

A small link shortener with click counting, built with Flask and SQLite. Create a short link, share it, and see how many times it was opened.

## Features

- `POST /api/links` creates a short code (7 random letters/digits, from Python's `secrets`) or uses a custom one
- `GET /<code>` redirects (HTTP 302) and counts the click with a timestamp
- `GET /api/links/<code>` returns the target, creation time, click count and last click
- Small web form at `/`
- Docker image served with gunicorn

## Safety choices

- Only absolute `http` and `https` URLs are accepted, so `javascript:`, `data:` and `file:` links are refused.
- Custom codes are 3 to 32 letters, digits, `-` or `_`, and reserved names such as `api` cannot be taken.
- The database uses parameterised queries only. The web page writes results with `textContent`, never `innerHTML`.

## Run it

```bash
pip install -r requirements.txt
python3 app.py                         # http://localhost:5002
python3 -m pytest
```

```bash
curl -X POST localhost:5002/api/links -H 'Content-Type: application/json' \
     -d '{"url": "https://www.jamk.fi", "code": "jamk"}'
curl -i localhost:5002/jamk
curl localhost:5002/api/links/jamk
```

With Docker:

```bash
docker build -t url-shortener .
docker run -p 8000:8000 -v shortener-data:/data url-shortener
```

(I have tested it with the Flask test client; the Docker build was not run in my build environment.)

## Tests

18 test cases cover URL validation (including dangerous schemes), redirects and click counts, custom code rules, error responses and uniqueness of 100 generated codes.

## Limits: this is a learning project

- No accounts, so anyone who can reach the API can create links. Don't expose it publicly as it is.
- No rate limiting, no expiry, no abuse or malware checks on target URLs. A public shortener needs all three.
- SQLite is fine for one small server; a busy service would use PostgreSQL and a cache.
- Clicks are counted per request, including bots and link previews.

## Licence

MIT
