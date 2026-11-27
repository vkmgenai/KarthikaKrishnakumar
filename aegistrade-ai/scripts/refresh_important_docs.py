"""Build the current Important_Docs design pack.

The script writes only to the supplied output directory.  It deliberately does
not move old files; classification/moving is a separate, reviewable operation.
"""
from __future__ import annotations

import argparse
from pathlib import Path
from textwrap import wrap

from PIL import Image, ImageDraw, ImageFont
from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt, RGBColor


BLUE = "#123E73"
MID = "#2F75B5"
PALE = "#EAF3FB"
GREEN = "#DDEFE3"
ORANGE = "#FDE9D2"
RED = "#F7D9D7"
INK = "#14243A"
GREY = "#617083"


def font(size: int, bold: bool = False):
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    try:
        return ImageFont.truetype(name, size)
    except OSError:
        return ImageFont.load_default()


def box(draw, xy, title, subtitle="", fill=PALE, outline=MID, title_size=25, sub_size=17):
    x1, y1, x2, y2 = xy
    draw.rounded_rectangle(xy, radius=18, fill=fill, outline=outline, width=3)
    lines = wrap(title, max(18, int((x2 - x1) / 15)))
    y = y1 + 18
    for line in lines:
        draw.text((x1 + 18, y), line, font=font(title_size, True), fill=INK)
        y += title_size + 7
    if subtitle:
        for line in wrap(subtitle, max(24, int((x2 - x1) / 10))):
            draw.text((x1 + 18, y + 4), line, font=font(sub_size), fill=GREY)
            y += sub_size + 6


def arrow(draw, start, end, label="", color=MID, width=4):
    draw.line((start, end), fill=color, width=width)
    import math
    a = math.atan2(end[1] - start[1], end[0] - start[0])
    s = 14
    pts = [end,
           (end[0] - s * math.cos(a - .55), end[1] - s * math.sin(a - .55)),
           (end[0] - s * math.cos(a + .55), end[1] - s * math.sin(a + .55))]
    draw.polygon(pts, fill=color)
    if label:
        x = (start[0] + end[0]) // 2 + 8
        y = (start[1] + end[1]) // 2 - 20
        draw.text((x, y), label, font=font(15, True), fill=color)


def title(draw, text, subtitle, width):
    draw.text((54, 34), text, font=font(35, True), fill=INK)
    draw.text((54, 82), subtitle, font=font(19), fill=GREY)
    draw.line((54, 120, width - 54, 120), fill=MID, width=3)


def langgraph_diagram(path: Path):
    w, h = 1900, 1760
    im = Image.new("RGB", (w, h), "white")
    d = ImageDraw.Draw(im)
    title(d, "AegisTrade executable LangGraph flows",
          "C1 single-agent baseline, C2 specialist graph, and checkpointed C2 portfolio orchestration", w)

    # C1
    d.rounded_rectangle((45, 145, 600, 1660), 22, fill="#F7FAFD", outline=MID, width=3)
    d.text((70, 170), "C1 · Same-budget baseline", font=font(27, True), fill=BLUE)
    c1 = [
        ((120, 250, 525, 345), "START / locked case", "Same historical snapshot, tools and allowance", GREEN),
        ((120, 430, 525, 545), "Single tool-using agent", "Plans, retrieves, reasons and returns one typed judgement", ORANGE),
        ((120, 650, 525, 765), "MCP read tools", "Market · strategy · policy/company evidence · records", PALE),
        ((120, 870, 525, 985), "Typed deterministic guard", "Schema · cutoff · citations · route · adverse-risk policy", RED),
        ((120, 1090, 525, 1205), "Saved result", "Decision, trace, calls, latency, errors and fixed-window P&L", GREEN),
        ((120, 1310, 525, 1405), "END", "SQLite checkpoint + immutable evidence bundle", GREEN),
    ]
    for xy, a, b, f in c1: box(d, xy, a, b, f)
    for y1, y2 in [(345,430),(545,650),(765,870),(985,1090),(1205,1310)]: arrow(d,(322,y1),(322,y2))
    arrow(d,(120,710),(75,485),"tool response",color="#6A48A5",width=3)

    # C2
    d.rounded_rectangle((635, 145, 1245, 1660), 22, fill="#F7FAFD", outline=MID, width=3)
    d.text((660, 170), "C2 · Supervisor + specialists", font=font(27, True), fill=BLUE)
    c2 = [
        ((710, 250, 1170, 345), "START / supervisor plan", "Locks task, cutoff, tools, budget and typed hand-offs", GREEN),
        ((710, 420, 1170, 530), "Market specialist", "Technical context + dated company evidence + adverse risks", ORANGE),
        ((710, 610, 1170, 720), "Strategy specialist", "Permitted route, policy RAG and ENTER/HOLD/EXIT proposal", ORANGE),
        ((710, 800, 1170, 910), "Graph validation / bounded replan", "Invalid output returns once for correction; no silent evidence removal", RED),
        ((710, 1000, 1170, 1110), "Independent critic", "Claims, citations, contradictions and policy compliance", ORANGE),
        ((710, 1200, 1170, 1310), "Final deterministic guard", "Only grounded, critic-accepted typed results pass", RED),
        ((710, 1400, 1170, 1495), "END / saved trace", "All hand-offs, citations, usage and failure category", GREEN),
    ]
    for xy, a, b, f in c2: box(d, xy, a, b, f)
    for y1,y2 in [(345,420),(530,610),(720,800),(910,1000),(1110,1200),(1310,1400)]: arrow(d,(940,y1),(940,y2))
    arrow(d,(710,855),(660,665),"one bounded replan",color="#6A48A5",width=3)

    # Portfolio outer graph
    d.rounded_rectangle((1280, 145, 1855, 1660), 22, fill="#F7FAFD", outline=MID, width=3)
    d.text((1305, 170), "C2 portfolio · Outer graph", font=font(27, True), fill=BLUE)
    p = [
        ((1350, 250, 1785, 345), "START / restore thread", "Pinned dataset, model, corpus, prompts and checkpoint", GREEN),
        ((1350, 430, 1785, 555), "Execute one deterministic session", "Open fills/exits → close marks/signals/ranking", PALE),
        ((1350, 650, 1785, 775), "Invoke C2 research subgraph", "Only for bounded candidate or holding-review cases", ORANGE),
        ((1350, 870, 1785, 995), "Conditional route", "Valid action · safe block · provider/budget pause · eligible evidence block", RED),
        ((1350, 1090, 1785, 1215), "LangGraph interrupt()", "HUMAN_EVIDENCE_OVERRIDE only; original C2 block is retained", ORANGE),
        ((1350, 1310, 1785, 1420), "Command(resume=decision)", "Keep blocked or record separate governed override", GREEN),
        ((1350, 1510, 1785, 1595), "END / next checkpoint", "Durable ledger, positions, costs, P&L and notifications", GREEN),
    ]
    for xy,a,b,f in p: box(d,xy,a,b,f)
    for y1,y2 in [(345,430),(555,650),(775,870),(995,1090),(1215,1310),(1420,1510)]: arrow(d,(1568,y1),(1568,y2))
    arrow(d,(1350,1365),(1298,500),"continue next session",color="#6A48A5",width=3)

    d.text((54, 1705), "C0 is a zero-LLM deterministic reference and is not a LangGraph agent architecture.",
           font=font(20, True), fill=BLUE)
    im.save(path)


def complete_design_diagram(path: Path):
    w, h = 2000, 1910
    im = Image.new("RGB", (w, h), "white")
    d = ImageDraw.Draw(im)
    title(d, "AegisTrade AI · Complete current design",
          "Simulation-only, dated evidence research, typed multi-agent orchestration and auditable human override", w)
    rows = [
        (150, "1  Streamlit UI · port 8501",
         "Research Universe Setup · Strategy Backtests · AI Agent Experiments · Capstone Evaluation · Policy Knowledge · Learning & Lessons · notification bell", GREEN),
        (330, "2  FastAPI control boundary",
         "Typed requests · reviewer authorization · explicit inference consent · call allowance · background jobs · saved-run APIs", RED),
        (510, "3  Data and deterministic preparation",
         "Frozen universes · NSEPython cached OHLCV · indicators · strategy routing · ranked shortlist · dated company archive", PALE),
        (690, "4  LangGraph research and portfolio orchestration",
         "C1 one-agent baseline · C2 supervisor + market/strategy/critic · graph validation/replan · outer checkpointed portfolio graph", ORANGE),
        (870, "5  Least-privilege MCP tool plane + inference adapters",
         "Market · Strategy · Knowledge/RAG · Risk · Records · Action servers | OpenRouter · ChatGPT/Codex CLI · Claude CLI", PALE),
        (1050, "6  Deterministic safety and evidence gates",
         "Schema · cutoff dates · citation IDs · route consistency · adverse evidence · critic acceptance · provider/budget classification", RED),
        (1230, "7  Historical execution and human governance",
         "Whole shares · NSE delivery charges · slippage · stops/targets · later-open fills · HUMAN_EVIDENCE_OVERRIDE interrupt/resume", GREEN),
        (1410, "8  Durable evidence, state and governed learning",
         "SQLite LangGraph checkpoints · immutable JSON ledgers · research traces · positions/P&L · notifications · accept-and-freeze lessons", PALE),
        (1590, "9  Capstone evaluation and operational evidence",
         "Same-case C1 vs C2 · retrieval Recall@5 · grounding · failures · calls/latency · security/ablation · CI and reviewer bundles", ORANGE),
    ]
    for y,a,b,f in rows:
        box(d,(120,y,1880,y+125),a,b,f,title_size=26,sub_size=18)
    for (y1,*_), (y2,*__) in zip(rows, rows[1:]): arrow(d,(1000,y1+125),(1000,y2))
    d.text((120,1785),"Boundary: no live broker connection. LLMs cannot size orders, move cash, bypass code guards or silently create lessons.",
           font=font(22,True),fill=BLUE)
    d.text((120,1830),"Known study limits: survivorship/selection bias, incomplete historical archives, raw corporate actions and no profitability guarantee.",
           font=font(20),fill=GREY)
    im.save(path)


def set_doc_defaults(doc: Document):
    styles = doc.styles
    styles["Normal"].font.name = "Aptos"
    styles["Normal"].font.size = Pt(10.5)
    for name, size, color in [("Title", 27, BLUE), ("Heading 1", 18, BLUE), ("Heading 2", 14, MID)]:
        styles[name].font.name = "Aptos Display"
        styles[name].font.size = Pt(size)
        styles[name].font.color.rgb = RGBColor.from_string(color.lstrip("#"))


def add_table(doc, headers, rows, widths=None):
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = "Light Shading Accent 1"
    for i,h in enumerate(headers): t.rows[0].cells[i].text = h
    for row in rows:
        cells=t.add_row().cells
        for i,v in enumerate(row): cells[i].text=str(v)
    return t


def design_doc(path: Path, lang_png: Path, design_png: Path):
    doc=Document(); set_doc_defaults(doc)
    sec=doc.sections[0]; sec.top_margin=Inches(.65); sec.bottom_margin=Inches(.65)
    p=doc.add_paragraph(); p.alignment=WD_ALIGN_PARAGRAPH.CENTER
    r=p.add_run("AEGISTRADE AI\nCURRENT DETAILED DESIGN & CODE GUIDE"); r.bold=True; r.font.size=Pt(25); r.font.color.rgb=RGBColor(18,62,115)
    p=doc.add_paragraph("API v0.35.0 · Current design as of 21 November 2026 · Simulation only")
    p.alignment=WD_ALIGN_PARAGRAPH.CENTER
    doc.add_paragraph("Purpose", style="Heading 1")
    doc.add_paragraph("This document describes the implemented project now shown on port 8501. It replaces pre-LangGraph, preview-UI and generic supervised-order diagrams. Python owns data, signals, money, validation and simulated fills. LLM agents research dated evidence and critique a permitted action. No live broker exists.")
    doc.add_paragraph("1. What the project does",style="Heading 1")
    doc.add_paragraph("AegisTrade replays historical NSE decisions over a frozen stock universe. Deterministic code creates technical candidates; C2 researches selected entry and holding-review cases with dated company evidence and policy RAG; typed gates validate the result; the historical engine simulates later-open actions and records P&L. C1 exists only as the same-tools, same-budget single-agent baseline in AI Agent Experiments. C0 is a zero-LLM deterministic reference.")
    add_table(doc,["Architecture","Purpose","Where visible"],[
        ("C0","Deterministic route reference; no generation calls","AI Agent Experiments"),
        ("C1","One tool-using agent with the same case/tools/budget as C2","AI Agent Experiments"),
        ("C2","Supervisor-led market, strategy and critic specialists","AI Agent Experiments and C2 Strategy Backtest"),
    ])
    doc.add_paragraph("2. Complete system design",style="Heading 1")
    doc.add_picture(str(design_png),width=Inches(7.0))
    doc.paragraphs[-1].alignment=WD_ALIGN_PARAGRAPH.CENTER
    doc.add_paragraph("Figure 1. Complete current architecture. Numbers match the design layers described in the diagram.")
    doc.add_paragraph("3. Current UI",style="Heading 1")
    doc.add_paragraph("The application on port 8501 uses a two-column layout. The standard Streamlit sidebar is hidden. A permanent navigation column on the left selects the workspace through radio controls, while the larger right column displays the selected workflow. The current universe and inference provider are shared controls, so a reviewer can confirm both before entering a paid or long-running workflow.")
    add_table(doc,["Workspace","Use in the final demonstration"],[
        ("Research Universe Setup","Select, download, activate and inspect a frozen universe. The same page contains the NSE single-stock view, OHLCV chart, indicators, regime and candidate strategy."),
        ("E2E C2 Simulation","Run, pause or resume the governed C2 historical portfolio. Run settings appear first, followed by live progress, eligible HUMAN_EVIDENCE_OVERRIDE review, saved simulations, traces and financial outcomes."),
        ("Multi Agent Comparison","Compare C1 single agent with the C2 supervisor-led specialist team on locked cases with the same model, tools and case budget. C0 remains the deterministic zero-LLM reference."),
        ("Capstone Evaluation","Inspect retained E1–E4 runs, repeat status, retrieval/security/ablation evidence and reviewer artifacts."),
        ("Policy Knowledge","Inspect RAG passages, source IDs, dates, retrieval mode and corpus fingerprint."),
        ("Learning & Lessons","Review conditional lessons and explicitly accept/reject/freeze a version before later retrieval."),
    ])
    doc.add_paragraph("Shared controls",style="Heading 2")
    doc.add_paragraph("The selected universe is shown above every workspace. A shared provider card selects OpenRouter, ChatGPT/Codex CLI or Claude CLI and displays readiness and model information. Changing the adapter affects new runs only; a saved run remains pinned to the provider and identity with which it started.")
    doc.add_paragraph("Live progress and human review",style="Heading 2")
    doc.add_paragraph("The C2 page keeps the status, market-session progress bar and current agent/tool activity visible. Detailed timestamps, research summaries, recent decisions and model usage are grouped inside the collapsed Run details panel. The top-right Alerts bell polls for C2 portfolios paused at an eligible human evidence override. Opening an alert loads the exact saved run; the bell is read-only and creates no LLM call.")
    doc.add_paragraph("The interface continues to state that execution is simulation-only. It has no live broker connection. Reviewer authorization is read from the private environment and is never entered or displayed in the browser.")
    doc.add_paragraph("4. Executable LangGraph orchestration",style="Heading 1")
    doc.add_picture(str(lang_png),width=Inches(7.0)); doc.paragraphs[-1].alignment=WD_ALIGN_PARAGRAPH.CENTER
    doc.add_paragraph("Figure 2. Executable graph families. C0 is not shown as an agent graph because it is deterministic code.")
    doc.add_paragraph("C1 graph",style="Heading 2")
    doc.add_paragraph("One agent receives a locked historical case and may call the same research tools available to C2. It produces one typed judgement which must pass the same deterministic evidence and route checks. This is the fair capstone single-agent baseline, not a portfolio engine.")
    doc.add_paragraph("C2 research graph",style="Heading 2")
    doc.add_paragraph("The supervisor locks the task, budget and typed hand-offs. The market specialist assesses the technical snapshot and dated company evidence. The strategy specialist reads the permitted route and policy RAG. Graph-level validation may request one bounded correction. The independent critic checks claims and citations. Code performs the final guard.")
    doc.add_paragraph("C2 portfolio outer graph",style="Heading 2")
    doc.add_paragraph("The checkpointed outer graph restores a saved thread, processes each historical session, calls the C2 research subgraph only for bounded candidates, and persists progress. An evidence-blocked case with a valid technical signal and no concrete adverse evidence may route to LangGraph interrupt(). The human decision resumes the exact thread with Command(resume=...). The original C2 block remains immutable.")
    doc.add_paragraph("5. RAG and evidence",style="Heading 1")
    doc.add_paragraph("The Knowledge MCP server exposes hybrid policy retrieval implemented in aegistrade/knowledge.py: BM25 lexical search and MiniLM vector retrieval are fused and reranked. Stable passage IDs, authority, source dates and corpus hashes are retained. Dated company packs come from bounded official filings and issuer releases; a web fallback may be used only when configured and constrained to information available by the case date. NSEPython supplies OHLCV, not company filings.")
    doc.add_paragraph("6. Historical execution",style="Heading 1")
    doc.add_paragraph("At each session the engine processes queued exits and entries at an eligible open, applies gap-aware stops/targets, marks holdings, updates trailing stops from completed closes, reviews due holdings, ranks new candidates, invokes C2 research where required and checkpoints. Whole-share quantity, NSE delivery costs, slippage, cash, exposure and P&L are deterministic. Open holdings are marked at the final close rather than forced to sell.")
    doc.add_paragraph("7. Human evidence override and learning",style="Heading 1")
    doc.add_paragraph("HUMAN_EVIDENCE_OVERRIDE is restricted to eligible evidence uncertainty. It is not a general approval step and cannot override provider, schema, policy, route, concrete adverse-event or risk-control failures. KEEP_BLOCKED or APPROVE_OVERRIDE is written as a separate ledger event. If an overridden BUY opens a position, its linked exit is tracked; protective exits remain automatic. Closed outcomes may become draft lessons, but memory requires explicit human acceptance and freezing.")
    doc.add_paragraph("8. Evaluation",style="Heading 1")
    doc.add_paragraph("The primary capstone comparison is same-case C1 versus C2 with the same tools, model family and case-level budget. Report route validity, citation grounding, evidence coverage, hard failures, calls, latency and retrieval Recall@5. Financial outcomes are secondary and must be reported separately from research quality. Current automated regression status: 380 tests passed.")
    doc.add_paragraph("9. Source-file map",style="Heading 1")
    add_table(doc,["File","Responsibility"],[
        ("app/ui.py","Current Streamlit navigation, forms, live progress, notification bell and result views."),
        ("app/main.py","FastAPI routes, typed control boundary, authorization, consent and saved-run APIs."),
        ("aegistrade/agentic.py","Executable C1 and C2 LangGraph research topologies, typed hand-offs and validation."),
        ("aegistrade/c2_portfolio.py","Checkpointed outer C2 portfolio LangGraph, interrupt/resume and orchestration state."),
        ("aegistrade/portfolio.py","Deterministic historical session engine, holdings, fills, costs, exits and P&L."),
        ("aegistrade/knowledge.py","Hybrid policy RAG, cutoff filtering, stable passage IDs and reranking."),
        ("aegistrade/mcp_runtime.py","Least-privilege MCP server/tool registration and invocation boundary."),
        ("aegistrade/inference.py","OpenRouter, ChatGPT/Codex CLI and Claude CLI adapters and failure classification."),
        ("aegistrade/evaluation.py","Experiment metrics, evidence bundles and capstone evaluation support."),
        ("data/langgraph/checkpoints.sqlite","Durable LangGraph checkpoints; run ledgers remain separate immutable artifacts."),
    ])
    doc.add_paragraph("10. Important limitations",style="Heading 1")
    for x in [
        "The simulation does not establish future profitability or investment advice.",
        "Current/curated universe membership applied backward creates survivorship and selection bias.",
        "Raw NSE prices may not resolve every split, bonus or demerger.",
        "Historical company archives and PDF extraction can be incomplete.",
        "A missing adverse item is not proof that no adverse event existed.",
        "LLM output is untrusted until typed, cited and code-validated.",
    ]: doc.add_paragraph(x,style="List Bullet")
    doc.save(path)


def index_doc(path: Path):
    text = """# Important_Docs — current index

Updated: 21 November 2026  
Source of truth: the application currently served on port 8501, API v0.35.0.

## Read first

1. `AegisTrade_Current_Detailed_Design.docx` — canonical current design and code guide.
2. `AegisTrade_Complete_Design_Current.png` — complete numbered architecture.
3. `AegisTrade_LangGraph_Flows_Current.png` — C1, C2 research and C2 portfolio executable graph families.
4. `AEGISTRADE_DESIGN_GUIDE.html` — browser-based learning guide, refreshed with a current-design notice.

The adjacent `.mmd` files are Mermaid source versions of the two diagrams.

## Retained historical or evidentiary material

- `AegisTrade_AI_Initial_Proposal.pptx` — original proposal; useful for showing design evolution, but not the final implementation specification.
- `C2_YESBANK_ENTRY_FORENSIC_WALKTHROUGH_DC3548410972.docx` — retained run-specific forensic evidence.
- Screenshots not moved to `Ignore` — retained evidence of RAG/MCP concepts, the governed override, or a historical completed C2 run. UI styling may predate the current navigation.

## Ignore folder

`Ignore/` preserves superseded or non-project-specific material. It is excluded from the current demo and viva narrative. Nothing was deleted.

- Generic course/reference slides are not proof of this implementation.
- Version 0.33 and pre-current orchestration diagrams are superseded by the two `Current` diagrams.
- The old C0/C2 portfolio comparison screenshot is not part of the current Strategy Backtests UI.
- The older duplicate detailed-design document is superseded by the canonical current document.

## Terminology

- C0: deterministic zero-LLM reference.
- C1: same-tools, same-budget single-agent baseline in AI Agent Experiments.
- C2: supervisor-led market, strategy and critic specialists; also used by the checkpointed C2 portfolio.
- HUMAN_EVIDENCE_OVERRIDE: a separate human ledger event for eligible evidence uncertainty; it does not rewrite the original C2 block.
"""
    path.write_text(text, encoding="utf-8")


def mermaid_files(out: Path):
    (out/"AegisTrade_LangGraph_Flows_Current.mmd").write_text("""flowchart TB
  subgraph C1[\"C1 same-budget single agent\"]
    C1S([START]) --> C1A[Single tool-using agent] --> C1G[Typed deterministic guard] --> C1E([END])
    C1A <--> C1T[(MCP read tools)]
  end
  subgraph C2[\"C2 supervisor and specialists\"]
    C2S([START]) --> P[Supervisor plan] --> M[Market specialist] --> ST[Strategy specialist]
    ST --> V{Graph validation}
    V -->|invalid; bounded| ST
    V -->|valid| CR[Independent critic] --> G[Final deterministic guard] --> C2E([END])
  end
  subgraph PF[\"C2 checkpointed portfolio\"]
    PS([START / restore]) --> X[Execute historical session] --> R[Invoke C2 research subgraph] --> Q{Conditional route}
    Q -->|eligible evidence block| H[[interrupt HUMAN_EVIDENCE_OVERRIDE]] --> RS[Command resume] --> X
    Q -->|continue / safe pause / complete| PE([Persist checkpoint / END])
  end
""",encoding="utf-8")
    (out/"AegisTrade_Complete_Design_Current.mmd").write_text("""flowchart TB
  UI[1 Streamlit UI: six workspaces + bell] --> API[2 FastAPI typed control boundary]
  API --> DATA[3 Frozen data, indicators, routes, dated company packs]
  DATA --> LG[4 LangGraph C1, C2 and checkpointed portfolio]
  LG --> MCP[5 Six least-privilege MCP servers + three inference adapters]
  MCP --> GUARD[6 Schema, cutoff, citation, route, critic and failure gates]
  GUARD --> EXEC[7 Historical execution + HUMAN_EVIDENCE_OVERRIDE]
  EXEC --> STATE[8 Checkpoints, ledgers, traces, P&L and governed lessons]
  STATE --> EVAL[9 C1/C2, Recall@5, grounding, reliability, security and CI evaluation]
""",encoding="utf-8")


def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--output",type=Path,required=True)
    args=ap.parse_args(); out=args.output; out.mkdir(parents=True,exist_ok=True)
    lg=out/"AegisTrade_LangGraph_Flows_Current.png"
    cd=out/"AegisTrade_Complete_Design_Current.png"
    langgraph_diagram(lg); complete_design_diagram(cd); mermaid_files(out)
    design_doc(out/"AegisTrade_Current_Detailed_Design.docx",lg,cd)
    index_doc(out/"README_CURRENT.md")
    print(out)


if __name__ == "__main__":
    main()
