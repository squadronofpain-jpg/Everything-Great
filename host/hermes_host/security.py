import hmac
import re
from dataclasses import dataclass
from typing import List, Tuple

SECRET_PATTERNS: List[Tuple[re.Pattern, str]] = [
    (re.compile(r"\bsk-[A-Za-z0-9_-]{16,}\b"), "[REDACTED_API_KEY]"),
    (re.compile(r"\bAIza[A-Za-z0-9_-]{20,}\b"), "[REDACTED_GEMINI_KEY]"),
    (re.compile(r"\bghp_[A-Za-z0-9]{20,}\b"), "[REDACTED_GITHUB_TOKEN]"),
    (re.compile(r"\bhs_[A-Za-z0-9_-]{16,}\b"), "[REDACTED_HERMES_TOKEN]"),
    (re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._~+/=-]{12,}"), r"\1[REDACTED_TOKEN]"),
    (re.compile(r"(?m)^([A-Z0-9_]*(?:KEY|TOKEN|SECRET|PASSWORD)[A-Z0-9_]*=).+$"), r"\1[REDACTED]"),
]

DESTRUCTIVE_PATTERNS: List[Tuple[re.Pattern, str]] = [
    (re.compile(r"\brm\s+-[a-zA-Z]*r[a-zA-Z]*f|\brm\s+-[a-zA-Z]*f[a-zA-Z]*r"), "Recursive forced delete"),
    (re.compile(r"\bsudo\b"), "Elevated privilege command"),
    (re.compile(r"\bmkfs\b|\bdd\s+if="), "Disk-level destructive command"),
    (re.compile(r"curl\s+.*\|\s*(sh|bash)"), "Remote script execution"),
    (re.compile(r"\bgit\s+push\s+--force|\bgit\s+reset\s+--hard"), "Destructive git operation"),
    (re.compile(r"\bshutdown\b|\breboot\b"), "System power command"),
]


def redact_secrets(text: str) -> str:
    if not text:
        return ""
    out = text
    for pattern, repl in SECRET_PATTERNS:
        out = pattern.sub(repl, out)
    return out


def verify_token(provided: str, expected: str) -> bool:
    if not provided or not expected:
        return False
    return hmac.compare_digest(provided.strip(), expected.strip())


@dataclass
class PolicyDecision:
    allowed: bool
    requires_approval: bool
    risk: str  # "low" | "medium" | "high"
    reason: str


class PermissionPolicyEngine:
    """Evaluates whether an action can auto-run or must prompt the user."""

    VALID_MODES = ("auto_safe", "ask_destructive", "strict_manual")

    def __init__(self, mode: str = "ask_destructive") -> None:
        self.mode = mode if mode in self.VALID_MODES else "ask_destructive"

    def evaluate_command(self, command: str) -> PolicyDecision:
        for pattern, label in DESTRUCTIVE_PATTERNS:
            if pattern.search(command):
                if self.mode == "auto_safe":
                    return PolicyDecision(False, True, "high", f"Blocked destructive pattern: {label}")
                return PolicyDecision(False, True, "high", label)
        if self.mode == "strict_manual":
            return PolicyDecision(False, True, "medium", "Strict manual approval mode is active")
        return PolicyDecision(True, False, "low", "Safe command")

    def evaluate_action(self, action: str, is_destructive: bool = False) -> PolicyDecision:
        if self.mode == "strict_manual":
            return PolicyDecision(False, True, "medium", f"Approval required for {action}")
        if is_destructive:
            return PolicyDecision(False, True, "high", f"Destructive action: {action}")
        return PolicyDecision(True, False, "low", "Allowed by policy")
