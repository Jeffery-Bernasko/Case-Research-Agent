from __future__ import annotations
import asyncio
import hashlib
from dataclasses import dataclass
from typing import Optional

import aiohttp


@dataclass
class FetchResult:
    url: str
    status: int
    text: str
    error: Optional[str] = None


def _ua() -> str:
    return "CaseAgent/1.0 (+https://localhost) Python aiohttp"


async def _fetch_one(session: aiohttp.ClientSession, url: str, sem: asyncio.Semaphore, timeout_s: int) -> FetchResult:
    async with sem:
        try:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=timeout_s)) as r:
                txt = await r.text(errors="ignore")
                return FetchResult(url=url, status=r.status, text=txt)
        except Exception as e:
            return FetchResult(url=url, status=0, text="", error=str(e))


async def fetch_many(urls: list[str], concurrency: int = 6, timeout_s: int = 20) -> list[FetchResult]:
    sem = asyncio.Semaphore(concurrency)
    headers = {"User-Agent": _ua()}

    async with aiohttp.ClientSession(headers=headers) as session:
        tasks = [_fetch_one(session, u, sem, timeout_s) for u in urls]
        return await asyncio.gather(*tasks)


def fetch_many_sync(urls: list[str], concurrency: int = 6, timeout_s: int = 20) -> list[FetchResult]:
    """Call async fetch from normal (sync) pipeline code."""
    return asyncio.run(fetch_many(urls, concurrency=concurrency, timeout_s=timeout_s))
