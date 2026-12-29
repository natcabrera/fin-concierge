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

"""Structured JSON logging and programmatic PII redaction for FinConcierge."""

import json
import logging
import re
import sys
from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel

# Regex patterns for financial PII detection and masking
_ACC_FORMAT_REGEX = re.compile(r"\bACC-(\d*)(\d{4})\b")
_CARD_FORMAT_REGEX = re.compile(r"\b(?:\d{4}[ -]?){3}(\d{4})\b")
_NUMERIC_ACCOUNT_REGEX = re.compile(r"\b\d{4,12}(\d{4})\b")
_SSN_REGEX = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
_SENSITIVE_KV_REGEX = re.compile(
    r'(?i)\b(from_account|to_account|account(?:_number)?|card(?:_number)?|ssn|password|secret)([\s:=]+)["\']?([A-Za-z0-9\-\*]+)["\']?'
)

# Sensitive dictionary keys for field-level redaction
SENSITIVE_KEYS = {
    "from_account",
    "to_account",
    "account",
    "account_number",
    "card",
    "card_number",
    "ssn",
    "password",
    "secret",
    "pin",
}


def mask_sensitive_value(value: str) -> str:
    """Masks an individual sensitive identifier, preserving only the last 4 characters."""
    if not value or not isinstance(value, str):
        return value
    cleaned = value.strip()
    if "****" in cleaned:
        return cleaned
    if cleaned.startswith("ACC-"):
        return f"ACC-****{cleaned[-4:]}"
    if len(cleaned) <= 4:
        return "****"
    return f"****{cleaned[-4:]}"


def redact_pii(data: Any) -> Any:
    """Programmatically redacts PII from strings, dicts, lists, and Pydantic models."""
    if data is None:
        return None

    if isinstance(data, BaseModel):
        data = data.model_dump()

    if isinstance(data, str):
        redacted = data
        # Redact ACC-XXXX identifiers (e.g., ACC-1001 -> ACC-****1001)
        redacted = _ACC_FORMAT_REGEX.sub(r"ACC-****\2", redacted)
        # Redact 16-digit credit/debit card numbers (e.g., 1234-5678-9012-3456 -> ****-****-****-3456)
        redacted = _CARD_FORMAT_REGEX.sub(r"****-****-****-\1", redacted)
        # Redact raw numeric accounts with 8-16 digits (e.g., 123456789012 -> ****9012)
        redacted = _NUMERIC_ACCOUNT_REGEX.sub(r"****\1", redacted)
        # Redact SSNs (e.g., 123-45-6789 -> ***-**-****)
        redacted = _SSN_REGEX.sub(r"***-**-****", redacted)

        # Redact labeled key-value occurrences in string formats while preserving delimiter
        def _kv_mask(m: re.Match) -> str:
            key = m.group(1)
            delim = m.group(2)
            raw_val = m.group(3)
            masked_val = mask_sensitive_value(raw_val)
            return f"{key}{delim}{masked_val}"

        redacted = _SENSITIVE_KV_REGEX.sub(_kv_mask, redacted)
        return redacted

    if isinstance(data, dict):
        cleaned_dict: dict[str, Any] = {}
        for k, v in data.items():
            if str(k).lower() in SENSITIVE_KEYS:
                if isinstance(v, str):
                    cleaned_dict[k] = mask_sensitive_value(v)
                else:
                    cleaned_dict[k] = redact_pii(v)
            else:
                cleaned_dict[k] = redact_pii(v)
        return cleaned_dict

    if isinstance(data, (list, tuple, set)):
        return [redact_pii(item) for item in data]

    return data


class StructuredJsonFormatter(logging.Formatter):
    """Custom logging formatter outputting structured JSON with automatic PII redaction."""

    # Standard LogRecord attributes to omit from the custom metadata payload
    RESERVED_ATTRS = {
        "args",
        "asctime",
        "created",
        "exc_info",
        "exc_text",
        "filename",
        "funcName",
        "levelname",
        "levelno",
        "lineno",
        "module",
        "msecs",
        "message",
        "msg",
        "name",
        "pathname",
        "process",
        "processName",
        "relativeCreated",
        "stack_info",
        "taskName",
        "thread",
        "threadName",
    }

    def format(self, record: logging.LogRecord) -> str:
        # Standardize message with PII redaction
        try:
            raw_msg = record.getMessage()
        except Exception:
            raw_msg = str(record.msg)
        cleaned_msg = redact_pii(raw_msg)

        # Extract additional contextual metadata passed via extra or record attributes
        metadata: dict[str, Any] = {}
        for key, value in record.__dict__.items():
            if key not in self.RESERVED_ATTRS:
                metadata[key] = redact_pii(value)

        log_payload: dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "severity": record.levelname,
            "level": record.levelname,
            "logger": record.name,
            "message": cleaned_msg,
        }

        if metadata:
            log_payload["metadata"] = metadata

        if record.exc_info:
            log_payload["exception"] = self.formatException(record.exc_info)

        return json.dumps(log_payload, default=str)


def get_logger(name: str = "fin_concierge") -> logging.Logger:
    """Configures and returns a logger equipped with StructuredJsonFormatter and PII redaction."""
    configured_logger = logging.getLogger(name)

    # Avoid duplicate handlers if already initialized
    if not any(isinstance(h.formatter, StructuredJsonFormatter) for h in configured_logger.handlers):
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(StructuredJsonFormatter())
        configured_logger.addHandler(handler)
        configured_logger.setLevel(logging.INFO)
        configured_logger.propagate = False

    return configured_logger


logger = get_logger("fin_concierge")


def log_tool_intent(
    tool_name: str,
    args: Any,
    agent_name: str | None = None,
    session_id: str | None = None,
    **kwargs: Any,
) -> None:
    """Hook capturing tool execution Intent (pre-execution) with scrubbed arguments."""
    payload = {
        "event": "tool_intent",
        "tool_name": tool_name,
        "agent_name": agent_name or "unknown",
        "status": "initiated",
        "tool_args": redact_pii(args),
    }
    if session_id:
        payload["session_id"] = session_id
    payload.update(kwargs)

    logger.info(f"Tool intent: {tool_name} initiated by {payload['agent_name']}", extra={"context": payload})


def log_tool_outcome(
    tool_name: str,
    outcome: str,
    result: Any = None,
    error: Any = None,
    agent_name: str | None = None,
    session_id: str | None = None,
    **kwargs: Any,
) -> None:
    """Hook capturing tool execution Outcome (post-execution) with scrubbed responses."""
    payload = {
        "event": "tool_outcome",
        "tool_name": tool_name,
        "agent_name": agent_name or "unknown",
        "outcome": outcome,
        "result": redact_pii(result) if result is not None else None,
    }
    if error is not None:
        payload["error"] = redact_pii(str(error))
    if session_id:
        payload["session_id"] = session_id
    payload.update(kwargs)

    if outcome == "error" or error is not None:
        logger.error(
            f"Tool outcome: {tool_name} failed with outcome '{outcome}'",
            extra={"context": payload},
        )
    else:
        logger.info(
            f"Tool outcome: {tool_name} completed with outcome '{outcome}'",
            extra={"context": payload},
        )
