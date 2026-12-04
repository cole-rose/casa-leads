"""Facebook Messenger API client for sending and receiving messages."""
import hashlib
import hmac
import logging
from typing import Optional

import requests

import config

log = logging.getLogger(__name__)

API_URL = "https://graph.facebook.com/v21.0"


def verify_signature(payload: bytes, signature: str) -> bool:
    if not config.FB_APP_SECRET:
        return False
    expected = hmac.HMAC(
        config.FB_APP_SECRET.encode(), payload, hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(f"sha256={expected}", signature)


def send_message(recipient_id: str, text: str) -> dict:
    resp = requests.post(
        f"{API_URL}/me/messages",
        params={"access_token": config.FB_PAGE_ACCESS_TOKEN},
        json={
            "recipient": {"id": recipient_id},
            "message": {"text": text},
            "messaging_type": "RESPONSE",
        },
        timeout=10,
    )
    resp.raise_for_status()
    return resp.json()


def get_user_profile(psid: str) -> dict:
    resp = requests.get(
        f"{API_URL}/{psid}",
        params={
            "fields": "first_name,last_name",
            "access_token": config.FB_PAGE_ACCESS_TOKEN,
        },
        timeout=10,
    )
    resp.raise_for_status()
    return resp.json()


def get_user_name(psid: str) -> str:
    try:
        profile = get_user_profile(psid)
        first = profile.get("first_name", "")
        last = profile.get("last_name", "")
        return f"{first} {last}".strip() or "Facebook User"
    except Exception as exc:
        log.warning("Could not fetch profile for PSID %s: %s", psid, exc)
        return "Facebook User"
