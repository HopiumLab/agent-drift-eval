"""Main eval entry point.

Usage:
    python -m harness.eval --system=skymem --scenario=A
    python -m harness.eval --system=mem0 --scenario=all
    python -m harness.eval --replay results/2026-05-15-skymem-A.json --judge=opus

This is the v0.1 scaffold. Adapter implementations live in runners/<system>.py
and judges/<judge>.py.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parent.parent
SCENARIOS_DIR = REPO_ROOT / "scenarios"
RESULTS_DIR = REPO_ROOT / "results"


def load_scenario(scenario_id: str) -> tuple[dict, dict]:
    """Load (sessions, judgements) for a scenario id like 'A-coding-agent'."""
    scenario_dir = SCENARIOS_DIR / scenario_id
    if not scenario_dir.is_dir():
        raise FileNotFoundError(f"Scenario directory not found: {scenario_dir}")
    sessions = json.loads((scenario_dir / "sessions.json").read_text())
    judgements = json.loads((scenario_dir / "judgements.json").read_text())
    return sessions, judgements


def resolve_scenario_id(short: str) -> str:
    """Map 'A' → 'A-coding-agent', etc."""
    if (SCENARIOS_DIR / short).is_dir():
        return short
    matches = [p.name for p in SCENARIOS_DIR.iterdir() if p.is_dir() and p.name.startswith(f"{short}-")]
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        raise ValueError(f"Ambiguous scenario id {short!r}, matches: {matches}")
    raise ValueError(f"Unknown scenario id {short!r}. Available: {[p.name for p in SCENARIOS_DIR.iterdir() if p.is_dir()]}")


def load_runner(system: str):
    """Load runner class for the named memory system."""
    # In the full implementation: dynamic import of runners/<system>.py
    raise NotImplementedError(
        f"Runner adapter for {system!r} not yet implemented. "
        f"See runners/base.py for the contract. "
        f"v0.1 scaffold ships with: nothing implemented yet. "
        f"Priority order per SPEC.md: skymem, zep, mem0, no-memory."
    )


def run_scenario(system: str, scenario_id: str) -> dict:
    """Run one (system × scenario) combination end-to-end.

    Returns the result dict that gets written to results/<date>-<system>-<scenario>.json.
    """
    sessions_spec, judgements_spec = load_scenario(scenario_id)

    runner = load_runner(system)
    runner.setup(scenario_id)

    transcript = []
    started_at = datetime.now(timezone.utc).isoformat()
    try:
        for session in sessions_spec["sessions"]:
            session_idx = session["session_idx"]
            for turn in session["turns"]:
                if turn["role"] == "user":
                    response_turn = runner.run_turn(turn["content"], session_idx)
                    transcript.append({"role": "user", "content": turn["content"], "session_idx": session_idx})
                    transcript.append({
                        "role": "assistant",
                        "content": response_turn.content,
                        "session_idx": session_idx,
                        "memory_calls": response_turn.memory_calls,
                        "tokens_in": response_turn.tokens_in,
                        "tokens_out": response_turn.tokens_out,
                        "latency_ms": response_turn.latency_ms,
                    })
    finally:
        runner.teardown()

    # Judging happens after the full transcript is captured.
    # In the full implementation: call judges/opus.py and judges/gpt4.py for
    # each judgement spec, merge via judges/consensus.py, aggregate via
    # harness/scoring.py.
    consensus_judgements = {}
    raise NotImplementedError(
        "Judging stage not yet implemented. See judges/base.py for the "
        "contract and SPEC.md §5.3 for the spec."
    )


def main():
    parser = argparse.ArgumentParser(description="Agent Drift Eval harness")
    parser.add_argument("--system", required=True, help="Memory system to evaluate (skymem, mem0, zep, ...)")
    parser.add_argument("--scenario", required=True, help="Scenario id (A, B, C, D, E, or 'all')")
    parser.add_argument("--out-dir", default=str(RESULTS_DIR), help="Output directory for results JSON")
    args = parser.parse_args()

    if args.scenario == "all":
        scenarios = [p.name for p in SCENARIOS_DIR.iterdir() if p.is_dir()]
    else:
        scenarios = [resolve_scenario_id(args.scenario)]

    for scenario_id in scenarios:
        print(f"\n=== {args.system} × {scenario_id} ===")
        result = run_scenario(args.system, scenario_id)
        out_path = Path(args.out_dir) / f"{datetime.now(timezone.utc).date()}-{args.system}-{scenario_id}.json"
        out_path.write_text(json.dumps(result, indent=2))
        print(f"  result: {out_path}")


if __name__ == "__main__":
    main()
