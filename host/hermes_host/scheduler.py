import asyncio
import time
from typing import Awaitable, Callable

from .memory import StudioStore


class CronScheduler:
    """Background interval job scheduler backed by SQLite."""

    def __init__(self, store: StudioStore, on_trigger: Callable[[str, str], Awaitable[None]]) -> None:
        self.store = store
        self.on_trigger = on_trigger
        self._running = False

    async def run_forever(self, tick_seconds: int = 30) -> None:
        self._running = True
        while self._running:
            now = time.time()
            for job in self.store.list_cron_jobs():
                if not job["enabled"]:
                    continue
                last = job["last_run_at"] or 0
                if now - last >= job["interval_seconds"]:
                    self.store.mark_cron_run(job["id"])
                    await self.on_trigger(job["name"], job["prompt"])
            await asyncio.sleep(tick_seconds)

    def stop(self) -> None:
        self._running = False
