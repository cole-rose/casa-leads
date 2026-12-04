"""Facebook Messenger webhook: receives messages, replies via LLM."""
import json
import logging

from fastapi import APIRouter, Query, Request, Response, HTTPException

import config
import messenger_client
import notifier
from gmail_client import get_credentials, get_gmail_service
from llm_agent import generate_reply
from sheets_client import get_sheets_service, ensure_sheet_headers, get_lead, add_lead, update_lead

log = logging.getLogger(__name__)

router = APIRouter()

TERMINAL_STATES = {"APPLIED_DIRECTLY", "DISQUALIFIED", "OWNER_TO_SCHEDULE", "SHOWING_COMPLETE"}


@router.get("/messenger/webhook")
def verify_webhook(
    request: Request,
    hub_mode: str = Query("", alias="hub.mode"),
    hub_verify_token: str = Query("", alias="hub.verify_token"),
    hub_challenge: str = Query("", alias="hub.challenge"),
):
    """Meta sends a GET to verify the webhook URL during setup."""
    if hub_mode == "subscribe" and hub_verify_token == config.FB_VERIFY_TOKEN:
        log.info("Messenger webhook verified")
        return Response(content=hub_challenge, media_type="text/plain")
    raise HTTPException(status_code=403, detail="Verification failed")


@router.post("/messenger/webhook")
async def receive_message(request: Request):
    """Handle incoming Messenger messages from Meta."""
    raw = await request.body()

    sig = request.headers.get("x-hub-signature-256", "")
    if config.FB_APP_SECRET and sig:
        if not messenger_client.verify_signature(raw, sig):
            raise HTTPException(status_code=403, detail="Invalid signature")

    body = json.loads(raw)

    if body.get("object") != "page":
        return {"status": "ignored"}

    for entry in body.get("entry", []):
        for event in entry.get("messaging", []):
            _handle_messaging_event(event)

    return {"status": "ok"}


def _handle_messaging_event(event: dict) -> None:
    sender_id = event.get("sender", {}).get("id", "")
    message = event.get("message", {})
    text = message.get("text", "")

    if not sender_id or not text:
        return

    # Ignore echo of our own messages
    if message.get("is_echo"):
        return

    lead_key = f"fb:{sender_id}"
    log.info("Messenger message from %s: %s", lead_key, text[:100])

    creds = get_credentials()
    sheets_service = get_sheets_service(creds)
    ensure_sheet_headers(sheets_service)

    existing = get_lead(sheets_service, lead_key)

    if existing and existing["state"] in TERMINAL_STATES:
        log.info("Lead %s in terminal state %s, skipping", lead_key, existing["state"])
        return

    if existing:
        _handle_reply(sheets_service, existing, text, sender_id)
    else:
        _handle_new_lead(sheets_service, text, sender_id, lead_key)


def _handle_new_lead(sheets_service, text: str, sender_id: str, lead_key: str) -> None:
    lead_name = messenger_client.get_user_name(sender_id)
    row = add_lead(sheets_service, lead_key, lead_name)
    log.info("New Messenger lead: %s (%s) at row %d", lead_name, lead_key, row)

    result = generate_reply(
        lead_name=lead_name,
        lead_message=text,
        current_state="NEW",
        lead_source="Facebook Marketplace",
        channel="messenger",
    )
    log.info("LLM -> next_state=%s unit=%s", result.next_state, result.unit_preference)

    messenger_client.send_message(sender_id, result.reply)
    log.info("Messenger reply sent to %s", lead_key)

    update_lead(
        sheets_service,
        row_index=row,
        state=result.next_state,
        unit_preference=result.unit_preference,
        income_verified=result.income_verified,
    )

    try:
        gmail_creds = get_credentials()
        gmail_service = get_gmail_service(gmail_creds)
        notifier.notify_new_lead(
            gmail_service, lead_name, lead_key, text,
            result.unit_preference, result.reply,
        )
    except Exception as exc:
        log.warning("SMS notification failed: %s", exc)


def _handle_reply(sheets_service, lead_data: dict, text: str, sender_id: str) -> None:
    state = lead_data["state"]
    unit = lead_data["unit_preference"] or None
    income_verified = None
    if lead_data.get("income_verified"):
        income_verified = lead_data["income_verified"].lower() == "true"

    if state == "AVAILABILITY_REQUESTED":
        first_name = lead_data["name"].split()[0]
        ack = f"Thanks for letting me know, {first_name}! I'll be in touch shortly to confirm a time."
        messenger_client.send_message(sender_id, ack)

        update_lead(
            sheets_service,
            row_index=lead_data["row_index"],
            state="OWNER_TO_SCHEDULE",
        )
        log.info("Lead %s -> OWNER_TO_SCHEDULE", lead_data["email"])

        try:
            gmail_creds = get_credentials()
            gmail_service = get_gmail_service(gmail_creds)
            notifier.notify_availability_received(
                gmail_service,
                lead_name=lead_data["name"],
                lead_email=lead_data["email"],
                unit_preference=unit or "",
                availability_message=text,
                thread_url=f"https://www.facebook.com/messages/t/{sender_id}",
            )
        except Exception as exc:
            log.warning("SMS notification failed: %s", exc)
        return

    result = generate_reply(
        lead_name=lead_data["name"],
        lead_message=text,
        current_state=state,
        unit_preference=unit,
        income_verified=income_verified,
        lead_source="Facebook Marketplace",
        channel="messenger",
    )
    log.info("LLM -> next_state=%s unit=%s income=%s", result.next_state, result.unit_preference, result.income_verified)

    messenger_client.send_message(sender_id, result.reply)
    log.info("Messenger reply sent to %s", lead_data["email"])

    update_lead(
        sheets_service,
        row_index=lead_data["row_index"],
        state=result.next_state,
        unit_preference=result.unit_preference or unit,
        income_verified=(
            result.income_verified if result.income_verified is not None else income_verified
        ),
    )

    if result.next_state == "AVAILABILITY_REQUESTED" and state == "QUALIFYING":
        try:
            gmail_creds = get_credentials()
            gmail_service = get_gmail_service(gmail_creds)
            notifier.notify_lead_qualified(
                gmail_service,
                lead_name=lead_data["name"],
                lead_email=lead_data["email"],
                unit_preference=result.unit_preference or unit or "",
                lead_message=text,
                thread_url=f"https://www.facebook.com/messages/t/{sender_id}",
            )
        except Exception as exc:
            log.warning("SMS notification failed: %s", exc)

    if result.next_state == "DISQUALIFIED":
        try:
            gmail_creds = get_credentials()
            gmail_service = get_gmail_service(gmail_creds)
            notifier.notify_lead_disqualified(gmail_service, lead_data["name"], lead_data["email"], text)
        except Exception as exc:
            log.warning("SMS notification failed: %s", exc)

    log.info("Lead %s -> %s", lead_data["email"], result.next_state)
