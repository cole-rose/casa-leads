"""
Notifier smoke test — exercises all 5 SMS events.

Usage:
    python tests/test_notifier.py           # dry run with sample data
    python tests/test_notifier.py --real    # preview with real leads + actual thread content (read-only)
    python tests/test_notifier.py --send    # send sample texts via Gmail (sample data only)

--real is always read-only. It fetches real lead data from the sheet and actual
message content from Gmail threads. It does NOT send anything and cannot be combined with --send.
"""
import argparse
import sys
import os
import textwrap

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import notifier

THREAD_URL = "https://mail.google.com/mail/#inbox/TESTTHREAD123"

SCENARIOS = [
    (
        "new_lead (exploring)",
        notifier.notify_new_lead,
        ("Jane Smith", "jane@example.com", "Hi, is anything still available? I saw your listing on Avail.", None),
    ),
    (
        "new_lead (unit preference)",
        notifier.notify_new_lead,
        ("Jane Smith", "jane@example.com", "Hi, is the downstairs suite still available? I'm looking to move in next month.", "downstairs"),
    ),
    (
        "lead_qualified",
        notifier.notify_lead_qualified,
        ("Jane Smith", "jane@example.com", "downstairs", "Yes, I earn well over 3x the rent and I'm totally fine with a background check.", THREAD_URL),
    ),
    (
        "availability_received",
        notifier.notify_availability_received,
        ("Jane Smith", "jane@example.com", "downstairs", "I'm free Thursday after 3pm or anytime Saturday.", THREAD_URL),
    ),
    (
        "lead_disqualified",
        notifier.notify_lead_disqualified,
        ("Bob Jones", "bob@example.com", "I don't think I make 3x the rent unfortunately, my income is pretty limited right now."),
    ),
    (
        "state_autocorrected",
        notifier.notify_state_autocorrected,
        ("Jane Smith", "jane@example.com", THREAD_URL),
    ),
]

STATE_EVENT = {
    "NEW":               "new_lead",
    "UNIT_PENDING":      "new_lead",
    "INCOME_PENDING":    "new_lead",
    "SHOWING_REQUESTED": "lead_qualified",
    "SHOWING_SCHEDULED": "availability_received",
    "QUALIFIED":         "lead_qualified",
    "DISQUALIFIED":      "lead_disqualified",
}

W = 56  # inner box width


def _box(body: str) -> str:
    top    = "  ┌" + "─" * (W + 2) + "┐"
    bottom = "  └" + "─" * (W + 2) + "┘"
    rows = []
    for line in body.splitlines():
        for wrapped in (textwrap.wrap(line, W) or [""]):
            rows.append(f"  │ {wrapped:<{W}} │")
    return "\n".join([top] + rows + [bottom])


def _print_sms_card(index: str, label: str, sms_body: str) -> None:
    print(f"\n  {index}  {label}")
    print(_box(sms_body))


def _capture_sms(fn, *args):
    captured = []
    original = notifier._send
    notifier._send = lambda _svc, body: captured.append(body)
    fn(None, *args)
    notifier._send = original
    return captured[0] if captured else "(no message)"


def _last_user_message(gmail_service, lead: dict, my_email: str) -> str:
    if not lead.get("last_email_id"):
        return "(no message on record)"
    from gmail_client import get_message_thread_id, get_thread_conversation, get_email_body
    from email_parser import parse_avail_notification
    try:
        thread_id = get_message_thread_id(gmail_service, lead["last_email_id"])
        history = get_thread_conversation(gmail_service, thread_id, my_email)
        for turn in reversed(history):
            if turn["role"] == "user":
                return turn["content"].strip()
        msg = gmail_service.users().messages().get(
            userId="me", id=lead["last_email_id"], format="full"
        ).execute()
        body = get_email_body(msg)
        if body:
            parsed = parse_avail_notification(body)
            if parsed and parsed.message and parsed.message != "No message provided.":
                return parsed.message.strip()
            return "(no message — clicked to inquire on Avail)"
    except Exception:
        pass
    return "(initial message not available)"


def _sms_for_lead(lead: dict, last_message: str) -> tuple[str, str]:
    name  = lead["name"]
    email = lead["email"]
    unit  = lead["unit_preference"] or ""
    state = lead["state"]
    thread_url = (
        f"https://mail.google.com/mail/#inbox/{lead['last_email_id']}"
        if lead.get("last_email_id") else "(no thread link)"
    )
    event = STATE_EVENT.get(state, "new_lead")

    if event == "new_lead":
        body = _capture_sms(notifier.notify_new_lead, name, email, last_message, unit or None)
    elif event == "lead_qualified":
        body = _capture_sms(notifier.notify_lead_qualified, name, email, unit, last_message, thread_url)
    elif event == "availability_received":
        body = _capture_sms(notifier.notify_availability_received, name, email, unit, last_message, thread_url)
    elif event == "lead_disqualified":
        body = _capture_sms(notifier.notify_lead_disqualified, name, email, last_message)
    else:
        body = _capture_sms(notifier.notify_state_autocorrected, name, email, thread_url)

    return event, body


def dry_run():
    sent = []
    original = notifier._send
    notifier._send = lambda _svc, body: sent.append(body)
    for _, fn, args in SCENARIOS:
        fn(None, *args)
    notifier._send = original

    print(f"\n{'─' * 62}")
    print(f"  SAMPLE DRY RUN — {len(sent)} SMS messages")
    print(f"{'─' * 62}")
    for i, (label, _, _) in enumerate(SCENARIOS):
        _print_sms_card(f"[{i + 1}/{len(SCENARIOS)}]", label, sent[i])
    print(f"\n{'─' * 62}\n")


def real_dry_run():
    from gmail_client import get_credentials, get_gmail_service, get_my_email
    from sheets_client import get_sheets_service, get_all_leads

    creds      = get_credentials()
    gmail_svc  = get_gmail_service(creds)
    sheets_svc = get_sheets_service(creds)
    my_email   = get_my_email(gmail_svc)

    leads = get_all_leads(sheets_svc)
    if not leads:
        print("No leads found in sheet.")
        return

    print(f"\n{'─' * 62}")
    print(f"  REAL DATA PREVIEW (read-only) — {len(leads)} leads · nothing will be sent")
    print(f"{'─' * 62}")

    for i, lead in enumerate(leads, 1):
        last_message       = _last_user_message(gmail_svc, lead, my_email)
        event, sms_body    = _sms_for_lead(lead, last_message)
        header = f"{lead['name']}  ·  {lead['state']}  ·  {event}"
        _print_sms_card(f"[{i}/{len(leads)}]", header, sms_body)

    print(f"\n{'─' * 62}\n")


def send():
    from gmail_client import get_credentials, get_gmail_service
    svc = get_gmail_service(get_credentials())

    print(f"\nSending {len(SCENARIOS)} test texts to {notifier.config.OWNER_SMS_EMAIL}...\n")
    for label, fn, args in SCENARIOS:
        print(f"  {label}... ", end="", flush=True)
        fn(svc, *args)
        print("sent")
    print("\nDone.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--real", action="store_true", help="Preview with real leads + thread content (read-only)")
    parser.add_argument("--send", action="store_true", help="Actually send sample texts via Gmail")
    args = parser.parse_args()

    if args.real and args.send:
        print("ERROR: --real and --send cannot be combined. --real is always read-only.")
        sys.exit(1)

    if args.send:
        send()
    elif args.real:
        real_dry_run()
    else:
        dry_run()
