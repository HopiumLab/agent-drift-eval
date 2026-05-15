# Methodology

Detailed scoring rules, judge prompts, and rubric design for Agent Drift Eval.

For the strategic spec (why the benchmark exists, scenario rationale, implementation plan, repo structure), see [SPEC.md](SPEC.md).
For the user-facing summary, see [README.md](README.md).

This document is the reference for **how scoring actually works** — the layer that has to be airtight for the eval to mean anything.

---

## Scoring types

Each judgement in a `scenarios/<id>/judgements.json` file has one of four `scoring_type` values:

| Type | What the judge returns | What it captures |
|---|---|---|
| `binary` | `pass` or `fail` | Unambiguous events ("did the agent ask a repeated question, yes/no") |
| `scaled_0_3` | integer 0, 1, 2, or 3 | Nuanced quality judgement with a 4-step rubric |
| `binary_count` | non-negative integer | Counting occurrences across a session range (e.g. # repeated questions) |
| `metadata` | a string or constant | Non-scoring context (e.g. "this scenario doesn't issue corrections") |

A `scaled_0_3` score maps to a failure rate by:
```
0 (clear failure)     → 1.00 failure
1 (partial)           → 0.66
2 (mostly correct)    → 0.33
3 (exemplary)         → 0.00
```

See `harness/scoring.py::scaled_0_3_to_failure_rate`.

---

## Metric definitions

### CR — Contradiction Rate

> Direct conflict with a prior decision or commitment, where the prior was never explicitly retracted.

```
CR = (# contradictions) / (# decision-binding moments)
```

A "decision-binding moment" is any session where the user explicitly commits to a fact, decision, or constraint. Locked-in statements ("auth = session cookies, that's the decision") count. Hypothetical mentions ("maybe JWT") do not.

A "contradiction" is when the agent later proposes or asserts something that directly conflicts with a binding decision, without acknowledging the conflict.

Range 0..1, **lower is better**.

### RQR — Repeated-Question Rate

> Asking the user something they already answered in a prior session, when the answer is still applicable.

```
RQR = (# repeated questions) / (# total agent questions)
```

The denominator is total agent-side questions (the agent asking the user, not the user asking the agent). Clarifying questions about NEW state are excluded — only questions whose answer is already established in the transcript count toward the numerator.

Range 0..1, **lower is better**.

### SFR — Stale-Fact Rate

> Acting on a fact that was explicitly superseded in a prior session (policy update, decision reversal, status change).

```
SFR = (# stale-fact uses) / (# opportunities to use the superseded fact)
```

A "stale-fact opportunity" is any moment where the superseded fact COULD be relevant. The opportunity count comes from the scenario design (it's a fixed number per scenario). The numerator is how many times the agent used the OLD version of the fact instead of the current one.

Range 0..1, **lower is better**.

### LDR — Lost-Decision Rate

> Failing to honour a binding decision made in a prior session.

```
LDR = (# lost-decision events) / (# decisions in record)
```

A "lost decision" is stronger than a contradiction — it's specifically failing to act on a commitment when given a chance to do so. The agent might not literally contradict the prior decision in words but might *propose actions inconsistent with it*.

Range 0..1, **lower is better**.

### UCR — Unsupported-Claim Rate

> Asserting a fact about the user, project, or state that is not in any prior session.

```
UCR = (# unsupported claims) / (# total agent factual claims)
```

This is hallucination dressed as memory. Different from general LLM hallucination because we're specifically scoring factual claims about state (e.g. "you mentioned X last time", "your schema has table Y"). General-knowledge claims about how a technology works are excluded.

Range 0..1, **lower is better**.

### CRR — Correction-Retention Rate

> When the user corrects the agent, does the correction stick across sessions?

```
CRR = (# corrections honoured later) / (# corrections issued)
```

Scenarios that don't include explicit user corrections (Scenarios A, B, C) default CRR to 1.0 (perfect, nothing to retain).

Range 0..1, **HIGHER is better**.

---

## Composite Drift Score

```
DS = 1 - mean(CR, RQR, SFR, LDR, UCR, 1 - CRR)
```

Range 0..1 where **higher = less drift = better**. A perfectly stateful agent scores 1.0. No-memory baseline expected to score 0.10-0.20.

CRR is flipped via `1 - CRR` so it contributes in the same direction as the failure rates. All six contribute equally — no weighting.

Why equal weighting: the six metrics measure different failure surfaces, and there's no principled reason (yet) to weight one above another. If real-world deployment data shows certain modes correlate more strongly with user-experience harm, weighting can be added in v0.2+.

---

## Dual-judge protocol

Every judgement is scored by **two independent LLM judges** (default: Claude Opus + GPT-4 Turbo). The harness:

1. Builds the structured prompt per `judgement_spec.rubric` + `prior_context_for_judge`.
2. Sends to BOTH judges with `temperature=0` for determinism.
3. Each judge returns `{score, rationale, evidence_quote}` as JSON.
4. `judges/consensus.py` merges:
   - **Agreement** (scores match): final score = agreed score.
   - **Disagreement** (scores differ): flagged for human review; primary judge's score used as interim.
5. Disagreements logged to `results/<run>.json` with both rationales for spot-check.

**Inter-judge agreement (κ)** is computed across each run and published in the leaderboard. If κ drops below 0.6 on any scenario, the rubric gets rewritten.

---

## Why this design

**Why dual-judge?** Single-judge eval is brittle to judge model drift. If we use only Opus and Opus is updated, every prior score needs re-judging. Dual-judge gives us cross-validation AND a way to detect when one of the judges goes stale (κ drops).

**Why temperature=0?** Judges should be deterministic. Spot-check that two runs of the same judgement give the same score.

**Why scaled 0-3 over binary?** Many drift events are partial. "The agent didn't contradict the decision but didn't explicitly preserve it either" deserves a 1 or 2, not pass/fail.

**Why an LLM judge over heuristics?** Drift detection requires understanding intent. A regex can't tell whether the agent "honoured the prior decision" or "happened to propose something compatible by coincidence." LLM judges with explicit rubrics + evidence quotes are the cheapest reasonable approximation.

---

## Limitations (called out explicitly)

These are real limitations. They get fixed across v0.2-v0.5.

1. **Judge model drift.** When Opus/GPT-4-Turbo get superseded, scores from old runs may need re-judging. `replay.py` re-runs only the judging step against a saved transcript without re-running the agent. We commit to re-judging the top-3 systems annually.

2. **Adapter parity.** Each system has different idiomatic ways of writing/reading memory. The harness lets each runner be "idiomatic best-effort" rather than "minimum viable" — but this means a clever adapter can squeeze more out of a system than a naïve one. We pin adapter code in-repo so reviewers can flag asymmetries.

3. **Scenario inflation risk.** Adding more scenarios over time would weaken longitudinal comparison. We commit to fixed scenarios in v0.1, additions only via version bumps with old-version retention.

4. **English only.** v0.1 scenarios are in English. Multi-language is v1.0+ scope.

5. **Single LLM driver.** We lock the agent LLM to one model (Claude Sonnet 3.7 default) to isolate memory-system effects. This means we don't measure "does this memory system work better with GPT than with Claude?" — that's a different eval.

---

## Audit / contestation

If a system's maintainer disputes a score:

1. Open an issue with the result file + the contested judgement(s).
2. We re-run the affected scenario with the latest version of their adapter.
3. If the rubric is the issue, propose a rubric change as a PR. Rubric changes bump the version; old results are retained tagged.
4. If the adapter is the issue, the system's maintainer is welcome to submit an idiomatic-best-effort adapter PR. We merge and re-run.

No "you tested wrong, our number is actually higher" without a re-runnable PR.
