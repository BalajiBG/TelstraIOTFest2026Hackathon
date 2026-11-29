"""Entry point and navigation for Telstra Resilio."""
import streamlit as st

navigation = st.navigation({
    "Overview": [
        st.Page("pages/0_Dashboard.py", title="Dashboard", icon="📊", default=True),
        st.Page("pages/6_Resilio_Assistant.py", title="Resilio Assistant", icon="💬"),
    ],
    "Operations": [
        st.Page("pages/7_Device_Telemetry.py", title="Device Telemetry", icon="📡"),
        st.Page("pages/1_Scenario_Lab.py", title="Scenario Lab", icon="🧪"),
        st.Page("pages/2_Incident_Intelligence.py", title="Incident Intelligence", icon="🔎"),
        st.Page("pages/3_Asset_Intelligence_and_Agent_Activity.py", title="Asset Intelligence", icon="🛰️"),
        st.Page("pages/5_Autonomous_Shift_Triage.py", title="Auto-Investigate Alerts", icon="🤖"),
    ],
    "Insights": [
        st.Page("pages/4_Business_Impact_Architecture_and_Settings.py", title="Business Impact & Settings", icon="📈"),
        st.Page("pages/8_Synthetic_Data.py", title="Synthetic Data", icon="🗂️"),
    ],
})
navigation.run()
