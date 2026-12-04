import os
from dotenv import load_dotenv

load_dotenv()


def _required(name: str) -> str:
    """Read a setting that has no safe default. Fail loudly rather than email leads blanks."""
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name} (set it in .env)")
    return value


# Property details. Kept out of the repo: set these in .env.
PROPERTY_NEIGHBORHOOD = _required("PROPERTY_NEIGHBORHOOD")
PROPERTY_CITY = _required("PROPERTY_CITY")
PROPERTY_ZIP = _required("PROPERTY_ZIP")
# Never given to the LLM. Only the tests use it, to check replies don't leak it.
PROPERTY_ADDRESS = os.getenv("PROPERTY_ADDRESS")
BUSINESS_NAME = os.getenv("BUSINESS_NAME", "Rental Listings")

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")
SPREADSHEET_ID = _required("SPREADSHEET_ID")
GMAIL_CREDENTIALS_FILE = os.getenv("GMAIL_CREDENTIALS_FILE", "credentials/gmail_credentials.json")
GMAIL_TOKEN_FILE = os.getenv("GMAIL_TOKEN_FILE", "credentials/gmail_token.json")

AVAIL_SENDER = "@reply.avail.co"
NEW_LEAD_SUBJECT = "New Renter Lead"
AVAIL_APPLICATION_LINK = _required("APPLICATION_LINK")
# Deliberately does not include the street address — leads should not learn the
# exact address from an email subject line. See llm_agent.py for the same rule
# applied to reply bodies.
REPLY_SUBJECT = os.getenv("REPLY_SUBJECT", f"Your Rental Inquiry - {PROPERTY_CITY} Listing")

# Monthly rent for the private lower-level suite — update when the listing price changes.
# The upper shared room was rented out and is no longer part of the listing.
RENT_LOWER_SUITE = _required("RENT_LOWER_SUITE")
# Multi-line listing description for the LLM prompt. "{rent}" is replaced with the rent, including the "$".
LISTING_DETAILS = _required("LISTING_DETAILS").replace("{rent}", f"${RENT_LOWER_SUITE}")

# Where leads are coming from — referenced in the bot's first message so leads
# know why they're being emailed. Change this if you list on a different platform.
LEAD_SOURCE = os.getenv("LEAD_SOURCE", "Avail")

REPLY_DELAY_SECONDS = int(os.getenv("REPLY_DELAY_SECONDS", "300"))

# Email address to notify when a lead requests a showing.
# Usually the Gmail account itself so notifications land in the same inbox.
OWNER_EMAIL = _required("OWNER_EMAIL")

# SMS notifications via email-to-SMS gateway — set to your carrier address, e.g.:
#   Verizon:  5551234567@vtext.com
#   AT&T:     5551234567@txt.att.net
#   T-Mobile: 5551234567@tmomail.net
# Leave unset to disable SMS gracefully.
OWNER_SMS_EMAIL = os.getenv("OWNER_SMS_EMAIL")
POLL_INTERVAL_SECONDS = int(os.getenv("POLL_INTERVAL_SECONDS", "300"))

SHOWING_DURATION_MINUTES = int(os.getenv("SHOWING_DURATION_MINUTES", "30"))
CALENDAR_ID = os.getenv("CALENDAR_ID", "primary")

# Dashboard
DASHBOARD_TOKEN = os.getenv("DASHBOARD_TOKEN")
LOG_FILE = os.getenv("LOG_FILE", "/tmp/lead_bot.log")

# Facebook Messenger integration
FB_PAGE_ACCESS_TOKEN = os.getenv("FB_PAGE_ACCESS_TOKEN")
FB_VERIFY_TOKEN = os.getenv("FB_VERIFY_TOKEN")
FB_APP_SECRET = os.getenv("FB_APP_SECRET")

# Google API scopes — shared between Gmail and Sheets
GOOGLE_SCOPES = [
    "https://www.googleapis.com/auth/gmail.modify",
    "https://www.googleapis.com/auth/gmail.send",
    "https://www.googleapis.com/auth/spreadsheets",
]
