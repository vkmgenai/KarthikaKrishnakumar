"""Create the project-specific C1/C2 LangGraph and ReAct learning guide."""
from __future__ import annotations

from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt, RGBColor

NAVY="#123E73"; BLUE="#2F75B5"; INK="#14243A"; MUTED="#50647A"
PALE="#E8F2FB"; GREEN="#DFF1E5"; ORANGE="#FDE9D2"; RED="#F7D9D7"; PURPLE="#EDE6F7"; WHITE="#FFFFFF"


def font(size,bold=False):
    path="/System/Library/Fonts/Supplemental/Arial Bold.ttf" if bold else "/System/Library/Fonts/Supplemental/Arial.ttf"
    return ImageFont.truetype(path,size)


def arrow(d,a,b,label=None,color=BLUE,width=5):
    import math
    d.line((a,b),fill=color,width=width)
    ang=math.atan2(b[1]-a[1],b[0]-a[0]);s=16
    d.polygon([b,(b[0]-s*math.cos(ang-.52),b[1]-s*math.sin(ang-.52)),(b[0]-s*math.cos(ang+.52),b[1]-s*math.sin(ang+.52))],fill=color)
    if label:d.text(((a[0]+b[0])//2+10,(a[1]+b[1])//2-28),label,font=font(20,True),fill=color)


def box(d,xy,title,lines=(),fill=PALE):
    x1,y1,x2,y2=xy
    d.rounded_rectangle(xy,radius=22,fill=fill,outline="#B8CBDE",width=3)
    d.text((x1+24,y1+20),title,font=font(31,True),fill=INK)
    y=y1+70
    for line in lines:
        d.text((x1+24,y),line,font=font(24),fill=MUTED);y+=37


def canvas(title,subtitle,w=2200,h=1250):
    im=Image.new("RGB",(w,h),"#F6F9FC");d=ImageDraw.Draw(im)
    d.rectangle((0,0,w,135),fill=NAVY)
    d.text((55,28),title,font=font(45,True),fill=WHITE)
    d.text((57,87),subtitle,font=font(25),fill="#DDEAF6")
    return im,d


def c1_diagram(path):
    im,d=canvas("C1 — Single-Agent LangGraph","A fair same-tools, same-model, same-case-budget baseline")
    nodes=[
        ((720,180,1480,305),"START — locked case",["Symbol • date • purpose • code route • evidence cutoff"],GREEN),
        ((720,385,1480,535),"Plan node",["Objective, evidence steps and bounded allowance"],PALE),
        ((570,625,1630,855),"Single-agent node",["One agent performs market + company + policy + route research","Runs the bounded ReAct tool loop and returns SingleJudgement"],ORANGE),
        ((720,950,1480,1075),"END — checkpointed result",["Typed result, trace, usage, citations and failure category"],GREEN),
    ]
    for xy,t,l,f in nodes:box(d,xy,t,l,f)
    for a,b in [((1100,305),(1100,385)),((1100,535),(1100,625)),((1100,855),(1100,950))]:arrow(d,a,b)
    box(d,(60,625,470,855),"Read tools",["Market snapshot","Company evidence","Policy search","Approved route","Optional dated web"],PURPLE)
    arrow(d,(570,700),(480,700),"action",color="#6F4AA2")
    arrow(d,(480,790),(570,790),"observation",color="#6F4AA2")
    box(d,(1730,625,2140,855),"Code validation",["Pydantic schema","Citation IDs","Cutoff + hashes","Action + route","Adverse-risk rules"],RED)
    arrow(d,(1630,700),(1720,700),"typed JSON")
    arrow(d,(1720,790),(1630,790),"correction",color="#B34C46")
    d.text((75,1155),"C1 has no separate LLM critic. Deterministic validation and the final guard still apply.",font=font(27,True),fill=NAVY)
    im.save(path)


def c2_diagram(path):
    im,d=canvas("C2 — Supervisor and Specialist LangGraph","Typed hand-offs separate evidence assessment, route interpretation and independent criticism",2400,1550)
    nodes=[
        ((760,170,1640,290),"START / supervisor plan",["Locks objective, cutoff, budget and hand-off sequence"],GREEN),
        ((760,365,1640,510),"Market specialist",["Market snapshot + company evidence","Returns MarketJudgement"],ORANGE),
        ((760,585,1640,730),"Strategy specialist",["Policy RAG + approved route","Returns StrategyJudgement"],ORANGE),
        ((760,805,1640,940),"Graph validation",["Route • action • required policy citations"],RED),
        ((1750,805,2300,940),"Bounded replan",["Typed feedback","Maximum one graph retry"],PURPLE),
        ((760,1045,1640,1190),"Independent critic",["Re-reads evidence, route and policies","Returns CriticJudgement"],ORANGE),
        ((760,1280,1640,1415),"END / final code guard",["Checkpoint + complete trace + validated decision"],GREEN),
    ]
    for xy,t,l,f in nodes:box(d,xy,t,l,f)
    for a,b in [((1200,290),(1200,365)),((1200,510),(1200,585)),((1200,730),(1200,805)),((1200,940),(1200,1045)),((1200,1190),(1200,1280))]:arrow(d,a,b)
    arrow(d,(1640,870),(1740,870),"invalid",color="#B34C46")
    d.line((2025,940,2025,985,1700,985,1700,655,1640,655),fill="#6F4AA2",width=5)
    arrow(d,(1700,655),(1640,655),"retry",color="#6F4AA2")
    box(d,(70,365,620,730),"Market ReAct tools",["market_snapshot","company_evidence","optional search_dated_web"],PURPLE)
    arrow(d,(620,435),(750,435),"observations",color="#6F4AA2")
    box(d,(70,1045,620,1260),"Critic ReAct tools",["company_evidence","check_strategy","search_policy","optional dated web"],PURPLE)
    arrow(d,(620,1120),(750,1120),"independent check",color="#6F4AA2")
    box(d,(1750,365,2300,670),"Strategy ReAct tools",["check_strategy","search_policy","Only observed POL-/REF IDs","may become top-level citations"],PURPLE)
    arrow(d,(1740,640),(1650,640),"typed hand-off",color="#6F4AA2")
    d.text((70,1470),"Early evidence/adverse-risk blocks stop the graph before unnecessary specialist calls. A critic rejection ends the case.",font=font(27,True),fill=NAVY)
    im.save(path)


def react_diagram(path):
    im,d=canvas("Bounded ReAct loop inside each specialist","Reason/plan → tool action → validated observation → revised reasoning → typed final answer",2200,1400)
    box(d,(730,180,1470,315),"1  Prompt + locked context",["Role, task, constraints, schema and case identity"],GREEN)
    box(d,(730,410,1470,545),"2  Model decides next step",["Call one/more permitted tools OR return final JSON"],ORANGE)
    box(d,(120,690,790,875),"3A  Tool action",["Function name + typed arguments","Permission and budget checked before execution"],PURPLE)
    box(d,(1410,690,2080,875),"3B  Final answer",["Strict JSON parsed into a Pydantic model","Required tools must already have been observed"],ORANGE)
    box(d,(120,1010,790,1195),"4  Observation",["Cutoff, hashes, source identity and injection checks","Added back as a tool message"],PALE)
    box(d,(1410,1010,2080,1195),"5  Deterministic validation",["Schema, citations, route, purpose and adverse-risk rules","Pass → typed hand-off; fail → bounded correction"],RED)
    arrow(d,(1100,315),(1100,410));arrow(d,(900,545),(455,680),"tool call",color="#6F4AA2")
    arrow(d,(1300,545),(1745,680),"final JSON")
    arrow(d,(455,875),(455,1010));arrow(d,(1745,875),(1745,1010))
    d.line((455,1195,455,1290,1040,1290,1040,575),fill="#6F4AA2",width=5)
    arrow(d,(1040,575),(1040,545),color="#6F4AA2")
    d.text((775,1270),"validated observation → continue",font=font(20,True),fill="#6F4AA2")
    d.line((1745,1195,1745,1315,1160,1315,1160,575),fill="#B34C46",width=5)
    arrow(d,(1160,575),(1160,545),color="#B34C46")
    d.text((1190,1270),"validation feedback → correct",font=font(20,True),fill="#B34C46")
    d.text((85,1335),"The model's hidden chain-of-thought is not stored. The audit records observable requests, tool calls, observations, typed answers and validation failures.",font=font(25,True),fill=NAVY)
    im.save(path)


def defaults(doc):
    doc.styles['Normal'].font.name='Aptos';doc.styles['Normal'].font.size=Pt(10.5)
    for n,s,c in [('Title',26,NAVY),('Heading 1',18,NAVY),('Heading 2',14,BLUE),('Heading 3',12,BLUE)]:
        doc.styles[n].font.name='Aptos Display';doc.styles[n].font.size=Pt(s);doc.styles[n].font.color.rgb=RGBColor.from_string(c[1:])


def table(doc,heads,rows):
    t=doc.add_table(rows=1,cols=len(heads));t.style='Light Shading Accent 1'
    for i,v in enumerate(heads):t.rows[0].cells[i].text=v
    for row in rows:
        cells=t.add_row().cells
        for i,v in enumerate(row):cells[i].text=str(v)
    return t


def bullets(doc,items):
    for x in items:doc.add_paragraph(x,style='List Bullet')


def build(out,c1,c2,react):
    doc=Document();defaults(doc)
    p=doc.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER
    r=p.add_run('AEGISTRADE AI\nC1 & C2 LANGGRAPH AND REACT GUIDE');r.bold=True;r.font.size=Pt(25);r.font.color.rgb=RGBColor.from_string(NAVY[1:])
    p=doc.add_paragraph('Project-specific learning guide · 23 November 2026 · API v0.35.0');p.alignment=WD_ALIGN_PARAGRAPH.CENTER

    doc.add_heading('1. Purpose',1)
    doc.add_paragraph('This guide explains the executable LangGraph orchestration used by AegisTrade AI Agent Experiments. It distinguishes the outer graph from the bounded ReAct loop executed inside each tool-using agent. It is based on aegistrade/agentic.py, config/agents.json, aegistrade/llm_research.py and aegistrade/mcp_runtime.py.')
    doc.add_paragraph('The essential boundary is: LangGraph controls which specialist runs next and persists graph state; the ReAct loop controls how one specialist gathers evidence; deterministic Python validates every tool observation and final typed result. No LLM can place a live order.')

    doc.add_heading('2. What LangGraph contributes',1)
    bullets(doc,[
        'An explicit state machine with named nodes and directed edges rather than an informal sequence of prompts.',
        'Typed shared state through ResearchState: plan, market, strategy, critic, status and bounded-correction fields.',
        'Conditional routing in C2: a strategy result either proceeds to the critic or returns once to the strategy specialist through the replan node.',
        'SQLite checkpointing with a stable thread ID and separate namespaces for C1 and C2.',
        'A reproducible graph topology that can be rendered without making a model call.',
    ])
    table(doc,['Concern','Owned by'],[
        ('Node order, conditional route and checkpoint','LangGraph'),
        ('Tool selection and evidence gathering within one node','Bounded ReAct specialist loop'),
        ('Schemas, citations, cutoff, route and adverse-risk enforcement','Deterministic Python/Pydantic gates'),
        ('Order quantity, cash, fees, stops and simulated fills','Historical portfolio engine—not the research graph'),
    ])

    doc.add_heading('3. C1 single-agent graph',1)
    doc.add_picture(str(c1),width=Inches(7.1));doc.paragraphs[-1].alignment=WD_ALIGN_PARAGRAPH.CENTER
    doc.add_paragraph('Figure 1. C1 executable topology and the bounded tool loop contained in its single_agent node.')
    doc.add_paragraph('C1 is the capstone single-agent baseline. It receives the same locked case, model family, read tools and bounded case allowance used for the fair comparison with C2. It is not a weaker technical-only strategy and is not a separate portfolio workflow.')
    doc.add_heading('3.1 Node sequence',2)
    table(doc,['Step','Node','What happens'],[
        ('1','START','A historical case is already locked to symbol, date, research purpose, regime, code-approved route and evidence cutoff.'),
        ('2','plan','Code creates the objective, evidence steps, symbol/date and budget. No LLM call is needed for this plan node.'),
        ('3','single_agent','One LLM agent uses market_snapshot, company_evidence, search_policy and check_strategy; dated web is optional when evidence is missing.'),
        ('4','END','The graph saves the typed SingleJudgement, tool trace, citations, usage and failure classification in the checkpointed result.'),
    ])
    doc.add_heading('3.2 What SingleJudgement contains',2)
    doc.add_paragraph('SingleJudgement combines the strategy decision with the company assessment. Its strict fields include strategy, top-level policy citations, explanation, portfolio_action and a nested company object containing status, adverse_risk, citations, event risks and limitations. Extra fields and wrong types are rejected.')
    doc.add_heading('3.3 C1 critic behavior',2)
    doc.add_paragraph('C1 has no second LLM critic. For comparison bookkeeping, critic_accept is set to true with an explicit explanation that no separate critic exists. This does not bypass validation: the company assessment, citations, route, action and final guard must still pass deterministic checks.')

    doc.add_heading('4. C2 supervisor and specialist graph',1)
    doc.add_picture(str(c2),width=Inches(7.1));doc.paragraphs[-1].alignment=WD_ALIGN_PARAGRAPH.CENTER
    doc.add_paragraph('Figure 2. C2 executable topology with typed specialist hand-offs, graph-level validation and one bounded replan.')
    table(doc,['Step','Node','Input → output'],[
        ('1','plan','Locked case → objective, ordered specialist steps and shared budget.'),
        ('2','market','Case + optional reviewed lessons → MarketJudgement with regime and CompanyAssessment.'),
        ('3','strategy','Market hand-off + policy/route tools → StrategyJudgement with permitted action and policy citations.'),
        ('4','validate_strategy','StrategyJudgement → route/action/citation check and correction_required flag.'),
        ('5','replan, conditional','Typed validation feedback → one return to strategy. A second graph retry is not allowed.'),
        ('6','critic','Market + strategy hand-offs → independent CriticJudgement with accept/reject and reason.'),
        ('7','END/final guard','Checkpointed graph state → code verifies all final conditions and records pass or failure.'),
    ])
    doc.add_heading('4.1 Market specialist',2)
    doc.add_paragraph('The market specialist reads market_snapshot and company_evidence together. If the historical archive is genuinely incomplete and web fallback is eligible, search_dated_web can supplement the same locked cutoff. It returns MarketJudgement. Insufficient evidence, an ineligible review-required entry, or a concrete unresolved adverse event can stop the graph before later specialists consume calls.')
    doc.add_heading('4.2 Strategy specialist',2)
    doc.add_paragraph('The strategy specialist does not invent a trading strategy. It calls check_strategy to read the deterministic route and search_policy to retrieve governing passages. It must return the exact permitted strategy, an action compatible with ENTRY, HOLDING_REVIEW or COMPANY_SCREEN, and only observed policy IDs as top-level citations.')
    doc.add_heading('4.3 Graph-level validation and replan',2)
    doc.add_paragraph('After the strategy node, validate_strategy checks route agreement, presence of policy citations and action compatibility. If a problem exists and no graph correction has been used, the conditional edge routes to replan. Replan records typed feedback and returns to the strategy node. Otherwise the graph continues to the critic. This is bounded self-correction, not an unlimited retry loop.')
    doc.add_heading('4.4 Independent critic',2)
    doc.add_paragraph('The critic independently calls company_evidence, check_strategy and search_policy. It checks source identity, citations, strategy-specific evidence policy, adverse-risk handling and action. Breakout cases receive an additional hard check requiring the critic to reproduce qualifying source-backed breakout evidence. A critic rejection ends eligibility; it does not authorize a different strategy.')

    doc.add_heading('5. The ReAct loop in detail',1)
    doc.add_picture(str(react),width=Inches(7.1));doc.paragraphs[-1].alignment=WD_ALIGN_PARAGRAPH.CENTER
    doc.add_paragraph('Figure 3. The bounded ReAct pattern implemented inside specialist().')
    doc.add_paragraph('ReAct means Reason + Act. In this implementation, reasoning is represented by the model choosing whether it needs a tool or can produce the final structured answer. The model’s private chain-of-thought is neither requested nor stored. The auditable trajectory contains only observable model requests/responses, tool actions, validated observations, typed hand-offs and validation failures.')
    doc.add_heading('5.1 One loop iteration',2)
    table(doc,['Phase','Detailed behavior'],[
        ('Prompt/context','The system prompt supplies role, task, constraints, strict output format and examples. The user message supplies the locked symbol, decision date and research purpose.'),
        ('Reason/plan','The model decides which missing evidence it needs. It is encouraged to request required tools together to save calls.'),
        ('Action','The model emits one or more function calls. Only tools declared for that role are accepted.'),
        ('Tool gate','Python validates the tool name, typed arguments, permission, shared tool budget and prompt-injection scan before calling the MCP runtime.'),
        ('Observation','Python validates ok status, case identity, historical cutoff, document/corpus hashes and source persistence. The sanitized observation is added as a tool message.'),
        ('Re-reason','The model sees the observation and either requests more evidence or returns final JSON.'),
        ('Typed answer','JSON is stripped, parsed and validated using MarketJudgement, StrategyJudgement, CriticJudgement or SingleJudgement.'),
        ('Correction','If validation fails and budget remains, code returns a precise diagnostic and requests a complete corrected JSON using the same evidence.'),
    ])
    doc.add_heading('5.2 Bounded execution',2)
    bullets(doc,[
        'C1 single agent receives at most four specialist turns.',
        'Each C2 specialist receives at most three turns.',
        'The configured case maximum is eight model calls and sixteen tool calls, further limited by the run allowance.',
        'Required tools must be observed before the model may finish successfully.',
        'Once required tools are present—or the last turn is reached—tool_choice is set to none, forcing a final answer rather than endless browsing.',
        'Context is capped at 42,000 characters. Evidence is never silently dropped to make the prompt fit.',
        'Duplicate observations are referenced compactly in the conversation while the complete repeated observation remains in the audit trace.',
    ])
    doc.add_heading('5.3 Controller-initiated dated-web fallback',2)
    doc.add_paragraph('For the market or C1 single role, code may request search_dated_web before allowing an evidence-based abstention. This happens only when required tools were already used, web fallback is eligible and the company pack remains missing or unknown. The enriched evidence must match the locked symbol/cutoff and the persisted source hash. The model then reassesses; the fallback is not permission to use current or future news.')

    doc.add_heading('6. Typed hand-offs and gates',1)
    table(doc,['Schema','Key fields'],[
        ('MarketJudgement','regime, explanation, CompanyAssessment'),
        ('CompanyAssessment','status, adverse_risk, summary, company citations, event risks, limitations and optional breakout evidence'),
        ('StrategyJudgement','strategy, policy citations, explanation, portfolio_action'),
        ('CriticJudgement','accept, reason and optional independently verified breakout evidence'),
        ('SingleJudgement','StrategyJudgement plus CompanyAssessment in one single-agent response'),
    ])
    doc.add_paragraph('A typed gate is a deterministic schema and policy check. It confirms field types and permitted values, but also verifies meaning against observed evidence: citations must exist, the corpus and company pack cannot change during the case, the route must match code, and the action must match the research purpose. Therefore valid JSON alone is not sufficient.')

    doc.add_heading('7. Checkpoints, traces and failure handling',1)
    bullets(doc,[
        'Every run receives a stable research thread ID; C1 and C2 use separate checkpoint namespaces.',
        'SQLite stores LangGraph checkpoints, while the result stores trajectory events, tool_trace, handoffs, usage, latency and observed hashes.',
        'Provider, timeout, context, schema, policy, evidence and critic failures remain distinguishable rather than being collapsed into one generic block.',
        'Telemetry callbacks are best-effort and cannot change a decision or cause an inference retry.',
    ])
    doc.add_heading('8. C1 versus C2: fair comparison',1)
    table(doc,['Dimension','C1','C2'],[
        ('Architecture','One general tool-using agent','Supervisor sequence with market, strategy and independent critic specialists'),
        ('Case/model/tools','Same locked case, model family and read-tool catalogue','Same locked case, model family and read-tool catalogue'),
        ('Specialization','All research responsibilities combined','Typed responsibility separation'),
        ('Critic','No separate LLM critic','Independent critic node'),
        ('Correction','Bounded schema/evidence correction inside the agent','Specialist correction plus one graph-level strategy replan'),
        ('Expected trade-off','Fewer hand-offs and potentially lower latency','More calls/latency in exchange for separation and independent checking'),
    ])
    doc.add_paragraph('The evaluation should compare grounding, route validity, evidence coverage, safe abstentions, hard failures, calls and latency. Historical P&L is secondary; it does not by itself prove that one architecture researched better or will be profitable in the future.')

    doc.add_heading('9. Viva-ready explanation',1)
    doc.add_paragraph('AegisTrade uses LangGraph to make orchestration explicit and checkpointed. C1 has a plan node and one general tool-using agent. C2 has a supervisor plan followed by market, strategy, validation/replan and independent critic nodes with typed hand-offs. Inside each LLM node, a bounded ReAct loop lets the specialist call only permitted read tools, observe validated dated evidence, and return a strict Pydantic object. Python then verifies citations, cutoff, route, action and adverse-risk policy. This keeps LLM research separate from deterministic financial execution and prevents free-form model text from becoming a simulated order.')

    doc.add_heading('10. Source files',1)
    table(doc,['File','Responsibility'],[
        ('aegistrade/agentic.py','ResearchState, executable C1/C2 graphs, specialist ReAct loop, typed hand-offs and final guard.'),
        ('config/agents.json','Role-specific tools, prompts, output formats and shared budgets.'),
        ('aegistrade/llm_research.py','Pydantic judgement schemas and inference client structures.'),
        ('aegistrade/mcp_runtime.py','Least-privilege MCP tool transport used by specialist actions.'),
        ('aegistrade/langgraph_runtime.py','SQLite checkpointer and thread configuration.'),
        ('aegistrade/c2_portfolio.py','Separate outer checkpointed portfolio LangGraph and human interrupt/resume lifecycle.'),
    ])
    doc.save(out)


def main():
    root=Path(__file__).resolve().parents[1]
    outdir=root/'docs'/'langgraph_react_guide';outdir.mkdir(parents=True,exist_ok=True)
    c1=outdir/'C1_LANGGRAPH_AND_REACT.png';c2=outdir/'C2_LANGGRAPH_AND_REACT.png';react=outdir/'BOUNDED_REACT_LOOP.png'
    c1_diagram(c1);c2_diagram(c2);react_diagram(react)
    out=root/'docs'/'AegisTrade_C1_C2_LangGraph_and_ReAct_Guide.docx'
    build(out,c1,c2,react);print(out)


if __name__=='__main__':main()
