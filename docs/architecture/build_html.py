"""Builds diagrams.html from ARCHITECTURE.md and FLOWS.md.

Run from the repository root:  python docs/architecture/build_html.py
The Markdown files stay the single source of truth. Uses only the standard library.
"""
import html
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCES = (("Architecture", HERE / "ARCHITECTURE.md"), ("Flows", HERE / "FLOWS.md"))
OUTPUT = HERE / "diagrams.html"


def _inline(text: str) -> str:
    """Escapes text and keeps **bold** and `code` from Markdown."""
    text = html.escape(text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"`(.+?)`", r"<code>\1</code>", text)
    return re.sub(r"\[(.+?)\]\((.+?)\)", r"\1", text)


def parse(path: Path) -> list[dict]:
    """Splits a Markdown file into '## ' sections, each with notes and Mermaid blocks."""
    sections: list[dict] = []
    current: dict | None = None
    in_code = False
    code: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("```"):
            if in_code:
                if current is not None and lang == "mermaid":
                    current["parts"].append(("diagram", "\n".join(code)))
                in_code, code = False, []
            else:
                in_code, lang = True, line[3:].strip()
            continue
        if in_code:
            code.append(line)
        elif line.startswith("## "):
            current = {"title": re.sub(r"^\d+\.\s*", "", line[3:].strip()), "parts": []}
            sections.append(current)
        elif current is not None and line.strip():
            current["parts"].append(("note", line.strip()))
    return [s for s in sections if any(kind == "diagram" for kind, _ in s["parts"])]


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def render() -> str:
    nav, body, count = [], [], 0
    for group, path in SOURCES:
        sections = parse(path)
        nav.append(f"<h3>{group}</h3><ol>")
        body.append(f'<h2 class="group">{group}</h2>')
        for s in sections:
            anchor = f"{_slug(group)}-{_slug(s['title'])}"
            nav.append(f'<li><a href="#{anchor}">{html.escape(s["title"])}</a></li>')
            body.append(f'<section id="{anchor}"><div class="head"><h3>{html.escape(s["title"])}</h3>'
                        f'<button class="dl" data-target="{anchor}" title="Download as SVG">Download SVG</button></div>')
            bullets: list[str] = []
            for kind, value in s["parts"]:
                if kind == "diagram":
                    count += 1
                    body.append(f'<div class="card"><pre class="mermaid">{html.escape(value)}</pre></div>')
                elif value.startswith("- "):
                    bullets.append(f"<li>{_inline(value[2:])}</li>")
                else:
                    body.append(f'<p class="note">{_inline(value)}</p>')
            if bullets:
                body.append(f'<ul class="note">{"".join(bullets)}</ul>')
            body.append("</section>")
        nav.append("</ol>")
    return TEMPLATE.replace("{{NAV}}", "\n".join(nav)).replace("{{BODY}}", "\n".join(body)).replace("{{COUNT}}", str(count))


TEMPLATE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Telstra Resilio - Architecture and flow diagrams</title>
<style>
  :root { --blue:#0B5CAD; --teal:#0FA3A3; --charcoal:#2B2F36; --line:#D6E0EA; --soft:#F4F8FB; }
  * { box-sizing: border-box; }
  body { margin:0; font-family: Inter, "Segoe UI", -apple-system, Helvetica, Arial, sans-serif; color:var(--charcoal);
         font-size:17px; line-height:1.55; background:#fff; }
  header { background:linear-gradient(120deg, var(--blue) 0%, #0A3D75 70%, var(--charcoal) 100%); color:#fff; padding:22px 32px; }
  header .desc { color:#BFE9E9; font-weight:600; letter-spacing:.05em; text-transform:uppercase; font-size:.8rem; }
  header h1 { margin:4px 0 2px; font-size:1.9rem; }
  header p { margin:0; opacity:.9; }
  .layout { display:grid; grid-template-columns:280px 1fr; }
  nav { position:sticky; top:0; align-self:start; height:100vh; overflow:auto; padding:20px; border-right:1px solid var(--line); background:var(--soft); }
  nav h3 { margin:14px 0 6px; font-size:.8rem; text-transform:uppercase; letter-spacing:.06em; color:var(--blue); }
  nav ol { margin:0; padding-left:20px; font-size:.93rem; }
  nav a { color:var(--charcoal); text-decoration:none; } nav a:hover { color:var(--teal); }
  main { padding:24px 36px 60px; max-width:1200px; }
  h2.group { border-bottom:3px solid var(--teal); padding-bottom:4px; margin-top:28px; }
  section { margin:26px 0 34px; scroll-margin-top:16px; }
  .head { display:flex; align-items:center; justify-content:space-between; gap:12px; }
  .head h3 { margin:0; color:var(--blue); }
  .card { border:1px solid var(--line); border-top:4px solid var(--teal); border-radius:10px; padding:18px; margin-top:10px;
          background:#fff; overflow-x:auto; text-align:center; }
  .note { margin:8px 2px; font-size:.95rem; color:#4A5260; }
  code { background:var(--soft); padding:1px 5px; border-radius:4px; font-size:.9em; }
  .dl { border:1px solid var(--line); background:#fff; border-radius:8px; padding:6px 12px; cursor:pointer; font-size:.85rem; color:var(--blue); }
  .dl:hover { border-color:var(--teal); }
  footer { color:#6B7380; font-size:.85rem; margin-top:40px; }
  @media print { nav, .dl { display:none; } .layout { display:block; } section { break-inside:avoid; } }
  @media (max-width:900px) { .layout { display:block; } nav { position:static; height:auto; } }
</style>
</head>
<body>
<header>
  <div class="desc">Connected Asset Operational Resilience</div>
  <h1>Telstra Resilio: architecture and flow diagrams</h1>
  <p>{{COUNT}} diagrams. Generated from ARCHITECTURE.md and FLOWS.md. All data is synthetic and every external action is simulated.</p>
</header>
<div class="layout">
<nav>{{NAV}}</nav>
<main>
{{BODY}}
<footer>Rendered with Mermaid (MIT licence), bundled locally in assets/mermaid.min.js, so this page works offline.
Regenerate with: python docs/architecture/build_html.py</footer>
</main>
</div>
<script src="assets/mermaid.min.js"></script>
<script>
  mermaid.initialize({ startOnLoad: true, securityLevel: "strict", theme: "base",
    themeVariables: { primaryColor: "#E8F1FA", primaryBorderColor: "#0B5CAD", primaryTextColor: "#2B2F36",
      lineColor: "#0FA3A3", secondaryColor: "#E6F6F6", tertiaryColor: "#F4F8FB",
      fontFamily: "Inter, Segoe UI, Arial, sans-serif", fontSize: "15px" },
    flowchart: { htmlLabels: true, curve: "basis" } });
  document.querySelectorAll(".dl").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var svg = document.querySelector("#" + btn.dataset.target + " svg");
      if (!svg) { return; }
      var blob = new Blob([new XMLSerializer().serializeToString(svg)], { type: "image/svg+xml" });
      var link = document.createElement("a");
      link.href = URL.createObjectURL(blob);
      link.download = "resilio-" + btn.dataset.target + ".svg";
      link.click();
      URL.revokeObjectURL(link.href);
    });
  });
</script>
</body>
</html>
"""

if __name__ == "__main__":
    OUTPUT.write_text(render(), encoding="utf-8")
    print(f"Wrote {OUTPUT.name}")
