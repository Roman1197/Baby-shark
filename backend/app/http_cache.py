"""ETag / 304 for GET JSON responses (pure ASGI, no extra dependency).

The app's GET responses are per parent, so they are marked ``private, no-cache``: Cloudflare never stores
them, and a client must revalidate. A client that sends back ``If-None-Match`` with the ETag it holds
gets ``304 Not Modified`` with no body when nothing changed. That saves the phone's data and the time to
download and parse a full Roadmap.
"""

from __future__ import annotations

import hashlib

from starlette.types import ASGIApp, Message, Receive, Scope, Send


def etag_for(body: bytes) -> str:
    return '"' + hashlib.blake2b(body, digest_size=16).hexdigest() + '"'


def _matches(if_none_match: str, etag: str) -> bool:
    candidates = [c.strip().removeprefix("W/") for c in if_none_match.split(",")]
    return etag in candidates or "*" in candidates


class ETagMiddleware:
    def __init__(self, app: ASGIApp, max_body_bytes: int = 2_000_000) -> None:
        self.app = app
        self.max_body_bytes = max_body_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["method"] != "GET":
            await self.app(scope, receive, send)
            return

        if_none_match = ""
        for k, v in scope.get("headers", []):
            if k == b"if-none-match":
                if_none_match = v.decode("latin-1")

        start: Message | None = None
        chunks: list[bytes] = []
        size = 0
        passthrough = False

        async def capture(message: Message) -> None:
            nonlocal start, size, passthrough
            if passthrough:
                await send(message)
                return
            if message["type"] == "http.response.start":
                headers = {k.lower(): v for k, v in message.get("headers", [])}
                json_ok = message["status"] == 200 and headers.get(b"content-type", b"").startswith(b"application/json")
                if not json_ok:
                    passthrough = True
                    await send(message)
                    return
                start = message
                return
            if message["type"] == "http.response.body":
                chunks.append(message.get("body", b""))
                size += len(chunks[-1])
                if size > self.max_body_bytes:  # too large to hash: stream what we have unchanged
                    passthrough = True
                    assert start is not None
                    await send(start)
                    await send({"type": "http.response.body", "body": b"".join(chunks), "more_body": message.get("more_body", False)})
                    return
                if message.get("more_body", False):
                    return
                assert start is not None
                body = b"".join(chunks)
                etag = etag_for(body)
                headers = [(k, v) for k, v in start.get("headers", []) if k.lower() not in (b"etag", b"content-length")]
                if not any(k.lower() == b"cache-control" for k, _ in headers):
                    headers.append((b"cache-control", b"private, no-cache"))
                headers.append((b"etag", etag.encode()))
                if if_none_match and _matches(if_none_match, etag):
                    await send({"type": "http.response.start", "status": 304, "headers": headers})
                    await send({"type": "http.response.body", "body": b""})
                    return
                headers.append((b"content-length", str(len(body)).encode()))
                await send({"type": "http.response.start", "status": 200, "headers": headers})
                await send({"type": "http.response.body", "body": body})
                return
            await send(message)

        await self.app(scope, receive, capture)
