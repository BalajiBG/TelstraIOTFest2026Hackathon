from datetime import datetime
from typing import Optional

from siteguard.decision.confidence import LOW_CONFIDENCE_THRESHOLD, score
from siteguard.enums import Classification as C
from siteguard.enums import Freshness, Mobility, NetworkStatus, RiskFlag, Severity
from siteguard.models import DecisionRecord, EvidenceBundle

SEVERITY = {
    C.UNEXPECTED_ASSET_LOCATION: Severity.HIGH, C.LOCAL_SITE_FAILURE: Severity.HIGH,
    C.REGIONAL_NETWORK_OUTAGE: Severity.MEDIUM, C.INDIVIDUAL_ASSET_CONNECTIVITY_FAILURE: Severity.MEDIUM,
    C.INSUFFICIENT_EVIDENCE: Severity.MEDIUM, C.PLANNED_ASSET_MOVEMENT: Severity.INFO,
    C.CONNECTIVITY_DEGRADATION: Severity.LOW, C.RECOVERED_TRANSIENT_EVENT: Severity.LOW,
}


def _all_related_reachable(b: EvidenceBundle) -> bool:
    return b.related_known and b.related_total > 0 and b.related_reachable == b.related_total


def _rule_planned(b: EvidenceBundle) -> tuple[bool, str]:
    explained = b.transport_active or b.maintenance_active
    ok = explained and b.location_verified is False
    return ok, ("Active transport or maintenance record explains the failed Location Verification."
                if ok else "No active transport or maintenance record explains a location exception.")


def _rule_regional(b: EvidenceBundle) -> tuple[bool, str]:
    ok = b.network_status == NetworkStatus.OUTAGE and b.network_outage_applicable and bool(b.connectivity_lost)
    return ok, "An applicable network outage explains the exception." if ok else "No applicable network outage."


def _rule_local(b: EvidenceBundle) -> tuple[bool, str]:
    ok = b.network_status == NetworkStatus.AVAILABLE and len(b.affected_asset_ids) >= 2 and bool(b.connectivity_lost)
    return ok, ("Several assets at the same site are unreachable while the network is available."
                if ok else "Fewer than two site assets affected, or the network is not confirmed available.")


def _rule_individual(b: EvidenceBundle) -> tuple[bool, str]:
    ok = (bool(b.connectivity_lost) and len(b.affected_asset_ids) <= 1 and _all_related_reachable(b)
          and b.location_verified is True and b.network_status == NetworkStatus.AVAILABLE)
    return ok, ("One asset is unreachable, related assets are healthy and location is verified."
                if ok else "Conditions for an isolated device failure are not met.")


def _rule_unexpected(b: EvidenceBundle) -> tuple[bool, str]:
    checks = {
        "mobile asset": b.mobility == Mobility.MOBILE,
        "connectivity exception": bool(b.connectivity_lost),
        "network available": b.network_status == NetworkStatus.AVAILABLE,
        "location verification false": b.location_verified is False,
        "evidence current": b.freshness == Freshness.CURRENT,
        "no approved transport": b.transport_records_available and not b.transport_active,
        "no maintenance booking": b.maintenance_records_available and not b.maintenance_active,
        "assignment points to site": b.assignment_matches_site is True,
        "related assets reachable": _all_related_reachable(b),
        "no contradictory evidence": not b.contradictions,
    }
    failed = [name for name, ok in checks.items() if not ok]
    if failed:
        return False, "Not met: " + ", ".join(failed) + "."
    return True, "All required evidence aligns."


def _rule_degradation(b: EvidenceBundle) -> tuple[bool, str]:
    ok = b.flap_count >= 3 and b.network_status == NetworkStatus.DEGRADED and b.location_verified is True
    return ok, "Repeated drops with degraded network and verified location." if ok else "Not a repeated-drop degradation pattern."


def _rule_recovered(b: EvidenceBundle) -> tuple[bool, str]:
    ok = b.recovered and b.location_verified is not False
    return ok, "Condition cleared and no location risk remains." if ok else "Condition has not cleared."


RULES = [
    ("1 PLANNED_ASSET_MOVEMENT", C.PLANNED_ASSET_MOVEMENT, _rule_planned),
    ("2 REGIONAL_NETWORK_OUTAGE", C.REGIONAL_NETWORK_OUTAGE, _rule_regional),
    ("3 LOCAL_SITE_FAILURE", C.LOCAL_SITE_FAILURE, _rule_local),
    ("4 INDIVIDUAL_ASSET_CONNECTIVITY_FAILURE", C.INDIVIDUAL_ASSET_CONNECTIVITY_FAILURE, _rule_individual),
    ("5 UNEXPECTED_ASSET_LOCATION", C.UNEXPECTED_ASSET_LOCATION, _rule_unexpected),
    ("6 CONNECTIVITY_DEGRADATION", C.CONNECTIVITY_DEGRADATION, _rule_degradation),
    ("7 RECOVERED_TRANSIENT_EVENT", C.RECOVERED_TRANSIENT_EVENT, _rule_recovered),
]


class DecisionEngine:
    """Applies the fixed priority rules. The only component that classifies."""

    @staticmethod
    def decide(bundle: EvidenceBundle, incident_id: str, decision_id: str, now: datetime) -> DecisionRecord:
        trace: list[str] = []
        classification: Optional[C] = None
        selected = ""
        for name, cls, fn in RULES:
            matched, reason = fn(bundle)
            trace.append(f"Rule {name}: {'MATCHED' if matched else 'not matched'}. {reason}")
            if matched:
                classification, selected = cls, f"Rule {name}"
                break
        if classification is None:
            classification, selected = C.INSUFFICIENT_EVIDENCE, "Rule 8 INSUFFICIENT_EVIDENCE"
            trace.append("Rule 8 INSUFFICIENT_EVIDENCE: essential evidence is missing, stale, unavailable or contradictory.")
        total, label, factors, penalties = score(classification, bundle)
        review = False
        if total < LOW_CONFIDENCE_THRESHOLD:
            review = True
            if classification != C.INSUFFICIENT_EVIDENCE:
                trace.append(f"Confidence {total} is below {LOW_CONFIDENCE_THRESHOLD}. Overriding to INSUFFICIENT_EVIDENCE.")
                classification, selected = C.INSUFFICIENT_EVIDENCE, "Low-confidence guard (Rule 8)"
                total, label, factors, penalties = score(classification, bundle)
        risk = RiskFlag.POSSIBLE_UNAUTHORISED_MOVEMENT if classification == C.UNEXPECTED_ASSET_LOCATION else None
        return DecisionRecord(
            decision_id=decision_id, incident_id=incident_id, classification=classification, risk_flag=risk,
            severity=SEVERITY[classification], confidence_score=total, confidence_label=label,
            selected_rule=selected, rule_trace=trace, factors=factors, penalties=penalties,
            requires_human_review=review or classification == C.INSUFFICIENT_EVIDENCE, decided_at=now,
        )
