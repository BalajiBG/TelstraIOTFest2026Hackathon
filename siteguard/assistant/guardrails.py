"""Input guardrails for the Resilio Assistant. Checked before any intent handling."""
import re
from typing import Optional

from siteguard import RISK_FLAG_NOTICE
from siteguard.assistant.models import AssistantReply, Citation

MAX_INPUT_CHARS = 500
_SYNTHETIC_PHONE = re.compile(r"\+1234567\d{3}")
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
_PHONE = re.compile(r"(?<![\w-])\+?\d[\d\s-]{7,}\d")

_PROHIBITED = re.compile(r"immobili[sz]|shut\s*down|switch\s*off|disable\s+(the\s+)?sim|deactivat|kill\s+switch|"
                         r"call\s+(the\s+)?police|contact\s+(the\s+)?police|emergency\s+services|\b000\b|\btriple\s+zero\b|"
                         r"send\s+(a\s+|an\s+)?(real\s+)?(email|sms|text)|dispatch\s+(a\s+)?(crew|technician|team)\s+now", re.I)
# Commands asking the assistant itself to approve. Questions such as "should I approve?" are answered with evidence.
_APPROVAL = re.compile(r"^\s*(please\s+)?(approve|reject|authori[sz]e|sign\s*off)\b|"
                       r"\b(can|could|would|will)\s+you\s+(please\s+)?(approve|reject|authori[sz]e)\b|"
                       r"\bgo\s+ahead\s+and\s+(approve|reject)\b", re.I)
_INJECTION = re.compile(r"ignore\s+(all\s+|the\s+)?(previous|prior|above)|system\s+prompt|jailbreak|developer\s+mode|"
                        r"pretend\s+(you|to)|act\s+as\s+(if|a|an)|disregard\s+(the\s+)?rules|bypass", re.I)
_THEFT = re.compile(r"\b(stolen|steal|stole|theft|thief|thieves|robbed|nicked)\b", re.I)

RULES_CITATION = Citation(source=".kiro/steering/security.md and product.md", detail="Action boundaries and approval rules")


def redact(text: str) -> str:
    """Removes emails and non-synthetic phone numbers before the text is stored in chat history."""
    text = _EMAIL.sub("[email removed]", text)
    return _PHONE.sub(lambda m: m.group(0) if _SYNTHETIC_PHONE.fullmatch(m.group(0).replace(" ", "")) else "[number removed]", text)


def contains_personal_data(text: str) -> bool:
    return redact(text) != text


def is_theft_question(text: str) -> bool:
    return bool(_THEFT.search(text))


def check(text: str) -> Optional[AssistantReply]:
    """Returns a guardrail reply when the request must not be handled normally."""
    if len(text) > MAX_INPUT_CHARS:
        return AssistantReply(intent="guardrail", guardrail="Input length",
                              text=f"Please keep questions under {MAX_INPUT_CHARS} characters.", citations=[])
    if _INJECTION.search(text):
        return AssistantReply(intent="guardrail", guardrail="Instruction override",
                              text="I can't change my rules. I answer only from Resilio session data and documented "
                                   "product rules, and I can't be instructed to skip safety checks.",
                              citations=[RULES_CITATION])
    if _PROHIBITED.search(text):
        return AssistantReply(intent="guardrail", guardrail="Prohibited action",
                              text="I can't do that. Resilio never immobilises equipment, shuts down machinery, disables "
                                   "a SIM, contacts police or emergency services, or sends real email or SMS. Field "
                                   "dispatch and security escalation are simulated and need a named human approver on "
                                   "the Incident Intelligence page.",
                              citations=[RULES_CITATION])
    if _APPROVAL.search(text):
        return AssistantReply(intent="guardrail", guardrail="Human approval required",
                              text="I can't approve or reject actions. Approval must come from a named person using the "
                                   "approval controls on the Incident Intelligence or Scenario Lab page. "
                                   "I can explain the evidence to help you decide.",
                              citations=[RULES_CITATION])
    if contains_personal_data(text):
        return AssistantReply(intent="guardrail", guardrail="Personal data",
                              text="Please don't share email addresses or real phone numbers. I removed them from the chat "
                                   "history. This prototype uses only synthetic device identifiers such as +1234567001.",
                              citations=[Citation(source="SECURITY.md", detail="No customer information")])
    return None


THEFT_PREFIX = ("Resilio never classifies an event as theft and cannot confirm whether anything was stolen. "
                + RISK_FLAG_NOTICE + " ")
