# Rental Lead Bot — Project Status

## What This Does
Monitors Gmail for Avail "New Renter Lead" notifications and direct lead replies. Uses Claude AI to handle the full qualifying conversation — intro, unit preference, income and background/credit check, move-in date, and application link. Tracks all state in a Google Sheet. Runs automatically once every 24 hours.

---

## Current State: LIVE ✓

### Cron Schedule
- Runs every 10 minutes via `run_if_due.sh`
- Script uses a lock file to prevent overlapping runs
- Deduplication handled by `last_email_id` in the sheet
- Logs to `/tmp/lead_bot.log`

### What Happens Each Run
1. Scans last 2 days of Gmail for Avail lead notifications
2. Skips leads already in the Google Sheet (no duplicate replies)
3. Skips Avail notification threads where you already replied manually
4. Deduplicates multiple notifications from the same lead (most recent wins)
5. For each new lead: calls Claude → sends intro reply (mentions Avail as source) → logs to Sheet
6. Loads all active (non-terminal) leads from the Sheet
7. For each active lead: searches Gmail for new emails from that lead's address
8. For each new reply: calls Claude with full thread history → sends follow-up → updates Sheet state
9. After reply loop: if lead is still SHOWING_REQUESTED and owner has already replied in thread, auto-corrects sheet state to SHOWING_SCHEDULED — no manual intervention needed
10. Opening or reading a lead's email in Gmail does not affect the bot — it deduplicates by the last processed message ID, not by read status

---

## Configuration

### Gmail
- Account: the rental Gmail account
- Watches for: `from:@reply.avail.co subject:"New Renter Lead"`
- Also monitors direct replies from any active lead's email address
- OAuth token saved at: `credentials/gmail_token.json`
- Credentials file: `credentials/gmail_credentials.json`

### Google Sheet
- URL: see SPREADSHEET_ID in .env
- Tab: Sheet1
- Columns: Email | Name | State | Unit Preference | Income Verified | Last Updated | Last Email ID

### Claude API
- Model: claude-opus-4-6
- Key stored in: `.env`

### Key env vars
| Variable | Default | Purpose |
|----------|---------|---------|
| `ANTHROPIC_API_KEY` | — | Claude API key |
| `SPREADSHEET_ID` | — | Google Sheet ID |
| `LEAD_SOURCE` | `Avail` | Platform name referenced in first reply so leads know why they're being emailed |
| `REPLY_DELAY_SECONDS` | `300` | Delay before sending (set to 0 for backfill runs) |
| `OWNER_SMS_EMAIL` | — | Carrier SMS gateway address (e.g. `5551234567@tmomail.net`); leave unset to disable SMS |

---

## AI Prompt Behavior
The LLM prompt enforces these rules (important for maintaining consistent tone):
- Mentions `LEAD_SOURCE` in the first reply so leads know how we got their contact
- Never invents property details not listed in the prompt
- Never quotes specific income dollar amounts — says "3x the monthly rent" instead
- No em dashes — uses commas or periods instead
- Frames background/credit check as a normal part of the process, not urgent
- Warm and conversational, not formal or robotic

---

## Lead State Machine
```
NEW → UNIT_PENDING → INCOME_PENDING → SHOWING_REQUESTED → SHOWING_SCHEDULED (terminal)
                                    → QUALIFIED (terminal)
                                    → DISQUALIFIED (terminal)
```
- **NEW**: First contact — bot describes both units, mentions lead source, asks for preference
- **UNIT_PENDING**: Lead is exploring; bot answers questions and steers toward a showing
- **INCOME_PENDING**: Bot asked about 3x income and standard background/credit check
- **SHOWING_REQUESTED**: Lead qualified — bot asked for their availability; owner handles scheduling
- **SHOWING_SCHEDULED**: Lead provided availability; bot sent non-committal ack; owner notified. Auto-corrected from SHOWING_REQUESTED if the owner already replied in thread.
- **QUALIFIED**: Lead wanted to apply directly (no showing) — bot sent application link
- **DISQUALIFIED**: Doesn't meet income or background/credit requirements

---

## Testing the AI Without Sending Emails
```bash
python -c "
from llm_agent import generate_reply
result = generate_reply(
    lead_name='Test User',
    lead_message='I want the upstairs room, can I come see it Wednesday?',
    current_state='UNIT_PENDING',
    unit_preference=None,
    income_verified=None,
)
print(result.reply)
print('next_state:', result.next_state)
"
```

---

## File Structure
```
agility/
├── main.py              # One-shot runner (python main.py --days 2)
├── run_if_due.sh        # Cron wrapper — enforces 24hr cooldown
├── llm_agent.py         # Claude API call, structured output (Pydantic), system prompt
├── gmail_client.py      # Gmail OAuth, fetch Avail notifications, fetch lead replies, send, mark-read
├── sheets_client.py     # Google Sheets read/write, get_active_leads, get_all_leads
├── email_parser.py      # Parse Avail notification body
├── notifier.py          # SMS via email-to-SMS gateway; no-op if OWNER_SMS_EMAIL unset
├── config.py            # All env vars including LEAD_SOURCE, OWNER_SMS_EMAIL
├── .env                 # Secrets (gitignored)
├── .env.example         # Template for new setups
├── requirements.txt     # pip dependencies
├── STATUS.md            # This file
├── tests/
│   ├── test_llm_agent.py        # LLM regression tests (pytest)
│   └── test_notifier.py         # SMS preview: dry run / --real / --send
└── credentials/
    ├── gmail_credentials.json   # Google OAuth client secret
    └── gmail_token.json         # Saved OAuth token (auto-generated)
```

---

## Setup Steps (if starting fresh)
1. `pip install -r requirements.txt`
2. Drop Google OAuth credentials JSON into `credentials/gmail_credentials.json`
3. Copy `.env.example` → `.env`, fill in `ANTHROPIC_API_KEY`, `SPREADSHEET_ID`, and optionally `LEAD_SOURCE`
4. Run `python main.py` once — browser opens for Gmail OAuth login
5. Token saves automatically — all future runs are headless
6. Install cron: `*/10 * * * * /path/to/repo/run_if_due.sh`

---

## Roadmap

### Phase 1: SMS Notifications ✓ LIVE
SMS texts to the owner for key events via Gmail email-to-SMS gateway (no Twilio required).

**Approach:** `send_email` to `OWNER_SMS_EMAIL` (e.g. `5551234567@tmomail.net`). One env var, no new packages.

**Events:**
- New lead received — name, unit interest, excerpt of their message
- Lead qualifies — income/background confirmed, bot asked for availability, qualifying message excerpt + thread link
- Availability received — lead's message + Gmail thread link to confirm time
- Lead disqualified — disqualifying message excerpt
- State auto-corrected — owner confirmed showing in thread

**Files added/changed:**
```
notifier.py              # new — _send(), 5 notify_* functions; no-op if OWNER_SMS_EMAIL unset
config.py                # added OWNER_SMS_EMAIL
main.py                  # 6 notifier call sites
.env.example             # documented OWNER_SMS_EMAIL
tests/test_notifier.py   # new — dry run (sample), --real (sheet + Gmail), --send (fires texts)
```

---

### Phase 2: Web/Mobile Dashboard
A lightweight Flask app that gives a read-only + light-action view of active leads. Runs on the same machine; accessible via Tailscale (private) or a small VPS (public).

**Pages:**
- `/` — lead list: name, email, state, unit, last updated; color-coded by state
- `/lead/<email>` — lead detail: full Gmail thread rendered inline, current sheet state, manual state override button
- `/logs` — last N lines of `/tmp/lead_bot.log` rendered in browser

**Architecture:**
```
web/
├── app.py           # Flask app, routes, auth (HTTP basic or token)
├── templates/
│   ├── leads.html   # lead list
│   ├── lead.html    # lead detail + thread view
│   └── logs.html    # log tail
└── static/
    └── style.css    # minimal mobile-friendly styles
```

**Data sources:** reads directly from Google Sheets (sheets_client) and Gmail (gmail_client) — no new database. Uses the same credentials already on disk.

**Auth:** HTTP basic auth or a single secret token in `.env` — enough to keep it private without building a full login system.

**Hosting options (pick one):**
- Local + Tailscale: zero cost, access from any device on your Tailscale network
- Render/Railway free tier: always-on, public URL, add basic auth

**Effort:** 1-2 days for a functional first version.

---

## Known Issues / Notes
- Python 3.9 produces FutureWarnings from Google auth libraries — harmless, suppressed in logs
- `REPLY_DELAY_SECONDS` is currently `0` in `.env` — set back to `300` for human-like delay on new leads
- Backfill run (Mar 7 2026): 24 leads contacted from last 30 days
