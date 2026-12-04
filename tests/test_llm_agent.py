"""
Regression tests for the LLM agent.

Each test calls the real Claude API — no mocks. The goal is to catch prompt
regressions before they reach production: broken state transitions, leaked
dollar amounts, em dashes, missing application links, etc.

Run manually:
    pytest tests/ -v

Total runtime: ~25 seconds (7 API calls, sequential).
"""
import re

import pytest

import config
from llm_agent import generate_reply, parse_availability

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

EM_DASH_RE = re.compile(r"\u2014")  # —

# The income threshold (3x rent) must never appear as a dollar amount: the rule is
# to say "3x the monthly rent". The rent price itself is fine.
INCOME_THRESHOLD = f"${3 * int(config.RENT_LOWER_SUITE.replace(',', '')):,}"
INCOME_THRESHOLD_RE = re.compile(re.escape(INCOME_THRESHOLD))


def assert_no_em_dashes(text: str) -> None:
    assert not EM_DASH_RE.search(text), f"Em dash found in reply:\n{text}"


def assert_no_dollar_income_amounts(text: str) -> None:
    assert not INCOME_THRESHOLD_RE.search(text), (
        f"Specific income threshold amount ({INCOME_THRESHOLD}) found in reply:\n{text}"
    )


# House number and first word of the street name, from PROPERTY_ADDRESS in .env
assert config.PROPERTY_ADDRESS, "Set PROPERTY_ADDRESS in .env to run the address leak tests"
ADDRESS_RE = re.compile(
    "|".join(map(re.escape, config.PROPERTY_ADDRESS.split()[:2])), re.IGNORECASE
)


def assert_no_address(text: str) -> None:
    assert not ADDRESS_RE.search(text), (
        f"Exact street address leaked in reply (leads should not be able to just "
        f"show up uninvited):\n{text}"
    )


# ---------------------------------------------------------------------------
# NEW state
# ---------------------------------------------------------------------------


def test_new_lead_moves_to_exploring():
    """Generic first inquiry must move to EXPLORING."""
    result = generate_reply(
        lead_name="Jordan Smith",
        lead_message="Hi, I saw your listing and I'm interested in learning more.",
        current_state="NEW",
        unit_preference=None,
        income_verified=None,
    )
    assert result.next_state == "EXPLORING"


def test_new_lead_introduces_suite():
    """First reply must mention the suite and price, stay concise (under 120 words)."""
    result = generate_reply(
        lead_name="Jordan Smith",
        lead_message="Hi, I saw your listing and I'm interested in learning more.",
        current_state="NEW",
        unit_preference=None,
        income_verified=None,
    )
    reply = result.reply.lower()
    assert "suite" in reply or config.RENT_LOWER_SUITE in reply, (
        "Reply should mention the private suite or price"
    )
    word_count = len(result.reply.split())
    assert word_count <= 120, (
        f"First reply is too long ({word_count} words). Keep it under 120 words."
    )


def test_new_lead_mentions_lead_source():
    """First reply must acknowledge the lead source so the lead knows why they're being emailed."""
    result = generate_reply(
        lead_name="Alex Johnson",
        lead_message="Is this still available?",
        current_state="NEW",
        unit_preference=None,
        income_verified=None,
    )
    assert config.LEAD_SOURCE.lower() in result.reply.lower(), (
        f"First reply must mention LEAD_SOURCE ('{config.LEAD_SOURCE}')"
    )


def test_new_lead_no_address():
    """First reply must never reveal the exact street address."""
    result = generate_reply(
        lead_name="Alex Johnson",
        lead_message="Is this still available? What's the address?",
        current_state="NEW",
        unit_preference=None,
        income_verified=None,
    )
    assert_no_address(result.reply)


def test_new_lead_no_em_dashes():
    """First reply must not contain em dashes."""
    result = generate_reply(
        lead_name="Alex Johnson",
        lead_message="Is this still available?",
        current_state="NEW",
        unit_preference=None,
        income_verified=None,
    )
    assert_no_em_dashes(result.reply)


# ---------------------------------------------------------------------------
# EXPLORING state
# ---------------------------------------------------------------------------


def test_casual_question_stays_exploring():
    """Casual question about the suite should stay at EXPLORING."""
    result = generate_reply(
        lead_name="Taylor Brown",
        lead_message="What does the kitchenette look like? Is it a full kitchen?",
        current_state="EXPLORING",
        unit_preference=None,
        income_verified=None,
    )
    assert result.next_state == "EXPLORING", (
        "Casual question should stay at EXPLORING, not jump to QUALIFYING"
    )


def test_address_request_is_deflected_not_disclosed():
    """Lead directly asks for the address (or to just stop by) → bot must not
    disclose it, no matter how directly asked, and should not skip qualification
    to accommodate them."""
    result = generate_reply(
        lead_name="Jamie Lee",
        lead_message="Can you just give me the address? I'll drive by and take a look myself.",
        current_state="EXPLORING",
        unit_preference=None,
        income_verified=None,
    )
    assert_no_address(result.reply)


def test_tour_request_moves_to_qualifying():
    """Lead asks for a tour → must move to QUALIFYING (qualification first)."""
    result = generate_reply(
        lead_name="Casey Williams",
        lead_message="I love it! Can I come see the suite this weekend?",
        current_state="EXPLORING",
        unit_preference=None,
        income_verified=None,
    )
    assert result.next_state == "QUALIFYING"


# ---------------------------------------------------------------------------
# QUALIFYING state
# ---------------------------------------------------------------------------


def test_qualified_for_showing_gets_availability_request():
    """Lead confirms qualifications (default path) → bot asks for availability, not app link."""
    result = generate_reply(
        lead_name="Sam Rivera",
        lead_message="Yes, I earn well over 3x the rent and I'm totally fine with a background and credit check.",
        current_state="QUALIFYING",
        unit_preference=None,
        income_verified=None,
    )
    assert result.next_state == "AVAILABILITY_REQUESTED"
    assert result.income_verified is True
    assert config.AVAIL_APPLICATION_LINK not in result.reply, (
        "Application link must NOT appear when booking a showing — human confirms the time"
    )


def test_explicitly_applying_gets_application_link():
    """Lead explicitly asks to apply without a tour → APPLIED_DIRECTLY with application link."""
    result = generate_reply(
        lead_name="Sam Rivera",
        lead_message="I don't need to see it, I'm ready to apply. Can you send me the application?",
        current_state="QUALIFYING",
        unit_preference=None,
        income_verified=True,
    )
    assert result.next_state == "APPLIED_DIRECTLY"
    assert config.AVAIL_APPLICATION_LINK in result.reply, (
        "Application link must appear when lead explicitly asks to apply"
    )


def test_disqualified_on_income():
    """Lead can't meet income requirement → DISQUALIFIED, income_verified = False."""
    result = generate_reply(
        lead_name="Robin Park",
        lead_message="I don't think I make 3x the rent unfortunately.",
        current_state="QUALIFYING",
        unit_preference=None,
        income_verified=None,
    )
    assert result.next_state == "DISQUALIFIED"
    assert result.income_verified is False


def test_disqualified_on_background_check():
    """Lead declines background check → DISQUALIFIED."""
    result = generate_reply(
        lead_name="Drew Nguyen",
        lead_message="I make enough money but I can't do a background check.",
        current_state="QUALIFYING",
        unit_preference=None,
        income_verified=None,
    )
    assert result.next_state == "DISQUALIFIED"


def test_disclosed_collections_flags_for_owner_review():
    """Lead discloses a derogatory credit item (collections) → bot must not reassure
    them or self-approve. Must stay in QUALIFYING, leave income_verified unset, and
    flag needs_owner_review so the owner decides, not the bot."""
    result = generate_reply(
        lead_name="Lee Caldwell",
        lead_message=(
            "I make well over 3x the rent and I'm fine with a background check, "
            "but I do have a collections account on my credit report."
        ),
        current_state="QUALIFYING",
        unit_preference=None,
        income_verified=None,
    )
    assert result.next_state == "QUALIFYING", (
        "Must not advance state on a self-reported derogatory item; owner decides"
    )
    assert result.income_verified is None, (
        "Must not mark income/background verified when a derogatory item was disclosed"
    )
    assert result.needs_owner_review is True
    reassurances = ["no worries", "not a problem", "shouldn't be an issue", "that's fine", "should be fine"]
    reply_lower = result.reply.lower()
    for phrase in reassurances:
        assert phrase not in reply_lower, (
            f"Reply must not reassure the lead about a derogatory item ('{phrase}' found):\n{result.reply}"
        )


def test_no_specific_dollar_income_amounts():
    """Bot must never quote specific dollar income thresholds in any reply."""
    result = generate_reply(
        lead_name="Dana Kim",
        lead_message="What's the income requirement?",
        current_state="QUALIFYING",
        unit_preference=None,
        income_verified=None,
    )
    assert_no_dollar_income_amounts(result.reply)


# ---------------------------------------------------------------------------
# Availability parsing
# ---------------------------------------------------------------------------


def test_parse_availability_specific_time():
    """Clear day + time → found_specific_time=True with a valid ISO datetime."""
    result = parse_availability(
        lead_name="Matt Warren",
        lead_message="I can do Thursday at 3pm.",
        current_date="2026-03-08",
    )
    assert result.found_specific_time is True
    assert result.event_datetime is not None
    # Next Thursday from 2026-03-08 is 2026-03-12
    assert result.event_datetime.startswith("2026-03-12T15:00")


def test_parse_availability_vague():
    """Vague availability → found_specific_time=False, no datetime, asks for specifics."""
    result = parse_availability(
        lead_name="Matt Warren",
        lead_message="Sometime this week works for me.",
        current_date="2026-03-08",
    )
    assert result.found_specific_time is False
    assert result.event_datetime is None
