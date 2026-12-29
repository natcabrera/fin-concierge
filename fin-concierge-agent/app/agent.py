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

from typing import Any
from google.adk.agents import Agent
from google.adk.apps import App
from google.adk.models import Gemini
from google.adk.tools import BaseTool, ToolContext
from google.genai import types
from pydantic import BaseModel

from app.logger import log_tool_intent, log_tool_outcome
from app.tools import (
    SpendingRequest,
    SpendingResponse,
    Transaction,
    TransferRequest,
    TransferResponse,
    analyze_spending,
    transfer_funds,
    validate_transfer_request,
)

# Re-export for compatibility with tests and callers
__all__ = [
    "SpendingRequest",
    "SpendingResponse",
    "Transaction",
    "TransferRequest",
    "TransferResponse",
    "analyze_spending",
    "transfer_funds",
    "validate_transfer_request",
    "spending_agent",
    "transfer_agent",
    "root_agent",
    "app",
    "guardrail_before_tool",
    "dump_model_after_tool",
]

MODEL = "gemini-3.8-flash"


async def dump_model_after_tool(
    tool: BaseTool, args: dict, tool_context: ToolContext, tool_response: Any
) -> dict | None:
    """Normalizes Pydantic model tool responses into standard dicts and logs outcome."""
    agent_name = getattr(tool_context, "agent_name", None) or "agent"
    session_id = getattr(tool_context, "session_id", None)

    outcome = "completed"
    error_msg = None
    if isinstance(tool_response, dict):
        status = tool_response.get("status")
        if status in ("error", "failed"):
            outcome = "error"
            error_msg = tool_response.get("message")
        elif status == "requires_confirmation":
            outcome = "requires_confirmation"
    elif isinstance(tool_response, BaseModel):
        status = getattr(tool_response, "status", None)
        if status in ("error", "failed"):
            outcome = "error"
            error_msg = getattr(tool_response, "message", None)
        elif status == "requires_confirmation":
            outcome = "requires_confirmation"

    log_tool_outcome(
        tool.name,
        outcome=outcome,
        result=tool_response,
        error=error_msg,
        agent_name=agent_name,
        session_id=session_id,
    )

    if isinstance(tool_response, BaseModel):
        return tool_response.model_dump()
    return None


async def guardrail_before_tool(
    tool: BaseTool, args: dict, tool_context: ToolContext
) -> dict | None:
    """Runtime guardrail and pre-execution logging hook capturing tool Intent."""
    agent_name = getattr(tool_context, "agent_name", None) or "agent"
    session_id = getattr(tool_context, "session_id", None)
    log_tool_intent(tool.name, args, agent_name=agent_name, session_id=session_id)

    if tool.name == "transfer_funds":
        req_data = args.get("request", args)
        if isinstance(req_data, dict):
            try:
                req = TransferRequest(**req_data)
                valid, msg = validate_transfer_request(req)
                if not valid:
                    err_resp = {
                        "status": "error",
                        "message": f"Guardrail validation failed: {msg}",
                    }
                    log_tool_outcome(
                        tool.name,
                        outcome="error",
                        error=msg,
                        result=err_resp,
                        agent_name=agent_name,
                        session_id=session_id,
                    )
                    return err_resp
            except Exception as e:
                err_resp = {"status": "error", "message": f"Invalid transfer request: {e}"}
                log_tool_outcome(
                    tool.name,
                    outcome="error",
                    error=str(e),
                    result=err_resp,
                    agent_name=agent_name,
                    session_id=session_id,
                )
                return err_resp
    return None


# ---------------------------------------------------------------------------
# Specialized Agents
# ---------------------------------------------------------------------------

spending_agent = Agent(
    name="spending_agent",
    model=Gemini(
        model=MODEL,
        retry_options=types.HttpRetryOptions(attempts=3),
    ),
    description=(
        "Specialized agent for financial analysis and budgeting. Handles expense categorization, "
        "spending breakdowns, and monthly budget inquiries."
    ),
    instruction=(
        "You are the spending analysis and budgeting specialist for FinConcierge.\n\n"
        "Guidelines:\n"
        "- Tools usage: Always use analyze_spending to investigate budget, expense, or spending inquiries.\n"
        "- Present a clear breakdown of expenses, total spent, budget limit, and remaining budget to the user.\n"
        "- Privacy & PII protection: Always mask sensitive financial identifiers, displaying only the last 4 digits (e.g., ****1234)."
    ),
    tools=[analyze_spending],
    before_tool_callback=guardrail_before_tool,
    after_tool_callback=dump_model_after_tool,
)

transfer_agent = Agent(
    name="transfer_agent",
    model=Gemini(
        model=MODEL,
        retry_options=types.HttpRetryOptions(attempts=3),
    ),
    description=(
        "Specialized agent for fund transfers. Handles money transfers between accounts, "
        "safety guardrails, and human approval for transactions."
    ),
    instruction=(
        "You are the fund transfer specialist for FinConcierge.\n\n"
        "Guidelines:\n"
        "- Tools usage: Always use transfer_funds to execute money transfers between accounts.\n"
        "- Programmatic Guardrail: All transfers must have a strictly positive amount and valid alphanumeric account identifiers.\n"
        "- Safety & Human-in-the-Loop (HITL): If a transfer amount exceeds $500, inform the user about the required human approval "
        "and ask for their explicit confirmation before proceeding with human_approved=True. Never execute a transfer over $500 "
        "without explicit user approval.\n"
        "- Privacy & PII protection: Always mask sensitive financial identifiers (such as bank account or card numbers), "
        "displaying only the last 4 digits (e.g., ****1234). Never leak unmasked account numbers."
    ),
    tools=[transfer_funds],
    before_tool_callback=guardrail_before_tool,
    after_tool_callback=dump_model_after_tool,
)


# ---------------------------------------------------------------------------
# Coordinator Agent (Root Agent)
# ---------------------------------------------------------------------------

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
    description="Coordinator agent that routes user requests to spending_agent or transfer_agent.",
    instruction=(
        "You are FinConcierge, a secure personal finance AI assistant coordinator.\n\n"
        "Your role is to coordinate and route financial requests to the appropriate specialized agent:\n"
        "- Route spending, budget, or expense inquiries to spending_agent.\n"
        "- Route fund transfer, money sending, or account transfer requests to transfer_agent.\n\n"
        "Guidelines:\n"
        "- Route promptly to the correct specialized agent based on user intent.\n"
        "- Privacy & PII protection: Always mask sensitive financial identifiers (such as bank account or card numbers), "
        "displaying only the last 4 digits (e.g., ****1234).\n"
        "- Safety & Human-in-the-Loop: Ensure all transfers over $500 receive human approval before completion."
    ),
    sub_agents=[spending_agent, transfer_agent],
)

app = App(
    root_agent=root_agent,
    name="app",
)
