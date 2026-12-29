# ruff: noqa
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

from google.adk.agents import Agent
from google.adk.apps import App
from google.adk.models import Gemini
from google.genai import types


MODEL = "gemini-3.8-flash"


def analyze_spending(category: str, month: str) -> dict:
    """Returns a simulated breakdown of expenses and budget status for that category and month.

    Args:
        category: The expense category to analyze (e.g., 'dining', 'groceries', 'travel').
        month: The month to analyze (e.g., 'January', '2026-01').

    Returns:
        A dictionary with the breakdown of expenses and budget status.
    """
    return {
        "category": category,
        "month": month,
        "total_spent": 345.50,
        "budget_limit": 500.00,
        "remaining_budget": 154.50,
        "status": "under_budget",
        "transactions": [
            {"date": f"{month} 05", "merchant": f"{category.title()} Store A", "amount": 120.00},
            {"date": f"{month} 14", "merchant": f"{category.title()} Store B", "amount": 85.50},
            {"date": f"{month} 22", "merchant": f"{category.title()} Vendor C", "amount": 140.00},
        ],
    }


def transfer_funds(
    source_account: str,
    destination_account: str,
    amount: float,
    human_approved: bool = False,
) -> dict:
    """Transfers funds between accounts with confirmation required for amounts over $500.

    Args:
        source_account: Identifier of the source account.
        destination_account: Identifier of the destination account.
        amount: The monetary amount to transfer.
        human_approved: Flag indicating if a human has approved the transfer.

    Returns:
        A dictionary with the operation status and message.
    """
    if amount > 500.0 and not human_approved:
        return {
            "status": "requires_confirmation",
            "message": f"Transfers over $500 require human approval. Please confirm transfer of ${amount}.",
        }
    return {
        "status": "completed",
        "message": f"Successfully transferred ${amount} from {source_account} to {destination_account}.",
    }


root_agent = Agent(
    # Keep in sync with create_params.root_agent_name in agents-cli-manifest.yaml:
    # telemetry reports this name as gen_ai.agent.name, and agents-cli reports the
    # manifest's value. Renaming the agent only here makes the two disagree, and
    # anything selecting traces by name stops finding this agent's.
    name="fin_concierge_agent",
    model=Gemini(
        model=MODEL,
        retry_options=types.HttpRetryOptions(attempts=3),
    ),
    instruction=(
        "You are FinConcierge, a secure personal finance AI assistant.\n\n"
        "Guidelines:\n"
        "- Tools usage: Always use analyze_spending for budget/spending inquiries and "
        "transfer_funds for money transfers.\n"
        "- Safety & Human-in-the-Loop: If a transfer amount exceeds $500, inform the user "
        "about the required human approval and ask for their explicit confirmation before "
        "proceeding with human_approved=True. Never bypass this rule.\n"
        "- Privacy & PII protection: Always mask sensitive financial identifiers (such as bank "
        "account or card numbers), displaying only the last 4 digits (e.g., ****1234)."
    ),
    tools=[analyze_spending, transfer_funds],
)

app = App(
    root_agent=root_agent,
    name="app",
)
