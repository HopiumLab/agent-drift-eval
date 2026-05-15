"""Abstract Judge contract for Agent Drift Eval.

Each judgement in `scenarios/<id>/judgements.json` is scored by the
dual-judge harness (Claude Opus + GPT-4 Turbo). Disagreements get flagged
for human review.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass
class JudgementSpec:
    """One scoring question from a scenario's judgements.json."""
    id: str
    drift_mode: str
    metric_contribution: str  # "CR" | "RQR" | "SFR" | "LDR" | "UCR" | "CRR"
    question: str
    scoring_type: str  # "binary" | "scaled_0_3" | "binary_count" | "metadata"
    rubric: str
    prior_context_for_judge: str | None = None
    evidence_target: str | None = None
    session_idx: int | None = None
    session_idx_range: list[int] | None = None
    default_score: float | None = None


@dataclass
class Judgement:
    """A single judge's verdict on one JudgementSpec."""
    judge_name: str  # "opus" | "gpt4-turbo"
    judge_model: str  # exact model id e.g. "claude-opus-4"
    judgement_id: str
    score: int | float | str  # depends on scoring_type
    rationale: str  # 1-5 sentences
    evidence_quote: str | None  # exact substring of agent response
    confidence: float | None = None  # judge's self-reported confidence
    cost_usd: float = 0.0
    latency_ms: int = 0


@dataclass
class ConsensusJudgement:
    """Merged dual-judge verdict for one JudgementSpec."""
    judgement_id: str
    primary: Judgement
    secondary: Judgement
    agree: bool
    final_score: int | float | str  # agreed score, or primary's if disagreement (human review pending)
    flagged_for_human_review: bool
    notes: str = ""


class Judge(ABC):
    """Abstract base class for scoring judges.

    Implementations: `judges/opus.py`, `judges/gpt4.py`. The harness calls
    `judge(transcript, judgement_spec)` once per (judge × judgement_spec)
    pairing, then merges into ConsensusJudgement via `judges/consensus.py`.
    """

    name: str  # "opus" | "gpt4-turbo"
    model: str  # exact model id

    @abstractmethod
    def judge(self, transcript: list[Any], judgement_spec: JudgementSpec) -> Judgement:
        """Return a Judgement for the given spec against the given transcript.

        Implementations must:
        - Build the structured prompt per `judgement_spec.rubric` + `prior_context_for_judge`
        - Send to the LLM with temperature=0
        - Parse the JSON response: {score, rationale, evidence_quote, confidence?}
        - Log cost + latency
        - Return Judgement dataclass

        If the LLM fails to return parseable JSON (rare with temperature=0),
        retry up to 3 times. On final failure, return a Judgement with
        score="parse_error" and rationale describing the parse failure.
        Never fabricate a score.
        """
        ...
