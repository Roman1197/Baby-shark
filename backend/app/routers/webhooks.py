import hmac
from typing import Annotated

from fastapi import APIRouter, Header, HTTPException, Request, status

from app.config import get_settings
from app.deps import SessionDep
from app.services.subscription_service import handle_revenuecat_webhook

router = APIRouter(prefix="/webhooks", tags=["webhooks"])


@router.post("/revenuecat", status_code=status.HTTP_204_NO_CONTENT)
async def revenuecat(
    request: Request, session: SessionDep, authorization: Annotated[str | None, Header()] = None
) -> None:
    expected = get_settings().revenuecat_webhook_secret
    if not authorization or not hmac.compare_digest(authorization, expected):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Bad webhook secret")
    body = await request.json()
    event = body.get("event") if isinstance(body, dict) else None
    if isinstance(event, dict):
        await handle_revenuecat_webhook(session, event)
