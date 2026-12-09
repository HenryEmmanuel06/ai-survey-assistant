"""Playwright browser session lifecycle management."""
from __future__ import annotations

import asyncio
import contextlib
import uuid
from dataclasses import dataclass, field
from pathlib import Path

from playwright.async_api import Browser, BrowserContext, Page, async_playwright

from app.automation.domain_guard import DomainGuard
from app.core.config import get_settings
from app.core.logging import get_logger

log = get_logger(__name__)

SCREENSHOT_DIR = Path(__file__).resolve().parents[2] / "screenshots"


@dataclass
class BrowserSession:
    id: str
    browser: Browser
    context: BrowserContext
    page: Page
    paused: asyncio.Event = field(default_factory=asyncio.Event)
    terminated: bool = False

    async def pause(self) -> None:
        self.paused.set()

    async def resume(self) -> None:
        self.paused.clear()

    async def check_pause(self) -> None:
        while self.paused.is_set() and not self.terminated:
            await asyncio.sleep(0.2)


class SessionManager:
    """Launches Chromium sessions bounded by MAX_CONCURRENT_SESSIONS."""

    def __init__(self) -> None:
        self._pw = None
        self._active: dict[str, BrowserSession] = {}
        self._sem = asyncio.Semaphore(get_settings().max_concurrent_sessions)
        self._lock = asyncio.Lock()

    async def _ensure_playwright(self):
        if self._pw is None:
            self._pw = await async_playwright().start()
        return self._pw

    async def launch(self, guard: DomainGuard) -> BrowserSession:
        s = get_settings()
        await self._sem.acquire()
        try:
            pw = await self._ensure_playwright()
            browser = await pw.chromium.launch(headless=s.browser_headless)
            context = await browser.new_context(
                viewport={"width": 1280, "height": 800},
                ignore_https_errors=True,
            )
            context.set_default_timeout(s.browser_timeout_ms)
            page = await context.new_page()
            await guard.attach(page)
            session = BrowserSession(
                id=str(uuid.uuid4()),
                browser=browser,
                context=context,
                page=page,
            )
            async with self._lock:
                self._active[session.id] = session
            log.info("browser session %s launched", session.id)
            return session
        except Exception:
            self._sem.release()
            raise

    async def close(self, session: BrowserSession) -> None:
        session.terminated = True
        async with self._lock:
            self._active.pop(session.id, None)
        with contextlib.suppress(Exception):
            await session.context.close()
        with contextlib.suppress(Exception):
            await session.browser.close()
        self._sem.release()
        log.info("browser session %s closed", session.id)

    async def shutdown(self) -> None:
        for sess in list(self._active.values()):
            await self.close(sess)
        if self._pw is not None:
            with contextlib.suppress(Exception):
                await self._pw.stop()
            self._pw = None

    def active_count(self) -> int:
        return len(self._active)


async def capture_screenshot(page, job_id: str, label: str) -> str:  # noqa: ANN001
    SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
    path = SCREENSHOT_DIR / f"{job_id}-{label}.png"
    with contextlib.suppress(Exception):
        await page.screenshot(path=str(path), full_page=False)
    return str(path)


manager = SessionManager()
