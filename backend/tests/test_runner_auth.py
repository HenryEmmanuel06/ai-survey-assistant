"""Browser-session credential injection for research sessions."""
import asyncio

from app.research.runner import _authenticate_browser


class _FakeContext:
    def __init__(self):
        self.headers = None
        self.cookies = None

    async def set_extra_http_headers(self, headers):
        self.headers = headers

    async def add_cookies(self, cookies):
        self.cookies = cookies


def test_authenticate_browser_injects_header_and_https_cookie():
    ctx = _FakeContext()
    asyncio.run(_authenticate_browser(
        ctx, "tok-abc", ["https://app.prolificss.com"], "prolific_session"))

    assert ctx.headers == {"Authorization": "Bearer tok-abc"}
    assert len(ctx.cookies) == 1
    c = ctx.cookies[0]
    assert c["name"] == "prolific_session"
    assert c["value"] == "tok-abc"
    assert c["url"] == "https://app.prolificss.com"
    assert c["secure"] is True
    assert c["httpOnly"] is True


def test_authenticate_browser_http_origin_insecure_cookie():
    ctx = _FakeContext()
    asyncio.run(_authenticate_browser(ctx, "tok", ["http://localhost:3000"], "session_token"))
    assert ctx.cookies[0]["secure"] is False


def test_authenticate_browser_multiple_origins():
    ctx = _FakeContext()
    asyncio.run(_authenticate_browser(
        ctx, "tok", ["https://prolificss.com", "https://app.prolificss.com"], "session_token"))
    assert {c["url"] for c in ctx.cookies} == {
        "https://prolificss.com", "https://app.prolificss.com"}
