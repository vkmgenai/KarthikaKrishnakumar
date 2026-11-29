# Veneet: Role and Study Guide

**Role in the initial proposal (PPT slide 4): Quantitative Trading & Evaluation (Research & evaluation)**
Responsibilities listed: **dataset and scope · strategies & backtesting · golden-set cases and metrics.** All three members also own integration and viva readiness.

Read the main design guide (`01_…`) sections 1–5 and 10 first.

---

## 1. What you own and where it lives

| Your area | What to be able to explain | Files |
|---|---|---|
| Dataset and scope | NSE daily OHLCV, universes, data quality, `Ready` warm-up, synthetic vs real data | `aegistrade/nse_data.py`, `market.py`, `universes.py`, `dataset_jobs.py`, `config/universes/`, `scripts/download_universe.py` |
| Indicators and regimes | EMA20/50, RSI14, ATR14, ADX14, Prior20High, RealizedVol20; regime decision tree | `aegistrade/strategies.py` |
| Strategies | EMA_TREND, EMA_PULLBACK, RSI_REVERSION, BREAKOUT (+ SMC for C1) entry/exit | `strategies.py`, `smc.py` |
| Stock selection | Liquidity, history, volatility and gap filters | `aegistrade/selection.py` |
| Backtesting | Next-session fill, fees, slippage, stops, trailing, re-entry, metrics | `engine.py`, `simulation_service.py`, `fees.py`, `trailing_stop.py`, `breakout_reentry.py` |
| Golden set and metrics | 20 dev + 40 held-out cases, task success, E1–E4 harness, E4 ablation | `evaluation/golden/`, `evaluation/run_capstone.py`, `evaluation/run_eval.py`, `reports/capstone_e4_v035.json` |

## 2. Your 60-second explanation

> "I built the deterministic quant foundation the agents stand on. Daily NSE bars become indicators. A code-defined regime classifier maps each completed bar to TREND, PULLBACK, RANGE, BREAKOUT, HIGH_VOL, WARMUP or UNCERTAIN, and the regime maps to exactly one pre-approved strategy, or to none. The LLM can explain or challenge that route but cannot change it. Backtests fill on the next session's open, include NSE delivery fees and 10 bps slippage, and use ATR stops, so there is no look-ahead. I also own the evaluation datasets: a 60-case golden set split 20 development and 40 held-out, and the E4 routing ablation. On synthetic data the router did not beat buy-and-hold, and we report that honestly. Our claim is governed, explainable decisions, not alpha."

## 3. Concepts you must know cold

**Indicators**
- **EMA** (exponential moving average) weights recent prices more. EMA20 > EMA50 means a short-term uptrend.
- **RSI14** = 100 − 100/(1+RS), where RS is the ratio of Wilder-smoothed average gain to average loss. Below 30–40 is oversold; we use < 42 for entry and > 58 for exit.
- **ATR14**: average true range, where TR = max(H−L, |H−prevC|, |L−prevC|). It measures volatility and sets stop distance (2 × ATR).
- **ADX14**: trend *strength* regardless of direction, built from +DI/−DI. ≥ 22 is a trend and < 22 is a range.
- **Prior20High**: highest high of the previous 20 bars, **shifted by one** so today's high cannot create its own breakout.
- **RealizedVol20**: 20-day std of returns × √252. Above 0.48 means HIGH_VOL, so the system abstains.

**Regime order matters:** WARMUP → HIGH_VOL → PULLBACK → BREAKOUT → TREND → RANGE → UNCERTAIN. Risk filters come first, so a high-volatility breakout is not traded.

**Backtest honesty:** signal at completed close, fill at a later session (POL-02). Fees from `fees.py` (~11.87 bps buy, ~10.37 bps sell). Slippage 10 bps. Breakouts risk 0.5% with a 2.5 × ATR stop. Biases we document: survivorship (today's index members), daily-bar sequencing ambiguity, and synthetic data.

**Metrics:** total return, CAGR, Sharpe (mean/std of daily returns × √252), maximum drawdown, completed trades, win rate, plus an equal-weight buy-and-hold benchmark under the same fees.

**Golden set:** each case has an `id`, `family`, `split`, `input` (case evidence) and `expected` (strategy, optional `blocked`). **Task success** = selected strategy == expected **and** blocked == expected. Held-out labels never enter prompts or tools and are never auto-labelled.

## 4. Numbers to remember (with source)

- Golden: **20 dev + 40 held-out = 60** (target 60+). Red team: **32 attacks + 10 clean**.
- E4 (`reports/capstone_e4_v035.json`, synthetic, 620 sessions, ₹2 lakh): ROUTER **+3.28%**, Sharpe 0.26, 133 trades, 36% win. EMA_TREND **+10.64%**. BREAKOUT has the best drawdown at **−1.83%**. Buy-and-hold **+76.66%**.
- Reference checks (`reports/eval_latest.json`): 60/60 deterministic reference cases correct. This checks the labels against the code route, not an LLM result.

## 5. Likely viva questions with answers

**Q1. Why did you route strategies with code rather than letting the LLM choose?**
A: Routing must be reproducible, testable and backtestable. An LLM at temperature 0 can still vary between runs and can be talked into a different choice by injected text. Code gives the same route for the same bar. The LLM's job is to gather evidence, explain and challenge. If it disagrees with the route, validation fails and the case blocks. It cannot override.

**Q2. How do you prevent look-ahead bias?**
A: Indicators use only completed bars. Prior20High is shifted by one bar. PullbackRecent uses only preceding bars. Orders fill at a later session's open (POL-02). Company and web evidence must be dated before the decision cutoff (`cutoff_for`). Portfolio runs freeze the data fingerprint and refuse to resume if the data changes.

**Q3. The router lost to buy-and-hold. Doesn't that mean the project failed?**
A: No. E4 runs on synthetic data and is a routing ablation, not a market claim. Buy-and-hold had no stops and no exposure caps, so it took more risk. In a strong up-trending synthetic series it naturally wins. Our objective is safe, explainable, auditable trade proposals. We report the result honestly instead of tuning until it looks good, which would be overfitting.

**Q4. Why is HIGH_VOL checked before BREAKOUT?**
A: Risk filters must come first. A breakout in a very volatile stock has a wide ATR stop, and the system is designed to abstain when risk is unclear (POL-10).

**Q5. What is the difference between development and held-out sets?**
A: Development cases are used to tune prompts, validation messages and lessons. Held-out cases are frozen and used only for the final report. Tuning on held-out cases would leak and inflate results.

**Q6. Why 0.5% risk for breakouts and 1% for others?**
A: Breakouts fail more often (false breakouts) and need a wider 2.5 × ATR stop, so we halve the risk per trade to keep the loss per failed trade small.

**Q7. How is a trade's quantity computed?**
A: `min(equity·risk/(entry−stop), equity·20%/entry, cash/(entry·(1+fee)))`, floored. Example: ₹2 lakh equity, ₹500 entry, ₹10 ATR → stop ₹480. The risk cap gives 100 shares and the 20% value cap gives 80, so the quantity is 80.

**Q8. What is a regime, and how many are there?**
A: A code label for the market state on a bar: WARMUP, HIGH_VOL, PULLBACK, BREAKOUT, TREND, RANGE, UNCERTAIN. Four of them map to strategies. The rest map to NONE, meaning abstain.

**Q9. What does stock selection filter?**
A: At least 60 sessions of history, at least ₹1 crore average turnover (liquidity), ATR/Close ≤ 6.5%, and relative gap ≤ 30%. Illiquid or erratic stocks are excluded before research.

**Q10. What is SMC, and why is it only in C1?**
A: SMC (Smart Money Concepts) is a daily-bar approximation: a liquidity sweep, then a break of structure, then an order-block retest. It is the strategy for the C1 single-agent portfolio flow. It is a different playbook, so C1 does not consume C2 portfolio lessons. It does not claim to detect real institutional orders.

**Q11. How do you know the golden labels are right?**
A: Many dev labels are seeded hypotheses marked `requires_independent_human_verification`. Team questionnaires and review templates (`evaluation/team_reviews/`, `docs/team_review_packet_20261117/`) collect independent review. We state the label status in reports rather than claim certainty.

**Q12. Why Sharpe and max drawdown, not only return?**
A: Return alone ignores risk. Sharpe is return per unit of volatility. Max drawdown is the worst peak-to-trough loss, which is what an investor actually experiences.

## 6. Mandatory questions your team must answer (your share)
1. What data, period and universe do you use, and why daily bars?
2. Draw the regime decision tree and the four strategy rules.
3. How do you avoid look-ahead and survivorship bias?
4. What are the golden-set size, split and scoring rule?
5. What do E1–E4 measure, and what did E4 show?
6. What baseline did you compare against, and was the comparison fair (same fees, slippage, period)?
