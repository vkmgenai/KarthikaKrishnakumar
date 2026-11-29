# AegisTrade AI: detailed viva pack (28 Nov 2026)

Read in this order:

1. `01_AegisTrade_Detailed_Design_and_Learning_Guide` (everyone): architecture, end-to-end flow, quant core, risk, all four LangGraph graphs, RAG, memory loop, evaluation (E1–E4), **RAGAS inspection**, security, code map, demo script.
2. Your role guide (roles taken from the initial proposal PPT, slide 4):
   - `02_Veneet_Role_and_Study_Guide`: dataset, strategies, backtesting, golden set, metrics
   - `03_Karthika_Role_and_Study_Guide`: RAG, MCP, LangGraph, routing, improvement loop, RAGAS
   - `04_Mathangi_Role_and_Study_Guide`: risk, approvals, mock broker, audit, UI, security, deployment
3. `05_Viva_Questions_and_Answers`: Part A mandatory questions (all), Part B by topic, Part C tricky follow-ups.

Each document exists as `.md` (source, with Mermaid diagrams) and `.docx`.

## Diagrams
- `diagrams/ALL_DIAGRAMS.html`: open in a browser to see all 12 rendered diagrams (needs internet for mermaid.js). Right-click to save, or print to PDF for slides.
- `diagrams/*.mmd`: editable Mermaid sources.
- To embed rendered PNGs in the Word files, run `sh render_diagrams.sh` (uses `npx @mermaid-js/mermaid-cli`). Until then the `.docx` files show the diagram source text. Section 3 of the design guide splits the architecture into six diagrams (overview + five close-ups) so the boxes stay readable on a portrait page.

## Before the viva
- Run one saved-run RAGAS evaluation (UI panel or `POST /evaluation/ragas/run`) and note its `run_id`, `examples` and `available_trace_examples`. No retained RAGAS report exists in `data/` yet.
- Note the run IDs for E1/E2/E3 results you plan to quote.
