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

"""Financial tools for account operations and transfers with Human-in-the-Loop."""

import uuid
from typing import Any, Dict
from google.adk.tools import FunctionTool


# Simulated in-memory account ledger for demonstration
ACCOUNTS_DB: Dict[str, Dict[str, Any]] = {
    "ACC-1001": {"owner": "Alice Smith", "balance": 5420.50, "currency": "USD", "type": "checking"},
    "ACC-1002": {"owner": "Alice Smith", "balance": 12800.00, "currency": "USD", "type": "savings"},
    "ACC-2001": {"owner": "Bob Jones", "balance": 1500.00, "currency": "USD", "type": "checking"},
    "ACC-3001": {"owner": "Charlie Brown", "balance": 350.00, "currency": "USD", "type": "checking"},
}


def get_account_balance(account_id: str) -> dict:
    """Checks the current balance and details of a financial account.

    Args:
        account_id: The account identifier (e.g. 'ACC-1001').

    Returns:
        A dictionary with account balance, currency, owner and status.
    """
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
    """Executes a monetary transfer between two accounts.

    This is a sensitive operation that requires Human-in-the-Loop (HITL) confirmation
    before it is executed.

    Args:
        source_account: Identifier of the account from which funds are debited (e.g., 'ACC-1001').
        destination_account: Identifier of the recipient account (e.g., 'ACC-2001').
        amount: The monetary amount to transfer (must be positive).
        currency: The 3-letter currency code (default: 'USD').
        description: Optional transfer reference or description.

    Returns:
        A dictionary containing the transfer status, transaction ID, and details.
    """
    src = source_account.strip().upper()
    dst = destination_account.strip().upper()

    if not src:
        return {"status": "error", "message": "Source account must be specified."}
    if not dst:
        return {"status": "error", "message": "Destination account must be specified."}

    if src == dst:
        return {
            "status": "error",
            "message": "Source and destination accounts cannot be identical.",
        }

    if amount <= 0:
        return {
            "status": "error",
            "message": f"Transfer amount must be positive, but got {amount}.",
        }

    if src not in ACCOUNTS_DB:
        return {
            "status": "error",
            "message": f"Source account '{src}' does not exist.",
        }

    if dst not in ACCOUNTS_DB:
        return {
            "status": "error",
            "message": f"Destination account '{dst}' does not exist.",
        }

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

    # Execute transfer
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
    """Predicate for Human-in-the-Loop confirmation.

    All fund transfers require explicit human approval.
    """
    return True


# Tool wrapped with Human-in-the-Loop confirmation requirement
transfer_tool = FunctionTool(
    execute_transfer,
    require_confirmation=require_transfer_approval,
)

balance_tool = FunctionTool(get_account_balance)
