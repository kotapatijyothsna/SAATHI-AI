"""WhatsAppService: official Meta WhatsApp Business Cloud API delivery with honest error reporting."""

from __future__ import annotations

import logging
import re
from typing import Optional

import httpx

from backend.app.config import get_settings

logger = logging.getLogger("saathi.whatsapp")


def normalize_e164_digits(phone: Optional[str]) -> str:
    """Extract digits for WhatsApp Cloud API recipient format (country code + number, no +)."""
    return re.sub(r"\D", "", phone or "")


def is_valid_phone_number(phone: Optional[str]) -> bool:
    digits = normalize_e164_digits(phone)
    return 8 <= len(digits) <= 15


def send_whatsapp_sos(
    to_phone: Optional[str],
    contact_name: str,
    user_name: str,
    timestamp_str: str,
    maps_url: Optional[str] = None,
    notes: Optional[str] = None,
) -> tuple[bool, str]:
    """Send an emergency notification via official WhatsApp Business Cloud API.

    Never claims delivery unless Meta Graph API returns a confirmed message ID.
    """
    settings = get_settings()
    if not settings.is_whatsapp_configured():
        return (
            False,
            "WhatsApp Business Cloud API is not configured. Set WHATSAPP_ACCESS_TOKEN and WHATSAPP_PHONE_NUMBER_ID in backend/.env.",
        )

    digits = normalize_e164_digits(to_phone)
    if not (8 <= len(digits) <= 15):
        return False, f"Invalid or missing mobile number for {contact_name} (requires country code + number)."

    url = (
        f"https://graph.facebook.com/{settings.WHATSAPP_API_VERSION.strip()}/"
        f"{settings.WHATSAPP_PHONE_NUMBER_ID.strip()}/messages"
    )
    headers = {
        "Authorization": f"Bearer {settings.WHATSAPP_ACCESS_TOKEN.strip()}",
        "Content-Type": "application/json",
    }

    location_text = maps_url or "Location unavailable"
    payload = {
        "messaging_product": "whatsapp",
        "to": digits,
        "type": "template",
        "template": {
            "name": settings.WHATSAPP_TEMPLATE_NAME.strip(),
            "language": {"code": settings.WHATSAPP_TEMPLATE_LANGUAGE.strip() or "en_US"},
            "components": [
                {
                    "type": "body",
                    "parameters": [
                        {"type": "text", "text": user_name[:60]},
                        {"type": "text", "text": timestamp_str[:60]},
                        {"type": "text", "text": location_text[:200]},
                    ],
                }
            ],
        },
    }

    try:
        resp = httpx.post(url, headers=headers, json=payload, timeout=12.0)
        data = resp.json() if resp.content else {}
        if 200 <= resp.status_code < 300:
            messages = data.get("messages") or []
            msg_id = messages[0].get("id") if messages and isinstance(messages[0], dict) else None
            if msg_id:
                logger.info("WhatsApp Cloud API accepted message for %s (id=%s)", contact_name, msg_id)
                return True, f"Accepted by WhatsApp Cloud API (id: {msg_id})"
            return False, "WhatsApp Cloud API did not return a message ID; delivery unconfirmed."

        err_obj = data.get("error", {}) if isinstance(data, dict) else {}
        err_msg = err_obj.get("message") or resp.text[:200] or f"HTTP {resp.status_code}"
        logger.warning("WhatsApp Cloud API error for %s: %s", contact_name, err_msg)
        return False, f"WhatsApp API error ({resp.status_code}): {err_msg}"
    except Exception as exc:
        logger.warning("WhatsApp Cloud API request failed for %s: %s", contact_name, exc)
        return False, f"WhatsApp request failed: {exc}"
