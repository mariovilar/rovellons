"""fetch_oa.py against a local HTTP server standing in for Unpaywall (no internet access)."""
from __future__ import annotations

import http.server
import json
import threading
import urllib.parse

import pytest

import _lib


@pytest.fixture
def server():
    routes: dict[str, tuple[str, bytes]] = {}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802 (stdlib API)
            path = urllib.parse.unquote(urllib.parse.urlparse(self.path).path)
            ctype, body = routes.get(path, ("text/plain", b""))
            self.send_response(200 if path in routes else 404)
            self.send_header("Content-Type", ctype)
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    httpd = http.server.HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{httpd.server_port}"
    yield base, routes
    httpd.shutdown()


def _unpaywall(routes, base, doi, pdf_path, is_oa=True):
    routes[f"/v2/{doi}"] = ("application/json", json.dumps({
        "is_oa": is_oa, "best_oa_location": {"url_for_pdf": base + pdf_path, "license": "cc-by"}}).encode())


def test_fetches_open_pdf_and_updates_note(repo, server):
    base, routes = server
    note = repo.note("open2020test", in_corpus=False, doi="10.1/open")
    repo.note("closed2020test", in_corpus=False, doi="10.1/closed")
    _unpaywall(routes, base, "10.1/open", "/open.pdf")
    _unpaywall(routes, base, "10.1/closed", "/x.pdf", is_oa=False)
    routes["/open.pdf"] = ("application/pdf", b"%PDF-1.4 synthetic")
    res = repo.run("fetch_oa.py", "--email", "test@example.org", "--api-base", base + "/v2/", "--update-notes")
    assert res.returncode == 0, res.stderr
    pdf = repo.root / "literature/pdf/open2020test.pdf"
    assert pdf.read_bytes() == b"%PDF-1.4 synthetic"
    assert repo.lock.read_text(encoding="utf-8") == f"{_lib.sha256(pdf)}  literature/pdf/open2020test.pdf\n"
    meta, _ = _lib.parse_front_matter(note.read_text(encoding="utf-8"))
    assert meta["in_corpus"] is True and meta["access"] == "open (cc-by)"
    assert "closed2020test: no open PDF found (closed)" in res.stdout


def test_landing_page_is_not_saved(repo, server):
    base, routes = server
    repo.note("land2020test", in_corpus=False, doi="10.1/land")
    _unpaywall(routes, base, "10.1/land", "/landing")
    routes["/landing"] = ("text/html", b"<html>paywall</html>")
    res = repo.run("fetch_oa.py", "--email", "t@example.org", "--api-base", base + "/v2/")
    assert "did not return a PDF" in res.stdout
    assert not (repo.root / "literature/pdf/land2020test.pdf").exists()


def test_email_required_for_unpaywall(repo):
    repo.note("open2020test", in_corpus=False, doi="10.1/open")
    res = repo.run("fetch_oa.py", env={"UNPAYWALL_EMAIL": ""})
    assert res.returncode == 2 and "e-mail is required" in res.stderr
