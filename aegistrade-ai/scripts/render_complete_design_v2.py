"""Render the presentation-ready landscape AegisTrade architecture diagram."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

W, H = 2400, 1500
NAVY = "#123B67"
BLUE = "#246FB6"
INK = "#14243A"
MUTED = "#4F6277"
BG = "#F5F8FC"
WHITE = "#FFFFFF"
DATA = "#E5F0FA"
AGENT = "#FFF0DC"
SAFE = "#F9DFDD"
STATE = "#DFF1E5"
PURPLE = "#EDE6F7"


def f(size, bold=False):
    try:
        family = "/System/Library/Fonts/Supplemental/Arial Bold.ttf" if bold else "/System/Library/Fonts/Supplemental/Arial.ttf"
        return ImageFont.truetype(family, size)
    except OSError:
        return ImageFont.load_default()


def box(d, xy, n, heading, lines, fill):
    x1,y1,x2,y2=xy
    d.rounded_rectangle(xy, radius=24, fill=fill, outline="#BED0E1", width=3)
    d.ellipse((x1+22,y1+22,x1+78,y1+78), fill=NAVY)
    nb=str(n); bb=d.textbbox((0,0),nb,font=f(32,True))
    d.text((x1+50-(bb[2]-bb[0])/2,y1+50-(bb[3]-bb[1])/2-2),nb,font=f(32,True),fill=WHITE)
    d.text((x1+98,y1+20),heading,font=f(36,True),fill=INK)
    y=y1+78
    for line in lines:
        d.text((x1+30,y),line,font=f(27),fill=MUTED)
        y += 39


def arrow(d, a, b, color=BLUE, width=6):
    import math
    d.line((a,b),fill=color,width=width)
    ang=math.atan2(b[1]-a[1],b[0]-a[0]); s=18
    d.polygon([b,(b[0]-s*math.cos(ang-.52),b[1]-s*math.sin(ang-.52)),
               (b[0]-s*math.cos(ang+.52),b[1]-s*math.sin(ang+.52))],fill=color)


def main(out):
    out=Path(out); out.parent.mkdir(parents=True,exist_ok=True)
    im=Image.new("RGB",(W,H),BG); d=ImageDraw.Draw(im)
    d.rectangle((0,0,W,150),fill=NAVY)
    d.text((72,28),"AegisTrade AI — Complete Current Design",font=f(50,True),fill=WHITE)
    d.text((74,94),"Simulation-only • dated evidence • typed LangGraph orchestration • auditable human governance",font=f(29),fill="#DCE9F6")

    # Top control plane
    box(d,(70,190,2330,340),1,"USER EXPERIENCE",
        ["Port 8501: Research Universe • C2 Backtest • Agent Experiments • Evaluation • Knowledge • Lessons",
         "Reviewer consent, inference adapter selection, live progress and human-review notification bell"],STATE)
    arrow(d,(1200,340),(1200,385))
    box(d,(300,385,2100,515),2,"FASTAPI CONTROL BOUNDARY",
        ["Typed requests • authorization • budget/consent • background jobs • saved-run APIs"],SAFE)

    # Three core columns
    arrow(d,(1200,515),(1200,565))
    box(d,(70,565,745,830),3,"DATA & CODE",
        ["Frozen NSE universe + cached OHLCV","Indicators, routes and ranked shortlist","Dated company evidence packs"],DATA)
    box(d,(862,565,1537,830),4,"LANGGRAPH AGENTS",
        ["C1: one tool-using agent","C2: supervisor + market + strategy + critic","Portfolio: checkpoint + interrupt/resume"],AGENT)
    box(d,(1655,565,2330,830),5,"TOOLS & MODELS",
        ["6 least-privilege MCP servers","Policy/company RAG + records","OpenRouter • ChatGPT/Codex • Claude"],PURPLE)
    # fanout and lateral tool exchange
    d.line((1200,540,1200,555),fill=BLUE,width=6)
    d.line((405,555,1992,555),fill=BLUE,width=6)
    arrow(d,(405,555),(405,565)); arrow(d,(1200,555),(1200,565)); arrow(d,(1992,555),(1992,565))
    arrow(d,(745,695),(850,695),color="#6F4AA2",width=5)
    arrow(d,(1537,695),(1642,695),color="#6F4AA2",width=5)
    arrow(d,(1642,745),(1548,745),color="#6F4AA2",width=5)

    # Guard
    arrow(d,(1200,830),(1200,880))
    box(d,(300,880,2100,1010),6,"DETERMINISTIC EVIDENCE & SAFETY GATE",
        ["Schema • historical cutoff • citation IDs • permitted route • adverse evidence • critic acceptance"],SAFE)

    # Outcome split
    d.line((1200,1010,1200,1060),fill=BLUE,width=6)
    d.line((625,1060,1775,1060),fill=BLUE,width=6)
    arrow(d,(625,1060),(625,1090)); arrow(d,(1775,1060),(1775,1090))
    box(d,(70,1090,1160,1285),7,"SIMULATED EXECUTION & HUMAN GOVERNANCE",
        ["Whole shares, fees, slippage, stops/targets","Later-open fills; no live broker connection","Eligible evidence block → HUMAN_EVIDENCE_OVERRIDE"],STATE)
    box(d,(1240,1090,2330,1285),8,"DURABLE STATE & EVALUATION",
        ["SQLite checkpoints + immutable ledgers + P&L","C1 vs C2, Recall@5, grounding, calls/latency","Security, ablations, CI and reviewed lessons"],DATA)

    # Boundary footer
    d.rounded_rectangle((70,1340,2330,1445),radius=20,fill=WHITE,outline="#CBD8E5",width=2)
    d.text((100,1355),"CONTROL BOUNDARY",font=f(29,True),fill=NAVY)
    d.text((450,1355),"LLMs research and critique. Python owns signals, order size, cash, validation and fills.",font=f(27),fill=INK)
    d.text((450,1398),"No model can access a live broker, bypass code gates, or silently write a lesson.",font=f(26),fill=MUTED)

    im.save(out,quality=95)
    print(out)


if __name__ == "__main__":
    import sys
    main(sys.argv[1] if len(sys.argv)>1 else "AegisTrade_Complete_Design_Current.png")
