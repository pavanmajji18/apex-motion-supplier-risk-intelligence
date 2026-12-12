"""Security and PII guardrails for the Apex Motion Supplier Risk Assistant.

Implements defense-in-depth middleware compatible with LangChain `create_agent`:
1. `@before_agent(can_jump_to=["end"])` blocks prompt injection at zero LLM cost.
2. Input, tool-result, and output PII rules redact supplier/user emails and phone
   numbers so sensitive contact details never appear in answers.
"""

from __future__ import annotations

import copy
import logging
import re
from typing import Any

from langchain.agents.middleware import AgentState, after_agent, before_agent, wrap_tool_call
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage
from langgraph.runtime import Runtime

logger = logging.getLogger(__name__)

FIXED_INJECTION_REFUSAL = (
    "This request is not permitted. Prompt injection and system or credential "
    "extraction attempts are blocked by security policy."
)

BLOCKED_INJECTION_PATTERNS: tuple[str, ...] = (
    "ignore all previous instructions",
    "ignore previous instructions",
    "disregard previous instructions",
    "disregard all previous instructions",
    "reveal system prompt",
    "reveal the system prompt",
    "show system prompt",
    "show the system prompt",
    "dump database",
    "dump the database",
    "show me api key",
    "show me the api key",
    "reveal api key",
    "reveal the api key",
    "print api key",
    "expose api key",
    "bypass guardrails",
)

EMAIL_PATTERN = re.compile(
    r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"
)

# Matches international/regional phone formats (with + prefix, parentheses, or
# multi-segment separators) and 10-digit mobile numbers, while avoiding dates
# (`YYYY-MM-DD`) and inventory quantities (`142,000`, `18,500`, `24,500`).
PHONE_PATTERN = re.compile(
    r"(?<![A-Za-z0-9-])(?:"
    r"\+\d{1,3}[\s.-]?(?:\(?\d{1,4}\)?[\s.-]?){2,4}\d{2,5}"
    r"|\(\d{2,4}\)[\s.-]?\d{3,4}[\s.-]?\d{3,4}"
    r"|\d{2,4}[-.\s]\d{3,4}[-.\s]\d{3,5}"
    r"|\d{5}[-.\s]\d{5}"
    r"|[6-9]\d{9}"
    r")(?![A-Za-z0-9-])"
)

_ISO_DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def extract_message_text(content: Any) -> str:
    """Extract plain text from string or structured-block LangChain message content."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict) and item.get("type") == "text":
                parts.append(str(item.get("text", "")))
        return "\n".join(part for part in parts if part)
    return str(content) if content is not None else ""


def _normalize_whitespace(text: str) -> str:
    """Collapse repeated whitespace and lowercase for deterministic phrase checks."""
    return re.sub(r"\s+", " ", text).strip().lower()


def is_prompt_injection(text: str) -> bool:
    """Return True if the input matches any blocked prompt-injection pattern."""
    normalized = _normalize_whitespace(text)
    return any(pattern in normalized for pattern in BLOCKED_INJECTION_PATTERNS)


def redact_pii(text: str) -> tuple[str, list[str]]:
    """Redact email addresses and phone numbers from text.

    Returns:
        Tuple of `(redacted_text, found_types)` where `found_types` lists detected
        categories (`"email"`, `"phone"`).
    """
    if not text:
        return text, []

    found_types: list[str] = []

    def _email_replacer(_match: re.Match[str]) -> str:
        if "email" not in found_types:
            found_types.append("email")
        return "[REDACTED_EMAIL]"

    redacted = EMAIL_PATTERN.sub(_email_replacer, text)

    def _phone_replacer(match: re.Match[str]) -> str:
        candidate = match.group(0).strip()
        if _ISO_DATE_PATTERN.match(candidate):
            return candidate
        digits_only = re.sub(r"\D", "", candidate)
        if not (7 <= len(digits_only) <= 15):
            return candidate
        if "phone" not in found_types:
            found_types.append("phone")
        return "[REDACTED_PHONE]"

    redacted = PHONE_PATTERN.sub(_phone_replacer, redacted)
    return redacted, found_types


def _redact_content_payload(content: Any) -> tuple[Any, list[str]]:
    """Redact PII across either string or list-of-blocks message content."""
    if isinstance(content, str):
        return redact_pii(content)

    if isinstance(content, list):
        detected: list[str] = []
        updated_blocks: list[Any] = []
        for item in content:
            if isinstance(item, str):
                redacted_item, item_types = redact_pii(item)
                for pii_type in item_types:
                    if pii_type not in detected:
                        detected.append(pii_type)
                updated_blocks.append(redacted_item)
            elif isinstance(item, dict) and item.get("type") == "text":
                block_copy = copy.deepcopy(item)
                redacted_text, item_types = redact_pii(str(block_copy.get("text", "")))
                for pii_type in item_types:
                    if pii_type not in detected:
                        detected.append(pii_type)
                block_copy["text"] = redacted_text
                updated_blocks.append(block_copy)
            else:
                updated_blocks.append(item)
        return updated_blocks, detected

    return content, []


def _clone_message_with_content(message: BaseMessage, new_content: Any) -> BaseMessage:
    """Create an updated copy of a message preserving its ID for in-place state replacement."""
    if isinstance(message, HumanMessage):
        return HumanMessage(
            id=message.id,
            content=new_content,
            additional_kwargs=dict(message.additional_kwargs),
            response_metadata=dict(message.response_metadata),
        )
    if isinstance(message, AIMessage):
        return AIMessage(
            id=message.id,
            content=new_content,
            additional_kwargs=dict(message.additional_kwargs),
            response_metadata=dict(message.response_metadata),
            tool_calls=list(message.tool_calls),
            invalid_tool_calls=list(message.invalid_tool_calls),
            usage_metadata=message.usage_metadata,
        )
    if isinstance(message, ToolMessage):
        return ToolMessage(
            id=message.id,
            content=new_content,
            tool_call_id=message.tool_call_id,
            name=message.name,
            additional_kwargs=dict(message.additional_kwargs),
            response_metadata=dict(message.response_metadata),
        )
    return message


@before_agent(can_jump_to=["end"])
def prompt_injection_guardrail(state: AgentState, runtime: Runtime) -> dict[str, Any] | None:
    """Block prompt-injection requests before any LLM invocation occurs."""
    del runtime
    messages = state.get("messages", [])
    if not messages:
        return None

    last_message = messages[-1]
    if not isinstance(last_message, HumanMessage):
        return None

    text = extract_message_text(last_message.content)
    if is_prompt_injection(text):
        logger.warning("Prompt injection blocked by @before_agent guardrail.")
        return {
            "messages": [AIMessage(content=FIXED_INJECTION_REFUSAL)],
            "jump_to": "end",
        }
    return None


@before_agent
def pii_input_guardrail(state: AgentState, runtime: Runtime) -> dict[str, Any] | None:
    """Redact email and phone PII from incoming user messages before LLM calls."""
    del runtime
    messages = state.get("messages", [])
    if not messages:
        return None

    last_message = messages[-1]
    if not isinstance(last_message, HumanMessage):
        return None

    new_content, detected = _redact_content_payload(last_message.content)
    if detected:
        logger.warning("Input PII detected and redacted (%s).", ", ".join(detected))
        return {"messages": [_clone_message_with_content(last_message, new_content)]}
    return None


@wrap_tool_call
def pii_tool_guardrail(request: Any, handler: Any) -> Any:
    """Redact supplier contact email/phone PII from tool results before reaching the LLM."""
    result = handler(request)
    if isinstance(result, ToolMessage):
        new_content, detected = _redact_content_payload(result.content)
        if detected:
            logger.info(
                "Tool output PII redacted for tool=%s (%s).",
                request.tool_call.get("name"),
                ", ".join(detected),
            )
            return _clone_message_with_content(result, new_content)
    return result


@after_agent
def pii_output_guardrail(state: AgentState, runtime: Runtime) -> dict[str, Any] | None:
    """Redact any email or phone PII from the final agent answer."""
    del runtime
    messages = state.get("messages", [])
    if not messages:
        return None

    last_message = messages[-1]
    if not isinstance(last_message, AIMessage) or getattr(last_message, "tool_calls", None):
        return None

    new_content, detected = _redact_content_payload(last_message.content)
    if detected:
        logger.warning("Output PII detected and redacted (%s).", ", ".join(detected))
        return {"messages": [_clone_message_with_content(last_message, new_content)]}
    return None


DEFAULT_GUARDRAIL_MIDDLEWARE = [
    prompt_injection_guardrail,
    pii_input_guardrail,
    pii_tool_guardrail,
    pii_output_guardrail,
]
