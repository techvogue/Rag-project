import socket
from urllib.parse import urljoin

import aiohttp
from aiohttp.resolver import ThreadedResolver
from fastapi.concurrency import run_in_threadpool

from app.utils.errors import ProcessingError
from app.utils.url_guard import is_public_ip, validate_public_url

MAX_REDIRECTS = 5


class PublicOnlyResolver(ThreadedResolver):
    """The connection uses these exact addresses, so DNS rebinding can't bypass the check."""

    async def resolve(self, host, port=0, family=socket.AF_INET):
        results = await super().resolve(host, port, family)
        if not results or not all(is_public_ip(r["host"]) for r in results):
            raise OSError("Host is not a public address")
        return results


async def download_public_file(url: str, path: str, max_mb: int) -> None:
    """Downloads a user-supplied URL without reaching internal hosts."""
    connector = aiohttp.TCPConnector(resolver=PublicOnlyResolver(), family=socket.AF_INET)
    timeout = aiohttp.ClientTimeout(total=300, connect=10, sock_read=30)
    async with aiohttp.ClientSession(connector=connector, timeout=timeout) as session:
        for _ in range(MAX_REDIRECTS + 1):
            try:
                validate_public_url(url)
            except ValueError as e:
                raise ProcessingError(str(e)) from e
            async with session.get(url, allow_redirects=False) as resp:
                if resp.status in (301, 302, 303, 307, 308):
                    location = resp.headers.get("Location")
                    if not location:
                        raise ProcessingError("The link has an invalid redirect.")
                    url = urljoin(url, location)
                    continue
                if resp.status >= 500:
                    raise RuntimeError(f"Link returned HTTP {resp.status}")  # worth retrying
                if resp.status != 200:
                    raise ProcessingError("The file could not be downloaded.")
                await _save(resp, path, max_mb)
                return
    raise ProcessingError("The link has too many redirects.")


async def _save(resp, path: str, max_mb: int) -> None:
    total = 0
    with open(path, "wb") as f:
        # Count real bytes; Content-Length can be missing or false
        async for chunk in resp.content.iter_chunked(1048576):
            total += len(chunk)
            if total > max_mb * 1024 * 1024:
                raise ProcessingError(f"The file exceeds {max_mb}MB.")
            await run_in_threadpool(f.write, chunk)
