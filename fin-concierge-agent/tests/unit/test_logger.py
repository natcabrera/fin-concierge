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

"""Unit tests for structured JSON logging, PII redaction, and tool observability hooks."""

import json
import logging
import pytest
from pydantic import BaseModel

from app.logger import (
    StructuredJsonFormatter,
    log_tool_intent,
    log_tool_outcome,
    mask_sensitive_value,
    redact_pii,
)


class SampleModel(BaseModel):
    account: str
    amount: float
    note: str


def test_mask_sensitive_value() -> None:
    """Tests individual identifier masking."""
    assert mask_sensitive_value("ACC-1001") == "ACC-****1001"
    assert mask_sensitive_value("1234567890") == "****7890"
    assert mask_sensitive_value("ACC-****1001") == "ACC-****1001"
    assert mask_sensitive_value("123") == "****"


def test_redact_pii_strings() -> None:
    """Tests PII redaction across various string formats."""
    # Account format ACC-XXXX
    text = "Transfer $100 from ACC-1001 to ACC-2001."
    redacted = redact_pii(text)
    assert "ACC-****1001" in redacted
    assert "ACC-****2001" in redacted
    assert "ACC-1001" not in redacted

    # Credit card numbers
    card_text = "Card payment using 4111-2222-3333-4444 approved."
    redacted_card = redact_pii(card_text)
    assert "****-****-****-4444" in redacted_card
    assert "4111-2222-3333-4444" not in redacted_card

    # SSN
    ssn_text = "Customer SSN is 123-45-6789 on file."
    redacted_ssn = redact_pii(ssn_text)
    assert "***-**-****" in redacted_ssn
    assert "123-45-6789" not in redacted_ssn

    # Raw 12-digit account
    num_text = "Account reference 123456789012 processed."
    redacted_num = redact_pii(num_text)
    assert "****9012" in redacted_num


def test_redact_pii_nested_structures() -> None:
    """Tests PII redaction on nested dictionaries, lists, and Pydantic models."""
    payload = {
        "from_account": "ACC-5555",
        "to_account": "ACC-6666",
        "nested": {
            "card_number": "1111-2222-3333-4444",
            "account": "987654321098",
            "safe_field": "Groceries",
        },
        "history": ["ACC-1111", "ACC-2222"],
    }
    redacted = redact_pii(payload)

    assert redacted["from_account"] == "ACC-****5555"
    assert redacted["to_account"] == "ACC-****6666"
    assert redacted["nested"]["card_number"] == "****4444"
    assert redacted["nested"]["account"] == "****1098"
    assert redacted["nested"]["safe_field"] == "Groceries"
    assert redacted["history"] == ["ACC-****1111", "ACC-****2222"]

    # Pydantic model
    model = SampleModel(account="ACC-9999", amount=250.0, note="Payment to ACC-8888")
    redacted_model = redact_pii(model)
    assert redacted_model["account"] == "ACC-****9999"
    assert "ACC-****8888" in redacted_model["note"]


def test_structured_json_formatter() -> None:
    """Tests that StructuredJsonFormatter outputs valid JSON with required fields and PII scrubbing."""
    formatter = StructuredJsonFormatter()
    record = logging.LogRecord(
        name="test_logger",
        level=logging.INFO,
        pathname=__file__,
        lineno=10,
        msg="Transferring funds for account ACC-1001",
        args=(),
        exc_info=None,
    )
    record.context = {"from_account": "ACC-1001", "amount": 50.0}

    formatted = formatter.format(record)
    parsed = json.loads(formatted)

    assert parsed["logger"] == "test_logger"
    assert parsed["severity"] == "INFO"
    assert parsed["level"] == "INFO"
    assert "timestamp" in parsed
    assert "ACC-****1001" in parsed["message"]
    assert parsed["metadata"]["context"]["from_account"] == "ACC-****1001"
    assert parsed["metadata"]["context"]["amount"] == 50.0


def test_tool_logging_hooks(caplog: pytest.LogCaptureFixture) -> None:
    """Tests that log_tool_intent and log_tool_outcome record structured events."""
    with caplog.at_level(logging.INFO, logger="fin_concierge"):
        log_tool_intent(
            "transfer_funds",
            {"from_account": "ACC-1001", "to_account": "ACC-2001", "amount": 75.0},
            agent_name="transfer_agent",
        )
        log_tool_outcome(
            "transfer_funds",
            outcome="completed",
            result={"status": "completed", "from_account": "ACC-1001"},
            agent_name="transfer_agent",
        )

    assert len(caplog.records) >= 2
    intent_record = caplog.records[0]
    outcome_record = caplog.records[1]

    assert "Tool intent: transfer_funds" in intent_record.message
    assert intent_record.context["event"] == "tool_intent"
    assert intent_record.context["tool_args"]["from_account"] == "ACC-****1001"

    assert "Tool outcome: transfer_funds" in outcome_record.message
    assert outcome_record.context["event"] == "tool_outcome"
    assert outcome_record.context["outcome"] == "completed"
