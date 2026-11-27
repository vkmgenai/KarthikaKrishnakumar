"""Create two AegisTrade project-status slides inspired by the supplied examples."""
from __future__ import annotations

from pathlib import Path
from textwrap import wrap

from PIL import Image, ImageDraw, ImageFont
from pptx import Presentation
from pptx.util import Inches

W, H = 2560, 1440
NAVY = "#172338"
BLUE = "#0F86C9"
PURPLE = "#5142E6"
TEAL = "#0C978F"
RED = "#E32735"
ORANGE = "#D97706"
PALE_BLUE = "#EDF8FD"
PALE_PURPLE = "#F1EFFF"
PALE_TEAL = "#ECFBF8"
PALE_RED = "#FFF0F1"
PALE_ORANGE = "#FFF6E8"
INK = "#172338"
MUTED = "#50647A"
LINE = "#D9E2EC"
WHITE = "#FFFFFF"


def font(size: int, bold: bool = False):
    path = "/System/Library/Fonts/Supplemental/Arial Bold.ttf" if bold else "/System/Library/Fonts/Supplemental/Arial.ttf"
    return ImageFont.truetype(path, size)


def rounded(d, xy, fill, outline=LINE, width=3, radius=22):
    d.rounded_rectangle(xy, radius=radius, fill=fill, outline=outline, width=width)


def text(d, xy, value, size, color=INK, bold=False, anchor=None):
    d.text(xy, value, font=font(size, bold), fill=color, anchor=anchor)


def multiline(d, x, y, value, size, color=MUTED, bold=False, max_chars=42, leading=1.28, anchor=None):
    lines = []
    for paragraph in value.split("\n"):
        lines.extend(wrap(paragraph, width=max_chars, break_long_words=False) or [""])
    step = int(size * leading)
    for line in lines:
        text(d, (x, y), line, size, color, bold, anchor)
        y += step
    return y


def arrow(d, a, b, color=BLUE, width=6):
    import math
    d.line((a, b), fill=color, width=width)
    angle = math.atan2(b[1] - a[1], b[0] - a[0])
    s = 17
    d.polygon([
        b,
        (b[0] - s * math.cos(angle - .55), b[1] - s * math.sin(angle - .55)),
        (b[0] - s * math.cos(angle + .55), b[1] - s * math.sin(angle + .55)),
    ], fill=color)


def header(d, title, subtitle):
    text(d, (105, 70), title, 57, INK, True)
    text(d, (108, 145), subtitle, 24, MUTED)


def lane_label(d, y1, y2, color, title, subtitle):
    rounded(d, (80, y1, 280, y2), color, color, radius=20)
    text(d, (180, y1 + 55), title, 27, WHITE, True, "mm")
    multiline(d, 180, y1 + 105, subtitle, 19, "#EAF4FF", max_chars=17, anchor="ma")


def node(d, xy, color, step, title, lines, pale=WHITE):
    x1, y1, x2, y2 = xy
    rounded(d, xy, pale, color, 4, 18)
    d.rounded_rectangle((x1, y1, x2, y1 + 42), radius=16, fill=color)
    d.rectangle((x1, y1 + 20, x2, y1 + 42), fill=color)
    text(d, (x1 + 15, y1 + 10), f"{step}. {title}", 19, WHITE, True)
    yy = y1 + 58
    for value, emphasis in lines:
        yy = multiline(d, x1 + 18, yy, value, 17 if not emphasis else 18, INK if emphasis else MUTED,
                       bold=emphasis, max_chars=max(22, int((x2 - x1) / 11))) + 3


def slide_one(path: Path):
    im = Image.new("RGB", (W, H), WHITE)
    d = ImageDraw.Draw(im)
    header(d, "Work Done Till Now: AegisTrade AI", "Historical research, multi-agent validation, portfolio orchestration and human governance")
    rounded(d, (55, 210, 2505, 1260), "#FBFCFE", LINE, 3, 24)

    # Stage headers
    text(d, (500, 232), "ACT 1 · DATA & TECHNICAL SCREENING", 19, BLUE, True)
    text(d, (1130, 232), "ACT 2 · GROUNDED C2 RESEARCH", 19, ORANGE, True)
    text(d, (1850, 232), "ACT 3 · PORTFOLIO & HUMAN CONTROL", 19, PURPLE, True)
    d.line((1010, 220, 1010, 1245), fill="#C6D2DF", width=3)
    d.line((1770, 220, 1770, 1245), fill="#C6D2DF", width=3)

    # Lanes
    lane_label(d, 275, 510, BLUE, "USER", "Streamlit research workspace")
    lane_label(d, 530, 850, NAVY, "LANGGRAPH", "Supervisor, specialists and typed gates")
    lane_label(d, 870, 1065, PURPLE, "REVIEWER", "Human evidence override")
    lane_label(d, 1085, 1235, TEAL, "EVIDENCE", "MCP, RAG, ledger and telemetry")

    # User lane
    node(d, (325, 295, 705, 480), BLUE, "1", "CONFIGURE RUN", [
        ("Universe · capital · date range", True),
        ("Select provider and authorize bounded inference", False),
    ], PALE_BLUE)
    node(d, (735, 295, 970, 480), BLUE, "2", "VIEW PROGRESS", [
        ("Live sessions, status and calls", True),
        ("Open saved run or resume", False),
    ], PALE_BLUE)
    node(d, (1830, 295, 2185, 480), BLUE, "10", "REVIEW REQUEST", [
        ("Bell notification", True),
        ("Price, entry, P&L, evidence block", False),
    ], PALE_BLUE)
    node(d, (2210, 295, 2465, 480), BLUE, "12", "RESULTS", [
        ("Equity, ledger, research trace", True),
        ("Simulation only", False),
    ], PALE_BLUE)

    # Graph lane nodes
    node(d, (325, 555, 660, 805), PURPLE, "3", "MARKET SCREEN", [
        ("NSE OHLCV → indicators", True),
        ("EMA · RSI · ADX · ATR · breakout", False),
        ("Rank bounded candidates", False),
    ], PALE_PURPLE)
    node(d, (700, 555, 985, 805), PURPLE, "4", "OUTER GRAPH", [
        ("Restore OPEN/CLOSE phase", True),
        ("Process sessions and checkpoint", False),
    ], PALE_PURPLE)
    node(d, (1045, 555, 1310, 805), ORANGE, "5", "MARKET AGENT", [
        ("Snapshot + dated company pack", True),
        ("Optional bounded web fallback", False),
    ], PALE_ORANGE)
    node(d, (1340, 555, 1585, 805), ORANGE, "6", "STRATEGY", [
        ("Policy RAG + approved route", True),
        ("Typed judgement", False),
    ], PALE_ORANGE)
    node(d, (1615, 555, 1745, 805), RED, "7", "GATE", [
        ("Validate", True),
        ("1 replan", False),
    ], PALE_RED)
    node(d, (1800, 555, 2075, 805), ORANGE, "8", "CRITIC", [
        ("Independent citation check", True),
        ("Accept or reject", False),
    ], PALE_ORANGE)
    node(d, (2110, 555, 2465, 805), PURPLE, "9", "PORTFOLIO ENGINE", [
        ("Risk · fills · stops · fees", True),
        ("Queue simulated action or pause", False),
    ], PALE_PURPLE)

    # Reviewer lane
    node(d, (1815, 895, 2145, 1035), PURPLE, "11", "HUMAN INTERRUPT", [
        ("APPROVE or KEEP_BLOCKED", True),
        ("Command(resume=...)", False),
    ], PALE_PURPLE)
    node(d, (2180, 895, 2465, 1035), PURPLE, "13", "OUTCOME REVIEW", [
        ("SUPPORTED / NOT_SUPPORTED", True),
        ("Eligible for lesson review", False),
    ], PALE_PURPLE)

    # Evidence lane
    node(d, (335, 1100, 740, 1215), TEAL, "A", "MARKET + COMPANY", [
        ("NSE data · dated packs · hashes", True),
    ], PALE_TEAL)
    node(d, (780, 1100, 1160, 1215), TEAL, "B", "MCP + POLICY RAG", [
        ("Read-only tools · Recall@5", True),
    ], PALE_TEAL)
    node(d, (1200, 1100, 1650, 1215), TEAL, "C", "CHECKPOINTS + AUDIT", [
        ("SQLite graph state · JSON ledger", True),
    ], PALE_TEAL)
    node(d, (1690, 1100, 2080, 1215), TEAL, "D", "OBSERVABILITY", [
        ("Usage · latency · failures", True),
    ], PALE_TEAL)
    node(d, (2120, 1100, 2465, 1215), TEAL, "E", "MEMORY", [
        ("Human-reviewed frozen lessons", True),
    ], PALE_TEAL)

    # Arrows
    for a, b, c in [
        ((705, 390), (735, 390), BLUE), ((580, 480), (500, 545), BLUE),
        ((660, 680), (700, 680), PURPLE), ((985, 680), (1045, 680), PURPLE),
        ((1310, 680), (1340, 680), ORANGE), ((1585, 680), (1615, 680), ORANGE),
        ((1745, 680), (1800, 680), RED), ((2075, 680), (2110, 680), ORANGE),
        ((2285, 805), (2000, 885), PURPLE), ((2145, 965), (2180, 965), PURPLE),
        ((2000, 885), (2000, 815), PURPLE), ((2185, 390), (2210, 390), BLUE),
    ]:
        arrow(d, a, b, c, 5)
    # Evidence links
    d.line((540, 1100, 540, 815), fill=TEAL, width=4)
    d.line((970, 1100, 970, 815), fill=TEAL, width=4)
    d.line((1425, 1100, 1425, 815), fill=TEAL, width=4)
    d.line((1885, 1100, 1885, 815), fill=TEAL, width=4)
    d.line((2290, 1100, 2290, 1035), fill=TEAL, width=4)

    # Footer cards
    cards = [
        (80, 1290, 800, BLUE, "RESEARCH USER", "Configures bounded historical work and inspects evidence, progress and simulated results."),
        (840, 1290, 1660, PURPLE, "LANGGRAPH + CODE", "Separates agent research from deterministic routing, financial arithmetic and resumable control."),
        (1700, 1290, 2480, TEAL, "HUMAN GOVERNANCE", "Resolves eligible evidence uncertainty; original C2 decisions remain immutable and auditable."),
    ]
    for x1, y1, x2, color, title, desc in cards:
        rounded(d, (x1, y1, x2, 1385), "#F8FAFC", LINE, 2, 16)
        rounded(d, (x1 + 16, y1 + 18, x1 + 215, y1 + 58), color, color, radius=18)
        text(d, (x1 + 115, y1 + 38), title, 17, WHITE, True, "mm")
        multiline(d, x1 + 235, y1 + 20, desc, 17, MUTED, max_chars=56)
    im.save(path)


def card(d, xy, num, kicker, title, body, status, color, badge):
    x1, y1, x2, y2 = xy
    rounded(d, xy, WHITE, LINE, 3, 20)
    d.rectangle((x1, y1 + 20, x1 + 6, y2 - 20), fill=color)
    text(d, (x1 + 32, y1 + 28), f"{num} · {kicker}", 18, color, True)
    badge_fill = {BLUE: PALE_BLUE, PURPLE: PALE_PURPLE, TEAL: PALE_TEAL, RED: PALE_RED, ORANGE: PALE_ORANGE}.get(color, PALE_BLUE)
    rounded(d, (x2 - 190, y1 + 22, x2 - 28, y1 + 56), badge_fill, color, 2, 14)
    text(d, (x2 - 109, y1 + 39), badge, 15, color, True, "mm")
    text(d, (x1 + 32, y1 + 77), title, 25, INK, True)
    multiline(d, x1 + 32, y1 + 120, body, 18, MUTED, max_chars=58, leading=1.36)
    d.line((x1 + 32, y2 - 50, x2 - 28, y2 - 50), fill=LINE, width=2)
    text(d, (x1 + 32, y2 - 38), "Status: " + status, 16, color, True)


def slide_two(path: Path):
    im = Image.new("RGB", (W, H), WHITE)
    d = ImageDraw.Draw(im)
    header(d, "Work To Be Done: Final Evaluation & Submission Evidence", "Convert the implemented platform into defensible, independently reviewed capstone results")

    # Top roadmap
    rounded(d, (70, 220, 2490, 620), "#FBFCFE", LINE, 3, 24)
    rounded(d, (110, 315, 475, 515), NAVY, NAVY, radius=20)
    text(d, (292, 354), "CURRENT BASELINE", 18, "#5BD4FF", True, "mm")
    text(d, (292, 405), "WORKING CORE", 28, WHITE, True, "mm")
    multiline(d, 292, 450, "C1/C2 LangGraphs\nC2 portfolio outer graph\nRAG + MCP + human override", 18, "#D6E4F2", max_chars=27, anchor="ma")

    rounded(d, (570, 275, 970, 395), PALE_PURPLE, PURPLE, 4, 18)
    text(d, (770, 302), "TRACK A · E1 / E3", 17, PURPLE, True, "mm")
    text(d, (770, 345), "Architecture & Memory", 24, INK, True, "mm")
    text(d, (770, 375), "Frozen review → held-out repeats", 16, MUTED, False, "mm")

    rounded(d, (570, 425, 970, 545), PALE_BLUE, BLUE, 4, 18)
    text(d, (770, 452), "TRACK B · E2 SECURITY", 17, BLUE, True, "mm")
    text(d, (770, 495), "Guardrail OFF / ON", 24, INK, True, "mm")
    text(d, (770, 525), "Attacks + clean false blocks", 16, MUTED, False, "mm")

    rounded(d, (1080, 275, 1530, 545), PALE_ORANGE, ORANGE, 4, 18)
    text(d, (1305, 305), "TRACK C · E4 + RETRIEVAL", 17, ORANGE, True, "mm")
    text(d, (1305, 355), "Finance Ablations", 26, INK, True, "mm")
    multiline(d, 1305, 407, "Critic OFF/ON\nSimple vs structured dated evidence\nRecall@5 + judge calibration", 18, MUTED, max_chars=34, anchor="ma")

    rounded(d, (1650, 275, 2050, 545), PALE_TEAL, TEAL, 4, 18)
    text(d, (1850, 305), "TRACK D · OPERATIONS", 17, TEAL, True, "mm")
    text(d, (1850, 355), "Release Evidence", 26, INK, True, "mm")
    multiline(d, 1850, 407, "Clean-machine setup\nHosted failed CI\nFired alert + demo recording", 18, MUTED, max_chars=31, anchor="ma")

    rounded(d, (2160, 315, 2450, 515), TEAL, TEAL, radius=20)
    text(d, (2305, 360), "FINAL PACKAGE", 18, "#B9FFF4", True, "mm")
    text(d, (2305, 410), "REPORT + DECK", 26, WHITE, True, "mm")
    multiline(d, 2305, 455, "Evidence-linked results\nContribution records", 17, "#D8FFF8", max_chars=24, anchor="ma")

    for a, b in [((475, 415), (560, 335)), ((475, 415), (560, 485)), ((970, 335), (1070, 365)), ((970, 485), (1070, 455)), ((1530, 410), (1640, 410)), ((2050, 410), (2150, 410))]:
        arrow(d, a, b, PURPLE if b[0] < 1600 else TEAL, 5)

    # Six tasks
    y1, y2, y3 = 665, 1000, 1335
    card(d, (70, y1, 825, y2), "01", "OFFLINE EVALUATION", "Golden Set & Judge Calibration", "Freeze independently reviewed development/held-out labels. Calibrate a different-family semantic judge against 20+ human labels and report agreement plus Cohen’s kappa.", "Review and freeze required", BLUE, "Evaluation")
    card(d, (905, y1, 1660, y2), "02", "ARCHITECTURE EVALUATION", "E1: C1 versus C2", "Run the same locked held-out cases through C1 single-agent and C2 multi-agent three times. Report grounding, coverage, failures, calls, latency, cost and secondary forward outcomes.", "Final held-out repeats pending", PURPLE, "C1 vs C2")
    card(d, (1740, y1, 2490, y2), "03", "SECURITY EVALUATION", "E2: Guardrail OFF / ON", "Add the dedicated guardrail classifier and run reviewed attacks plus clean controls with the model guard OFF/ON. Keep hard permissions, typed gates and broker isolation enabled.", "Guardrail integration and run pending", RED, "Safety")

    card(d, (70, 1030, 825, y3), "04", "CONTROLLED ABLATIONS", "E3 Memory & E4 Finance", "E3 compares reviewed memory OFF/ON. Complete E4 with critic OFF/ON and simple versus structured dated evidence; retain regressions and negative results.", "E3 and full E4 evidence pending", ORANGE, "Ablation")
    card(d, (905, 1030, 1660, y3), "05", "RELEASE ENGINEERING", "Operations & Deployment Proof", "Capture clean-machine installation, real Grafana/Prometheus traces, one fired alert, restart/resume evidence and a hosted failed-CI record tied to the final commit.", "External proof to capture", TEAL, "Ops")
    card(d, (1740, 1030, 2490, y3), "06", "FINAL REVIEW PACKAGE", "Report, Deck & Demo Video", "Update the 4–6 page evaluation report, README, design diagram, contribution log, 10–12 slide deck and backup demo video with immutable run IDs and limitations.", "Assemble after frozen experiments", PURPLE, "Submission")

    text(d, (1280, 1392), "AegisTrade AI · simulation only · final claims require reviewed, frozen and reproducible evidence", 17, MUTED, True, "mm")
    im.save(path)


def build_ppt(out: Path, images: list[Path]):
    prs = Presentation()
    prs.slide_width = Inches(13.333333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]
    for image in images:
        slide = prs.slides.add_slide(blank)
        slide.shapes.add_picture(str(image), 0, 0, width=prs.slide_width, height=prs.slide_height)
    prs.save(out)


def main():
    root = Path(__file__).resolve().parents[1]
    outdir = root / "docs" / "presentation_assets" / "project_status_2slides"
    outdir.mkdir(parents=True, exist_ok=True)
    s1 = outdir / "SLIDE_1_WORK_DONE.png"
    s2 = outdir / "SLIDE_2_WORK_TO_BE_DONE.png"
    slide_one(s1)
    slide_two(s2)
    ppt = root / "docs" / "AegisTrade_Project_Status_Two_Slides.pptx"
    build_ppt(ppt, [s1, s2])
    print(ppt)


if __name__ == "__main__":
    main()
