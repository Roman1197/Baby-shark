from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.fs import client
from app.domain.notifications import is_valid_timezone
from starlette.middleware.gzip import GZipMiddleware

from app.http_cache import ETagMiddleware
from app.observability import init_error_reporting
from app.routers import account, admin, auth, care, me, notifications, parent, webhooks
from app.services.baby_service import request_timezone

settings = get_settings()
init_error_reporting("api")

# Production must not start with development secrets (see Settings.production_problems).
if settings.is_prod and (problems := settings.production_problems()):
    raise RuntimeError("Refusing to start in production:\n  - " + "\n  - ".join(problems))

_docs = settings.expose_docs if settings.expose_docs is not None else not settings.is_prod

app = FastAPI(
    title="Baby Shark API: First-Year Development (Weeks 0–52)",
    version="0.1.0",
    description="Week-by-week guidance, daily activities and milestones for infants aged 0–12 months.",
    docs_url="/docs" if _docs else None,
    redoc_url="/redoc" if _docs else None,
    openapi_url="/openapi.json" if _docs else None,
)

class TimezoneMiddleware:
    """Reads the app's X-Timezone header (an IANA name such as Asia/Jerusalem) for this request."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        tz = next((v.decode("latin-1") for k, v in scope.get("headers", []) if k == b"x-timezone"), None)
        token = request_timezone.set(tz if tz and len(tz) <= 64 and is_valid_timezone(tz) else None)
        try:
            await self.app(scope, receive, send)
        finally:
            request_timezone.reset(token)


app.add_middleware(TimezoneMiddleware)
app.add_middleware(ETagMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["ETag"],
)
# Smaller responses through Firebase Hosting, whose transfer is what costs money first (after the free tier).
app.add_middleware(GZipMiddleware, minimum_size=1024)

app.include_router(auth.router)
app.include_router(me.router)
app.include_router(notifications.router)
app.include_router(parent.router)
app.include_router(care.router)
app.include_router(admin.router)
app.include_router(webhooks.router)
app.include_router(account.router)


@app.get("/health", tags=["meta"])
async def health() -> dict[str, str]:
    """Liveness: the process is up. Does not touch the database."""
    return {"status": "ok"}


@app.get("/health/ready", tags=["meta"])
async def ready() -> dict[str, str]:
    """Readiness: the database answers. Use this for deploy checks and uptime monitors."""
    try:
        await client().collection("_counters").document("users").get()
    except Exception:
        raise HTTPException(503, "database unavailable")
    return {"status": "ready"}
