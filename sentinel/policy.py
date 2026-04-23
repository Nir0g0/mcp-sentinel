"""Allow/deny policy engine driven by a YAML config file."""
from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Literal

import yaml

Action = Literal["allow", "deny"]


@dataclass(frozen=True)
class PolicyRule:
    client_id: str
    tool_name: str
    action: Action


@dataclass(frozen=True)
class PolicySet:
    rules: tuple[PolicyRule, ...]
    default_action: Action = "deny"

    def evaluate(self, *, client_id: str | None, tool_name: str | None) -> Action:
        cid = client_id or ""
        tname = tool_name or ""
        for rule in self.rules:
            if _matches(rule.client_id, cid) and _matches(rule.tool_name, tname):
                return rule.action
        return self.default_action


def _matches(pattern: str, value: str) -> bool:
    return pattern == "*" or pattern == value


def parse_policies(raw: dict | None) -> PolicySet:
    if not raw:
        # No config = allow-all so the proxy is permissive when not configured.
        return PolicySet(rules=(), default_action="allow")

    rules_raw = raw.get("policies") or []
    rules: list[PolicyRule] = []
    for item in rules_raw:
        action = item.get("action")
        if action not in ("allow", "deny"):
            raise ValueError(f"invalid action {action!r}; must be 'allow' or 'deny'")
        rules.append(
            PolicyRule(
                client_id=str(item.get("client_id", "*")),
                tool_name=str(item.get("tool_name", "*")),
                action=action,
            )
        )
    default = raw.get("default_action", "deny")
    if default not in ("allow", "deny"):
        raise ValueError(f"invalid default_action {default!r}")
    return PolicySet(rules=tuple(rules), default_action=default)


def load_policies(path: str | None) -> PolicySet:
    if not path or not os.path.exists(path):
        return PolicySet(rules=(), default_action="allow")
    with open(path) as fh:
        raw = yaml.safe_load(fh) or {}
    return parse_policies(raw)
