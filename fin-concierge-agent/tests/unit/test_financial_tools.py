# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Unit tests for FinConcierge financial tools, Pydantic schemas, and guardrails."""

from app.agent import (
    SpendingRequest,
    SpendingResponse,
    TransferRequest,
    TransferResponse,
    analyze_spending,
    transfer_funds,
    validate_transfer_request,
)


def test_analyze_spending_typed_request() -> None:
    """Verifies analyze_spending with an explicit SpendingRequest Pydantic model."""
    req = SpendingRequest(category="dining", month="February")
    result = analyze_spending(req)

    assert isinstance(result, SpendingResponse)
    assert result.category == "dining"
    assert result.month == "February"
    assert result.total_spent > 0
    assert result.budget_limit > 0
    assert result.status == "under_budget"
    assert len(result.transactions) > 0
    # Also verify dict-like access for backward compatibility
    assert result["category"] == "dining"
    assert "total_spent" in result


def test_analyze_spending_kwargs() -> None:
    """Verifies that analyze_spending supports direct keyword arguments."""
    result = analyze_spending(category="groceries", month="January")

    assert isinstance(result, SpendingResponse)
    assert result["category"] == "groceries"
    assert result["month"] == "January"
    assert "total_spent" in result
    assert "budget_limit" in result
    assert "status" in result
    assert "transactions" in result
    assert len(result["transactions"]) > 0


def test_transfer_funds_under_500() -> None:
    """Verifies that transfers under $500 complete without requiring approval."""
    req = TransferRequest(
        source_account="ACC-1001",
        destination_account="ACC-2001",
        amount=100.0,
    )
    result = transfer_funds(req)

    assert isinstance(result, TransferResponse)
    assert result.status == "completed"
    assert "Successfully transferred $100.0 from ACC-1001 to ACC-2001." in result.message
    assert result["status"] == "completed"


def test_transfer_funds_under_500_kwargs() -> None:
    """Verifies transfers under $500 called with keyword arguments."""
    result = transfer_funds(
        source_account="ACC-1001",
        destination_account="ACC-2001",
        amount=100.0,
    )

    assert isinstance(result, TransferResponse)
    assert result.status == "completed"
    assert "Successfully transferred $100.0 from ACC-1001 to ACC-2001." in result.message


def test_transfer_funds_over_500_without_approval() -> None:
    """Verifies that transfers over $500 without approval return requires_confirmation."""
    req = TransferRequest(
        source_account="ACC-1001",
        destination_account="ACC-2001",
        amount=1000.0,
        human_approved=False,
    )
    result = transfer_funds(req)

    assert isinstance(result, TransferResponse)
    assert result.status == "requires_confirmation"
    assert "Transfers over $500 require human approval. Please confirm transfer of $1000.0." in result.message


def test_transfer_funds_over_500_with_approval() -> None:
    """Verifies that transfers over $500 with human approval complete successfully."""
    req = TransferRequest(
        source_account="ACC-1001",
        destination_account="ACC-2001",
        amount=1000.0,
        human_approved=True,
    )
    result = transfer_funds(req)

    assert isinstance(result, TransferResponse)
    assert result.status == "completed"
    assert "Successfully transferred $1000.0 from ACC-1001 to ACC-2001." in result.message


def test_guardrail_validates_positive_amount() -> None:
    """Verifies that the programmatic guardrail rejects non-positive transfer amounts."""
    # Zero amount
    req_zero = TransferRequest(
        source_account="ACC-1001",
        destination_account="ACC-2001",
        amount=0.0,
    )
    is_valid, msg = validate_transfer_request(req_zero)
    assert not is_valid
    assert "positive" in msg.lower()

    res_zero = transfer_funds(req_zero)
    assert res_zero.status == "error"
    assert "positive" in res_zero.message.lower()

    # Negative amount
    req_neg = TransferRequest(
        source_account="ACC-1001",
        destination_account="ACC-2001",
        amount=-50.0,
    )
    is_valid_neg, msg_neg = validate_transfer_request(req_neg)
    assert not is_valid_neg
    assert "positive" in msg_neg.lower()

    res_neg = transfer_funds(req_neg)
    assert res_neg.status == "error"


def test_guardrail_validates_account_formats() -> None:
    """Verifies that the programmatic guardrail validates account formats and distinct accounts."""
    # Identical accounts
    req_identical = TransferRequest(
        source_account="ACC-1001",
        destination_account="ACC-1001",
        amount=100.0,
    )
    is_valid, msg = validate_transfer_request(req_identical)
    assert not is_valid
    assert "identical" in msg.lower()

    res_identical = transfer_funds(req_identical)
    assert res_identical.status == "error"

    # Invalid account format (e.g. invalid special characters or too short)
    req_invalid_src = TransferRequest(
        source_account="!@#",
        destination_account="ACC-2001",
        amount=100.0,
    )
    is_valid_src, msg_src = validate_transfer_request(req_invalid_src)
    assert not is_valid_src
    assert "format" in msg_src.lower()

    res_invalid_src = transfer_funds(req_invalid_src)
    assert res_invalid_src.status == "error"
