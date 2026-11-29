# UI standards

- Original theme: blue (#0B5CAD), white, charcoal (#2B2F36), teal (#0FA3A3). No Telstra logo or brand asset.
- Every page starts with `bootstrap()` from `siteguard/ui/components.py` (page config, styles, sidebar, session state).
- Always show: product name, descriptor and tagline. Under the header, show live page-specific status items (for example open incidents, awaiting approval). Show the environment (Demo or Sandbox) in the sidebar and the synthetic-data notice on the Dashboard. Do not show the prototype disclaimer sentence.
- Label simulated actions: "Simulated action. No external system was changed."
- Label estimates: "Estimated outcomes based on synthetic scenarios and configurable demonstration assumptions. Production benefits would require validation using customer operational data."
- Label telematics: "Synthetic customer telematics data". State that it did not come from Location Verification.
- Location Verification only: show geofence and status, no invented coordinates, no path, no distance.
- Maps use Plotly with a no-token tile style and a coordinate scatter fallback.
- Streamlit controls have unique keys. Empty states show a short message, never blank space or None.
- Every provider call shows the raw request (method, path, params/body, x-correlator), the raw response envelope and one badge: "Synthetic mock following the sandbox API contract", "Recorded sandbox sample" or "Sandbox API response". Never label mock output as a live call.
- Telematics from Location Retrieval-shaped data is drawn as an area plus an "Approximate straight-line displacement (not a recorded route)".
