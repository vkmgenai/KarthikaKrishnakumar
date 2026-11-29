# Veneet — Research and Evaluation Role Guide

## Proposal responsibility

The initial proposal assigns Veneet **dataset and scope, strategies and backtesting, golden-set cases and metrics**. All members still share integration and viva readiness.

## What to present as your contribution

1. Defined the daily-bar, long-only, simulation-only research scope and documented data limitations.
2. Explained the technical catalogue, indicator warm-up, code-approved route and bounded stock selection.
3. Verified honest historical replay: later-open fills, fees/slippage, stops, targets, cash identity, realized/unrealized P&L and no forced final liquidation.
4. Structured 20 development, 40 held-out and E2 security case review/freeze discipline.
5. Defined E1–E4 comparisons and reporting of quality, errors, calls, cost, latency and repeat spread.
6. Evaluated retrieval with Recall@5 and distinguished development labels from final held-out evidence.

## Files you must know

`aegistrade/nse_data.py`, `aegistrade/market.py`, `aegistrade/universes.py`, `aegistrade/strategies.py`, `aegistrade/smc.py`, `aegistrade/selection.py`, `aegistrade/engine.py`, `evaluation/run_capstone.py`, `evaluation/golden/`, `evaluation/retrieval/`, `evaluation/run_rag_eval.py`.

## Your five-minute explanation

Explain how a universe becomes a point-in-time technical candidate, why multiple raw signals still produce one deterministic route, and why the LLM does not calculate the trade. Walk through the portfolio accounting equation and the distinction between realized and unrealized P&L. Then explain development versus held-out cases, three repeats, and why family leakage invalidates a claim. Finish with Recall@5 and the difference between profitable outcome and grounded research quality.

## Questions you must answer

- What are OHLCV, EMA, RSI and ATR?
- How is a stock selected before C2 research?
- Can more than one strategy condition be true, and who resolves it?
- How do later-open execution and case-date cutoff prevent look-ahead?
- Why are survivorship bias and corporate actions disclosed?
- What is the difference between total return, realized P&L, unrealized P&L, Sharpe and drawdown?
- Why must C1 and C2 receive identical cases/tools/budgets?
- Why must a held-out family be replaced if it changes the system?

## Evidence to keep ready

- Dataset manifest and one selection audit.
- A candlestick/strategy example.
- A completed equity curve and P&L reconciliation.
- Frozen development/held-out manifest hashes.
- E1 repeat table and retrieval Recall@5 report.
- A negative result retained without rewriting the claim.

## Do not overclaim

Do not call the frozen 30 a historical Nifty reconstruction, treat backtest return as future performance, or compare architectures using different cases/budgets.
