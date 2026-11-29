"""Build the viva pack: extract Mermaid diagrams, build an HTML viewer, export .docx with pandoc.

Usage (from this folder):
    python3 build_docs.py            # extract diagrams + viewer + docx
If diagrams/<name>.png files exist (rendered with render_diagrams.sh), the .docx
files embed the PNGs instead of the Mermaid source.
"""
from pathlib import Path
import re, subprocess, html

HERE = Path(__file__).resolve().parent
DIAG = HERE / "diagrams"
DIAG.mkdir(exist_ok=True)
DOCS = sorted(p for p in HERE.glob("0*.md"))
BLOCK = re.compile(r"```mermaid\n(.*?)```", re.S)

viewer = []
for doc in DOCS:
    text = doc.read_text(encoding="utf-8")
    blocks = BLOCK.findall(text)
    for i, src in enumerate(blocks, 1):
        name = f"{doc.stem}_d{i:02d}"
        (DIAG / f"{name}.mmd").write_text(src, encoding="utf-8")
        viewer.append((name, src))

    index = iter(range(1, len(blocks) + 1))

    def replace(match):
        i = next(index)
        name = f"{doc.stem}_d{i:02d}"
        png = DIAG / f"{name}.png"
        if png.exists():
            return f"![Diagram {i}](diagrams/{name}.png)"
        return ("*Diagram source (render with render_diagrams.sh or open diagrams/ALL_DIAGRAMS.html):*\n\n"
                + match.group(0))

    out_md = HERE / "_build" / doc.name
    out_md.parent.mkdir(exist_ok=True)
    out_md.write_text(BLOCK.sub(replace, text), encoding="utf-8")
    subprocess.run(["pandoc", str(out_md), "-o", str(HERE / f"{doc.stem}.docx"),
                    "--resource-path", str(HERE), "--toc", "--toc-depth=2"], check=True)
    print("built", doc.stem + ".docx", f"({len(blocks)} diagrams)")

sections = "\n".join(
    f'<h2 id="{n}">{n}</h2>\n<pre class="mermaid">{html.escape(s)}</pre>' for n, s in viewer)
(DIAG / "ALL_DIAGRAMS.html").write_text(f"""<!doctype html><html><head><meta charset="utf-8">
<title>AegisTrade viva diagrams</title>
<style>html,body{{background:#fff;color:#111}}body{{font-family:system-ui;margin:2rem}}pre.mermaid{{overflow-x:auto}}h2{{font-size:1rem;color:#444;border-top:1px solid #ddd;padding-top:1rem}}</style>
<script type="module">import mermaid from 'https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.esm.min.mjs';mermaid.initialize({{startOnLoad:true,theme:'default'}});</script>
</head><body><h1>AegisTrade AI: viva diagrams</h1>
<p>Rendered from the Mermaid sources in the viva documents. Right-click a diagram and save, or print to PDF.</p>
{sections}</body></html>""", encoding="utf-8")
print("viewer", DIAG / "ALL_DIAGRAMS.html", len(viewer), "diagrams")
