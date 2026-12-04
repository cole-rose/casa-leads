"""Google Sheets helpers for lead state tracking."""
from datetime import datetime
from typing import Optional

from googleapiclient.discovery import build
from google.oauth2.credentials import Credentials

import config

SHEET_NAME = "Sheet1"
# Column G stores the Gmail message ID of the last Avail notification processed
# for this lead — prevents double-replies on re-runs.
HEADERS = ["Email", "Name", "State", "Unit Preference", "Income Verified", "Last Updated", "Last Email ID"]


def get_sheets_service(creds: Credentials):
    return build("sheets", "v4", credentials=creds)


def ensure_sheet_headers(service) -> None:
    """Create header row if the sheet is empty."""
    result = (
        service.spreadsheets()
        .values()
        .get(spreadsheetId=config.SPREADSHEET_ID, range=f"{SHEET_NAME}!A1:G1")
        .execute()
    )
    if not result.get("values"):
        service.spreadsheets().values().update(
            spreadsheetId=config.SPREADSHEET_ID,
            range=f"{SHEET_NAME}!A1",
            valueInputOption="RAW",
            body={"values": [HEADERS]},
        ).execute()


def get_lead(service, email: str) -> Optional[dict]:
    """Return a lead row dict keyed by column name, or None if not found."""
    result = (
        service.spreadsheets()
        .values()
        .get(spreadsheetId=config.SPREADSHEET_ID, range=f"{SHEET_NAME}!A:G")
        .execute()
    )
    rows = result.get("values", [])

    for i, row in enumerate(rows[1:], start=2):  # skip header
        if row and row[0].lower() == email.lower():
            return {
                "row_index": i,
                "email": row[0] if len(row) > 0 else "",
                "name": row[1] if len(row) > 1 else "",
                "state": row[2] if len(row) > 2 else "NEW",
                "unit_preference": row[3] if len(row) > 3 else "",
                "income_verified": row[4] if len(row) > 4 else "",
                "last_updated": row[5] if len(row) > 5 else "",
                "last_email_id": row[6] if len(row) > 6 else "",
            }

    return None


def get_all_leads(service) -> list[dict]:
    """Return every lead row regardless of state."""
    result = (
        service.spreadsheets()
        .values()
        .get(spreadsheetId=config.SPREADSHEET_ID, range=f"{SHEET_NAME}!A:G")
        .execute()
    )
    rows = result.get("values", [])
    leads = []
    for i, row in enumerate(rows[1:], start=2):
        if row and len(row) >= 3:
            leads.append({
                "row_index": i,
                "email": row[0],
                "name": row[1] if len(row) > 1 else "",
                "state": row[2],
                "unit_preference": row[3] if len(row) > 3 else "",
                "income_verified": row[4] if len(row) > 4 else "",
                "last_updated": row[5] if len(row) > 5 else "",
                "last_email_id": row[6] if len(row) > 6 else "",
            })
    return leads


def get_active_leads(service) -> list[dict]:
    """Return all leads not in a terminal state (QUALIFIED or DISQUALIFIED)."""
    result = (
        service.spreadsheets()
        .values()
        .get(spreadsheetId=config.SPREADSHEET_ID, range=f"{SHEET_NAME}!A:G")
        .execute()
    )
    rows = result.get("values", [])
    active = []
    for i, row in enumerate(rows[1:], start=2):
        if row and len(row) >= 3 and row[2] not in ("APPLIED_DIRECTLY", "DISQUALIFIED", "OWNER_TO_SCHEDULE", "SHOWING_COMPLETE"):
            active.append({
                "row_index": i,
                "email": row[0],
                "name": row[1] if len(row) > 1 else "",
                "state": row[2],
                "unit_preference": row[3] if len(row) > 3 else "",
                "income_verified": row[4] if len(row) > 4 else "",
                "last_updated": row[5] if len(row) > 5 else "",
                "last_email_id": row[6] if len(row) > 6 else "",
            })
    return active


def add_lead(service, email: str, name: str) -> int:
    """Append a new lead row and return its 1-based row index."""
    values = [[email, name, "NEW", "", "", datetime.now().isoformat(), ""]]
    result = (
        service.spreadsheets()
        .values()
        .append(
            spreadsheetId=config.SPREADSHEET_ID,
            range=f"{SHEET_NAME}!A:G",
            valueInputOption="RAW",
            body={"values": values},
        )
        .execute()
    )
    updated_range = result["updates"]["updatedRange"]
    row_num = int(updated_range.split("!")[1].split(":")[0][1:])
    return row_num


def update_lead(
    service,
    row_index: int,
    state: str,
    email_id: str = "",
    unit_preference: Optional[str] = None,
    income_verified: Optional[bool] = None,
) -> None:
    """Update state and optionally unit/income fields for a lead row."""
    data = [
        {"range": f"{SHEET_NAME}!C{row_index}", "values": [[state]]},
        {"range": f"{SHEET_NAME}!F{row_index}", "values": [[datetime.now().isoformat()]]},
        {"range": f"{SHEET_NAME}!G{row_index}", "values": [[email_id]]},
    ]
    if unit_preference is not None:
        data.append(
            {"range": f"{SHEET_NAME}!D{row_index}", "values": [[unit_preference]]}
        )
    if income_verified is not None:
        data.append(
            {"range": f"{SHEET_NAME}!E{row_index}", "values": [[str(income_verified)]]}
        )

    service.spreadsheets().values().batchUpdate(
        spreadsheetId=config.SPREADSHEET_ID,
        body={"valueInputOption": "RAW", "data": data},
    ).execute()
