"""Google Calendar helpers for scheduling property showings."""
from datetime import datetime, timedelta

from googleapiclient.discovery import build
from google.oauth2.credentials import Credentials

import config


def get_calendar_service(creds: Credentials):
    return build("calendar", "v3", credentials=creds)


def create_showing_event(
    service,
    lead_name: str,
    lead_email: str,
    unit_preference: str,
    start_iso: str,
    duration_minutes: int = None,
) -> str:
    """Create a showing on the owner's calendar and send an invite to the lead.

    Returns the created event ID.
    start_iso: naive ISO 8601 datetime in Eastern Time, e.g. '2026-03-12T15:00:00'
    """
    if duration_minutes is None:
        duration_minutes = config.SHOWING_DURATION_MINUTES

    unit_label = unit_preference.capitalize() if unit_preference else "Unit"
    start_dt = datetime.fromisoformat(start_iso)
    end_dt = start_dt + timedelta(minutes=duration_minutes)

    # Deliberately no street address in "location" or "summary" — this event has
    # sendUpdates="all" and invites the lead, so anything here reaches their inbox.
    # The owner shares the exact address with the lead separately once confirmed.
    event = {
        "summary": f"Showing — {config.PROPERTY_CITY} listing ({unit_label})",
        "description": f"Showing for {lead_name}\nContact: {lead_email}\nUnit: {unit_label}",
        "start": {"dateTime": start_dt.isoformat(), "timeZone": "America/New_York"},
        "end": {"dateTime": end_dt.isoformat(), "timeZone": "America/New_York"},
        "attendees": [{"email": lead_email, "displayName": lead_name}],
        "reminders": {
            "useDefault": False,
            "overrides": [
                {"method": "email", "minutes": 24 * 60},  # day-before reminder
                {"method": "popup", "minutes": 30},
            ],
        },
    }

    result = (
        service.events()
        .insert(calendarId=config.CALENDAR_ID, body=event, sendUpdates="all")
        .execute()
    )
    return result["id"]
