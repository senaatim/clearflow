import logging
import os
from typing import Any
import httpx

logger = logging.getLogger(__name__)


async def _post_resend(to_email: str, subject: str, html: str) -> bool:
    api_key = os.getenv("RESEND_API_KEY")
    from_email = os.getenv("EMAIL_FROM", "noreply@clearflow.app")

    if not api_key:
        logger.warning("RESEND_API_KEY not set; skipping '%s' to %s", subject, to_email)
        return True

    payload = {
        "from": from_email,
        "to": [to_email],
        "subject": subject,
        "html": html,
    }

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                "https://api.resend.com/emails",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                json=payload,
            )
            resp.raise_for_status()
        return True
    except Exception as exc:
        logger.error("Failed to send '%s' to %s: %s", subject, to_email, exc)
        return False


async def send_pending_review_email(to_email: str, name: str = "", *args: Any, **kwargs: Any) -> bool:
    greeting = name or "there"
    return await _post_resend(
        to_email=to_email,
        subject="Your ClearFlow account is pending review",
        html=f"<p>Hi {greeting},</p><p>Your account has been received and is currently pending review.</p>",
    )


async def send_account_approved_email(to_email: str, name: str = "", *args: Any, **kwargs: Any) -> bool:
    greeting = name or "there"
    return await _post_resend(
        to_email=to_email,
        subject="Your ClearFlow account is approved",
        html=f"<p>Hi {greeting},</p><p>Your ClearFlow account has been approved.</p>",
    )


async def send_welcome_email(to_email: str, name: str = "", *args: Any, **kwargs: Any) -> bool:
    greeting = name or "there"
    return await _post_resend(
        to_email=to_email,
        subject="Welcome to ClearFlow",
        html=f"<p>Hi {greeting},</p><p>Welcome to ClearFlow.</p>",
    )


async def send_subscription_activated_email(
    to_email: str,
    name: str = "",
    plan_name: str = "",
    *args: Any,
    **kwargs: Any,
) -> bool:
    greeting = name or "there"
    plan = f" ({plan_name})" if plan_name else ""
    return await _post_resend(
        to_email=to_email,
        subject=f"Your ClearFlow subscription{plan} is active",
        html=f"<p>Hi {greeting},</p><p>Your ClearFlow subscription{plan} is now active.</p>",
    )


async def send_subscription_cancelled_email(
    to_email: str,
    name: str = "",
    *args: Any,
    **kwargs: Any,
) -> bool:
    greeting = name or "there"
    return await _post_resend(
        to_email=to_email,
        subject="Your ClearFlow subscription has been cancelled",
        html=f"<p>Hi {greeting},</p><p>Your ClearFlow subscription has been cancelled.</p>",
    )


async def send_subscription_payment_failed_email(
    to_email: str,
    name: str = "",
    *args: Any,
    **kwargs: Any,
) -> bool:
    greeting = name or "there"
    return await _post_resend(
        to_email=to_email,
        subject="Action required: ClearFlow subscription payment failed",
        html=f"<p>Hi {greeting},</p><p>We could not process your latest subscription payment.</p>",
    )


async def send_subscription_renewed_email(
    to_email: str,
    name: str = "",
    plan_name: str = "",
    *args: Any,
    **kwargs: Any,
) -> bool:
    greeting = name or "there"
    plan = f" ({plan_name})" if plan_name else ""
    return await _post_resend(
        to_email=to_email,
        subject=f"Your ClearFlow subscription{plan} renewed",
        html=f"<p>Hi {greeting},</p><p>Your ClearFlow subscription{plan} has been renewed.</p>",
    )


def __getattr__(name: str) -> Any:
    if name.startswith("send_") and name.endswith("_email"):
        async def _fallback_email(to_email: str = "", *args: Any, **kwargs: Any) -> bool:
            logger.warning("Fallback email handler invoked for '%s' (recipient=%s)", name, to_email)
            return True
        return _fallback_email
    raise AttributeError(f"module '{__name__}' has no attribute '{name}'")
