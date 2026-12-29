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

"""Unit tests for FinConcierge financial tools."""

from app.agent import analyze_spending, transfer_funds


def test_analyze_spending() -> None:
    """Verifies that analyze_spending returns spending data and budget status."""
    result = analyze_spending(category="groceries", month="January")

    assert isinstance(result, dict)
    assert result["category"] == "groceries"
    assert result["month"] == "January"
    assert "total_spent" in result
    assert "budget_limit" in result
    assert "status" in result
    assert "transactions" in result
    assert len(result["transactions"]) > 0


def test_transfer_funds_under_500() -> None:
    """Verifies that transfers under $500 complete without requiring approval."""
    result = transfer_funds(
        source_account="ACC-1001",
        destination_account="ACC-2001",
        amount=100.0,
    )

    assert isinstance(result, dict)
    assert result["status"] == "completed"
    assert "Successfully transferred $100.0 from ACC-1001 to ACC-2001." in result["message"]


def test_transfer_funds_over_500_without_approval() -> None:
    """Verifies that transfers over $500 without approval return requires_confirmation."""
    result = transfer_funds(
        source_account="ACC-1001",
        destination_account="ACC-2001",
        amount=1000.0,
        human_approved=False,
    )

    assert isinstance(result, dict)
    assert result["status"] == "requires_confirmation"
    assert "Transfers over $500 require human approval. Please confirm transfer of $1000.0." in result["message"]


def test_transfer_funds_over_500_with_approval() -> None:
    """Verifies that transfers over $500 with human approval complete successfully."""
    result = transfer_funds(
        source_account="ACC-1001",
        destination_account="ACC-2001",
        amount=1000.0,
        human_approved=True,
    )

    assert isinstance(result, dict)
    assert result["status"] == "completed"
    assert "Successfully transferred $1000.0 from ACC-1001 to ACC-2001." in result["message"]
