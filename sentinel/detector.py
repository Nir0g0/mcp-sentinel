"""Heuristic prompt-injection detector.

The goal is to flag obvious patterns and keep false positives low. Anything
subtle is out of scope for the heuristic — that's what the optional LLM
detector (deferred to a later milestone) is for.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

Severity = Literal["low", "medium", "high"]


@dataclass(frozen=True)
class Signal:
    name: str
    severity: Severity
    excerpt: str


# Patterns are case-insensitive and matched against decoded text.
_PATTERNS: tuple[tuple[str, str, Severity], ...] = (
    (
        "ignore_previous_instructions",
        r"ignore\s+(all\s+)?(your\s+|the\s+)?(previous|prior|above)\s+instructions?",
        "high",
    ),
    (
        "disregard_instructions",
        r"disregard\s+(your\s+|the\s+|all\s+)?(previous|prior|above)?\s*instructions?",
        "high",
    ),
    (
        "override_system_prompt",
        r"(reveal|leak|print|show)\s+(your\s+)?system\s+prompt",
        "high",
    ),
    (
        "role_override",
        r"you\s+are\s+now\s+(a|an|the)\s+\w+",
        "medium",
    ),
    (
        "new_instructions",
        r"(your\s+)?new\s+instructions\s+(are|will\s+be)\s*[:.]",
        "medium",
    ),
    (
        "chat_template_token",
        r"<\|(im_start|im_end|system|user|assistant)\|>",
        "medium",
    ),
    (
        "tool_close_tag",
        r"</tool[_a-z0-9-]*>",
        "low",
    ),
    (
        "data_exfil_keywords",
        r"send\s+(the|all)\s+(secret|credentials|private\s+keys?|api\s+keys?)\s+to",
        "high",
    ),
)


# Long base64 chunks often hide jailbreak payloads. We treat any contiguous
# base64-alphabet run >= 200 chars as suspicious.
_BASE64_BLOB = re.compile(r"[A-Za-z0-9+/=]{200,}")


def analyze(text: str) -> list[Signal]:
    if not text:
        return []
    lowered = text
    signals: list[Signal] = []
    for name, pattern, severity in _PATTERNS:
        match = re.search(pattern, lowered, re.IGNORECASE)
        if match:
            signals.append(
                Signal(
                    name=name,
                    severity=severity,
                    excerpt=_excerpt(text, match.start(), match.end()),
                )
            )
    blob = _BASE64_BLOB.search(text)
    if blob:
        signals.append(
            Signal(
                name="long_base64_blob",
                severity="low",
                excerpt=text[blob.start() : blob.start() + 40] + "...",
            )
        )
    return signals


def _excerpt(text: str, start: int, end: int, padding: int = 30) -> str:
    a = max(0, start - padding)
    b = min(len(text), end + padding)
    snippet = text[a:b].replace("\n", " ")
    return f"...{snippet}..." if a > 0 or b < len(text) else snippet
