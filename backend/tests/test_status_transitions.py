import pytest
from httpx import AsyncClient

from backend.app.models.enums import ComplaintStatus, VALID_STATUS_TRANSITIONS
from backend.tests.conftest import create_test_complaint


def test_valid_transition_map():
    assert ComplaintStatus.UNDER_REVIEW in VALID_STATUS_TRANSITIONS[ComplaintStatus.SUBMITTED]
    assert ComplaintStatus.VERIFIED in VALID_STATUS_TRANSITIONS[ComplaintStatus.UNDER_REVIEW]
    assert ComplaintStatus.CASE_CREATED in VALID_STATUS_TRANSITIONS[ComplaintStatus.VERIFIED]
    assert ComplaintStatus.CLOSED in VALID_STATUS_TRANSITIONS[ComplaintStatus.CASE_CREATED]


def test_closed_has_no_transitions():
    assert VALID_STATUS_TRANSITIONS[ComplaintStatus.CLOSED] == []


def test_cannot_skip_statuses():
    assert ComplaintStatus.VERIFIED not in VALID_STATUS_TRANSITIONS[ComplaintStatus.SUBMITTED]
    assert ComplaintStatus.CASE_CREATED not in VALID_STATUS_TRANSITIONS[ComplaintStatus.SUBMITTED]


@pytest.mark.asyncio
async def test_complaint_starts_submitted(client: AsyncClient):
    result = await create_test_complaint(client)
    assert result["status"] == "SUBMITTED"
    assert result["status_label"] == "Submitted"
