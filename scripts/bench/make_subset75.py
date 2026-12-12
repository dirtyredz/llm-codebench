"""Regenerates polyglot_subset75.json: a seeded, language-proportional sample of 75 exercises.

Run from the repo root: uv run python scripts/bench/make_subset75.py
Largest-remainder quotas per language over the pinned 225-exercise inventory, then
random.Random(SEED).sample per language from the sorted ids. Ends with OK / FAILED.
"""

import json
import random
import sys
from pathlib import Path

from llm_codebench.polyglot import (
    EXPECTED_EXERCISES,
    LANGUAGES,
    POLYGLOT_SHA,
    ensure_checkout,
    inventory,
)

SEED = 20261212
SIZE = 75
OUT = Path(__file__).resolve().parents[2] / "src" / "llm_codebench" / "polyglot_subset75.json"


def quotas(counts: dict[str, int], size: int) -> dict[str, int]:
    total = sum(counts.values())
    base = {k: size * v // total for k, v in counts.items()}
    by_remainder = sorted(counts, key=lambda k: (-(size * counts[k] % total), k))
    for k in by_remainder[: size - sum(base.values())]:
        base[k] += 1
    return base


def main() -> int:
    ids = sorted(inventory(ensure_checkout()))
    if len(ids) != EXPECTED_EXERCISES:
        print(f"FAILED: inventory has {len(ids)} exercises")
        return 1
    by_lang = {lang: [i for i in ids if i.startswith(lang + "/")] for lang in LANGUAGES}
    want = quotas({k: len(v) for k, v in by_lang.items()}, SIZE)
    rng = random.Random(SEED)
    picked = sorted(i for lang in LANGUAGES for i in rng.sample(by_lang[lang], want[lang]))
    OUT.write_text(
        json.dumps(
            {
                "seed": SEED,
                "dataset_sha": POLYGLOT_SHA,
                "per_language": want,
                "generator": "uv run python scripts/bench/make_subset75.py",
                "task_ids": picked,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"OK: wrote {len(picked)} ids to {OUT} {want}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
