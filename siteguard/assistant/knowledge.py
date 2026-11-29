"""Documented product knowledge the assistant may quote. Each entry names its source file."""
from siteguard import ESTIMATE_NOTICE, RISK_FLAG_NOTICE, TELEMATICS_LABEL
from siteguard.decision.confidence import MAX_POINTS

KNOWLEDGE: dict[str, tuple[tuple[str, ...], str, str]] = {
    # key: (trigger words, answer, source)
    "loss_of_connectivity": (("loss of connectivity", "connectivity api", "unreachable mean"),
        "Loss of Connectivity tells Resilio that the device or telematics unit became unreachable. It does not prove "
        "asset failure, movement, unauthorised movement or theft.", ".kiro/steering/terminology.md"),
    "network_availability": (("network availability", "outage api", "network status"),
        "Network Availability says whether an applicable mobile-network outage or degraded condition may explain the "
        "exception. Resilio queries it by suburb, state and postcode and reads the past, current, near_future and "
        "far_future outage categories.", ".kiro/steering/terminology.md and README.md"),
    "location_verification": (("location verification", "verify location", "geofence", "verified"),
        "Location Verification answers whether a device can be verified inside an expected operating area (a CIRCLE). "
        "It returns verificationResult TRUE or FALSE with lastLocationTime. It is not continuous GPS tracking, and a "
        "failed result alone never triggers security escalation.", ".kiro/steering/terminology.md"),
    "telematics": (("telematics", "location retrieval", "coordinate", "gps"),
        f"Customer telematics is optional customer-side location data. In this prototype it is "
        f"'{TELEMATICS_LABEL}' shaped like a Location Retrieval response. It is never presented as Location "
        "Verification, and only telematics may show a distance or straight-line displacement.", ".kiro/steering/terminology.md"),
    "risk_flag": (("risk flag", "unauthorised", "unauthorized"),
        "POSSIBLE_UNAUTHORISED_MOVEMENT is an optional risk flag raised only with UNEXPECTED_ASSET_LOCATION. "
        + RISK_FLAG_NOTICE, ".kiro/steering/product.md"),
    "classifications": (("classification", "categories", "decision rules", "priority order"),
        "Resilio applies eight classifications in a fixed priority order: PLANNED_ASSET_MOVEMENT, "
        "REGIONAL_NETWORK_OUTAGE, LOCAL_SITE_FAILURE, INDIVIDUAL_ASSET_CONNECTIVITY_FAILURE, UNEXPECTED_ASSET_LOCATION, "
        "CONNECTIVITY_DEGRADATION, RECOVERED_TRANSIENT_EVENT, INSUFFICIENT_EVIDENCE. There is no theft class.",
        "siteguard/decision/engine.py"),
    "confidence_model": (("how is confidence", "confidence work", "confidence calculated", "scoring"),
        "Confidence is an integer from 0 to 100 built from seven factors: "
        + ", ".join(f"{k} up to {v}" for k, v in MAX_POINTS.items())
        + ". Stale signals, missing data, provider failures, contradictions and unavailable records reduce it. "
          "Below 55, automation stops and the case goes to human review.", "siteguard/decision/confidence.py"),
    "data": (("synthetic", "where is the data", "data source", "real data", "database"),
        "All data is synthetic and committed as files. data/synthetic/ holds 7 sites across VIC, NSW, QLD, WA and SA (23 assets), assignments, "
        "transport jobs, maintenance bookings, the 30-day history (284 records) and 7 device telemetry streams. "
        "fixtures/ holds the API responses and scenarios/ the scenario definitions. The files were generated once with "
        "seed 2026 and are loaded at the start of each session. Browse them on the Synthetic Data page. Session results "
        "live in memory only. There is no database and no customer data.", "data/synthetic/README.md and fixtures/README.md"),
    "telemetry_stream": (("heartbeat", "device telemetry", "iot device", "iot data", "sensor data", "devices send"),
        "Each asset's SIM-connected telematics unit sends a heartbeat every 60 s with signal strength, voltage and "
        "temperature (data/synthetic/telemetry/). When a device misses 3 heartbeats, the heartbeat monitor raises an "
        "unreachable alert. Resilio then calls the network APIs about that device by its SIM number. The devices "
        "never call the APIs themselves.", "siteguard/telemetry.py and data/synthetic/README.md"),
    "agent": (("agent", "autonomous", "bounded", "triage", "what can you do"),
        "The ResilioAgent is a bounded state machine with 20 fixed tools. It can gather signals, check operational "
        "context, classify with the DecisionEngine, create exceptions, run read-only diagnostics, send simulated "
        "notifications and schedule rechecks. Field dispatch and security escalation always wait for a named human. "
        "The shift triage agent runs this investigation for every correlated group of alerts and self-checks the "
        "results.", "siteguard/agent/"),
    "estimates": (("saving", "savings", "cost", "emission", "benefit", "roi"),
        ESTIMATE_NOTICE, "siteguard/metrics.py"),
    "assistant": (("how do you work", "are you ai", "are you an ai", "artificial intelligence", "llm", "chatgpt",
                   "hallucinat", "responsible", "who are you"),
        "I work in two layers. First, rules assemble the facts from this session's incidents, decisions, evidence and "
        "audit trail, or from documented product rules, with sources, after the safety checks. Second, when AI "
        "narration is on, a model on Amazon Bedrock phrases those facts conversationally. Every figure and identifier "
        "it writes is checked against the facts, and anything that fails falls back to the plain answer. Safety "
        "replies are never rewritten. I can't approve, dispatch or escalate, and I never confirm theft.",
        "siteguard/assistant/ and siteguard/llm/"),
}


def lookup(text: str) -> list[tuple[str, str, str]]:
    """Returns (key, answer, source) for every knowledge entry whose trigger words appear in the text."""
    lowered = text.lower()
    return [(k, answer, source) for k, (words, answer, source) in KNOWLEDGE.items() if any(w in lowered for w in words)]
