"""Benchmark estimators: problem-level rates, Wilson and bootstrap intervals, exact McNemar.

Outcomes are `{task_id: [bool, ...]}` with one entry per trial. The task is the unit of resampling:
all trials of a task stay together, so repeated samples sharpen per-task rates without pretending
the suite has more problems than it does.
"""

import math
import random
from statistics import NormalDist

B_RESAMPLES = 10_000
SEED = 20261212


def z_value(level: float) -> float:
    return NormalDist().inv_cdf(0.5 + level / 2)


def wilson(k: int, n: int, level: float = 0.95) -> tuple[float, float]:
    """Wilson score interval for k successes out of n."""
    if n == 0:
        return (0.0, 1.0)
    z = z_value(level)
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    lo = 0.0 if k == 0 else max(0.0, centre - half)
    return (lo, 1.0 if k == n else min(1.0, centre + half))


def task_rates(outcomes: dict[str, list[bool]]) -> dict[str, float]:
    return {t: sum(v) / len(v) for t, v in outcomes.items()}


def mean_rate(outcomes: dict[str, list[bool]]) -> float:
    rates = task_rates(outcomes)
    return sum(rates.values()) / len(rates)


def _bootstrap(values: list[float], level: float, b: int, seed: int) -> tuple[float, float, float]:
    """Mean-of-resampled-values distribution: returns (se, lo, hi) by the percentile method."""
    n = len(values)
    rng = random.Random(seed)
    means = sorted(sum(values[rng.randrange(n)] for _ in range(n)) / n for _ in range(b))
    mu = sum(means) / b
    se = math.sqrt(sum((m - mu) ** 2 for m in means) / (b - 1))
    alpha = (1 - level) / 2
    return se, means[int(alpha * b)], means[min(b - 1, int((1 - alpha) * b))]


def bootstrap_mean(
    outcomes: dict[str, list[bool]], level: float = 0.95, b: int = B_RESAMPLES, seed: int = SEED
) -> dict:
    """Problem-cluster bootstrap of the mean per-task pass rate. Task order does not matter."""
    rates = task_rates(outcomes)
    values = [rates[t] for t in sorted(rates)]
    se, lo, hi = _bootstrap(values, level, b, seed)
    return {"mean": sum(values) / len(values), "se": se, "lo": lo, "hi": hi}


def paired_difference(
    a: dict[str, list[bool]],
    b_: dict[str, list[bool]],
    level: float = 0.95,
    b: int = B_RESAMPLES,
    seed: int = SEED,
) -> dict:
    """Mean of per-task (rate_a - rate_b), resampling the same task ids on both sides."""
    if set(a) != set(b_):
        raise ValueError("paired comparison needs identical task ids on both sides")
    ra, rb = task_rates(a), task_rates(b_)
    diffs = [ra[t] - rb[t] for t in sorted(ra)]
    se, lo, hi = _bootstrap(diffs, level, b, seed)
    return {"diff": sum(diffs) / len(diffs), "se": se, "lo": lo, "hi": hi}


def mcnemar_exact(b: int, c: int) -> float:
    """Two-sided exact McNemar p-value from the discordant counts b (A only) and c (B only)."""
    n = b + c
    if n == 0:
        return 1.0
    tail = sum(math.comb(n, i) for i in range(min(b, c) + 1)) / 2**n
    return min(1.0, 2 * tail)


def bonferroni_level(level: float, m: int) -> float:
    """Per-comparison confidence level giving `level` simultaneous coverage over m comparisons."""
    return 1 - (1 - level) / m
