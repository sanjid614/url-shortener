import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app import create_app, valid_url  # noqa: E402


@pytest.fixture
def c(tmp_path):
    return create_app(tmp_path / "t.db").test_client()


@pytest.mark.parametrize("u", ["https://example.com", "http://a.b/c?d=1#e"])
def test_valid(u):
    assert valid_url(u)


@pytest.mark.parametrize("u", ["javascript:alert(1)", "data:text/html,x", "file:///etc/passwd", "ftp://x.y", "example.com", "", "https://", "https://a b.com", None, 5, "https://x.com/" + "a" * 2100])
def test_invalid(u):
    assert not valid_url(u)


def test_create_and_redirect_and_count(c):
    r = c.post("/api/links", json={"url": "https://example.com/long"})
    assert r.status_code == 201
    code = r.get_json()["code"]
    assert len(code) == 7
    for _ in range(3):
        resp = c.get("/" + code)
        assert resp.status_code == 302 and resp.headers["Location"] == "https://example.com/long"
    s = c.get(f"/api/links/{code}").get_json()
    assert s["clicks"] == 3 and s["last_click"]


def test_custom_code_rules(c):
    assert c.post("/api/links", json={"url": "https://a.io", "code": "mylink"}).status_code == 201
    assert c.post("/api/links", json={"url": "https://b.io", "code": "mylink"}).status_code == 409
    for bad in ["ab", "has space", "api", "API", "x" * 40, "ö-ä", 7]:
        assert c.post("/api/links", json={"url": "https://a.io", "code": bad}).status_code == 400, bad


def test_rejects_bad_urls_and_bodies(c):
    assert c.post("/api/links", json={"url": "javascript:alert(1)"}).status_code == 400
    assert c.post("/api/links", json={}).status_code == 400
    assert c.post("/api/links", data="not json", content_type="text/plain").status_code == 400
    assert c.post("/api/links", json={"url": 5}).status_code == 400


def test_unknown_and_reserved(c):
    assert c.get("/nope123").status_code == 404
    assert c.get("/api/links/nope123").status_code == 404
    assert c.get("/health").get_json() == {"status": "ok"}
    assert c.get("/").status_code == 200


def test_codes_are_unique(c):
    codes = {c.post("/api/links", json={"url": "https://x.com"}).get_json()["code"] for _ in range(100)}
    assert len(codes) == 100
