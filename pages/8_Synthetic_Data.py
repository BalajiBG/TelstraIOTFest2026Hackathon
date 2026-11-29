import pandas as pd
import streamlit as st

from siteguard.config import ROOT_DIR
from siteguard.data_loader import DATASETS, DataFileError, file_path, raw_frame
from siteguard.providers.preview import APIS, fixture_names
from siteguard.services import scenario_service as ss
from siteguard.ui.components import bootstrap, note, render_header, show_frame

repo = bootstrap("Synthetic Data", "🗂️")
render_header(compact=True, page="data")
st.header("Synthetic Data")
note("Every value in this prototype comes from the files below. They are committed to the repository in data/synthetic/ "
     "and fixtures/, were generated once with a fixed seed (2026) by scripts/generate_synthetic_data.py, and are loaded "
     "and validated at the start of each session. Nothing is invented at runtime. No real customer, asset or device data.")

scenario_ids = [s.scenario_id for s in ss.list_scenarios()]
rows = []
for key, ds in DATASETS.items():
    if key == "telemetry":
        count = sum(len(raw_frame(key, sid)) for sid in scenario_ids)
        rows.append({"Dataset": ds.title, "File": f"data/synthetic/{ds.file}", "Rows": f"{count:,} ({len(scenario_ids)} files)",
                     "What it is": ds.description})
    else:
        rows.append({"Dataset": ds.title, "File": f"data/synthetic/{ds.file}", "Rows": f"{len(raw_frame(key)):,}",
                     "What it is": ds.description})
fixture_count = sum(len(fixture_names(api)) for api in APIS)
rows.append({"Dataset": "API response fixtures", "File": "fixtures/<api>/*.json", "Rows": f"{fixture_count} files",
             "What it is": "Contract-shaped responses for the four network APIs. Preview them on Business Impact & Settings."})
rows.append({"Dataset": "Scenario definitions", "File": "scenarios/*.json", "Rows": f"{len(scenario_ids)} files",
             "What it is": "Which fixtures, assets and operational records each scenario uses."})
st.subheader("Datasets")
show_frame(pd.DataFrame(rows), "")

st.subheader("Explore a dataset")
c1, c2 = st.columns([2, 2])
key = c1.selectbox("Dataset", list(DATASETS), format_func=lambda k: DATASETS[k].title, key="data_select")
scenario_id = ""
if key == "telemetry":
    scenario_id = c2.selectbox("Scenario stream", scenario_ids, key="data_telemetry_scenario")
try:
    frame = raw_frame(key, scenario_id)
except DataFileError as exc:
    st.error(str(exc))
    st.stop()
path = file_path(key, scenario_id)
st.caption(f"File: {path.relative_to(ROOT_DIR).as_posix()} · {len(frame):,} rows · {len(frame.columns)} columns")
st.dataframe(frame, hide_index=True, width="stretch", height=360)
st.download_button(f"Download {path.name}", path.read_bytes(), path.name, "text/csv", key=f"data_dl_{key}_{scenario_id}")

st.subheader("Data dictionary")
show_frame(pd.DataFrame([{"Column": c, "Meaning": m} for c, m in DATASETS[key].columns.items()]), "")
st.caption("To regenerate every file identically: python scripts/generate_synthetic_data.py")
