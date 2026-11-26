# UI standards

- Original theme: blue (#0B5CAD), white, charcoal (#2B2F36), teal (#0FA3A3). No Telstra logo or brand asset.
- Every page starts with `bootstrap()` from `siteguard/ui/components.py` (page config, styles, sidebar, session state).
- Always show: product name, descriptor, prototype disclaimer, DEMO mode badge, synthetic-data notice.
- Label simulated actions: "Simulated action. No external system was changed."
- Label estimates: "Estimated outcomes based on synthetic scenarios and configurable demonstration assumptions. Production benefits would require validation using customer operational data."
- Label telematics: "Synthetic customer telematics data". State that it did not come from Location Verification.
- Location Verification only: show geofence and status, no invented coordinates, no path, no distance.
- Maps use Plotly with a no-token tile style and a coordinate scatter fallback.
- Streamlit controls have unique keys. Empty states show a short message, never blank space or None.
