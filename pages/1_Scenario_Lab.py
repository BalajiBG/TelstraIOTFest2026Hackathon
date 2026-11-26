import pandas as pd
import streamlit as st

from siteguard.services import scenario_service as ss
from siteguard.ui.components import bootstrap, note, render_header, render_run_panel, show_frame
from siteguard.ui.formatters import label

repo = bootstrap("Scenario Lab", "🧪")
render_header(compact=True)
st.header("Scenario Lab")
st.caption("Seven deterministic synthetic scenarios. Every action is simulated.")

scenarios = ss.list_scenarios()
by_id = {s.scenario_id: s for s in scenarios}
PRIMARY, TRANSFER = "unexpected_excavator_location", "approved_equipment_transfer"


def _evidence_rows(sid: str) -> pd.DataFrame:
    s = by_id[sid]
    loc = {True: "TRUE (verified)", False: "FALSE (not verified)", None: "Unavailable"}[s.location.verified]
    transport = f"ACTIVE to {repo.sites[s.transport_job.destination_site_id].name}" if s.transport_job else "NONE ACTIVE"
    return pd.DataFrame([
        ("Network Availability", s.network.status.value), ("Location Verification", loc),
        ("Approved transport job", transport), ("Maintenance booking", "ACTIVE" if s.maintenance_booking else "NONE ACTIVE"),
        ("Expected decision", label(s.expected_classification)),
    ], columns=["Evidence", "Value (synthetic)"])


st.subheader("Why context changes the decision")
col1, col2 = st.columns(2)
for column, sid, heading in ((col1, PRIMARY, "Unexpected Excavator Location"), (col2, TRANSFER, "Approved Equipment Transfer")):
    with column:
        st.markdown(f"#### {heading}")
        st.caption(by_id[sid].summary)
        show_frame(_evidence_rows(sid), "")
        run = ss.get_run(repo, sid)
        if run is not None and run.incident_id in repo.decisions:
            d = repo.decisions[run.incident_id]
            flag = label(d.risk_flag) if d.risk_flag else "None"
            st.success(f"Result: {label(d.classification)} | confidence {d.confidence_score}% | risk flag: {flag}")
        if st.button(f"Run: {heading}", key=f"lab_cmp_run_{sid}"):
            ss.start_run(repo, sid, auto=True)
            repo.selected_scenario_id = sid
            st.rerun()
note("The same failed location verification produces a different decision because approved operational context explains the movement.")

st.subheader("Run a scenario")
ids = list(by_id)
current = repo.selected_scenario_id if repo.selected_scenario_id in by_id else PRIMARY
choice = st.selectbox("Scenario", ids, index=ids.index(current), key="lab_select",
                      format_func=lambda i: f"{by_id[i].number}. {by_id[i].name}")
repo.selected_scenario_id = choice
selected = by_id[choice]
st.markdown(f"**{selected.name}.** {selected.summary}")
st.caption(f"Business question: {selected.business_question}")
if selected.comparison_note:
    st.caption(selected.comparison_note)
render_run_panel(repo, selected, f"lab_{choice}")
