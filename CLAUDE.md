# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

```bash
# Run the bot (scans last N days of Gmail, processes new leads and replies)
python main.py --days 2
python main.py --days 30 --dry-run   # preview replies without sending

# Tests (calls real Claude API, ~25s total)
pytest tests/ -v
pytest tests/test_llm_agent.py::test_new_lead_moves_to_exploring -v

# Test LLM replies interactively
python -c "
from llm_agent import generate_reply
result = generate_reply(lead_name='Test', lead_message='Is this available?', current_state='NEW')
print(result.reply, result.next_state)
"

# Dashboard
uvicorn web.api.server:app --reload --port 8000   # API (from repo root)
cd web && npm run dev                               # Frontend dev (port 5173, proxies /api → :8000)
cd web && npm run build                             # Production build → web/dist/
```

## Architecture

The bot is a one-shot runner (`main.py`) triggered every 10 minutes via cron (`run_if_due.sh`). It is not a daemon.

**Core loop** (`main.py:run()`):
1. Poll Gmail for Avail "New Renter Lead" notifications → `process_notification()` for each new lead
2. Load active (non-terminal) leads from Google Sheets → poll Gmail for replies from each → `process_lead_reply()`
3. Reconciliation pass: auto-correct sheet state if owner already replied in a thread

**State machine** — tracked in Google Sheets column C, drives which LLM prompt branch runs:
```
NEW → EXPLORING → QUALIFYING → AVAILABILITY_REQUESTED → OWNER_TO_SCHEDULE (terminal)
                             → APPLIED_DIRECTLY (terminal)
                             → DISQUALIFIED (terminal)
```
Terminal states: `APPLIED_DIRECTLY`, `DISQUALIFIED`, `OWNER_TO_SCHEDULE`, `SHOWING_COMPLETE`. The bot stops processing a lead once it reaches a terminal state.

**LLM layer** (`llm_agent.py`): Single system prompt with state-conditional rules. Uses `anthropic.messages.parse()` with Pydantic `LLMResponse` model for structured output (reply text, next_state, unit_preference, income_verified). A separate `parse_availability()` function extracts showing date/time from lead messages.

**Single listing**: one private lower-level suite; details and price come from `.env`. The upper shared room was rented out and removed from the listing/prompt. `unit_preference` is a legacy field (kept in the sheet/dashboard schema) and stays null going forward since there's nothing to choose between.

**Safety guards** prevent duplicate replies:
- `already_replied_in_thread()` — skips threads where the owner replied manually
- `our_last_reply_is_unanswered()` — skips if last message in thread is from us
- `after_id` deduplication — tracks last processed Gmail message ID per lead in the sheet
- Terminal state break — stops processing a lead mid-run if it reaches a terminal state

**Notifications** (`notifier.py`): SMS via email-to-SMS gateway (sends email to carrier address like `number@tmomail.net`). No-ops gracefully if `OWNER_SMS_EMAIL` is unset. New lead notifications are split across multiple SMS messages to avoid carrier truncation.

**Dashboard** (`web/`): FastAPI backend + React/TypeScript/Vite frontend. Reads from the same Google Sheets and Gmail — no separate database. Auth via `DASHBOARD_TOKEN` env var.

## Key conventions

- The bot never auto-confirms a showing time — it collects availability and hands off to the owner.
- The bot never discloses the exact street address, in any state, even if asked directly — only the city and neighborhood are fine. The exact address is withheld from the LLM's own system prompt (not just prohibited) so it can't leak what it isn't given. This also applies to `REPLY_SUBJECT` in `config.py` and the local, untracked `listing.txt` (ad copy) — none of it should contain the street address. `calendar_client.py`'s `create_showing_event()` is unused dead code but was patched too since it sends a calendar invite (with `location`) straight to the lead's inbox if ever wired up.
- The LLM prompt forbids em dashes, invented property details, and specific dollar income amounts (must say "3x the monthly rent").
- Tests call the real Claude API with no mocks. They verify state transitions, prompt compliance (no em dashes, no dollar income amounts, application link presence/absence), and availability parsing.
- `config.py` is the single source for all env vars. This repo is public: never commit addresses, emails, links, or other property/personal details. The listing price lives in `RENT_LOWER_SUITE`.
- Email parsing (`email_parser.py`) handles Avail's `Message from Lead: "..."` format with `\r\n` line endings and HTML entity decoding.
