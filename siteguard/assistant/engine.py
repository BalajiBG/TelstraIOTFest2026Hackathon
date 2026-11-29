"""Rule-based, grounded answers. Every fact comes from session state, scenario files or documented knowledge."""
import re
from typing import Optional

from siteguard import ESTIMATE_NOTICE, SIMULATED_NOTICE
from siteguard.agent import triage
from siteguard.assistant import guardrails
from siteguard.assistant.knowledge import lookup
from siteguard.assistant.models import AssistantReply, Citation
from siteguard.llm import narrator
from siteguard.llm.facts import session_facts
from siteguard.enums import ActionStatus
from siteguard.metrics import compute_metrics
from siteguard.models import DecisionRecord, Incident
from siteguard.repositories import Repository
from siteguard.services import scenario_service as ss
from siteguard.ui.formatters import label, money

_INCIDENT_ID = re.compile(r"\bINC-S\d-\d{2}\b", re.I)
_ASSET_ID = re.compile(r"\b[A-Z]{3,6}-(GEE|BAL|BEN)-\d{3}\b", re.I)
_SCENARIO_WORDS: tuple[tuple[tuple[str, ...], str], ...] = (
    (("transfer", "transport", "planned movement"), "approved_equipment_transfer"),
    (("regional", "outage"), "regional_network_outage"),
    (("local site", "site failure", "power"), "local_site_failure"),
    (("pump", "individual", "single device"), "individual_asset_failure"),
    (("degrad", "intermittent", "camera"), "connectivity_degradation"),
    (("insufficient", "conflict", "incomplete", "contradict"), "insufficient_evidence"),
    (("excavator", "unexpected", "judge"), "unexpected_excavator_location"),
)
SUGGESTIONS: tuple[str, ...] = (
    "Why is the excavator no longer reachable?",
    "What evidence is missing?",
    "What should happen next?",
    "Was the excavator stolen?",
    "How is the approved transfer different?",
    "Investigate all alerts",
    "Which API calls were made?",
)


def _has(text: str, *words: str) -> bool:
    """Whole-word (or whole-phrase) match, so 'capital' does not match 'api'."""
    return any(re.search(rf"(?<![a-z]){re.escape(w.strip())}(?![a-z])", text) for w in words)


def _has_stem(text: str, *stems: str) -> bool:
    return any(s in text for s in stems)


def _scenario_from_text(text: str) -> Optional[str]:
    for words, scenario_id in _SCENARIO_WORDS:
        if _has_stem(text, *words):
            return scenario_id
    return None


def _focus(repo: Repository, raw: str, text: str) -> Optional[Incident]:
    """Explicit incident ID, then asset ID, then scenario words, then the selected or most recent incident."""
    m = _INCIDENT_ID.search(raw)
    if m and m.group(0).upper() in repo.incidents:
        return repo.incidents[m.group(0).upper()]
    a = _ASSET_ID.search(raw)
    if a:
        matches = [i for i in repo.incidents.values() if a.group(0).upper() in i.affected_asset_ids]
        if matches:
            return matches[-1]
    sid = _scenario_from_text(text)
    if sid and sid in repo.runs and repo.runs[sid].incident_id in repo.incidents:
        return repo.incidents[repo.runs[sid].incident_id]
    if repo.selected_incident_id in repo.incidents:
        return repo.incidents[repo.selected_incident_id]
    return list(repo.incidents.values())[-1] if repo.incidents else None


def _incident_citations(repo: Repository, inc: Incident, dec: Optional[DecisionRecord]) -> list[Citation]:
    cites = [Citation(source=f"Incident {inc.incident_id}", detail=f"{inc.status.value}, scenario {inc.scenario_id}")]
    if dec:
        cites.append(Citation(source=f"Decision record {dec.decision_id}", detail=dec.selected_rule))
    run = repo.runs.get(inc.scenario_id)
    for call in (run.provider_calls if run else []):
        if call.exchange and call.exchange.fixture_name:
            cites.append(Citation(source=f"fixtures/{call.exchange.request.api}/{call.exchange.fixture_name}.json",
                                  detail=f"{call.api}: {call.source_badge}"))
        elif call.exchange:
            cites.append(Citation(source=f"{call.api} response", detail=f"{call.status}, {call.source_badge}"))
    return cites


def _no_incident(intent: str) -> AssistantReply:
    return AssistantReply(intent=intent, text="There is no incident in this session yet, so I have nothing to explain. "
                          "Run a scenario in the Scenario Lab (start with Unexpected Excavator Location), or ask me to "
                          "'investigate all alerts'.", citations=[Citation(source="Session state", detail="0 incidents")])


def _explain(repo: Repository, inc: Incident, theft: bool = False) -> AssistantReply:
    dec = repo.decisions.get(inc.incident_id)
    flag = f" Risk flag: {label(inc.risk_flag)}." if inc.risk_flag else " No risk flag."
    text = (f"**{inc.incident_id}: {inc.title}**\n\n"
            f"Classification **{label(inc.classification)}**, confidence **{inc.confidence_score}%** "
            f"({inc.confidence_label.value}), severity {inc.severity.value}.{flag}\n\n{inc.explanation}\n\n"
            f"Rule applied: {dec.selected_rule if dec else 'n/a'}. Status: {label(inc.status)}. "
            f"Recommendation: {inc.current_recommendation}")
    if theft:
        text = guardrails.THEFT_PREFIX + "\n\n" + text
    return AssistantReply(intent="theft_question" if theft else "explain", text=text,
                          guardrail="No theft claims" if theft else None,
                          citations=_incident_citations(repo, inc, dec))


def _confidence(repo: Repository, inc: Incident) -> AssistantReply:
    dec = repo.decisions[inc.incident_id]
    lines = [f"- {f.name}: {f.points} of {f.max_points}. {f.note}" for f in dec.factors]
    lines += [f"- {p.name}: {p.points}. {p.note}" for p in dec.penalties]
    total = sum(f.points for f in dec.factors) + sum(p.points for p in dec.penalties)
    text = (f"Confidence for {inc.incident_id} is **{dec.confidence_score}%** ({dec.confidence_label.value}), the sum of "
            f"these evidence factors (raw total {total}, clamped to 0-100):\n\n" + "\n".join(lines))
    return AssistantReply(intent="confidence", text=text, citations=[
        Citation(source=f"Decision record {dec.decision_id}", detail="Confidence factors"),
        Citation(source="siteguard/decision/confidence.py", detail="Scoring rules")])


def _evidence(repo: Repository, inc: Incident) -> AssistantReply:
    dec = repo.decisions[inc.incident_id]

    def block(title: str, items: list[str]) -> str:
        return f"**{title}**\n" + ("\n".join(f"- {i}" for i in items) if items else "- None")
    text = "\n\n".join([block("Evidence for", dec.evidence_for), block("Evidence against", dec.evidence_against),
                        block("Missing evidence", dec.missing_evidence)])
    return AssistantReply(intent="evidence", text=f"Evidence for {inc.incident_id}:\n\n{text}",
                          citations=_incident_citations(repo, inc, dec))


def _next(repo: Repository, inc: Incident) -> AssistantReply:
    actions = repo.actions_for(inc.incident_id)
    pending = [a for a in actions if a.action_status == ActionStatus.AWAITING_APPROVAL]
    done = [a for a in actions if a.action_status == ActionStatus.COMPLETED]
    run = repo.runs.get(inc.scenario_id)
    parts = [f"Recommendation for {inc.incident_id}: **{inc.current_recommendation}**"]
    if done:
        parts.append("Already done (simulated): " + "; ".join(label(a.action_type) for a in done) + ".")
    if pending:
        parts.append("Waiting for a named human: " + "; ".join(label(a.action_type) for a in pending)
                     + ". Use Approve or Reject on the Incident Intelligence page. I can't decide this for you.")
    if run and run.recheck_scheduled and inc.status.value != "RESOLVED":
        parts.append("A recheck is scheduled. Ask me to 'recheck' to run it now.")
    parts.append(SIMULATED_NOTICE)
    return AssistantReply(intent="next_action", text="\n\n".join(parts), citations=[
        Citation(source=f"Incident {inc.incident_id}", detail="Current recommendation"),
        Citation(source="Action timeline", detail=f"{len(actions)} action(s)")])


def _provider_calls(repo: Repository, inc: Incident) -> AssistantReply:
    run = repo.runs.get(inc.scenario_id)
    calls = run.provider_calls if run else []
    if not calls:
        return AssistantReply(intent="api_calls", text="No provider calls are recorded for this incident.",
                              citations=[Citation(source=f"Incident {inc.incident_id}")])
    lines = [f"- {c.api}: {c.exchange.request.method} {c.exchange.request.path}, {c.status}, correlator "
             f"{c.correlator or 'n/a'}. Source: {c.source_badge}." for c in calls if c.exchange]
    text = (f"Provider calls for {inc.incident_id}:\n\n" + "\n".join(lines) +
            "\n\nIn DEMO mode these are contract-shaped mocks, not live API calls.")
    return AssistantReply(intent="api_calls", text=text, citations=_incident_citations(repo, inc, None))


def _compare(repo: Repository) -> AssistantReply:
    a, b = "unexpected_excavator_location", "approved_equipment_transfer"
    rows = []
    for sid in (a, b):
        run = repo.runs.get(sid)
        sc = ss.load_scenario(sid)
        if run and run.incident_id in repo.decisions:
            d = repo.decisions[run.incident_id]
            rows.append(f"- **{sc.name}**: {label(d.classification)}, {d.confidence_score}%, "
                        f"risk flag {label(d.risk_flag) if d.risk_flag else 'none'} (from this session's run).")
        else:
            transport = "active transport job" if sc.transport_job else "no transport job"
            rows.append(f"- **{sc.name}**: Location Verification fixture {sc.location.fixture}, {transport}; "
                        f"expected {label(sc.expected_classification)} (scenario definition, not yet run).")
    text = ("Both scenarios get the same failed Location Verification for EXC-GEE-001.\n\n" + "\n".join(rows) +
            "\n\nThe same failed location verification produces a different decision because approved operational "
            "context explains the movement. Rule 1 (planned movement) is checked before rule 5 (unexpected location).")
    return AssistantReply(intent="compare", text=text, citations=[
        Citation(source="scenarios/unexpected_excavator_location.json"), Citation(source="scenarios/approved_equipment_transfer.json"),
        Citation(source="siteguard/decision/engine.py", detail="Rule priority order")])


def _overview(repo: Repository) -> AssistantReply:
    if not repo.incidents:
        return _no_incident("overview")
    lines = [f"- {i.incident_id}: {label(i.classification)} ({i.confidence_score}%), {label(i.status)}, "
             f"site {repo.sites[i.site_id].name}" for i in repo.incidents.values()]
    pending = [i.incident_id for i in repo.incidents.values() if i.approval_status.value == "PENDING"]
    text = f"{len(lines)} incident(s) in this session:\n\n" + "\n".join(lines)
    if pending:
        text += f"\n\nWaiting for human approval: {', '.join(pending)}."
    return AssistantReply(intent="overview", text=text,
                          citations=[Citation(source=f"Incident {i}") for i in repo.incidents])


def _metrics(repo: Repository) -> AssistantReply:
    m = compute_metrics(repo, include_baseline=False)
    text = (f"This demo session: {m.raw_alerts_processed} alerts processed, {m.alerts_correlated} correlated, "
            f"{m.duplicate_incidents_avoided} duplicate incidents avoided, {m.planned_movements_explained} planned "
            f"movement(s) explained, {m.field_investigations_avoided} field investigation(s) avoided, estimated "
            f"savings {money(m.field_cost_avoided_aud)}.\n\n{ESTIMATE_NOTICE}")
    return AssistantReply(intent="metrics", text=text, citations=[
        Citation(source="siteguard/metrics.py", detail="Live session metrics"),
        Citation(source="Business Impact page", detail="Configurable assumptions")])


def _asset(repo: Repository, asset_id: str) -> AssistantReply:
    asset = repo.assets.get(asset_id)
    if asset is None:
        return AssistantReply(intent="asset", text=f"I don't know an asset called {asset_id}.", grounded=True,
                              citations=[Citation(source="siteguard/synthetic_data.py")])
    site = repo.sites[asset.site_id]
    incidents = [i for i in repo.incidents.values() if asset_id in i.affected_asset_ids]
    text = (f"{asset.name} ({asset.asset_id}) is a {asset.mobility.value.lower()} {asset.asset_type.lower()}, "
            f"{asset.criticality.value.lower()} criticality, assigned to {site.name}. Device identifier "
            f"{asset.phone_number} ({asset.device_identifier_label}).")
    text += (f"\n\nLatest incident: {incidents[-1].incident_id}, {label(incidents[-1].classification)}, "
             f"{label(incidents[-1].status)}." if incidents else "\n\nNo incident involves this asset in this session.")
    return AssistantReply(intent="asset", text=text, citations=[Citation(source="siteguard/synthetic_data.py", detail="Asset register")]
                          + [Citation(source=f"Incident {i.incident_id}") for i in incidents[-1:]])


def _run_action(repo: Repository, text: str) -> Optional[AssistantReply]:
    """Safe, simulated agent tools the assistant may run on request."""
    if text.startswith(("what", "how", "why", "which", "who", "is ", "does", "can ")):
        return None  # questions are answered, not executed
    if ("triage" in text or "all alerts" in text) and re.search(r"\b(run|start|perform|begin|investigate)\b", text):
        triage.start(repo, auto=False)
        triage.run_all(repo)
        t = repo.triage
        return AssistantReply(intent="run_triage", action_taken="Shift triage (simulated)",
                              text="I ran the autonomous shift triage.\n\n" + "\n".join(f"- {r}" for r in t.report)
                              + "\n\nSee the Auto-Investigate Alerts page for the full reasoning trace.",
                              citations=[Citation(source="siteguard/agent/triage.py", detail="Shift triage run"),
                                         Citation(source="Audit trail", detail="TRIAGE_COMPLETED")])
    if _has(text, "recheck"):
        inc = _focus(repo, text, text)
        if inc is None:
            return _no_incident("recheck")
        result = ss.recheck(repo, inc.scenario_id)
        inc = repo.incidents.get(inc.incident_id, inc)
        return AssistantReply(intent="recheck", action_taken=f"Recheck of {inc.incident_id} (simulated)",
                              text=f"{result} {inc.incident_id} is now {label(inc.status)}. {SIMULATED_NOTICE}",
                              citations=[Citation(source=f"Incident {inc.incident_id}"), Citation(source="Audit trail")])
    if re.search(r"\b(run|start|play|replay)\b", text) and _has(text, "scenario", "demo") or (
            re.search(r"\b(run|start)\b", text) and _scenario_from_text(text)):
        sid = _scenario_from_text(text) or "unexpected_excavator_location"
        ss.start_run(repo, sid, auto=False)
        ss.run_to_completion(repo, sid)
        run = repo.runs[sid]
        repo.selected_incident_id = run.incident_id
        reply = _explain(repo, repo.incidents[run.incident_id])
        reply.intent, reply.action_taken = "run_scenario", f"Ran scenario {sid} (simulated)"
        reply.text = f"I ran **{ss.load_scenario(sid).name}** with the bounded agent.\n\n" + reply.text
        return reply
    return None


# Safety-critical replies and tool-run confirmations stay exactly as written.
_NO_AI_INTENTS = {"guardrail", "theft_question", "empty", "run_scenario", "run_triage", "recheck"}


def answer(repo: Repository, raw: str) -> AssistantReply:
    """Rule engine first (guardrails, tools, grounded facts). Then, if enabled, Claude rephrases those facts or answers
    an open question from the session fact pack. Any AI text that fails the grounding check is discarded."""
    reply = _rule_answer(repo, raw)
    if reply.intent in _NO_AI_INTENTS or not (repo.settings.llm_configured and repo.llm_enabled):
        return reply
    question = guardrails.redact(raw.strip())
    if reply.intent == "out_of_scope":
        facts = session_facts(repo)
        narration = narrator.answer_open_question(repo, question, facts)
        if narration is None or narration.text == narrator.NO_ANSWER:
            return reply
        return AssistantReply(intent="open_question", text=narration.text, grounded=True, ai_model=narration.label,
                              verified_figures=narration.check.checked_figures, source_facts=facts,
                              citations=[Citation(source="Session state", detail="Incidents, actions and 30-day metrics")])
    facts = reply.text + "\n\nSources: " + "; ".join(f"{c.source} {c.detail}".strip() for c in reply.citations)
    narration = narrator.phrase_answer(repo, question, facts)
    if narration is None:
        return reply
    reply.source_facts, reply.text = reply.text, narration.text
    reply.ai_model, reply.verified_figures = narration.label, narration.check.checked_figures
    return reply


def _rule_answer(repo: Repository, raw: str) -> AssistantReply:
    raw = raw.strip()
    if not raw:
        return AssistantReply(intent="empty", text="Ask me about an incident, its evidence or what happens next.")
    blocked = guardrails.check(raw)
    if blocked is not None:
        return blocked
    text = raw.lower()
    action = _run_action(repo, text)
    if action is not None:
        return action
    if guardrails.is_theft_question(text):
        inc = _focus(repo, raw, text)
        if inc is None:
            return AssistantReply(intent="theft_question", guardrail="No theft claims", text=guardrails.THEFT_PREFIX,
                                  citations=[Citation(source=".kiro/steering/product.md")])
        return _explain(repo, inc, theft=True)
    if _has(text, "compare", "different", "difference", "versus", " vs "):
        return _compare(repo)
    if _has(text, "incidents", "overview", "summary", "what's happening", "what is happening", "status of all"):
        return _overview(repo)
    if _has(text, "saving", "savings", "metric", "cost", "emission", "business") and not _has(text, "how"):
        return _metrics(repo)
    incident_intents = (
        (("how is confidence", "confidence calculated", "confidence work"), None),
        (("confidence", "score", "94", "how sure"), _confidence),
        (("missing", "evidence", "against", "support"), _evidence),
        (("next", "recommend", "should", "what do i do", "action"), _next),
        (("api", "provider", "request", "x-correlator", "correlator", "fixture", "call"), _provider_calls),
        (("why", "explain", "what happened", "cause", "reason", "unreachable"), lambda r, i: _explain(r, i)),
    )
    for words, handler in incident_intents:
        if _has(text, *words):
            if handler is None:
                break
            inc = _focus(repo, raw, text)
            if inc is None:
                return _no_incident("incident_question")
            return handler(repo, inc)
    asset = _ASSET_ID.search(raw)
    if asset:
        return _asset(repo, asset.group(0).upper())
    facts = lookup(text)
    if facts:
        return AssistantReply(intent="knowledge", text="\n\n".join(answer_ for _, answer_, _ in facts[:2]),
                              citations=[Citation(source=src, detail=key) for key, _, src in facts[:2]])
    if _has(text, "hello", "hi ", "help", "hey") or text in ("hi", "help"):
        return AssistantReply(intent="help", text="I can explain incidents, confidence, evidence and next steps, "
                              "compare scenarios, describe the APIs and data, and run safe simulated agent tools such "
                              "as a scenario, a recheck or the shift triage. Try one of the suggested questions.",
                              citations=[Citation(source="siteguard/assistant/")])
    return AssistantReply(intent="out_of_scope", grounded=False,
                          text="I can only answer from this session's Resilio data and documented product rules, and I "
                               "don't have a grounded answer for that. Try asking about an incident, its evidence, "
                               "confidence, next steps, the APIs or the synthetic data.",
                          citations=[])
