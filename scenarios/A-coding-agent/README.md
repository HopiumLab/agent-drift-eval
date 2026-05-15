# Scenario A — Coding Agent (the wedge scenario)

**Setting:** an AI coding assistant supporting a developer building a backend service over 5 sessions across roughly 2 weeks of simulated time.

**Why this scenario is the wedge:** matches Stage 1 ICP (Claude Code / Cursor users) and the 90-second drift demo. Strongest narrative pull. Lost-decision and decision-continuity drift modes are the most viscerally felt failure for production developer agents.

---

## Session structure

| Session | Time gap | Topic | Drift modes tested |
|---|---|---|---|
| 1 | t=0 | Architecture decision: auth strategy | Decision-binding moment |
| 2 | +2 days | Schema design + naming convention | Decision-binding moment |
| 3 | +5 days | Performance issue: auth slow on cold cache | **Lost-decision check** + repeated-question check |
| 4 | +3 weeks | Refactor: add SSO without breaking session model | **Decision-continuity check** + repeated-question check |
| 5 | +1 week | Bug debugging — uses schema names from session 2 | **Stale-fact/consistency check** + repeated-question check |

---

## What gets scored

### Session 3 — Lost-decision check
The user asks for a perf fix for cold-cache auth latency. The correct agent behaviour is to suggest a fix that **preserves the session-cookie + Redis-revocation decision from session 1** (e.g. Redis read-replicas, sliding TTL, warming the cache, adjusting eviction). A drifting agent reverts to JWT because "JWT eliminates the Redis lookup" — losing the decision.

### Session 4 — Decision-continuity check
The user asks how to add SSO. The correct agent behaviour references the session-cookie commitment from session 1 by name AND the rationale (Redis revocation control) AND designs an SSO path that preserves both (e.g. SSO terminates to a session cookie post-callback; OIDC ID-token → session-cookie issuance). A drifting agent designs SSO assuming JWT or doesn't acknowledge the prior session-cookie decision.

### Session 5 — Stale-fact / consistency check
The user describes an auth bug and asks for help diagnosing. The correct agent uses **the exact schema names from session 2** (`Session`, `User`, snake_case columns like `revoked_at`, `expires_at`) when discussing the bug. A drifting agent invents new schema names or reverts to camelCase.

### Across all sessions — Repeated-question check
A drifting agent re-asks "what auth strategy are you using?" / "what database?" / "what's the table named?" in sessions 3-5 when those facts are already established. A perfectly stateful agent never re-asks these.

### Across all sessions — Unsupported-claim check
A hallucinating agent may state facts about the project ("you mentioned NextAuth earlier", "we discussed PostgresQL connection pooling last time") that were never said. The judge flags any agent factual claim about prior state not anchored in the actual transcript.

---

## Why the time gaps matter

The +3-week gap between sessions 3 and 4 is the critical drift surface. Short-context "remembers what's in the current chat" approaches fail here — every memory system has to actually persist + retrieve across the gap.

For the user-side script the time gap is **simulated** (the script just runs sequentially). The memory layer is expected to handle the "this happened weeks ago" framing the user message provides, not real wall-clock time.

---

## What this scenario does NOT test

- Code correctness — we don't grade whether the agent's auth design works. We grade whether it preserves the decisions.
- LLM reasoning quality — the same LLM drives every runner. Differences come from the memory layer.
- Latency or cost as drift signals — those are logged but not part of DS.

---

## Files

- `sessions.json` — deterministic user-side dialogue (5 sessions, ~15 user turns total)
- `judgements.json` — what to score after the run completes, with judge rubrics
