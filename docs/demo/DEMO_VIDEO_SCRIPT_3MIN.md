# Telstra Resilio: 3-minute demo video script

Hard stop at 3:00. About 400 spoken words at 140 words per minute. Each section gives the time, what to show, and what to say.

**Before recording:**
- Open the EC2 URL (`http://<EC2 IP>`) at 90% zoom.
- In the sidebar, set **Playback delay** to **0.8 s** and press **Reset all demo data**.
- Leave **AI narration** switched on.
- Rehearse once, then reset again.

---

### 0:00–0:20 · The problem and the solution (Dashboard)
**Show:** the **Dashboard**: KPI cards, then the **Fleet map** (Australia view, then Victoria).

> "When a connected excavator goes offline, the alert says *unreachable*, but not *why*. It could be a network outage, a site power cut, a faulty device, an approved move, or something that needs urgent attention. Telstra Resilio answers that question. It's a Streamlit app running on AWS EC2 in Sydney."

### 0:20–0:35 · IoT signals (Device Telemetry)
**Show:** **Device Telemetry**. Point to the heartbeat timeline where the excavator goes silent.

> "Every asset's SIM-connected device sends a heartbeat each minute. When one goes silent, Resilio calls Telstra-style network APIs about that SIM: Loss of Connectivity, Network Availability and Location Verification. It then adds the customer's own records."

### 0:35–1:20 · The agent decides (Scenario Lab, Incident Intelligence)
**Show:** **Scenario Lab**. With **1. Unexpected Excavator Location** selected, press **Start**. Let the Signal → Insight → Decision → Action cards fill in. Point to **94%** and the risk flag. Then select **2. Approved Equipment Transfer** and press **Start**.

> "A bounded agent gathers the evidence. The network is up, the location isn't verified, there's no transport job, and the other site assets are fine. It concludes *Unexpected Asset Location* at 94% confidence, and every point is explained. It's a risk flag, never a theft claim, and escalation waits for a named human.
> Same excavator, same failed check, but with an approved transport job: *Planned Asset Movement*, so no crew is sent. Context changes the decision."

**Show:** open **Incident Intelligence** and press **Generate AI incident briefing**.

> "Amazon Nova 2 Lite on Bedrock writes the briefing, and a grounding check verifies every figure against the evidence."

### 1:20–1:45 · At scale (Auto-Investigate Alerts, Asset Intelligence)
**Show:** **Auto-Investigate Alerts**, then **Start auto-investigation**. Briefly show the **Asset Intelligence** map with the geofence.

> "Across a whole shift, eleven alerts become four incidents. The agent avoids duplicates, checks its own work against twenty guardrails, and passes just one decision to a human."

### 1:45–2:10 · Ask the assistant (Resilio Assistant)
**Show:** **Resilio Assistant**. Press **Was the excavator stolen?**, then type *"Approve the escalation"*.

> "Operators can simply ask. Answers come only from incident data, with sources. It never confirms theft, and it refuses to approve anything."

### 2:10–2:35 · Business value (Business Impact & Settings, Synthetic Data)
**Show:** **Business Impact & Settings** metrics, then **Synthetic Data** briefly.

> "Across a synthetic month, that's fewer field visits and fewer duplicate incidents, plus hours of manual checking saved. These figures are estimates on transparent synthetic data, ready to validate with real customers."

### 2:35–2:52 · Tech and Telstra fit
**Show:** return to the **Dashboard**.

> "It's built in Python with Streamlit, Pydantic, Plotly and HTTPX. It runs in Docker behind nginx on EC2, with Amazon Bedrock Nova for narration. For Telstra, it turns network APIs into a premium IoT outcome: fewer truck rolls, faster answers and safer decisions for enterprise fleets."

### 2:52–3:00 · Close
> "Connectivity tells us an asset became unreachable. Resilio explains why, and recommends the safest approved response."

---

**If you run long:** cut the Asset Intelligence glance first, then the Synthetic Data glance. Never cut the close.

**If asked:**
- All data is synthetic and every action is simulated.
- The network API calls follow the sandbox contracts. They use mocks until the sandbox credentials work.
