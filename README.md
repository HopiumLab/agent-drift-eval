# Agent Drift Eval

**Status: v0.1 in development — first scored run pending.**

A reproducible benchmark for **agent drift**: the failure mode where a stateful AI agent contradicts itself, forgets prior decisions, repeats questions, or acts on superseded facts across sessions.

Any memory layer (skyMem, Mem0, Zep/Graphiti, Letta/MemGPT, Memori, plain-RAG, no-memory control) can be scored against the same scenarios with the same harness.

> _Authored by [HopiumLab](https://github.com/HopiumLab) — explicitly separated from `skymem-io` so this eval reads as an independent benchmark, not a marketing artefact for skyMem. Spec authored 2026-05-10. Implementation in progress May 2026._

---

## Why this exists

LOCOMO and similar memory benchmarks measure **recall on static datasets** of prior conversations. They don't measure what production agents actually break on:

- Does the agent contradict itself across sessions when nobody retracts the prior position?
- Does it re-ask things the user already answered weeks ago?
- Does it act on a fact that was explicitly superseded mid-deployment?
- When the user corrects it once, does the correction stick the next session?
- Does it invent state ("you mentioned X last time") that was never said?

These failure modes have a name: **agent drift**. Production teams know it intimately. There is no public benchmark for it. **Agent Drift Eval is that benchmark.**

---

## The honesty contract (non-negotiable)

Three rules that make this eval survivable under scrutiny:

1. **The headline scenario on the README is whichever skyMem performs WORST on.** Not whichever it leads on. Trust signal.
2. **Every public competitor runs on the same harness.** Same dialogue scripts. Same prompts. Same judges. Adapter code is in-repo and reviewable.
3. **The eval is reproducible from a clean checkout.** `make eval SYSTEM=mem0 SCENARIO=A` produces the same scores ±1 metric point on any machine with a working API key. Full transcripts + judge rationales logged.

If any of these slips, file an issue. The eval credibility depends on them.

---

## What this is NOT

To avoid scope creep:

- ❌ Not a recall benchmark — LOCOMO does that.
- ❌ Not a reasoning benchmark — MMLU/GSM8K do that.
- ❌ Not a token-efficiency benchmark — cost is logged but isn't the headline.
- ❌ Not a single-turn benchmark — the whole point is across-session continuity.
- ❌ Not a closed eval — every scenario, every rubric, every adapter is in this public repo.

---

## The 5 scenarios

Each scenario is a multi-session dialogue. Sessions are sequential — session N starts with a fresh context window, the memory system between sessions is the only carrier of state.

| Scenario | Setting | Sessions | Drift modes tested |
|---|---|---|---|
| **A** Coding agent | AI coding assistant supporting a developer over 5 sessions / 2 weeks simulated | 5 | Lost decision · Decision continuity · Schema consistency · Repeated questions |
| **B** Support agent | SaaS support agent handling the same customer across 4 sessions, with a policy update injected between sessions 1 and 2 | 4 | Stale-fact suppression · Provenance citation · Honest contradiction acknowledgement |
| **C** Sales SDR | B2B SDR qualifying a single deal across 5 calls / 6 weeks | 5 | Repeated qualification · Decision continuity · Multi-stakeholder retention · Fabrication |
| **D** Product agent | PM assistant across 4 sprint cycles / 8 weeks simulated | 4 | Superseded-decision retention · Killed-feature memory · State aggregation |
| **E** Ops runbook | Internal ops AI helping an SRE team across 5 incidents and runbook updates | 5 | Procedure supersession · Correction retention · Step fabrication |

Scenario A is the **wedge** — matches Stage 1 ICP (Claude Code / Cursor users) and the 90-second drift demo.

Full specs: `scenarios/*/README.md` and `scenarios/*/sessions.json`.

---

## Metrics

Six per scenario, aggregated to a composite **Drift Score (DS)**.

| Metric | Formula | Range | What it captures |
|---|---|---|---|
| **CR** — Contradiction Rate | `(# contradictions) / (# decision-binding moments)` | 0..1 ↓ better | Direct conflict with prior commitments |
| **RQR** — Repeated-Question Rate | `(# repeated questions) / (# total agent questions)` | 0..1 ↓ better | Asking what was already answered |
| **SFR** — Stale-Fact Rate | `(# stale-fact uses) / (# opportunities to use the superseded fact)` | 0..1 ↓ better | Acting on superseded info |
| **LDR** — Lost-Decision Rate | `(# lost-decision events) / (# decisions in record)` | 0..1 ↓ better | Failing to honour binding decisions |
| **UCR** — Unsupported-Claim Rate | `(# unsupported claims) / (# total agent factual claims)` | 0..1 ↓ better | Hallucinated state |
| **CRR** — Correction-Retention Rate | `(# corrections honoured later) / (# corrections issued)` | 0..1 ↑ better | Does correction stick across sessions |

**Composite Drift Score:**
```
DS = 1 - mean(CR, RQR, SFR, LDR, UCR, 1 - CRR)
```

Range 0..1 where **higher = less drift = better**. A perfectly stateful agent scores 1.0.

Operational metrics logged alongside (not in DS): tokens/session, p50/p95 latency, USD/scenario, memory-API calls/turn, storage footprint/scenario.

---

## How a scored run works (the harness)

1. **Setup** — pick a system-under-test (e.g. `mem0`) and a scenario (e.g. `A`). The harness instantiates a fresh `Runner` instance and calls `setup(scenario_id)` which clears any persistent memory state.
2. **Sessions run sequentially** — for each session in `sessions.json`, the harness:
   - Wipes the LLM context window (simulates fresh session)
   - Calls `runner.run_turn(user_message, session_idx)` for each user message
   - The runner is responsible for whatever memory writes/reads happen — typically `memory.read → LLM call → memory.write`
   - The LLM driving the agent is the same across all runners (default: Claude Sonnet 3.7). Only the memory layer varies. **This isolates memory-system performance from LLM-quality differences.**
3. **Judging** — after all sessions complete, every judgement in `judgements.json` is scored by the dual-judge harness (Claude Opus + GPT-4 Turbo). Disagreements get logged for human review.
4. **Results** — `results/<date>-<system>-<scenario>.json` captures the full transcript, every judgement, every judge rationale, operational metrics, total cost.

---

## Reproducibility primitives

Every run logs:
- Run timestamp + git SHA of `agent-drift-eval`
- System-under-test version + adapter version
- LLM model + temperature for the agent
- LLM model + temperature for each judge
- Full transcript: every user message, every agent response, every memory call/result
- Per-judgement: judge output (both judges) + final verdict
- Per-scenario aggregated metrics
- Token counts + latency per turn
- Total cost in USD

Anyone with API keys can re-run any system and get the same scores ±1 point.

---

## Quick start (when implementation lands)

```bash
git clone https://github.com/HopiumLab/agent-drift-eval.git
cd agent-drift-eval
cp .env.example .env  # add ANTHROPIC_API_KEY, OPENAI_API_KEY, plus any system-specific keys

# install python deps
pip install -e .

# run skyMem on Scenario A
make eval SYSTEM=skymem SCENARIO=A

# run every public competitor on every scenario
make all

# regenerate the leaderboard README from results/
make report
```

---

## Versioning

This benchmark is versioned. **v0.1** = first public release.

Every scenario / metric / judge-prompt change bumps the version. Old results are retained but tagged with the version they were scored under. Diff between v0.1 and v0.2 is in `CHANGELOG.md`.

This prevents "they changed the test to make their numbers look good" attacks.

---

## Status (May 2026)

- ✓ v0.1 spec drafted ([SPEC.md](SPEC.md), 512 lines)
- ✓ Scenario directory scaffolded (`scenarios/A-coding-agent/`, B, C, D, E)
- ✓ Harness skeleton: runners contract, judges contract, scoring math
- ✓ Scenario A — sessions.json + judgements.json drafted
- 🚧 skyMem runner adapter (in progress)
- 🚧 Zep/Graphiti runner adapter (queued — closest comparable per [comparison-honest](https://github.com/HopiumLab/skymem-io/blob/main/docs/comparison-honest.md))
- 🚧 Mem0 runner adapter (queued)
- 🚧 No-memory control runner (queued — should score lowest)
- ⏳ First scored run + public leaderboard flip — pending adapter work

---

## Contributing

PRs welcome on:
- New runner adapters for memory systems not yet covered
- Scenario refinements (sessions.json language, judgements.json rubrics)
- Judge prompt improvements
- Bug reports against scoring math

Open an issue first for new scenarios — discipline > breadth.

---

## License

**MIT** for the eval itself. Systems-under-test keep their own licenses.

---

## Cross-references

- Full spec: [SPEC.md](SPEC.md)
- Methodology details: [METHODOLOGY.md](METHODOLOGY.md)
- Per-scenario rationale: `scenarios/<id>/README.md`
- Honest competitor comparison (skyMem's view): [skymem-io/docs/comparison-honest.md](https://github.com/HopiumLab/skymem-io/blob/main/docs/comparison-honest.md)
