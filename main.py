"""
Rental Lead Bot — one-shot runner
----------------------------------------
Scans the last N days of Avail 'New Lead' emails, skips any already
processed (tracked by Gmail message ID in the sheet), and replies to
the rest.  Safe to re-run as often as you like — no duplicate replies.

Usage:
    python main.py               # scan last 30 days (default)
    python main.py --days 7      # scan last 7 days
    python main.py --dry-run     # preview replies without sending anything
"""
import argparse
import logging
import time

import config
from email_parser import parse_avail_notification
from gmail_client import (
    get_credentials,
    get_gmail_service,
    get_lead_emails,
    get_lead_reply_emails,
    get_thread_conversation,
    get_message_thread_id,
    get_email_body,
    get_my_email,
    already_replied_in_thread,
    our_last_reply_is_unanswered,
    mark_as_read,
    send_email,
)
import notifier
from llm_agent import generate_reply
from sheets_client import (
    get_sheets_service,
    ensure_sheet_headers,
    get_lead,
    get_active_leads,
    add_lead,
    update_lead,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger(__name__)

TERMINAL_STATES = {"APPLIED_DIRECTLY", "DISQUALIFIED", "OWNER_TO_SCHEDULE"}

DRY_RUN_DIVIDER = "-" * 60


def _showing_confirmed_in_thread(thread_history: list[dict]) -> bool:
    """Return True if there is an assistant reply after the first user message.

    Used to detect that the owner already replied to the lead's availability
    (manually or via a prior ack) so we don't send a duplicate.
    """
    found_user = False
    for turn in thread_history:
        if turn["role"] == "user":
            found_user = True
        elif found_user and turn["role"] == "assistant":
            return True
    return False


def _print_dry_run_reply(to: str, subject: str, body: str) -> None:
    print(f"\n{DRY_RUN_DIVIDER}")
    print(f"[DRY RUN] Would send email")
    print(f"  To:      {to}")
    print(f"  Subject: {subject}")
    print(f"  Body:\n")
    for line in body.splitlines():
        print(f"    {line}")
    print(DRY_RUN_DIVIDER)


def send_qualified_notification(
    gmail_service,
    lead_name: str,
    lead_email: str,
    unit_preference: str,
    lead_message: str,
    thread_id: str,
    dry_run: bool = False,
) -> None:
    """Notify the owner when a lead qualifies and the bot has asked for their availability."""
    unit_label = unit_preference.capitalize() if unit_preference else "Not specified"
    thread_url = f"https://mail.google.com/mail/#inbox/{thread_id}"
    body = (
        f"A lead has qualified and the bot has asked for their availability.\n\n"
        f"Name:   {lead_name}\n"
        f"Email:  {lead_email}\n"
        f"Unit:   {unit_label}\n\n"
        f"Reply in Gmail: {thread_url}\n"
    )
    subject = f"Lead qualified — {lead_name} ({unit_label})"
    if dry_run:
        _print_dry_run_reply(to=config.OWNER_EMAIL, subject=subject, body=body)
        log.info("[DRY RUN] Would send qualified notification to %s", config.OWNER_EMAIL)
    else:
        send_email(gmail_service, to=config.OWNER_EMAIL, subject=subject, body=body)
        log.info("Qualified notification sent to %s", config.OWNER_EMAIL)
        notifier.notify_lead_qualified(gmail_service, lead_name, lead_email, unit_preference, lead_message, thread_url)


def send_availability_notification(
    gmail_service,
    lead_name: str,
    lead_email: str,
    unit_preference: str,
    availability_message: str,
    thread_id: str,
    dry_run: bool = False,
) -> None:
    """Notify the owner when a lead has replied with their showing availability."""
    unit_label = unit_preference.capitalize() if unit_preference else "Not specified"
    thread_url = f"https://mail.google.com/mail/#inbox/{thread_id}"
    body = (
        f"A lead has shared their availability for a showing.\n"
        f"Please reply to them directly to confirm a time.\n\n"
        f"Name:   {lead_name}\n"
        f"Email:  {lead_email}\n"
        f"Unit:   {unit_label}\n\n"
        f"Their message:\n{availability_message}\n\n"
        f"Reply in Gmail: {thread_url}\n"
    )
    subject = f"Availability received — {lead_name} ({unit_label})"
    if dry_run:
        _print_dry_run_reply(to=config.OWNER_EMAIL, subject=subject, body=body)
        log.info("[DRY RUN] Would send availability notification to %s", config.OWNER_EMAIL)
    else:
        send_email(gmail_service, to=config.OWNER_EMAIL, subject=subject, body=body)
        log.info("Availability notification sent to %s", config.OWNER_EMAIL)
        notifier.notify_availability_received(gmail_service, lead_name, lead_email, unit_preference, availability_message, thread_url)


def process_notification(
    gmail_service, sheets_service, avail_msg: dict, my_email: str, dry_run: bool = False
) -> None:
    msg_id = avail_msg["id"]
    thread_id = avail_msg.get("threadId", msg_id)

    if already_replied_in_thread(gmail_service, thread_id, my_email):
        log.info("Already replied in thread %s — skipping", thread_id)
        if not dry_run:
            mark_as_read(gmail_service, msg_id)
        return

    body = get_email_body(avail_msg)
    if not body:
        log.warning("Empty body in message %s — skipping", msg_id)
        if not dry_run:
            mark_as_read(gmail_service, msg_id)
        return

    lead = parse_avail_notification(body)
    if not lead:
        log.warning("Could not parse lead info from message %s — skipping", msg_id)
        if not dry_run:
            mark_as_read(gmail_service, msg_id)
        return

    log.info("Lead: %s <%s>", lead.name, lead.email)

    existing = get_lead(sheets_service, lead.email)
    if existing:
        log.info("Already contacted %s (state: %s) — skipping", lead.email, existing["state"])
        if not dry_run:
            mark_as_read(gmail_service, msg_id)
        return

    if dry_run:
        log.info("[DRY RUN] Would add %s to sheet", lead.email)
        row = 0
    else:
        row = add_lead(sheets_service, lead.email, lead.name)
        log.info("New lead added at row %d", row)

    result = generate_reply(
        lead_name=lead.name,
        lead_message=lead.message,
        current_state="NEW",
        unit_preference=None,
        income_verified=None,
    )
    log.info(
        "LLM → next_state=%s  unit=%s  income_verified=%s  needs_owner_review=%s",
        result.next_state, result.unit_preference, result.income_verified, result.needs_owner_review,
    )

    if not dry_run and config.REPLY_DELAY_SECONDS > 0:
        log.info("Waiting %ds before sending reply...", config.REPLY_DELAY_SECONDS)
        time.sleep(config.REPLY_DELAY_SECONDS)

    if dry_run:
        _print_dry_run_reply(
            to=lead.email,
            subject=f"Re: {config.REPLY_SUBJECT}",
            body=result.reply,
        )
        log.info("[DRY RUN] Would update sheet: state=%s", result.next_state)
        log.info("[DRY RUN] Would mark message %s as read", msg_id)
        if result.needs_owner_review:
            log.info("[DRY RUN] Would notify owner for review: %s", result.review_reason)
    else:
        send_email(gmail_service, to=lead.email, subject=f"Re: {config.REPLY_SUBJECT}", body=result.reply)
        log.info("Reply sent to %s", lead.email)
        notifier.notify_new_lead(gmail_service, lead.name, lead.email, lead.message, result.unit_preference, result.reply)
        if result.needs_owner_review:
            notifier.notify_needs_review(gmail_service, lead.name, lead.email, result.review_reason or "", lead.message)
        update_lead(
            sheets_service,
            row_index=row,
            state=result.next_state,
            email_id=msg_id,
            unit_preference=result.unit_preference,
            income_verified=result.income_verified,
        )
        mark_as_read(gmail_service, msg_id)

    log.info("Lead %s → %s", lead.email, result.next_state)


def process_lead_reply(
    gmail_service, sheets_service, reply_msg: dict, lead_data: dict, my_email: str, dry_run: bool = False
) -> None:
    msg_id = reply_msg["id"]
    thread_id = reply_msg.get("threadId", msg_id)

    if our_last_reply_is_unanswered(gmail_service, thread_id, my_email):
        log.info("Last message in thread is ours — skipping %s to avoid double reply", lead_data["email"])
        return

    body = get_email_body(reply_msg)
    if not body:
        log.warning("Empty body in reply from %s — skipping", lead_data["email"])
        if not dry_run:
            mark_as_read(gmail_service, msg_id)
        return

    state = lead_data["state"]
    unit = lead_data["unit_preference"] or None
    income_verified = None
    if lead_data.get("income_verified"):
        income_verified = lead_data["income_verified"].lower() == "true"

    # --- Availability path: lead replied with their availability ---
    # Bot sends a non-committal ack; owner gets the message and schedules manually.
    if state == "AVAILABILITY_REQUESTED":
        # Before sending the ack, check if the showing was already handled in the
        # thread (e.g. the owner replied manually to confirm, or the ack was already
        # sent but the sheet state wasn't updated).  An assistant message appearing
        # after the first user message means we've already replied to the availability.
        thread_history = get_thread_conversation(gmail_service, thread_id, my_email)
        if _showing_confirmed_in_thread(thread_history):
            log.info(
                "Showing already handled in thread for %s — skipping duplicate ack",
                lead_data["email"],
            )
            if not dry_run:
                update_lead(
                    sheets_service,
                    row_index=lead_data["row_index"],
                    state="OWNER_TO_SCHEDULE",
                    email_id=msg_id,
                )
                mark_as_read(gmail_service, msg_id)
                log.info("Sheet updated: %s → OWNER_TO_SCHEDULE", lead_data["email"])
                notifier.notify_state_autocorrected(
                    gmail_service,
                    lead_data["name"],
                    lead_data["email"],
                    f"https://mail.google.com/mail/#inbox/{thread_id}",
                )
            else:
                log.info("[DRY RUN] Would update sheet: %s → OWNER_TO_SCHEDULE", lead_data["email"])
            return

        first_name = lead_data["name"].split()[0]
        ack = f"Thanks for letting me know, {first_name}! I'll be in touch shortly to confirm a time."

        if dry_run:
            _print_dry_run_reply(
                to=lead_data["email"],
                subject=f"Re: {config.REPLY_SUBJECT}",
                body=ack,
            )
            log.info("[DRY RUN] Would send availability notification to owner")
            log.info("[DRY RUN] Would update sheet: state=SHOWING_SCHEDULED")
            log.info("[DRY RUN] Would mark message %s as read", msg_id)
        else:
            send_email(
                gmail_service,
                to=lead_data["email"],
                subject=f"Re: {config.REPLY_SUBJECT}",
                body=ack,
                thread_id=thread_id,
            )
            send_availability_notification(
                gmail_service,
                lead_name=lead_data["name"],
                lead_email=lead_data["email"],
                unit_preference=unit or "",
                availability_message=body,
                thread_id=thread_id,
            )
            update_lead(
                sheets_service,
                row_index=lead_data["row_index"],
                state="OWNER_TO_SCHEDULE",
                email_id=msg_id,
            )
            mark_as_read(gmail_service, msg_id)

        log.info("Lead %s → OWNER_TO_SCHEDULE", lead_data["email"])
        return

    # --- Normal conversation path ---
    thread_history = get_thread_conversation(gmail_service, thread_id, my_email)
    result = generate_reply(
        lead_name=lead_data["name"],
        lead_message=body,
        current_state=state,
        unit_preference=unit,
        income_verified=income_verified,
        thread_history=thread_history,
    )
    log.info(
        "LLM → next_state=%s  unit=%s  income_verified=%s  needs_owner_review=%s",
        result.next_state, result.unit_preference, result.income_verified, result.needs_owner_review,
    )

    if not dry_run and config.REPLY_DELAY_SECONDS > 0:
        log.info("Waiting %ds before sending reply...", config.REPLY_DELAY_SECONDS)
        time.sleep(config.REPLY_DELAY_SECONDS)

    if dry_run:
        _print_dry_run_reply(
            to=lead_data["email"],
            subject=f"Re: {config.REPLY_SUBJECT}",
            body=result.reply,
        )
        log.info("[DRY RUN] Would update sheet: state=%s", result.next_state)
        log.info("[DRY RUN] Would mark message %s as read", msg_id)
    else:
        send_email(
            gmail_service,
            to=lead_data["email"],
            subject=f"Re: {config.REPLY_SUBJECT}",
            body=result.reply,
            thread_id=thread_id,
        )
        log.info("Follow-up reply sent to %s", lead_data["email"])
        update_lead(
            sheets_service,
            row_index=lead_data["row_index"],
            state=result.next_state,
            email_id=msg_id,
            unit_preference=result.unit_preference or unit,
            income_verified=(
                result.income_verified if result.income_verified is not None else income_verified
            ),
        )
        mark_as_read(gmail_service, msg_id)

    # Only notify the owner when a lead qualifies — never for premature state jumps.
    if result.next_state == "AVAILABILITY_REQUESTED" and state == "QUALIFYING":
        send_qualified_notification(
            gmail_service,
            lead_name=lead_data["name"],
            lead_email=lead_data["email"],
            unit_preference=result.unit_preference or unit or "",
            lead_message=body,
            thread_id=thread_id,
            dry_run=dry_run,
        )

    if result.next_state == "DISQUALIFIED" and not dry_run:
        notifier.notify_lead_disqualified(gmail_service, lead_data["name"], lead_data["email"], body)

    if result.needs_owner_review:
        if dry_run:
            log.info("[DRY RUN] Would notify owner for review: %s", result.review_reason)
        else:
            notifier.notify_needs_review(gmail_service, lead_data["name"], lead_data["email"], result.review_reason or "", body)

    log.info("Lead %s → %s", lead_data["email"], result.next_state)


def run(days: int = 30, dry_run: bool = False) -> None:
    if dry_run:
        log.info("=== DRY RUN — no emails will be sent, sheet will not be updated ===")
    log.info("=== Rental Lead Bot — scanning last %d days ===", days)

    creds = get_credentials()
    gmail_service = get_gmail_service(creds)
    sheets_service = get_sheets_service(creds)

    ensure_sheet_headers(sheets_service)
    my_email = get_my_email(gmail_service)
    log.info("Authenticated as %s", my_email)

    emails = get_lead_emails(gmail_service, days=days)
    log.info("Found %d Avail lead notification(s)", len(emails))

    seen_leads: set[str] = set()
    deduped = []
    for email in emails:
        body = get_email_body(email)
        lead = parse_avail_notification(body) if body else None
        if lead and lead.email not in seen_leads:
            seen_leads.add(lead.email)
            deduped.append(email)

    log.info("Processing %d unique lead(s) after deduplication", len(deduped))
    for email in deduped:
        process_notification(gmail_service, sheets_service, email, my_email, dry_run=dry_run)

    active_leads = get_active_leads(sheets_service)
    log.info("Checking %d active lead(s) for replies", len(active_leads))
    for lead_data in active_leads:
        replies = get_lead_reply_emails(
            gmail_service,
            lead_data["email"],
            days=days,
            after_id=lead_data.get("last_email_id", ""),
        )
        for reply in replies:
            process_lead_reply(gmail_service, sheets_service, reply, lead_data, my_email, dry_run=dry_run)
            if not dry_run:
                updated = get_lead(sheets_service, lead_data["email"])
                if updated:
                    lead_data = updated
            if lead_data["state"] in TERMINAL_STATES:
                break

        # Reconciliation: if still SHOWING_REQUESTED with no new replies (or
        # after processing replies that didn't advance state), check whether the
        # showing was already confirmed in the Gmail thread and self-correct.
        # This handles the case where the owner replied manually without the bot
        # having a new lead message to trigger the per-reply check.
        if lead_data["state"] == "AVAILABILITY_REQUESTED" and lead_data.get("last_email_id"):
            thread_id = get_message_thread_id(gmail_service, lead_data["last_email_id"])
            history = get_thread_conversation(gmail_service, thread_id, my_email)
            if _showing_confirmed_in_thread(history):
                log.info(
                    "Showing already confirmed in thread for %s — auto-correcting state to SHOWING_SCHEDULED",
                    lead_data["email"],
                )
                if not dry_run:
                    update_lead(
                        sheets_service,
                        row_index=lead_data["row_index"],
                        state="OWNER_TO_SCHEDULE",
                    )
                    notifier.notify_state_autocorrected(
                        gmail_service,
                        lead_data["name"],
                        lead_data["email"],
                        f"https://mail.google.com/mail/#inbox/{thread_id}",
                    )
                else:
                    log.info(
                        "[DRY RUN] Would auto-correct %s → OWNER_TO_SCHEDULE",
                        lead_data["email"],
                    )

    log.info("Done.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--days",
        type=int,
        default=30,
        help="How many days back to scan (default: 30)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview what the bot would say without sending emails or updating the sheet",
    )
    args = parser.parse_args()
    run(days=args.days, dry_run=args.dry_run)
