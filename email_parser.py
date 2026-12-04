"""Parse Avail lead notification emails to extract lead details."""
import re
from dataclasses import dataclass
from typing import Optional


@dataclass
class LeadInfo:
    name: str
    email: str
    message: str


def parse_avail_notification(email_body: str) -> Optional[LeadInfo]:
    """
    Extract name, email, and initial message from an Avail notification body.
    Returns None if a lead email address cannot be found.
    """
    name = _extract_name(email_body)
    lead_email = _extract_lead_email(email_body)
    if not lead_email:
        return None
    message = _extract_message(email_body)
    return LeadInfo(name=name, email=lead_email, message=message)


def _extract_name(body: str) -> str:
    patterns = [
        r"(?:Name|From|Applicant|Contact|Renter):\s*([^\n]+)",
        r"([A-Z][a-z]+ [A-Z][a-z]+) (?:has|sent|submitted|is interested)",
    ]
    for pattern in patterns:
        match = re.search(pattern, body, re.IGNORECASE)
        if match:
            return match.group(1).strip()
    return "Prospective Tenant"


def _extract_lead_email(body: str) -> Optional[str]:
    # Prefer a labeled email field first
    labeled = re.search(
        r"(?:Email|E-mail|Reply[- ]to|Contact email):\s*([a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,})",
        body,
        re.IGNORECASE,
    )
    if labeled:
        candidate = labeled.group(1).strip()
        if "avail.co" not in candidate and "noreply" not in candidate.lower():
            return candidate

    # Fall back to any email in the body that isn't Avail's
    for match in re.finditer(
        r"\b([a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,})\b", body
    ):
        candidate = match.group(1)
        if "avail.co" not in candidate and "noreply" not in candidate.lower():
            return candidate

    return None


def _extract_message(body: str) -> str:
    # Avail wraps the lead's message in double quotes after "Message from Lead:"
    quoted = re.search(
        r'Message from Lead:\s*"(.+?)"\s*(?:\r?\n\r?\n|--\s*\n|\Z)',
        body,
        re.IGNORECASE | re.DOTALL,
    )
    if quoted:
        msg = quoted.group(1).strip()
        msg = msg.replace("&apos;", "'").replace("&amp;", "&").replace("&quot;", '"')
        if len(msg) > 10:
            return msg

    patterns = [
        r"(?:Message|Note|Comments?|Initial Message|Lead Message):\s*\n?\s*(.+?)(?:\r?\n\r?\n|--\s*\n|\Z)",
        r"(?:wrote|says|said):\s*\n?\s*[\"']?(.+?)[\"']?\s*(?:\r?\n\r?\n|\Z)",
    ]
    for pattern in patterns:
        match = re.search(pattern, body, re.IGNORECASE | re.DOTALL)
        if match:
            msg = match.group(1).strip()
            msg = msg.replace("&apos;", "'").replace("&amp;", "&").replace("&quot;", '"')
            if len(msg) > 10:
                return msg
    return "No message provided."
