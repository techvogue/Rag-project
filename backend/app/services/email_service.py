"""Sends account emails (verification, password reset) through Resend."""
import html
import logging

import httpx

from app.config import APP_URL, EMAIL_FROM, IS_PRODUCTION, RESEND_API_KEY

logger = logging.getLogger(__name__)

RESEND_URL = "https://api.resend.com/emails"


async def send_email(to: str, subject: str, text: str) -> None:
    """Never raises: it runs after the response, so a failure is logged instead."""
    if not RESEND_API_KEY:
        if IS_PRODUCTION:
            logger.error("Email not sent: RESEND_API_KEY is not set")
        else:
            # Development only: the link is printed so the flow can be tried without email
            logger.warning("Email not sent (no RESEND_API_KEY). To %s: %s\n%s", to, subject, text)
        return
    body = {
        "from": EMAIL_FROM,
        "to": [to],
        "subject": subject,
        "text": text,
        "html": "<p>" + html.escape(text).replace("\n\n", "</p><p>").replace("\n", "<br>") + "</p>",
    }
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.post(
                RESEND_URL, json=body, headers={"Authorization": f"Bearer {RESEND_API_KEY}"}
            )
        if response.status_code >= 400:
            logger.error("Resend rejected an email: %s %s", response.status_code, response.text[:300])
    except httpx.HTTPError:
        logger.exception("Could not reach Resend")


def link(path: str, token: str) -> str:
    # In the fragment (#), so the token never reaches server logs or other sites
    return f"{APP_URL}{path}#token={token}"
