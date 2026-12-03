"""Public account-deletion page, for the store listings (Google Play asks for a web link that works without the
app). It asks for the e-mail, sends a confirmation link, and deletes only after the link is opened and confirmed.
"""

from __future__ import annotations

import html
from typing import Annotated
from urllib.parse import parse_qs

from fastapi import APIRouter, Query, Request
from fastapi.responses import HTMLResponse

from app.deps import SessionDep
from app.i18n import RTL, resolve_locale
from app.i18n.messages import msg
from app.services import account_service
from app.services.rate_limit import check_auth_attempt

router = APIRouter(prefix="/account", tags=["account"], include_in_schema=False)


def _page(locale: str, body: str) -> HTMLResponse:
    title = html.escape(msg(locale, "del_title"))
    direction = "rtl" if locale in RTL else "ltr"
    return HTMLResponse(f"""<!DOCTYPE html>
<html lang="{locale}" dir="{direction}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><meta name="robots" content="noindex">
<title>{title}</title>
<style>
body{{font-family:system-ui,sans-serif;background:#fff8f3;color:#3b2a24;margin:0;padding:24px;line-height:1.5}}
main{{max-width:480px;margin:40px auto;background:#fff;border-radius:16px;padding:24px;box-shadow:0 1px 4px #0001}}
input{{width:100%;box-sizing:border-box;padding:12px;border:1px solid #d9c4ba;border-radius:10px;font-size:16px;margin:8px 0 16px}}
button{{width:100%;padding:12px;border:0;border-radius:24px;background:#f2a68a;color:#4a2e25;font-size:16px;font-weight:600}}
button.danger{{background:#b3261e;color:#fff}}
</style></head><body><main><h1>{title}</h1>{body}</main></body></html>""")


async def _form(request: Request) -> dict[str, str]:
    # A plain URL-encoded form; parsed here so no extra form library is needed.
    raw = (await request.body()).decode("utf-8", errors="replace")
    return {k: v[0] for k, v in parse_qs(raw).items()}


def _lang(request: Request, lang: str | None) -> str:
    return resolve_locale(lang, request.headers.get("accept-language"))


@router.get("/delete", response_class=HTMLResponse)
async def delete_page(request: Request, lang: Annotated[str | None, Query()] = None) -> HTMLResponse:
    loc = _lang(request, lang)
    e = lambda k: html.escape(msg(loc, k))  # noqa: E731
    return _page(loc, f"""<p>{e("del_intro")}</p>
<form method="post" action="/account/delete?lang={loc}"><label>{e("del_email")}
<input type="email" name="email" required autocomplete="email"></label>
<button type="submit">{e("del_send")}</button></form>""")


@router.post("/delete", response_class=HTMLResponse)
async def request_deletion(request: Request, session: SessionDep, lang: Annotated[str | None, Query()] = None) -> HTMLResponse:
    loc = _lang(request, lang)
    email = (await _form(request)).get("email", "").strip().lower()
    if email:
        check_auth_attempt(request, email)
        await account_service.send_deletion_link(session, email, str(request.base_url), loc)
    return _page(loc, f"<p>{html.escape(msg(loc, 'del_sent'))}</p>")


@router.get("/delete/confirm", response_class=HTMLResponse)
async def confirm_page(request: Request, session: SessionDep, token: str = "",
                       lang: Annotated[str | None, Query()] = None) -> HTMLResponse:
    # Showing the page deletes nothing: mail scanners open links, so deleting needs the button below.
    loc = _lang(request, lang)
    user = await account_service.user_for_token(session, token)
    if user is None:
        return _page(loc, f"<p>{html.escape(msg(loc, 'del_invalid'))}</p>")
    return _page(loc, f"""<p>{html.escape(msg(loc, "del_confirm", email=user.email))}</p>
<form method="post" action="/account/delete/confirm?lang={loc}"><input type="hidden" name="token" value="{html.escape(token)}">
<button class="danger" type="submit">{html.escape(msg(loc, "del_confirm_button"))}</button></form>""")


@router.post("/delete/confirm", response_class=HTMLResponse)
async def confirm_deletion(request: Request, session: SessionDep, lang: Annotated[str | None, Query()] = None) -> HTMLResponse:
    loc = _lang(request, lang)
    user = await account_service.user_for_token(session, (await _form(request)).get("token", ""))
    if user is None:
        return _page(loc, f"<p>{html.escape(msg(loc, 'del_invalid'))}</p>")
    await account_service.delete_user(session, user.id)
    return _page(loc, f"<p>{html.escape(msg(loc, 'del_done'))}</p>")
