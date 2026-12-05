"""Firestore emulator helpers for the API tests (they run when FIRESTORE_EMULATOR_HOST is set, as in CI)."""

import os

EMULATOR = os.environ.get("FIRESTORE_EMULATOR_HOST")
SKIP_REASON = "FIRESTORE_EMULATOR_HOST not set (start the Firestore emulator)"


async def reset_firestore() -> None:
    """Empty the emulator's database and drop the cached client (each test module runs its own event loop)."""
    import httpx

    from app import fs

    project = fs.client().project
    fs.client.cache_clear()
    async with httpx.AsyncClient() as http:
        r = await http.delete(f"http://{EMULATOR}/emulator/v1/projects/{project}/databases/(default)/documents")
        r.raise_for_status()
