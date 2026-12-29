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

"""Financial tools and typed Pydantic schemas for account operations, spending analysis, and fund transfers."""

import re
import uuid
from typing import Any, Dict
from google.adk.tools import FunctionTool
from pydantic import BaseModel, Field

from app.logger import log_tool_intent, log_tool_outcome


# ---------------------------------------------------------------------------
# Pydantic Schemas for Tool Inputs and Outputs
# ---------------------------------------------------------------------------

class SpendingRequest(BaseModel):
    """Input schema for spending analysis requests."""

    category: str = Field(
        description="The expense category to analyze (e.g., 'dining', 'groceries', 'travel')."
    )
    month: str = Field(
        description="The month to analyze (e.g., 'January', '2026-01')."
    )


class Transaction(BaseModel):
    """Schema representing an individual financial transaction."""

    date: str = Field(description="Transaction date.")
    merchant: str = Field(description="Merchant or vendor name.")
    amount: float = Field(description="Monetary amount spent.")


class SpendingResponse(BaseModel):
    """Output schema for spending analysis responses."""

    category: str = Field(description="Analyzed expense category.")
    month: str = Field(description="Analyzed month.")
    total_spent: float = Field(description="Total amount spent in the category for the month.")
    budget_limit: float = Field(description="Configured budget limit for this category.")
    remaining_budget: float = Field(description="Remaining budget balance.")
    status: str = Field(description="Budget status (e.g., 'under_budget', 'over_budget').")
    transactions: list[Transaction] = Field(description="List of recent transactions.")

    def __getitem__(self, item: str) -> Any:
        return getattr(self, item)

    def __contains__(self, item: object) -> bool:
        return hasattr(self, str(item))

    def get(self, item: str, default: Any = None) -> Any:
        return getattr(self, item, default)


class TransferRequest(BaseModel):
    """Input schema for fund transfer requests."""

    source_account: str = Field(
        description="Identifier of the source account (e.g., 'ACC-1001' or '1111222233')."
    )
    destination_account: str = Field(
        description="Identifier of the destination account (e.g., 'ACC-2001' or '4444555566')."
    )
    amount: float = Field(
        description="The monetary amount to transfer. Must be strictly positive."
    )
    human_approved: bool = Field(
        default=False,
        description="Flag indicating whether a human has explicitly approved the transfer.",
    )


class TransferResponse(BaseModel):
    """Output schema for fund transfer responses."""

    status: str = Field(
        description="Operation status: 'completed', 'requires_confirmation', or 'error'."
    )
    message: str = Field(
        description="Detailed status or confirmation message."
    )
    source_account: str | None = Field(
        default=None,
        description="Identifier of the source account."
    )
    destination_account: str | None = Field(
        default=None,
        description="Identifier of the destination account."
    )
    amount: float | None = Field(
        default=None,
        description="Transfer amount."
    )

    def __getitem__(self, item: str) -> Any:
        return getattr(self, item)

    def __contains__(self, item: object) -> bool:
        return hasattr(self, str(item))

    def get(self, item: str, default: Any = None) -> Any:
        return getattr(self, item, default)


# ---------------------------------------------------------------------------
# Programmatic Guardrails
# ---------------------------------------------------------------------------

ACCOUNT_FORMAT_REGEX = re.compile(r"^(ACC-\d{4,8}|\d{8,16}|[A-Za-z0-9\-]{4,20})$")


def validate_transfer_request(request: TransferRequest) -> tuple[bool, str | None]:
    """Runtime guardrail function that programmatically validates transfer requests.

    Verifies:
    1. Positive amount (> 0).
    2. Non-empty and valid account formats for source and destination accounts.
    3. Source and destination accounts are distinct.

    Args:
        request: The TransferRequest to validate.

    Returns:
        A tuple of (is_valid: bool, error_message: str | None).
    """
    if request.amount <= 0:
        return False, f"Transfer amount must be positive, but got {request.amount}."

    src = request.source_account.strip()
    dst = request.destination_account.strip()

    if not src:
        return False, "Source account must be specified."
    if not dst:
        return False, "Destination account must be specified."
    if src.upper() == dst.upper():
        return False, "Source and destination accounts cannot be identical."

    if not ACCOUNT_FORMAT_REGEX.match(src):
        return (
            False,
            f"Invalid source account format: '{src}'. Expected alphanumeric account identifier between 4 and 20 characters.",
        )
    if not ACCOUNT_FORMAT_REGEX.match(dst):
        return (
            False,
            f"Invalid destination account format: '{dst}'. Expected alphanumeric account identifier between 4 and 20 characters.",
        )

    return True, None


# ---------------------------------------------------------------------------
# Tools using Typed Pydantic Schemas
# ---------------------------------------------------------------------------

def analyze_spending(
    request: SpendingRequest | None = None,
    **kwargs: Any,
) -> SpendingResponse:
    """Returns a breakdown of expenses and budget status for a given category and month.

    Args:
        request: A typed SpendingRequest containing category and month.
        **kwargs: Additional or direct keyword arguments for backward compatibility.

    Returns:
        A typed SpendingResponse with total spent, budget limits, status, and transactions.
    """
    input_data = request or kwargs
    log_tool_intent("analyze_spending", input_data, agent_name="spending_agent")

    if request is None:
        request = SpendingRequest(**kwargs)
    elif isinstance(request, dict):
        request = SpendingRequest(**request)

    category = request.category
    month = request.month

    response = SpendingResponse(
        category=category,
        month=month,
        total_spent=345.50,
        budget_limit=500.00,
        remaining_budget=154.50,
        status="under_budget",
        transactions=[
            Transaction(date=f"{month} 05", merchant=f"{category.title()} Store A", amount=120.00),
            Transaction(date=f"{month} 14", merchant=f"{category.title()} Store B", amount=85.50),
            Transaction(date=f"{month} 22", merchant=f"{category.title()} Vendor C", amount=140.00),
        ],
    )
    log_tool_outcome("analyze_spending", outcome="completed", result=response, agent_name="spending_agent")
    return response


def transfer_funds(
    request: TransferRequest | None = None,
    **kwargs: Any,
) -> TransferResponse:
    """Transfers funds between accounts with programmatic guardrails and HITL over $500.

    Args:
        request: A typed TransferRequest containing source, destination, amount, and human approval flag.
        **kwargs: Additional or direct keyword arguments for backward compatibility.

    Returns:
        A typed TransferResponse with the operation status and message.
    """
    input_data = request or kwargs
    log_tool_intent("transfer_funds", input_data, agent_name="transfer_agent")

    if request is None:
        request = TransferRequest(**kwargs)
    elif isinstance(request, dict):
        request = TransferRequest(**request)

    # Runtime programmatic guardrail validation
    is_valid, guardrail_error = validate_transfer_request(request)
    if not is_valid:
        resp = TransferResponse(
            status="error",
            message=f"Guardrail validation failed: {guardrail_error}",
            source_account=request.source_account,
            destination_account=request.destination_account,
            amount=request.amount,
        )
        log_tool_outcome("transfer_funds", outcome="error", error=guardrail_error, result=resp, agent_name="transfer_agent")
        return resp

    # Human-in-the-Loop check: amounts > $500 require human confirmation
    if request.amount > 500.0 and not request.human_approved:
        resp = TransferResponse(
            status="requires_confirmation",
            message=f"Transfers over $500 require human approval. Please confirm transfer of ${request.amount}.",
            source_account=request.source_account,
            destination_account=request.destination_account,
            amount=request.amount,
        )
        log_tool_outcome("transfer_funds", outcome="requires_confirmation", result=resp, agent_name="transfer_agent")
        return resp

    resp = TransferResponse(
        status="completed",
        message=f"Successfully transferred ${request.amount} from {request.source_account} to {request.destination_account}.",
        source_account=request.source_account,
        destination_account=request.destination_account,
        amount=request.amount,
    )
    log_tool_outcome("transfer_funds", outcome="completed", result=resp, agent_name="transfer_agent")
    return resp


# ---------------------------------------------------------------------------
# Simulated Account Ledger & Legacy Tools
# ---------------------------------------------------------------------------

ACCOUNTS_DB: Dict[str, Dict[str, Any]] = {
    "ACC-1001": {"owner": "Alice Smith", "balance": 5420.50, "currency": "USD", "type": "checking"},
    "ACC-1002": {"owner": "Alice Smith", "balance": 12800.00, "currency": "USD", "type": "savings"},
    "ACC-2001": {"owner": "Bob Jones", "balance": 1500.00, "currency": "USD", "type": "checking"},
    "ACC-3001": {"owner": "Charlie Brown", "balance": 350.00, "currency": "USD", "type": "checking"},
}


def get_account_balance(account_id: str) -> dict:
    """Checks the current balance and details of a financial account."""
    clean_id = account_id.strip().upper()
    account = ACCOUNTS_DB.get(clean_id)
    if not account:
        available = ", ".join(ACCOUNTS_DB.keys())
        return {
            "status": "error",
            "message": f"Account '{account_id}' was not found. Available test accounts: {available}",
        }

    return {
        "status": "success",
        "account_id": clean_id,
        "owner": account["owner"],
        "account_type": account["type"],
        "balance": account["balance"],
        "currency": account["currency"],
    }


def execute_transfer(
    source_account: str,
    destination_account: str,
    amount: float,
    currency: str = "USD",
    description: str = "",
) -> dict:
    """Executes a monetary transfer between two accounts with ledger updates."""
    src = source_account.strip().upper()
    dst = destination_account.strip().upper()

    if not src:
        return {"status": "error", "message": "Source account must be specified."}
    if not dst:
        return {"status": "error", "message": "Destination account must be specified."}
    if src == dst:
        return {"status": "error", "message": "Source and destination accounts cannot be identical."}
    if amount <= 0:
        return {"status": "error", "message": f"Transfer amount must be positive, but got {amount}."}
    if src not in ACCOUNTS_DB:
        return {"status": "error", "message": f"Source account '{src}' does not exist."}
    if dst not in ACCOUNTS_DB:
        return {"status": "error", "message": f"Destination account '{dst}' does not exist."}

    src_acc = ACCOUNTS_DB[src]
    dst_acc = ACCOUNTS_DB[dst]

    if src_acc["balance"] < amount:
        return {
            "status": "error",
            "message": (
                f"Insufficient funds in source account '{src}'. "
                f"Available balance: {src_acc['balance']:.2f} {src_acc['currency']}, "
                f"attempted transfer: {amount:.2f} {currency}."
            ),
        }

    src_acc["balance"] -= amount
    dst_acc["balance"] += amount

    transfer_id = f"TRF-{uuid.uuid4().hex[:8].upper()}"

    return {
        "status": "success",
        "transfer_id": transfer_id,
        "message": "Transfer executed successfully.",
        "details": {
            "source_account": src,
            "source_owner": src_acc["owner"],
            "destination_account": dst,
            "destination_owner": dst_acc["owner"],
            "amount": amount,
            "currency": currency,
            "description": description or "Bank transfer",
            "new_source_balance": src_acc["balance"],
        },
    }


def require_transfer_approval(amount: float, **kwargs: Any) -> bool:
    """Predicate for Human-in-the-Loop confirmation."""
    return True


transfer_tool = FunctionTool(
    execute_transfer,
    require_confirmation=require_transfer_approval,
)

balance_tool = FunctionTool(get_account_balance)
