# Rental Lead Bot

Automatically handles rental inquiries from Avail end-to-end. When a new lead comes in, the bot replies with unit details and explains it saw their inquiry on Avail, so they know why they're being contacted. As the conversation continues, it qualifies them on income and background/credit check, asks about their move-in timeline, and sends the application link once they're approved — all without any manual work.

---

## How It Works

1. Scans Gmail for Avail "New Renter Lead" notifications
2. Skips leads already contacted or threads where you replied manually
3. For new leads: calls Claude to generate a warm intro reply, referencing where the lead came from (configurable via `LEAD_SOURCE`)
4. On follow-up: when the lead replies, bot continues the conversation — confirms unit choice, asks about income (3x rent), background/credit check, and move-in date
5. Once qualified, sends the application link
6. Logs all state changes to a Google Sheet

Runs once every 24 hours via cron. Safe to trigger manually anytime.

---

## Setup

### 1. Install dependencies
```bash
pip install -r requirements.txt
```

### 2. Google Cloud credentials
- Enable **Gmail API** and **Google Sheets API** in Google Cloud Console
- Create an OAuth 2.0 Desktop App credential
- Download the JSON and save it to `credentials/gmail_credentials.json`

### 3. Environment variables
```bash
cp .env.example .env
```
Fill in:
- `ANTHROPIC_API_KEY` — from [console.anthropic.com](https://console.anthropic.com)
- `SPREADSHEET_ID` — the ID from your Google Sheet URL
- `OWNER_EMAIL` — where owner notifications go
- `PROPERTY_NEIGHBORHOOD`, `PROPERTY_CITY`, `PROPERTY_ZIP` — general location shared with leads
- `PROPERTY_ADDRESS` — street address, used only by the tests to check it never leaks
- `RENT_LOWER_SUITE` — monthly rent, e.g. `"1,000"`
- `APPLICATION_LINK` — rental application URL
- `LISTING_DETAILS` — multi-line, double-quoted listing description; `{rent}` is replaced with the rent, including the `$`
- `BUSINESS_NAME` — optional, shown on the privacy page
- `PYTHON_BIN` — optional, Python interpreter used by cron
- `LEAD_SOURCE` — defaults to `Avail`; change if leads come from a different platform

### 4. First run (OAuth login)
```bash
python main.py
```
A browser window will open for Gmail authorization. The token is saved automatically — all future runs are headless.

### 5. Schedule it
```bash
crontab -e
```
Add:
```
*/10 * * * * /path/to/agility/run_if_due.sh
```
The wrapper script ensures the bot only runs once every 24 hours regardless of how often cron fires.

---

## Usage

```bash
# Run manually (scans last 2 days)
python main.py

# Scan further back
python main.py --days 30

# Dry run — preview what the bot would say without sending any emails or updating the sheet
python main.py --dry-run

# Dry run over a longer history
python main.py --dry-run --days 30
```

Dry run is safe to run at any time. It fetches real emails and computes real replies but does not send anything or modify the Google Sheet. Use this to verify bot behavior before re-enabling cron.

---

## Testing the AI Reply

To test what the bot would say without sending any real emails:

```bash
python -c "
from llm_agent import generate_reply
result = generate_reply(
    lead_name='Test User',
    lead_message='I am interested in the upstairs room and would love to schedule a tour.',
    current_state='UNIT_PENDING',
    unit_preference=None,
    income_verified=None,
)
print(result.reply)
print()
print('next_state:', result.next_state)
print('unit_preference:', result.unit_preference)
"
```

Change `current_state` to `NEW`, `UNIT_PENDING`, or `INCOME_PENDING` to test different points in the conversation.

---

## Google Sheet Columns

| Email | Name | State | Unit Preference | Income Verified | Last Updated | Last Email ID |
|-------|------|-------|----------------|----------------|--------------|---------------|

### Lead States
- `NEW` — Bot sends intro describing both units, mentions the lead source, asks for preference
- `UNIT_PENDING` — Waiting for unit choice; if lead mentions a tour, bot asks about qualifications and move-in date
- `INCOME_PENDING` — Bot asked about 3x income and background/credit check, waiting for confirmation
- `QUALIFIED` — Qualifications confirmed, application link sent
- `DISQUALIFIED` — Doesn't meet income or background/credit requirements

---

## How Manual Replies Work

If you reply to a lead's email yourself, Gmail marks that message as read. The bot only processes **unread** messages from leads, so it will skip anything you've already handled and pick up on the next unread reply naturally.

---

## Property

Property details live in `.env`, never in the repo.

---

## Expanding This Into a Real Product

This bot is intentionally simple — one property, one Gmail account, one Google Sheet. But the core architecture (inbound notification → AI qualification → outbound reply → state tracking) is the same pattern used by enterprise leasing platforms. Here's how it scales:

### Multi-Property Support
Right now the property details are hardcoded in the AI prompt. The next step is a **properties table** (database or Sheet) where each property has its own units, pricing, income requirements, and application link. The bot would look up the property from the Avail notification subject line and inject the right context into the prompt automatically. One codebase, unlimited properties.

### Multi-Landlord SaaS
Wrap the bot in a web app where landlords sign up, connect their Gmail and Avail accounts via OAuth, and configure their properties through a dashboard. Each landlord gets isolated data. Charge a monthly fee per property or per lead contacted. The AI and Gmail infrastructure is already built — the product layer is just auth, a settings UI, and a database.

### Smarter Qualification
The current state machine is linear. A real product would handle messier conversations — leads who ask about pet policies, parking, move-in dates, or roommates. This means giving the AI a richer set of known FAQs per property and letting it answer freely before steering back toward qualification. You'd also add a handoff trigger: when a lead is qualified, automatically notify the landlord via text or Slack instead of just updating a spreadsheet.

### CRM Integration
The Google Sheet is a stand-in for a real CRM. At scale you'd push lead data into something like HubSpot, Airtable, or a custom Postgres database. This unlocks pipelines, reporting (conversion rates by property, source, price point), and integrations with e-signature tools to send leases automatically once a lead is approved.

### Other Inbound Channels
Avail is one source. The same pipeline works for Zillow, Apartments.com, Facebook Marketplace, or a property's own website contact form — anything that sends an email notification. Each source just needs its own parser (like `email_parser.py`) and the rest of the system stays the same.

### The Wedge
The easiest go-to-market is targeting independent landlords with 2-10 units who list on Avail. They're already getting leads they can't respond to fast enough, they're not using enterprise software, and a $29-49/month tool that responds to leads within minutes is an obvious buy. From there you expand up-market to property management companies managing dozens of properties.
