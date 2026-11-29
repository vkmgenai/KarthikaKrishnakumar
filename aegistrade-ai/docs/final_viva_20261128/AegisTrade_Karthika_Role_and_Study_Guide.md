# Karthika — Agents and Intelligence Role Guide

## Proposal responsibility

The initial proposal assigns Karthika **RAG knowledge retrieval, MCP tools and LangGraph, routing, and the improvement loop**. All members still share integration and viva readiness.

## What to present as your contribution

1. Designed the C1 fair single-agent baseline and C2 supervisor-led specialist architecture.
2. Implemented/explained LangGraph typed state, SQLite checkpointing, bounded replan, and the outer portfolio interrupt/resume flow.
3. Integrated policy RAG, dated company evidence and stable citation IDs through typed MCP tools.
4. Kept LLM authority narrow: the model explains a permitted route; Python owns money, permissions and final guards.
5. Developed the governed learning loop: development failure → draft lesson → human review → immutable freeze → explicit memory-on evaluation.
6. Integrated saved-run RAGAS diagnostics and explained the difference between faithfulness, Recall@5 and a verified hallucination rate.

## Files you must know

`aegistrade/agentic.py`, `aegistrade/langgraph_runtime.py`, `aegistrade/c2_portfolio.py`, `aegistrade/knowledge.py`, `aegistrade/company_research.py`, `aegistrade/dated_web.py`, `aegistrade/portfolio_memory.py`, `mcp_servers/knowledge_server.py`, `mcp_servers/market_server.py`, `evaluation/ragas_service.py`.

## Your five-minute explanation

Start with the authority split. Draw C1 and C2. Explain that C1 has one agent with the same tools and budget, while C2 separates market, strategy and critic duties. Walk through one policy query: a typed MCP call returns dated passages with IDs; the agent cites only observed IDs; Python checks them. Then show the outer portfolio graph and the human override. Finish with RAGAS: Recall@5 tests retrieval IDs, faithfulness tests answer support, and `1 − faithfulness` is only a proxy.

## Questions you must answer

- Why is C1 the fair baseline and C0 not the single-agent baseline?
- What exactly is stored in LangGraph state and what remains in the financial ledger?
- What triggers the bounded replan?
- Why can the critic not submit an order?
- How is look-ahead prevented in RAG and dated web fallback?
- What is the difference between an MCP contract and an ordinary unconstrained tool call?
- How can memory be corrected, deleted or excluded from a run?
- Why is a one-case RAGAS score not the system hallucination rate?

## Evidence to keep ready

- The two LangGraph diagrams.
- One C1 and C2 trace on the same case.
- A `search_policy` observation and its cited passage IDs.
- One validation/replan event.
- One frozen lesson manifest and one rejected lesson.
- A saved RAGAS report showing model/backend/sample count.

## Do not overclaim

Do not say the LLM discovers profitable strategies, that RAG guarantees truth, that missing evidence means no risk, or that one RAGAS trace proves a project-wide hallucination rate.
