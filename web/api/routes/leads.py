"""Lead endpoints: list, detail, per-lead logs, state override."""
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException

import config
import gmail_client
import sheets_client
from ..auth import verify_token
from ..models import LeadDetail, LeadRow, LogsResponse, StateUpdateRequest, ThreadMessage

router = APIRouter(dependencies=[Depends(verify_token)])

_VALID_STATES = {
    "NEW",
    "EXPLORING",
    "QUALIFYING",
    "AVAILABILITY_REQUESTED",
    "OWNER_TO_SCHEDULE",
    "SHOWING_COMPLETE",
    "APPLIED_DIRECTLY",
    "DISQUALIFIED",
    "UNIT_PENDING",
    "INCOME_PENDING",
    "SHOWING_REQUESTED",
    "SHOWING_SCHEDULED",
    "QUALIFIED",
}


def _get_services():
    creds = gmail_client.get_credentials()
    return gmail_client.get_gmail_service(creds), sheets_client.get_sheets_service(creds)


def _row_to_lead_row(row: dict) -> LeadRow:
    return LeadRow(
        email=row["email"],
        name=row.get("name", ""),
        state=row.get("state", "NEW"),
        unit_preference=row.get("unit_preference", ""),
        income_verified=row.get("income_verified", ""),
        last_updated=row.get("last_updated", ""),
        last_email_id=row.get("last_email_id", ""),
    )


@router.get("/leads", response_model=list[LeadRow])
def list_leads():
    _, sheets_svc = _get_services()
    rows = sheets_client.get_all_leads(sheets_svc)
    leads = [_row_to_lead_row(r) for r in rows]
    leads.sort(key=lambda x: x.last_updated, reverse=True)
    return leads


@router.get("/leads/{email}", response_model=LeadDetail)
def get_lead_detail(email: str):
    gmail_svc, sheets_svc = _get_services()
    row = sheets_client.get_lead(sheets_svc, email)
    if not row:
        raise HTTPException(status_code=404, detail="Lead not found")

    thread: list[ThreadMessage] = []
    last_email_id = row.get("last_email_id", "")
    if last_email_id:
        try:
            my_email = gmail_client.get_my_email(gmail_svc)
            thread_id = gmail_client.get_message_thread_id(gmail_svc, last_email_id)
            raw = gmail_client.get_thread_conversation(gmail_svc, thread_id, my_email)
            thread = [ThreadMessage(role=m["role"], content=m["content"]) for m in raw]
        except Exception:
            pass  # best-effort — return lead without thread on any Gmail error

    return LeadDetail(**_row_to_lead_row(row).model_dump(), thread=thread)


@router.get("/leads/{email}/logs", response_model=LogsResponse)
def get_lead_logs(email: str):
    """Return log lines that mention this lead's email address."""
    log_file = Path(config.LOG_FILE)
    if not log_file.exists():
        return LogsResponse(lines=[])
    with open(log_file) as f:
        all_lines = f.readlines()
    needle = email.lower()
    filtered = [ln.rstrip("\n") for ln in all_lines if needle in ln.lower()]
    return LogsResponse(lines=filtered)


@router.patch("/leads/{email}/state", response_model=LeadRow)
def update_lead_state(email: str, body: StateUpdateRequest):
    _, sheets_svc = _get_services()
    row = sheets_client.get_lead(sheets_svc, email)
    if not row:
        raise HTTPException(status_code=404, detail="Lead not found")
    if body.state not in _VALID_STATES:
        raise HTTPException(status_code=400, detail=f"Invalid state: {body.state}")

    sheets_client.update_lead(
        sheets_svc,
        row["row_index"],
        body.state,
        email_id=row.get("last_email_id", ""),
    )
    updated = sheets_client.get_lead(sheets_svc, email)
    return _row_to_lead_row(updated)
