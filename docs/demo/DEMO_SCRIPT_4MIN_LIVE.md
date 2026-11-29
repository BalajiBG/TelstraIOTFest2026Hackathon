# Four-minute demonstration script

All data is synthetic and every action is simulated.

| Time | Action |
|---|---|
| 0:00-0:25 | Explain why an unreachable alert is insufficient. It could be an outage, a site failure, a device fault, an approved move or an unexpected location. Each needs a different response. |
| 0:25-0:45 | Explain the combined signals: Loss of Connectivity, Network Availability, Location Verification, plus assignment, transport, maintenance and related assets. |
| 0:45-1:45 | Open **Scenario Lab**, keep **1. Unexpected Excavator Location** selected and press **Start** ("Why is the excavator no longer reachable?"). Watch Signal, Insight, Decision, Action. Point to UNEXPECTED_ASSET_LOCATION, risk flag, 94% and the confidence factors. Show evidence for, against and missing. Press **Approve Escalation** (enter a name) and note "Simulated action. No external system was changed." |
| 1:45-2:20 | Open **Scenario Lab**. Run **Approved Equipment Transfer**. Same failed Location Verification, but PLANNED_ASSET_MOVEMENT, no escalation. Press **Recheck** to resolve after destination verification. |
| 2:20-2:50 | Select **Regional Network Outage**. Five alerts become one operational exception. |
| 2:50-3:15 | Open **Business Impact**. Show estimated outcomes and the estimate disclaimer. |
| 3:15-3:45 | Open **Asset Intelligence and Agent Activity**. Show agent states, tool calls with reasons, guarded and prohibited actions. Open **Incident Intelligence** for the audit trail. |
| 3:45-4:00 | Close: "Connectivity tells us that an asset became unreachable. Network, location and operational context help explain why. Resilio turns those signals into a cautious operational decision and the safest approved response." |

Tips: lower the playback delay in the sidebar for a faster run. Use **Reset Demo** between takes.

## Showing the API contracts (optional, within 3:15-3:45)
1. In the Scenario Lab run, open the **Provider calls** tab and pick a call. The panel shows the raw request (for example `POST /location-verification/verify` with `device.phoneNumber`, `area.areaType` CIRCLE, `maxAge` and an `x-correlator`) and the response (`verificationResult` "FALSE", `lastLocationTime`), with the badge "Synthetic mock following the sandbox API contract".
2. Say: "These responses follow the sandbox API contracts, but they are synthetic mocks, not live calls. Real sandbox JSON can be dropped in and is labelled as a recorded sample."
3. On **Business Impact, Architecture and Settings**, open **Providers** to show the confirmed contract elements next to the unconfirmed assumptions.

## Agentic and assistant extras (use if time allows, or in Q&A)
1. **Autonomous Shift Triage:** press **Start shift triage**. Narrate the trace: "11 alerts, 4 incidents, 7 duplicates avoided, 20 of 20 guardrail checks passed, one item for a human." Then press **Review INC-S1-01**.
2. **Resilio Assistant:** ask these in turn:
   - "Why is the excavator no longer reachable?"
   - "What evidence is missing?"
   - "Was the excavator stolen?" It shows the responsible-AI answer.
   - "Approve the escalation." It refuses and points to the human controls.

   Open **Sources** on any reply to show grounding.
