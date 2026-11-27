# Important_Docs — current index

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
