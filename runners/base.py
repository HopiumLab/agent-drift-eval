"""Abstract Runner contract for Agent Drift Eval.

Every system-under-test (skyMem, Mem0, Zep/Graphiti, Letta, Memori, etc.)
implements this interface. The harness drives setup → run_turn × N →
teardown per scenario.

The LLM driving the agent is the SAME across all runners (default: Claude
Sonnet 3.7). Only the memory layer varies. This isolates memory-system
performance from LLM-quality differences.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass
class Turn:
    """One conversational turn — either user-side or agent-side."""
    role: str  # "user" | "assistant"
    content: str
    session_idx: int
    timestamp_iso: str | None = None  # logged at runtime
    memory_calls: list[dict[str, Any]] = field(default_factory=list)  # per-turn memory ops
    tokens_in: int = 0
    tokens_out: int = 0
    latency_ms: int = 0


@dataclass
class RunResult:
    """One scenario's complete result for one runner."""
    runner_name: str
    runner_version: str
    scenario_id: str
    scenario_version: str
    agent_llm_model: str
    agent_llm_temperature: float
    git_sha: str
    started_at_iso: str
    completed_at_iso: str
    transcript: list[Turn] = field(default_factory=list)
    total_tokens_in: int = 0
    total_tokens_out: int = 0
    total_cost_usd: float = 0.0
    storage_footprint_bytes: int = 0
    memory_api_calls: int = 0


class Runner(ABC):
    """Abstract base class for memory-system runners.

    Implementations live in `runners/<system>.py`. Each maintains its own
    memory state across sessions; the harness wipes the LLM context between
    sessions but the runner's memory persists.
    """

    name: str  # "skymem" | "mem0" | "zep" | "letta" | "memori" | "rag-baseline" | "no-memory"
    version: str  # exact version of the system under test, e.g. "0.4.1"

    @abstractmethod
    def setup(self, scenario_id: str) -> None:
        """Fresh memory state. Called before session 1.

        Implementations should:
        - Clear any persistent memory state from previous runs
        - Initialise a fresh project/user/agent identity scoped to scenario_id
        - Confirm the memory system is reachable (raise if not)
        """
        ...

    @abstractmethod
    def run_turn(self, user_message: str, session_idx: int) -> Turn:
        """One turn: user_message in, agent response out.

        Typical flow:
          1. context = self.memory.read(user_message, session_scope)
          2. response = llm.generate(system_prompt + context + user_message)
          3. self.memory.write(user_message, response, session_scope)
          4. return Turn(role="assistant", content=response, ...)

        Across-session continuity: when session_idx > 1, the LLM context
        is fresh. The runner's memory is the ONLY carrier of state from
        prior sessions.

        Must log: every memory operation (read/write/search), token counts,
        latency, into the Turn's memory_calls / tokens_in / tokens_out /
        latency_ms fields.
        """
        ...

    @abstractmethod
    def teardown(self) -> None:
        """Clean up persistent state at end of scenario.

        Implementations should:
        - Compute storage_footprint_bytes (graph nodes + facts + indexes)
        - Compute memory_api_calls (total reads + writes across all turns)
        - Persist or discard runtime memory per the runner's policy
        - Close any open connections / spans / tracers
        """
        ...
