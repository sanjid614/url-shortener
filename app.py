import os
import re
import secrets
import sqlite3
import string
from datetime import datetime, timezone
from urllib.parse import urlparse

from flask import Flask, abort, jsonify, redirect, request, send_from_directory

ALPHABET = string.ascii_letters + string.digits
CODE_RE = re.compile(r"^[A-Za-z0-9_-]{3,32}$")
RESERVED = {"api", "static", "health", "favicon.ico"}
MAX_URL = 2048

SCHEMA = """
CREATE TABLE IF NOT EXISTS links(
  code TEXT PRIMARY KEY, url TEXT NOT NULL, created TEXT NOT NULL, clicks INTEGER NOT NULL DEFAULT 0, last_click TEXT
);
"""


def valid_url(url):
    """Only absolute http(s) URLs with a host are accepted (no javascript:, data:, file: ...)."""
    if not isinstance(url, str) or not url or len(url) > MAX_URL:
        return False
    try:
        p = urlparse(url)
    except ValueError:
        return False
    return p.scheme in ("http", "https") and bool(p.netloc) and " " not in url


def new_code(length=7):
    return "".join(secrets.choice(ALPHABET) for _ in range(length))


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def create_app(db_path=None):
    app = Flask(__name__, static_folder="static")
    path = db_path or os.environ.get("SHORTENER_DB", "links.db")

    def con():
        c = sqlite3.connect(path)
        c.row_factory = sqlite3.Row
        return c

    with con() as c:
        c.executescript(SCHEMA)

    @app.get("/")
    def index():
        return send_from_directory(app.static_folder, "index.html")

    @app.get("/health")
    def health():
        return jsonify(status="ok")

    @app.post("/api/links")
    def create():
        d = request.get_json(silent=True) or {}
        url = (d.get("url") or "").strip() if isinstance(d.get("url"), str) else ""
        if not valid_url(url):
            return jsonify(error="url must be an absolute http or https address"), 400
        custom = d.get("code")
        with con() as c:
            if custom is not None:
                if not isinstance(custom, str) or not CODE_RE.match(custom) or custom.lower() in RESERVED:
                    return jsonify(error="code must be 3-32 letters, digits, - or _ and not reserved"), 400
                try:
                    c.execute("INSERT INTO links(code,url,created) VALUES(?,?,?)", (custom, url, now()))
                except sqlite3.IntegrityError:
                    return jsonify(error="that code is already taken"), 409
                code = custom
            else:
                for _ in range(10):
                    code = new_code()
                    try:
                        c.execute("INSERT INTO links(code,url,created) VALUES(?,?,?)", (code, url, now()))
                        break
                    except sqlite3.IntegrityError:
                        continue
                else:
                    return jsonify(error="could not allocate a code, try again"), 503
        return jsonify(code=code, short_url=request.host_url + code, url=url), 201

    @app.get("/api/links/<code>")
    def stats(code):
        with con() as c:
            r = c.execute("SELECT * FROM links WHERE code=?", (code,)).fetchone()
        if r is None:
            return jsonify(error="not found"), 404
        return jsonify(dict(r))

    @app.get("/<code>")
    def follow(code):
        if code in RESERVED:
            abort(404)
        with con() as c:
            r = c.execute("SELECT url FROM links WHERE code=?", (code,)).fetchone()
            if r is None:
                abort(404)
            c.execute("UPDATE links SET clicks = clicks + 1, last_click = ? WHERE code = ?", (now(), code))
        return redirect(r["url"], code=302)

    return app


if __name__ == "__main__":
    create_app().run(port=5002)
