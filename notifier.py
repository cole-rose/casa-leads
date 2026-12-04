"""
SMS notifications via Gmail email-to-SMS gateway.

Set OWNER_SMS_EMAIL in .env to your carrier's SMS gateway address:
  Verizon:  5551234567@vtext.com
  AT&T:     5551234567@txt.att.net
  T-Mobile: 5551234567@tmomail.net

Leave unset to disable notifications gracefully.
"""
import logging

import config
from gmail_client import send_email

log = logging.getLogger(__name__)


def _send(gmail_service, body: str) -> None:
    if not config.OWNER_SMS_EMAIL:
        return
    try:
        send_email(gmail_service, to=config.OWNER_SMS_EMAIL, subject="", body=body)
        log.info("SMS notification sent to %s", config.OWNER_SMS_EMAIL)
    except Exception as exc:
        log.warning("SMS notification failed: %s", exc)


def _excerpt(text: str, limit: int = 100) -> str:
    text = text.strip().replace("\n", " ")
    return text[:limit] + ("..." if len(text) > limit else "")


def notify_new_lead(
    gmail_service,
    lead_name: str,
    lead_email: str,
    lead_message: str,
    unit_preference: str = None,
    bot_reply: str = "",
) -> None:
    unit_label = f"Interested in: {unit_preference}" if unit_preference else "Exploring options"
    _send(
        gmail_service,
        f"New lead: {lead_name}\n{unit_label}",
    )
    _send(
        gmail_service,
        f"Their message:\n{lead_message.strip()}",
    )
    if bot_reply:
        _send(
            gmail_service,
            f"Our reply to {lead_name.split()[0]}:\n{bot_reply.strip()}",
        )


def notify_lead_qualified(
    gmail_service,
    lead_name: str,
    lead_email: str,
    unit_preference: str,
    lead_message: str,
    thread_url: str,
) -> None:
    unit_label = unit_preference.capitalize() if unit_preference else "unit TBD"
    _send(
        gmail_service,
        f"Ready to schedule: {lead_name} ({unit_label})\n"
        f"Income & background confirmed. Bot asked for availability.\n"
        f"\"{_excerpt(lead_message)}\"\n"
        f"{thread_url}",
    )


def notify_availability_received(
    gmail_service,
    lead_name: str,
    lead_email: str,
    unit_preference: str,
    availability_message: str,
    thread_url: str,
) -> None:
    unit_label = unit_preference.capitalize() if unit_preference else "unit TBD"
    _send(
        gmail_service,
        f"Showing availability: {lead_name} ({unit_label})\n"
        f"\"{_excerpt(availability_message)}\"\n"
        f"Reply in Gmail to confirm: {thread_url}",
    )


def notify_lead_disqualified(
    gmail_service,
    lead_name: str,
    lead_email: str,
    lead_message: str,
) -> None:
    _send(
        gmail_service,
        f"Lead disqualified: {lead_name}\n"
        f"\"{_excerpt(lead_message)}\"",
    )


def notify_needs_review(
    gmail_service,
    lead_name: str,
    lead_email: str,
    review_reason: str,
    lead_message: str,
) -> None:
    _send(
        gmail_service,
        f"Needs your review: {lead_name}\n"
        f"{review_reason or 'Lead disclosed something during qualifying.'}\n"
        f"\"{_excerpt(lead_message)}\"\n"
        f"Bot did not reassure them or advance their state; it's waiting on you.",
    )


def notify_state_autocorrected(
    gmail_service, lead_name: str, lead_email: str, thread_url: str
) -> None:
    _send(
        gmail_service,
        f"Showing scheduled: {lead_name}\n"
        f"Owner confirmed showing in thread.\n"
        f"{thread_url}",
    )
