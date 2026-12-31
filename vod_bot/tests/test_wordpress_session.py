"""wordpress.py の接続設定（_session）と日付計算のユニットテスト。"""

import http.server
import logging
import threading
from datetime import date

import pytest
import requests

import wordpress


@pytest.fixture(autouse=True)
def _wp_env(monkeypatch):
    """WordPress の接続情報をテスト用の値にする。"""
    monkeypatch.setenv("WP_USER", "u")
    monkeypatch.setenv("WP_APP_PASSWORD", "p")
    for name in ("WP_BASIC_USER", "WP_BASIC_PASSWORD", "WP_BUILD_TOKEN"):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture
def server():
    """/redirect は転送、それ以外は403を返すサーバー。受け取ったパスを記録する。"""
    seen: list[str] = []

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            seen.append(self.path)
            if self.path == "/redirect":
                self.send_response(301)
                self.send_header("Location", "/moved")
            else:
                self.send_response(403)
                self.send_header("cf-ray", "abc-NRT")
            self.send_header("Content-Length", "0")
            self.end_headers()

        def log_message(self, *_args):
            pass

    httpd = http.server.HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_port}", seen
    httpd.shutdown()


@pytest.mark.parametrize("wp_auth", [False, True])
def test_build_token_is_sent_for_read_and_write(monkeypatch, wp_auth):
    monkeypatch.setenv("WP_BUILD_TOKEN", " secret ")
    assert wordpress._session(wp_auth=wp_auth).headers["x-build-token"] == "secret"


@pytest.mark.parametrize("value", [None, "", " "])
def test_build_token_is_omitted_when_unset(monkeypatch, value):
    """未登録のGitHub Secretは空文字で渡るため、空文字も未設定として扱う。"""
    if value is not None:
        monkeypatch.setenv("WP_BUILD_TOKEN", value)
    assert "x-build-token" not in wordpress._session().headers


def test_redirect_is_not_followed(server):
    base, seen = server
    with pytest.raises(requests.TooManyRedirects):
        wordpress._session().get(f"{base}/redirect", timeout=5)
    assert seen == ["/redirect"]


def test_forbidden_logs_ray_without_secret(monkeypatch, server, caplog):
    monkeypatch.setenv("WP_BUILD_TOKEN", "very-secret")
    with caplog.at_level(logging.ERROR):
        resp = wordpress._session().get(f"{server[0]}/posts", timeout=5)
    assert resp.status_code == 403
    assert "cf-ray=abc-NRT" in caplog.text
    assert "very-secret" not in caplog.text


@pytest.mark.parametrize(
    ("day", "expected"),
    [
        (date(2026, 12, 31), date(2026, 11, 30)),
        (date(2027, 3, 30), date(2027, 2, 28)),
        (date(2028, 3, 31), date(2028, 2, 29)),
        (date(2027, 1, 31), date(2026, 12, 31)),
        (date(2026, 6, 15), date(2026, 5, 15)),
    ],
)
def test_one_month_before(day, expected):
    assert wordpress._one_month_before(day) == expected
