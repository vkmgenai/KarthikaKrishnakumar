# Educational 10-case golden-set candidate packet

This packet demonstrates candidate generation; it is **not** an additional
official golden dataset. It contains five BHARTIARTL/TREND cases and five
ITC/BREAKOUT cases.

## How each candidate was generated

1. Load the configured historical OHLCV cache.
2. Calculate indicators and deterministic market regimes.
3. Keep only the chosen symbol/regime family and valid weekdays.
4. Keep only dates with a cached, completed exchange-scan evidence pack.
5. Sort chronologically and choose five evenly spaced dates. Model outcomes and
   future returns are never consulted.
6. Serialize the typed historical snapshot and evidence-pack locator/hash.
7. Withhold `expected.strategy` and `expected.blocked` using
   `REVIEW_REQUIRED`/`null`.
8. A human reviews the technical snapshot and dated evidence before adding a
   gold label. Only a separately validated and frozen copy may be evaluated.

Do not merge these records into the official 20 development or 40 held-out
sets. Re-running the generator refuses to overwrite this packet.
