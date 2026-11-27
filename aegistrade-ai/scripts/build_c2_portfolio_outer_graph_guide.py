"""Build the project-specific C2 portfolio outer-graph learning guide."""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt, RGBColor

from build_langgraph_react_guide import (
    NAVY, BLUE, INK, MUTED, PALE, GREEN, ORANGE, RED, PURPLE, WHITE,
    arrow, box, bullets, defaults, font, table,
)


def outer_graph_diagram(path: Path) -> None:
    im = Image.new("RGB", (2400, 1680), "#F6F9FC")
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 2400, 145), fill=NAVY)
    d.text((55, 28), "C2 Portfolio — Outer LangGraph", font=font(46, True), fill=WHITE)
    d.text((57, 92), "Long-running portfolio lifecycle around separately checkpointed C2 research cases", font=font(25), fill="#DDEAF6")

    box(d, (790, 185, 1610, 310), "START", ["thread_id = portfolio:<run_id>"], GREEN)
    box(d, (560, 385, 1480, 610), "execute_sessions", [
        "Restore saved financial state and exact OPEN/CLOSE phase",
        "Process fills, stops, holdings, screening and bounded candidates",
        "Invoke one inner C2 research graph only when research is needed",
    ], ORANGE)
    box(d, (590, 735, 1450, 875), "Conditional route", ["PAUSED_HUMAN_OVERRIDE with a pending request?"], RED)
    box(d, (120, 985, 880, 1155), "human_gate", [
        "LangGraph interrupt(HUMAN_EVIDENCE_OVERRIDE)",
        "Persist exact thread and wait for the reviewer",
    ], PURPLE)
    box(d, (120, 1285, 880, 1460), "apply_human_resume", [
        "Record KEEP_BLOCKED or APPROVE as a separate event",
        "Clear pending request; do not rewrite the C2 block",
    ], PURPLE)
    box(d, (1520, 985, 2280, 1155), "done", [
        "Finish or expose a non-human pause/status",
        "COMPLETED • BUDGET • PROVIDER • USER • INTERRUPTED",
    ], GREEN)
    box(d, (1640, 300, 2320, 765), "Inner C2 research", [
        "One symbol + one date + one purpose",
        "Supervisor plan",
        "Market specialist",
        "Strategy specialist",
        "Typed validation / one replan",
        "Independent critic",
        "Final deterministic guard",
        "Own thread: portfolio:<run_id>:<research_id>",
    ], PALE)

    arrow(d, (1200, 310), (1200, 385))
    arrow(d, (1020, 610), (1020, 735))
    arrow(d, (590, 805), (500, 975), "yes", color="#6F4AA2")
    arrow(d, (1450, 805), (1900, 975), "no")
    arrow(d, (500, 1155), (500, 1285), "Command(resume=...)", color="#6F4AA2")
    d.line((500, 1460, 500, 1550, 585, 1550, 585, 510, 660, 510), fill="#6F4AA2", width=5)
    arrow(d, (585, 510), (660, 510), "continue", color="#6F4AA2")
    arrow(d, (1480, 455), (1630, 455), "bounded candidate")
    arrow(d, (1640, 640), (1485, 570), "typed result")
    arrow(d, (1900, 1155), (1900, 1515))
    d.text((1740, 1540), "END", font=font(34, True), fill=NAVY)
    d.text((75, 1605), "LangGraph checkpoint = orchestration position. Versioned JSON state = cash, positions, orders, ledgers and equity calculations.", font=font(26, True), fill=NAVY)
    im.save(path)


def lifecycle_diagram(path: Path) -> None:
    im = Image.new("RGB", (2400, 1420), "#F6F9FC")
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 2400, 145), fill=NAVY)
    d.text((55, 28), "Human Evidence Override — Immutable Decision Lifecycle", font=font(43, True), fill=WHITE)
    d.text((57, 92), "The reviewer resolves evidence uncertainty; hard safety and policy failures remain non-overridable", font=font(24), fill="#DDEAF6")
    nodes = [
        ((70, 240, 470, 405), "1  Technical signal", ["Valid routed candidate"], GREEN),
        ((550, 240, 950, 405), "2  C2 research", ["Evidence-limited BLOCKED"], ORANGE),
        ((1030, 240, 1430, 405), "3  Eligibility gate", ["No concrete adverse finding", "No hard policy/provider failure"], RED),
        ((1510, 240, 1910, 405), "4  interrupt()", ["Exact payload checkpointed"], PURPLE),
        ((1990, 240, 2330, 405), "5  Human", ["APPROVE or", "KEEP_BLOCKED"], PURPLE),
    ]
    for xy, title, lines, fill in nodes:
        box(d, xy, title, lines, fill)
    for x1, x2 in [(470, 550), (950, 1030), (1430, 1510), (1910, 1990)]:
        arrow(d, (x1, 320), (x2, 320))

    box(d, (160, 590, 1040, 825), "Original C2 research ledger", [
        "action = BLOCKED",
        "reason and citations retained exactly",
        "never rewritten as ENTER or EXIT",
    ], PALE)
    box(d, (1360, 590, 2240, 825), "Human override ledger", [
        "marker = HUMAN_EVIDENCE_OVERRIDE",
        "reviewer, decision, rationale and override ID",
        "linked to any later simulated position and exit",
    ], PURPLE)
    arrow(d, (1200, 405), (600, 580), "immutable AI record")
    arrow(d, (2160, 405), (1800, 580), "separate human record", color="#6F4AA2")

    box(d, (420, 1010, 1980, 1190), "Outcome after the complete simulated lifecycle", [
        "Open position → INCONCLUSIVE_OPEN    Positive realized P&L → SUPPORTED",
        "Non-positive realized P&L → NOT_SUPPORTED    No execution → counterfactual review required",
    ], GREEN)
    arrow(d, (1800, 825), (1500, 1000), "position / exit events", color="#6F4AA2")
    d.text((175, 1300), "Outcome labels make the override eligible for later human lesson review. They do not automatically enter agent memory.", font=font(28, True), fill=NAVY)
    im.save(path)


def build(out: Path, outer: Path, lifecycle: Path) -> None:
    doc = Document()
    defaults(doc)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("AEGISTRADE AI\nC2 PORTFOLIO OUTER LANGGRAPH GUIDE")
    r.bold = True
    r.font.size = Pt(25)
    r.font.color.rgb = RGBColor.from_string(NAVY[1:])
    p = doc.add_paragraph("Easy-learning guide · 24 November 2026 · Based on the implemented portfolio-v11 outer graph")
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER

    doc.add_heading("1. The idea in one minute", 1)
    doc.add_paragraph(
        "The C2 research graph decides one research case: one stock, one historical date and one purpose. "
        "The C2 portfolio outer graph manages the much longer lifecycle around those individual decisions: many sessions, candidates, positions, research calls, pauses and resumes. "
        "It is called outer because separately checkpointed C2 research graphs are invoked from inside its session-processing node."
    )
    table(doc, ["Graph", "Scope", "Question answered"], [
        ("C1 research graph", "One stock/date/purpose", "What does one general tool-using agent conclude?"),
        ("C2 research graph", "One stock/date/purpose", "What does the supervisor/specialist/critic team conclude?"),
        ("C2 portfolio outer graph", "Complete date range and portfolio", "When should the simulation process, research, pause, resume or finish?"),
    ])

    doc.add_heading("2. Implemented outer-graph topology", 1)
    doc.add_picture(str(outer), width=Inches(7.15))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    doc.add_paragraph("Figure 1. The implemented outer graph and the separately checkpointed inner C2 research invocation.")
    table(doc, ["Node", "Responsibility"], [
        ("execute_sessions", "Restore the versioned portfolio, process the exact session/phase, run deterministic finance operations and call C2 only for bounded candidates."),
        ("conditional route", "Send a pending eligible HUMAN_EVIDENCE_OVERRIDE to human_gate; otherwise route to done."),
        ("human_gate", "Call LangGraph interrupt() with the exact review payload and persist the waiting thread."),
        ("apply_human_resume", "Record the reviewer decision separately, clear the pending request and return to execute_sessions."),
        ("done", "End the graph or expose the current completed/non-human paused status."),
    ])
    doc.add_paragraph(
        "Implementation nuance: the day-by-day financial loop is inside execute_sessions. Each trading day is not a separate LangGraph node. "
        "Likewise, the C2 research graph is compiled and invoked by the financial engine rather than being registered as a visible child node in the outer StateGraph. "
        "It is still a subgraph in the architectural sense because it is a separate typed, checkpointed LangGraph with its own thread."
    )

    doc.add_heading("3. What execute_sessions does", 1)
    bullets(doc, [
        "Restore the saved run and exact OPEN or CLOSE phase.",
        "Verify that data fingerprint, prompt version, policy-corpus hash and inference adapter still match the frozen run.",
        "Apply queued next-open BUY/SELL fills, fees, slippage and cash checks.",
        "Apply deterministic stop, trailing-stop and exit-signal rules.",
        "Schedule dated holding reviews and issuer-news-triggered reviews.",
        "Rank technically eligible entry candidates subject to slots, cash, risk and daily-loss controls.",
        "Prepare or reuse point-in-time company evidence.",
        "Reserve inference allowance before invoking C2 and reconcile actual calls afterward.",
        "Persist decisions, orders, positions, curves, selection audit, research files and progress checkpoints.",
    ])
    doc.add_heading("3.1 Why C2 is called only for bounded candidates", 2)
    doc.add_paragraph(
        "The outer engine does not research every stock on every day. Deterministic screening first removes ineligible cases. "
        "It then selects a small ranked pool based on available positions and configured screening capacity. This keeps cost bounded and prevents an evidence-blocked first candidate from hiding the next technically eligible candidate."
    )

    doc.add_heading("4. How the inner C2 research graph fits", 1)
    doc.add_paragraph("For each selected case, the outer engine locks a CaseEvidence snapshot and calls run_agentic_case(config='C2', max_calls=8). The inner graph runs:")
    doc.add_paragraph("Supervisor plan → Market specialist → Strategy specialist → typed validation/one replan → Independent critic → final deterministic guard", style="Intense Quote")
    table(doc, ["Identity", "Example"], [
        ("Outer thread", "portfolio:<run_id>"),
        ("Inner research thread", "portfolio:<run_id>:<research_id>"),
        ("Outer checkpoint namespace", "portfolio"),
        ("Inner checkpoint namespace", "c2"),
    ])
    doc.add_paragraph(
        "The research graph returns a typed result, trace, citations, model/tool usage and failure classification. "
        "It does not calculate cash, quantity, fees, stops or fills; those remain deterministic portfolio-engine responsibilities."
    )

    doc.add_heading("5. Two persistence layers", 1)
    table(doc, ["Store", "What it remembers", "Why separate"], [
        ("LangGraph SQLite checkpoint", "Graph node position, interrupt state and resume continuity", "Orchestration can pause and resume the exact thread."),
        ("Versioned portfolio JSON", "Cash, positions, queued orders, session index/phase, ledgers, equity curve, allowance and processed keys", "Financial arithmetic remains explicit, versioned and backwards-readable."),
        ("Per-case research JSON", "C2 hand-offs, tool trace, citations, usage and errors", "A completed research case can be audited or reused without paying for it again."),
    ])
    doc.add_paragraph(
        "On an unexpected engine failure, the implementation reloads the last saved JSON state, rolling back uncheckpointed financial mutations. "
        "Processed decision keys and OPEN/CLOSE phase markers help prevent duplicate work when resuming."
    )

    doc.add_heading("6. Human interrupt and exact-thread resume", 1)
    doc.add_picture(str(lifecycle), width=Inches(7.15))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    doc.add_paragraph("Figure 2. Human evidence override lifecycle and separation of AI and human records.")
    doc.add_heading("6.1 Which cases may interrupt", 2)
    doc.add_paragraph("A pause is possible only when a technically valid BUY or holding-review SELL is blocked for evidence uncertainty and there is no concrete adverse finding or hard failure.")
    table(doc, ["May be eligible", "Not eligible"], [
        ("Insufficient/limited company evidence", "Confirmed material adverse event"),
        ("REVIEW_REQUIRED evidence assessment", "Invalid or conflicting strategy route"),
        ("Valid technical candidate remains", "Schema, policy-citation or provider failure"),
        ("No concrete adverse evidence", "Cash, position, risk or other hard-control failure"),
    ])
    doc.add_paragraph("The reviewer resolves uncertainty. The reviewer cannot disable deterministic risk, fabricate evidence or turn a non-signal into a valid signal.")

    doc.add_heading("6.2 What interrupt() saves", 2)
    bullets(doc, [
        "Run and override identifiers, stock, signal date and ENTRY/HOLDING_REVIEW purpose.",
        "Proposed BUY or SELL, technical strategy and signal-close price.",
        "For a holding: entry price, quantity, gross P&L and return at the review signal.",
        "C2 blocking reason and company assessment.",
        "The exact graph position before any human decision is applied.",
    ])
    doc.add_heading("6.3 Resume", 2)
    doc.add_paragraph(
        "The application resumes the waiting graph with Command(resume=review). LangGraph continues at apply_human_resume rather than restarting the run. "
        "The implementation records APPROVE or KEEP_BLOCKED, reviewer and rationale, clears the pending request and loops back to execute_sessions. Completed C2 research is not repeated."
    )

    doc.add_heading("7. Why the original C2 block is immutable", 1)
    doc.add_paragraph(
        "Human approval does not edit C2's historical conclusion. The research ledger continues to say BLOCKED with its reason and citations. "
        "A separate HUMAN_EVIDENCE_OVERRIDE event records the human choice. If a position opens or closes, those events carry the override ID. "
        "This preserves who decided what and permits a fair later comparison between the AI recommendation, the human intervention and the simulated outcome."
    )
    table(doc, ["Lifecycle state", "Evaluation label", "Lesson status"], [
        ("Approved position still open", "INCONCLUSIVE_OPEN", "Wait for exit"),
        ("Closed with positive realized P&L", "SUPPORTED", "Eligible for human lesson review"),
        ("Closed with non-positive realized P&L", "NOT_SUPPORTED", "Eligible for human lesson review"),
        ("Human kept it blocked", "INCONCLUSIVE_NOT_EXECUTED", "Needs counterfactual review"),
    ])
    doc.add_paragraph("These are evaluation labels, not automatic memory. A lesson still needs explicit human review, acceptance and freezing.")

    doc.add_heading("8. Worked example", 1)
    table(doc, ["Step", "Example event"], [
        ("1", "On 20 November the session engine identifies a valid TREND entry candidate."),
        ("2", "The outer engine creates a locked ENTRY snapshot and invokes the inner C2 research graph."),
        ("3", "C2 returns BLOCKED because dated company evidence is limited, with no concrete adverse event."),
        ("4", "Eligibility code creates HUMAN_EVIDENCE_OVERRIDE and execute_sessions returns PAUSED_HUMAN_OVERRIDE."),
        ("5", "human_gate calls interrupt(); the run appears in the pending-review inbox."),
        ("6", "The reviewer selects APPROVE or KEEP_BLOCKED and supplies identity and rationale."),
        ("7", "Command(resume=...) continues the exact thread through apply_human_resume."),
        ("8", "If approved, the proposed order is queued and still faces next-open cash, gap and risk checks."),
        ("9", "The next session continues from the saved phase; the original C2 block and human decision remain separate."),
        ("10", "A later exit closes the lifecycle, producing an evaluation outcome that may be reviewed as a lesson."),
    ])

    doc.add_heading("9. Why use an outer graph", 1)
    table(doc, ["Benefit", "Meaning in AegisTrade"], [
        ("Long-running orchestration", "A multi-month simulation can coordinate many sessions and bounded research calls."),
        ("Durable pause/resume", "Human, budget, provider and user pauses do not require rebuilding the portfolio from day one."),
        ("Idempotency", "Saved phases and processed keys reduce duplicate fills or decisions after resume."),
        ("Human control", "interrupt() is a real execution boundary, not a form shown after continuation."),
        ("Auditability", "AI research, human judgement and financial execution remain separate linked records."),
    ])

    doc.add_heading("10. Responsibility boundaries", 1)
    table(doc, ["Component", "Owns", "Does not own"], [
        ("Outer LangGraph", "Continue, interrupt, resume and finish routing", "Stock analysis or money arithmetic"),
        ("Portfolio engine", "Sessions, cash, positions, fees, stops, fills and ledgers", "Free-form research judgement"),
        ("Inner C2 graph", "Grounded market/strategy/critic research for one case", "Order quantity or simulated submission"),
        ("Human reviewer", "Eligible evidence-uncertainty decision and rationale", "Bypassing hard risk or policy controls"),
    ])

    doc.add_heading("11. Viva-ready answer", 1)
    doc.add_paragraph(
        "The C2 research graph handles one stock-date decision. The C2 portfolio outer graph manages the long historical lifecycle around those decisions. "
        "It restores the saved run, processes sessions, invokes C2 only for bounded candidates, persists progress and uses a native LangGraph interrupt for eligible evidence blocks. "
        "The reviewer resumes the exact checkpoint with Command(resume=...), while the original C2 block remains immutable and the human choice is recorded in a separate linked ledger."
    )

    doc.add_heading("12. Source files", 1)
    table(doc, ["File", "Responsibility"], [
        ("aegistrade/c2_portfolio.py", "Outer StateGraph, financial engine integration, interrupt/resume, ledgers and outcome labels."),
        ("aegistrade/agentic.py", "Inner C2 research LangGraph and bounded specialist ReAct loops."),
        ("aegistrade/langgraph_runtime.py", "SQLite checkpointer path and thread/namespace configuration."),
        ("app/api.py", "Portfolio create/resume/status endpoints and notification inbox."),
        ("app/ui.py", "Run progress, pending-human notification and review controls."),
    ])
    doc.save(out)


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    assets = root / "docs" / "c2_portfolio_outer_graph_guide"
    assets.mkdir(parents=True, exist_ok=True)
    outer = assets / "C2_PORTFOLIO_OUTER_GRAPH.png"
    lifecycle = assets / "HUMAN_OVERRIDE_LIFECYCLE.png"
    outer_graph_diagram(outer)
    lifecycle_diagram(lifecycle)
    out = root / "docs" / "AegisTrade_C2_Portfolio_Outer_Graph_Guide.docx"
    build(out, outer, lifecycle)
    print(out)


if __name__ == "__main__":
    main()
