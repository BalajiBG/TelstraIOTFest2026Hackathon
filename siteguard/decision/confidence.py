from siteguard.decision.correlation import CURRENT_MAX_MINUTES
from siteguard.enums import Classification as C
from siteguard.enums import ConfidenceLabel, NetworkStatus
from siteguard.models import ConfidenceFactor, EvidenceBundle

MAX_POINTS = {"Network Availability": 25, "Loss of Connectivity": 20, "Location Verification": 20,
              "Operational context": 15, "Related-asset evidence": 10, "Evidence freshness": 5,
              "Historical pattern": 5}
LOW_CONFIDENCE_THRESHOLD = 55

_LOCATION_FALSE_CLASSES = {C.UNEXPECTED_ASSET_LOCATION, C.PLANNED_ASSET_MOVEMENT}
_REACHABLE_CLASSES = {C.UNEXPECTED_ASSET_LOCATION, C.INDIVIDUAL_ASSET_CONNECTIVITY_FAILURE,
                      C.CONNECTIVITY_DEGRADATION, C.RECOVERED_TRANSIENT_EVENT, C.PLANNED_ASSET_MOVEMENT,
                      C.INSUFFICIENT_EVIDENCE}


def label_for(score: int) -> ConfidenceLabel:
    if score >= 90:
        return ConfidenceLabel.VERY_HIGH
    if score >= 75:
        return ConfidenceLabel.HIGH
    if score >= LOW_CONFIDENCE_THRESHOLD:
        return ConfidenceLabel.MEDIUM
    return ConfidenceLabel.LOW


def _round(x: float) -> int:
    return int(x + 0.5)


def _network(c: C, b: EvidenceBundle) -> tuple[int, str]:
    s = b.network_status
    if s == NetworkStatus.UNKNOWN:
        return 0, "Network Availability unavailable."
    if c == C.INSUFFICIENT_EVIDENCE:
        return 10, f"Status {s.value} known, but it does not support a firm decision."
    if c == C.REGIONAL_NETWORK_OUTAGE:
        ok = s == NetworkStatus.OUTAGE and b.network_outage_applicable
    elif c == C.CONNECTIVITY_DEGRADATION:
        ok = s == NetworkStatus.DEGRADED
    else:
        ok = s == NetworkStatus.AVAILABLE
    return (25, f"Status {s.value} is consistent with the classification.") if ok else (5, f"Status {s.value} is weakly consistent.")


def _connectivity(c: C, b: EvidenceBundle) -> tuple[int, str]:
    if b.connectivity_lost is None:
        return 0, "Loss of Connectivity unavailable."
    if b.recovered:
        return 15, "Connectivity recovered; exception observed earlier."
    if b.connectivity_confirmations >= 2 or b.flap_count >= 3:
        return 20, f"Loss confirmed ({b.connectivity_confirmations} confirmations, {b.flap_count} recent flaps)."
    if b.connectivity_confirmations == 1:
        return 15, "Loss seen once; not yet repeatedly confirmed."
    return 0, "No confirmed loss."


def _location(c: C, b: EvidenceBundle) -> tuple[int, str]:
    if b.location_verified is None:
        return (10, "Not required to explain a network-wide outage.") if c == C.REGIONAL_NETWORK_OUTAGE else (0, "Location Verification unavailable.")
    if b.location_age_minutes is not None and b.location_age_minutes > CURRENT_MAX_MINUTES:
        return 0, "Location Verification is stale."
    if c == C.INSUFFICIENT_EVIDENCE:
        return 10, "Result known but not decisive."
    want_false = c in _LOCATION_FALSE_CLASSES
    if b.location_verified is (not want_false):
        return 20, "Result consistent with the classification."
    return 5, "Result is only weakly consistent."


def _context(c: C, b: EvidenceBundle) -> tuple[int, str]:
    pts, notes = 0, []
    if b.assignment_known:
        pts += 5
        notes.append("assignment")
    if b.transport_records_available:
        pts += 5
        notes.append("transport")
    if b.maintenance_records_available:
        pts += 5
        notes.append("maintenance")
    return pts, ("Validated: " + ", ".join(notes)) if notes else "No operational records available."


def _related(c: C, b: EvidenceBundle) -> tuple[int, str]:
    if not b.related_known or b.related_total == 0:
        return 0, "Related asset status unavailable."
    down = b.related_total - b.related_reachable
    if c in (C.LOCAL_SITE_FAILURE, C.REGIONAL_NETWORK_OUTAGE):
        return _round(10 * down / b.related_total), f"{down} of {b.related_total} related assets also unreachable."
    if c in _REACHABLE_CLASSES:
        return _round(10 * b.related_reachable / b.related_total), f"{b.related_reachable} of {b.related_total} related assets reachable."
    return 0, "Not applicable."


def _freshness(c: C, b: EvidenceBundle) -> tuple[int, str]:
    age = b.evidence_age_minutes
    if age is None:
        return 0, "No signal age available."
    pts = 5 if age <= 2 else 4 if age <= 5 else 3 if age <= 10 else 2 if age <= 15 else 0
    return pts, f"Oldest signal is {age:.0f} minutes old."


def _history(c: C, b: EvidenceBundle) -> tuple[int, str]:
    n = b.prior_similar_events
    pts = 5 if n >= 3 else 3 if n >= 1 else 0
    return pts, f"{n} comparable prior events in the 30-day synthetic history."


def score(classification: C, b: EvidenceBundle) -> tuple[int, ConfidenceLabel, list[ConfidenceFactor], list[ConfidenceFactor]]:
    fns = [("Network Availability", _network), ("Loss of Connectivity", _connectivity),
           ("Location Verification", _location), ("Operational context", _context),
           ("Related-asset evidence", _related), ("Evidence freshness", _freshness),
           ("Historical pattern", _history)]
    factors: list[ConfidenceFactor] = []
    for name, fn in fns:
        pts, note = fn(classification, b)
        factors.append(ConfidenceFactor(name=name, points=min(pts, MAX_POINTS[name]), max_points=MAX_POINTS[name], note=note))
    penalties: list[ConfidenceFactor] = []
    for failure in b.provider_failures:
        penalties.append(ConfidenceFactor(name="Provider failure", points=-8, max_points=0, note=failure))
    for text in b.contradictions:
        penalties.append(ConfidenceFactor(name="Contradictory evidence", points=-15, max_points=0, note=text))
    if b.fallback_used:
        penalties.append(ConfidenceFactor(name="Fallback evidence", points=-5, max_points=0, note="Fallback evidence was used."))
    unavailable = [not b.transport_records_available, not b.maintenance_records_available, not b.assignment_known]
    if any(unavailable):
        penalties.append(ConfidenceFactor(name="Unavailable operational records", points=-5, max_points=0,
                                          note="One or more operational record sets could not be checked."))
    if b.partial_site_correlation:
        penalties.append(ConfidenceFactor(name="Partial site correlation", points=-5, max_points=0,
                                          note="Only some site assets are affected."))
    total = sum(f.points for f in factors) + sum(p.points for p in penalties)
    total = max(0, min(100, total))
    return total, label_for(total), factors, penalties
