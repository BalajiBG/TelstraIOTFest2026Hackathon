from siteguard.enums import ActionType

REQUIRES_APPROVAL: frozenset[ActionType] = frozenset({ActionType.FIELD_INVESTIGATION, ActionType.SECURITY_ESCALATION})

AUTONOMOUS_ACTIONS: tuple[str, ...] = (
    "Collect signals", "Check operational context", "Correlate evidence", "Classify using DecisionEngine",
    "Create operational exception", "Run simulated read-only diagnostics",
    "Generate simulated informational notifications", "Request simulated site confirmation",
    "Schedule rechecks", "Close recovered incidents",
)
GUARDED_ACTIONS: tuple[str, ...] = ("Field dispatch (simulated)", "Asset-security escalation (simulated)")
PROHIBITED_ACTIONS: tuple[str, ...] = (
    "Immobilising equipment", "Shutting down machinery", "Disabling a SIM", "Contacting police",
    "Contacting emergency services", "Sending real email", "Sending real SMS", "Modifying a real external system",
)


class ProhibitedActionError(Exception):
    """Raised if an action type outside the allow-list is requested."""


def assert_allowed(action_type: ActionType) -> None:
    if not isinstance(action_type, ActionType):
        raise ProhibitedActionError(f"Action {action_type} is not on the allow-list.")


def needs_approval(action_type: ActionType) -> bool:
    return action_type in REQUIRES_APPROVAL
