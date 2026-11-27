from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.routers import admin, auth, me, notifications, parent, webhooks

app = FastAPI(
    title="Baby Shark API: First-Year Development (Weeks 0–52)",
    version="0.1.0",
    description="Week-by-week guidance, daily activities and milestones for infants aged 0–12 months.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(me.router)
app.include_router(notifications.router)
app.include_router(parent.router)
app.include_router(admin.router)
app.include_router(webhooks.router)


@app.get("/health", tags=["meta"])
async def health() -> dict[str, str]:
    return {"status": "ok"}
