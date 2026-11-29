# Architecture and flow diagrams

| File | Diagrams |
|---|---|
| [ARCHITECTURE.md](ARCHITECTURE.md) | System context, component architecture, primary investigation sequence, planned-transfer comparison, decision hierarchy, agent state machine, deployment, contract-faithful provider layer |
| [FLOWS.md](FLOWS.md) | End-to-end Signal-to-Outcome flow, primary investigation decision tree, confidence breakdown, autonomous shift triage loop, bounded agent states, Resilio Assistant request flow, human approval flow, provider data flow |

| [diagrams.html](diagrams.html) | **All 17 diagrams on one HTML page**: sidebar navigation, Telstra Resilio colours, and a **Download SVG** button on every diagram for slides. Works offline. |

## Viewing
- **HTML:** double-click `diagrams.html` to open it in any browser. Mermaid is bundled in `assets/mermaid.min.js` (MIT licence), so no internet is needed. Use the browser's print function to save a PDF.
- **Markdown:** the `.md` files render on GitHub and in the Kiro or VS Code Markdown preview.

## Updating
The Markdown files are the source of truth. After editing them, regenerate the HTML page from the repository root:
```powershell
python docs/architecture/build_html.py
```
