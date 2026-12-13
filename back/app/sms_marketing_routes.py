"""Public SMS marketing unsubscribe (#592)."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from fastapi.responses import HTMLResponse
from sqlmodel import Session

from .db import get_session
from . import sms_marketing as sms_mkt

public_router = APIRouter(tags=["Marketing — SMS"])


@public_router.get(
    "/public/sms-marketing/unsubscribe/{token}",
    response_class=HTMLResponse,
)
def public_sms_marketing_unsubscribe(
    token: str,
    session: Session = Depends(get_session),
) -> HTMLResponse:
    ok = sms_mkt.apply_unsubscribe(session, token)
    title = "Unsubscribed" if ok else "Link not found"
    if ok:
        msg = (
            "You have been unsubscribed from marketing SMS for this restaurant. "
            "You will no longer receive win-back messages."
        )
    else:
        msg = (
            "This unsubscribe link is invalid or already used. "
            "If you still receive messages, reply STOP or contact the restaurant."
        )
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<title>{title}</title>
</head>
<body style="margin:0;padding:24px;font-family:Arial,Helvetica,sans-serif;color:#1a1a1a;background:#f4f4f5;">
  <main style="max-width:480px;margin:40px auto;padding:24px;background:#fff;border-radius:8px;">
    <h1 style="font-size:1.25rem;margin:0 0 12px;">{title}</h1>
    <p style="margin:0;line-height:1.5;">{msg}</p>
  </main>
</body>
</html>
"""
    return HTMLResponse(content=html, status_code=200 if ok else 404)
