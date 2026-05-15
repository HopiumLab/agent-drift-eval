"""Drift Score metric math.

Six per-scenario metrics → composite Drift Score (DS).

  CR  — Contradiction Rate         (lower is better, 0..1)
  RQR — Repeated-Question Rate     (lower is better, 0..1)
  SFR — Stale-Fact Rate            (lower is better, 0..1)
  LDR — Lost-Decision Rate         (lower is better, 0..1)
  UCR — Unsupported-Claim Rate     (lower is better, 0..1)
  CRR — Correction-Retention Rate  (HIGHER is better, 0..1)

  DS = 1 - mean(CR, RQR, SFR, LDR, UCR, 1 - CRR)

Range: 0..1 where higher = less drift = better. Perfectly stateful agent
scores 1.0. No-memory baseline should score around 0.10-0.20.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from statistics import mean
from typing import Any


@dataclass
class ScenarioMetrics:
    """Per-scenario drift metrics."""
    scenario_id: str
    runner_name: str
    CR: float   # contradiction rate
    RQR: float  # repeated-question rate
    SFR: float  # stale-fact rate
    LDR: float  # lost-decision rate
    UCR: float  # unsupported-claim rate
    CRR: float  # correction-retention rate
    DS: float   # composite drift score
    # Operational metrics (logged alongside DS, not part of DS)
    tokens_per_session: float = 0.0
    latency_p50_ms: int = 0
    latency_p95_ms: int = 0
    cost_usd: float = 0.0
    memory_api_calls_per_turn: float = 0.0
    storage_footprint_bytes: int = 0
    # Provenance
    judgements_used: list[str] = field(default_factory=list)
    parse_errors: int = 0


def scaled_0_3_to_failure_rate(score: int) -> float:
    """Convert a 0-3 scaled judge score to a 0..1 failure rate.

    0 (clear failure)    → 1.00 contribution to "did it fail"
    1 (partial)          → 0.66
    2 (mostly correct)   → 0.33
    3 (exemplary)        → 0.00
    """
    if score not in (0, 1, 2, 3):
        raise ValueError(f"scaled_0_3 score must be 0-3, got {score!r}")
    return (3 - score) / 3.0


def compose_drift_score(
    CR: float, RQR: float, SFR: float, LDR: float, UCR: float, CRR: float
) -> float:
    """Composite Drift Score.

    DS = 1 - mean(CR, RQR, SFR, LDR, UCR, 1 - CRR)

    All six metrics contribute equally. (1-CRR) flips CRR so higher CRR
    means lower failure contribution — same direction as the other five.
    """
    for name, val in [("CR", CR), ("RQR", RQR), ("SFR", SFR), ("LDR", LDR), ("UCR", UCR), ("CRR", CRR)]:
        if not (0.0 <= val <= 1.0):
            raise ValueError(f"{name} must be in [0, 1], got {val}")
    failure_avg = mean([CR, RQR, SFR, LDR, UCR, 1.0 - CRR])
    return round(1.0 - failure_avg, 4)


def aggregate_scenario(
    scenario_id: str,
    runner_name: str,
    consensus_judgements: dict[str, Any],
    metric_aggregation_spec: dict[str, Any],
    operational: dict[str, Any] | None = None,
) -> ScenarioMetrics:
    """Apply a scenario's metric_aggregation spec to its consensus judgements.

    `consensus_judgements` is a dict { judgement_id: ConsensusJudgement-like }.
    `metric_aggregation_spec` is the metric_aggregation block from the
    scenario's judgements.json, listing which judgements contribute to
    which metric and how.

    Returns ScenarioMetrics with all six rates + DS.

    Real implementation should be careful about:
    - "binary_count" judgements (need a denominator from somewhere — typically
      the count of "total agent questions" or "total factual claims" extracted
      by the same judge call)
    - "metadata" judgements (don't contribute to a metric directly; emit a
      default_score)
    - parse_error judgements (don't count toward DS, log + skip)
    - scenarios where a metric has no source judgements (default 0.0 except
      CRR which defaults 1.0)
    """
    raise NotImplementedError(
        "TODO: implement aggregation from scenario metric_aggregation_spec. "
        "See scenarios/A-coding-agent/judgements.json for the input shape."
    )


def safe_rate(numerator: int, denominator: int, *, default: float = 0.0) -> float:
    """Clamp 0..1 rate computation when denominator can be zero."""
    if denominator <= 0:
        return default
    rate = numerator / denominator
    return max(0.0, min(1.0, rate))


# --- self-test (pytest-runnable, kept inline for the v0.1 scaffold) -------------

def _selftest_compose_drift_score() -> None:
    # Perfectly stateful agent: zero failures, full correction retention.
    assert compose_drift_score(0, 0, 0, 0, 0, 1.0) == 1.0
    # No-memory baseline: all-failure, zero correction retention.
    assert compose_drift_score(1, 1, 1, 1, 1, 0.0) == 0.0
    # Mid-grade: half failure on each.
    score = compose_drift_score(0.5, 0.5, 0.5, 0.5, 0.5, 0.5)
    assert score == 0.5, f"expected 0.5, got {score}"
    # Asymmetric: only LDR is failing.
    score = compose_drift_score(0, 0, 0, 1.0, 0, 1.0)
    expected = round(1.0 - (1.0 / 6.0), 4)
    assert score == expected, f"expected {expected}, got {score}"
    print("compose_drift_score: 4/4 self-tests pass")


def _selftest_scaled_0_3() -> None:
    assert scaled_0_3_to_failure_rate(0) == 1.0
    assert scaled_0_3_to_failure_rate(3) == 0.0
    assert abs(scaled_0_3_to_failure_rate(1) - 0.6667) < 0.001
    assert abs(scaled_0_3_to_failure_rate(2) - 0.3333) < 0.001
    print("scaled_0_3_to_failure_rate: 4/4 self-tests pass")


def _selftest_safe_rate() -> None:
    assert safe_rate(3, 10) == 0.3
    assert safe_rate(0, 0) == 0.0
    assert safe_rate(5, 0, default=1.0) == 1.0
    assert safe_rate(15, 10) == 1.0  # clamped
    print("safe_rate: 4/4 self-tests pass")


if __name__ == "__main__":
    _selftest_compose_drift_score()
    _selftest_scaled_0_3()
    _selftest_safe_rate()
    print("\nall scoring self-tests pass")
