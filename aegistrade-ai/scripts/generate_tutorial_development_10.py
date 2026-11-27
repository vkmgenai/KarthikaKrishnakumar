"""Generate ten educational, blinded development candidates.

This packet demonstrates how AegisTrade creates candidate cases before human
labelling.  It is deliberately separate from the official development and
held-out datasets and is not executable until every case is reviewed.
"""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

from scripts.generate_agentic_evaluation_templates import (
    agentic_records,
    pack_inventory,
    sha256,
    write_jsonl,
)
from scripts.launch_local import read_env


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "evaluation" / "tutorial_development_10_20261126"
FAMILIES = [("BHARTIARTL", "TREND"), ("ITC", "BREAKOUT")]


def main() -> None:
    if OUTPUT.exists():
        raise FileExistsError(f"Refusing to overwrite tutorial packet: {OUTPUT}")

    import os

    os.environ.update(read_env(ROOT / ".env"))
    from aegistrade.market import load_configured_market
    from aegistrade.strategies import prepare_indicators

    frame = prepare_indicators(load_configured_market())
    frame["Date"] = frame.Date.astype(str)
    rows = agentic_records(frame, pack_inventory(), FAMILIES, "tutorial-development")
    if len(rows) != 10:
        raise AssertionError(f"Expected 10 cases, generated {len(rows)}")

    OUTPUT.mkdir(parents=True)
    dataset = OUTPUT / "agentic_development_10_REVIEW_TEMPLATE.jsonl"
    write_jsonl(dataset, rows)

    manifest = {
        "schema": "aegistrade-agentic-review-templates-v1",
        "purpose": "EDUCATIONAL_ONLY",
        "generated_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "count": len(rows),
        "families": [f"{symbol}/{regime}" for symbol, regime in FAMILIES],
        "selection_policy": (
            "Five evenly spaced weekday cases per symbol/regime family, limited "
            "to dates with a cached exchange-scan evidence pack; model outcomes "
            "and future returns are not used."
        ),
        "label_policy": (
            "Expected strategy and blocked status are intentionally withheld. "
            "A human must inspect the locked snapshot and dated evidence."
        ),
        "official_evaluation_dataset": False,
        "currently_runnable": False,
        "sha256": sha256(dataset),
    }
    (OUTPUT / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    (OUTPUT / "README.md").write_text(
        """# Educational 10-case golden-set candidate packet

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
"""
    )
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
