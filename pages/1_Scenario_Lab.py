import streamlit as st

from siteguard.services import scenario_service as ss
from siteguard.ui.components import bootstrap, render_header, render_run_panel

repo = bootstrap("Scenario Lab", "🧪")
render_header(compact=True, page="lab")
st.header("Scenario Lab")
st.caption("Seven deterministic synthetic scenarios. Every action is simulated.")

scenarios = ss.list_scenarios()
by_id = {s.scenario_id: s for s in scenarios}
PRIMARY = "unexpected_excavator_location"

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
