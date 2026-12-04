"""Gmail API helpers: auth, fetch, send, mark-read."""
import base64
import os
from email.mime.text import MIMEText
from typing import Optional

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

import config


def get_credentials() -> Credentials:
    """Load stored OAuth token, refreshing or re-authorising as needed."""
    creds: Optional[Credentials] = None

    if os.path.exists(config.GMAIL_TOKEN_FILE):
        creds = Credentials.from_authorized_user_file(
            config.GMAIL_TOKEN_FILE, config.GOOGLE_SCOPES
        )
        # If the stored token is missing a required scope, force re-auth.
        if creds and not all(s in (creds.scopes or []) for s in config.GOOGLE_SCOPES):
            creds = None

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(
                config.GMAIL_CREDENTIALS_FILE, config.GOOGLE_SCOPES
            )
            creds = flow.run_local_server(port=0)

        os.makedirs(os.path.dirname(config.GMAIL_TOKEN_FILE), exist_ok=True)
        with open(config.GMAIL_TOKEN_FILE, "w") as f:
            f.write(creds.to_json())

    return creds


def get_gmail_service(creds: Credentials):
    return build("gmail", "v1", credentials=creds)


def get_lead_emails(service, days: int = 30) -> list[dict]:
    """Return all Avail 'New Lead' notifications from the last N days."""
    query = (
        f'from:{config.AVAIL_SENDER} '
        f'subject:"{config.NEW_LEAD_SUBJECT}" '
        f'newer_than:{days}d'
    )
    result = service.users().messages().list(userId="me", q=query).execute()
    message_stubs = result.get("messages", [])

    emails = []
    for stub in message_stubs:
        full = service.users().messages().get(
            userId="me", id=stub["id"], format="full"
        ).execute()
        emails.append(full)

    return emails


def get_email_body(message: dict) -> str:
    """Decode the plain-text body from a full Gmail message object."""

    def _decode_part(part: dict) -> str:
        if part.get("mimeType") == "text/plain":
            data = part.get("body", {}).get("data", "")
            if data:
                return base64.urlsafe_b64decode(data).decode("utf-8", errors="replace")
        for sub in part.get("parts", []):
            result = _decode_part(sub)
            if result:
                return result
        return ""

    return _decode_part(message.get("payload", {}))


def get_my_email(service) -> str:
    """Return the authenticated user's Gmail address."""
    profile = service.users().getProfile(userId="me").execute()
    return profile["emailAddress"]


def already_replied_in_thread(service, thread_id: str, my_email: str) -> bool:
    """Return True if the user has already sent a message in this thread."""
    thread = service.users().threads().get(
        userId="me", id=thread_id, format="metadata",
        metadataHeaders=["From"]
    ).execute()
    for msg in thread.get("messages", []):
        headers = {h["name"].lower(): h["value"] for h in msg["payload"]["headers"]}
        if my_email.lower() in headers.get("from", "").lower():
            return True
    return False


def our_last_reply_is_unanswered(service, thread_id: str, my_email: str) -> bool:
    """Return True if the last message in the thread is from us.

    Used to prevent double-replies: if we already sent a message and the
    lead hasn't responded yet, we should not send another one.
    """
    thread = service.users().threads().get(
        userId="me", id=thread_id, format="metadata",
        metadataHeaders=["From"]
    ).execute()
    messages = thread.get("messages", [])
    if not messages:
        return False
    last_headers = {h["name"].lower(): h["value"] for h in messages[-1]["payload"]["headers"]}
    return my_email.lower() in last_headers.get("from", "").lower()


def get_message_thread_id(service, message_id: str) -> str:
    """Return the threadId for the given message ID."""
    msg = service.users().messages().get(
        userId="me", id=message_id, format="minimal"
    ).execute()
    return msg.get("threadId", message_id)


def get_thread_conversation(service, thread_id: str, my_email: str) -> list[dict]:
    """Return thread messages as role/content dicts, oldest first.

    Skips Avail notification messages (from config.AVAIL_SENDER).
    Lead messages → "user", our messages → "assistant".
    Consecutive same-role messages are merged so the list always alternates.
    """
    thread = service.users().threads().get(
        userId="me", id=thread_id, format="full"
    ).execute()

    result = []
    for msg in thread.get("messages", []):
        headers = {h["name"].lower(): h["value"] for h in msg["payload"]["headers"]}
        from_addr = headers.get("from", "")
        if config.AVAIL_SENDER.lower() in from_addr.lower():
            continue
        body = get_email_body(msg).strip()
        if not body:
            continue
        role = "assistant" if my_email.lower() in from_addr.lower() else "user"
        if result and result[-1]["role"] == role:
            result[-1]["content"] += "\n\n" + body
        else:
            result.append({"role": role, "content": body})

    return result


def get_lead_reply_emails(service, lead_email: str, days: int = 7, after_id: str = "") -> list[dict]:
    """Return recent emails FROM a specific lead address, oldest first.

    Deduplicates via after_id (the last Gmail message ID we already processed for
    this lead) rather than is:unread, so opening an email in Gmail does not cause
    the bot to miss it.
    """
    query = f"from:{lead_email} newer_than:{days}d"
    result = service.users().messages().list(userId="me", q=query).execute()
    message_stubs = result.get("messages", [])

    emails = []
    for stub in message_stubs:
        full = service.users().messages().get(
            userId="me", id=stub["id"], format="full"
        ).execute()
        emails.append(full)

    # Gmail returns newest-first; reverse so we process oldest reply first
    emails.reverse()

    # Skip everything up to and including the last message we already replied to.
    # after_id is the Avail notification ID for brand-new leads, which will never
    # appear in a from:{lead_email} search, so the filter is safely a no-op then.
    if after_id:
        ids = [m["id"] for m in emails]
        if after_id in ids:
            emails = emails[ids.index(after_id) + 1:]

    return emails


def mark_as_read(service, message_id: str) -> None:
    service.users().messages().modify(
        userId="me",
        id=message_id,
        body={"removeLabelIds": ["UNREAD"]},
    ).execute()


def send_email(
    service, to: str, subject: str, body: str, thread_id: Optional[str] = None
) -> dict:
    """Send an email; optionally attach it to an existing thread."""
    mime = MIMEText(body)
    mime["to"] = to
    mime["subject"] = subject

    payload: dict = {"raw": base64.urlsafe_b64encode(mime.as_bytes()).decode()}
    if thread_id:
        payload["threadId"] = thread_id

    return service.users().messages().send(userId="me", body=payload).execute()
