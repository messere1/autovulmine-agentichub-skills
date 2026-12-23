#!/usr/bin/env python3
"""Runnable openJiuwen 0.1.21 v1 Dynamic Repair Swarm SwarmSkill template.

Showcases AutoVulMine's full Repair Swarm v1 pattern completely offline:
- Adaptive Leader Blueprint (Tier 1 / Tier 2 / Tier 3 worker selection)
- Monotonic-seq Shared Board (`#seq` citations, atomic `swarm_board.jsonl`)
- `@mention` zero-poll Doorbell (`InProcessMessager` + `interaction.router` + `asyncio.Event`)
- Parallel Fixers (`minimal-fixer` + `defensive-fixer`)
- Independent Verifier & Deterministic Arbitrator + `BranchComponent` Round-2 reflection
- Notify-only HITS Inbox (`HumanAgentInbox` availability probe + `@human` handoff)
- `JiuwenMemory==0.2.1` (`LocalMemoryAPI` via `asyncio.to_thread`),
  `SharedMemoryManager` (`TEAM_MEMORY.md`), `security_mask.mask_complete`,
  and `OtelWorkflowHandler` (`otel_spans.json`).
"""

from __future__ import annotations

import argparse
import asyncio
import importlib.metadata
import json
import re
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from jiuwen_memory.api.memory_api import Context, DisclosureLevel
from jiuwen_memory.api.memory_api_impl.assembly import assemble, new_request_context
from jiuwen_memory.common.security.types import AuthContext, Surface
from jiuwen_memory.common.type_def import Scope
from openjiuwen.agent_teams.interaction.human_agent_inbox import HumanAgentInbox
from openjiuwen.agent_teams.interaction.router import parse_mention
from openjiuwen.agent_teams.memory.shared_memory import SharedMemoryManager
from openjiuwen.agent_teams.messager.base import MessagerTransportConfig
from openjiuwen.agent_teams.messager.inprocess import InProcessMessager
from openjiuwen.agent_teams.schema.events import EventMessage, TeamTopic
from openjiuwen.core.session.constants import WORKFLOW_EXECUTE_TIMEOUT
from openjiuwen.core.session.workflow import create_workflow_session
from openjiuwen.core.workflow import BranchComponent, Workflow
from openjiuwen.core.workflow.base import WorkflowCard
from openjiuwen.core.workflow.components.component import WorkflowComponent
from openjiuwen.core.workflow.components.flow.end_comp import End
from openjiuwen.core.workflow.components.flow.start_comp import Start
from openjiuwen.extensions.tracer_otel import OtelTracerConfig, OtelWorkflowHandler
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from security_mask import mask_complete

WORKFLOW_TIMEOUT_SECONDS = 300.0
_MASK_PATTERNS = [
    r"(?i)(?:api[_-]?key|secret[_-]?key|password|token)\s*[:=]\s*['\"]?[A-Za-z0-9._/+=-]{8,}['\"]?",
    r"\b(?:postgres(?:ql)?|mysql|redis)://[^/\s:@]+:[^/\s@]+@[^\s'\"]+",
]
_INLINE_MENTION_RE = re.compile(r"(?<![A-Za-z0-9_])@([A-Za-z0-9_-]+)")


def _extract_mentions(text: str) -> list[str]:
    found: list[str] = []
    parsed = parse_mention(text.strip())
    if parsed and parsed[0]:
        found.append(parsed[0].lstrip("@"))
    for m in _INLINE_MENTION_RE.finditer(text):
        tok = m.group(1)
        if tok not in found:
            found.append(tok)
    return found


@dataclass
class SwarmBoardEntry:
    seq: int
    agent: str
    role: str
    content: str
    mentions: list[str]
    redacted: bool


class MiniSharedBoard:
    """Monotonic-seq board with security_mask redaction and @mention doorbell events."""

    def __init__(self, jsonl_path: Path | None = None) -> None:
        self._jsonl_path = jsonl_path
        self._entries: list[SwarmBoardEntry] = []
        self._doorbell: dict[str, asyncio.Event] = {}
        self.masked_count: int = 0

    def register_member(self, name: str) -> None:
        self._doorbell[name] = asyncio.Event()

    def post(self, agent: str, role: str, content: str) -> SwarmBoardEntry:
        masked = mask_complete(content, _MASK_PATTERNS)
        redacted = masked != content
        if redacted:
            self.masked_count += 1
        mentions = _extract_mentions(masked)
        entry = SwarmBoardEntry(
            seq=len(self._entries) + 1,
            agent=agent,
            role=role,
            content=masked,
            mentions=mentions,
            redacted=redacted,
        )
        self._entries.append(entry)
        for target in mentions:
            if target == "all":
                for name, ev in self._doorbell.items():
                    if name != agent:
                        ev.set()
            elif target in self._doorbell and target != agent:
                self._doorbell[target].set()
        if self._jsonl_path is not None:
            self._jsonl_path.parent.mkdir(parents=True, exist_ok=True)
            with self._jsonl_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(entry.__dict__, ensure_ascii=False) + "\n")
        return entry

    def to_dicts(self) -> list[dict[str, Any]]:
        return [e.__dict__ for e in self._entries]


@dataclass
class SwarmCandidate:
    candidate_id: str
    author: str
    round_index: int
    diff_lines: int
    business_passed: bool
    security_passed: bool
    git_apply_clean: bool = True

    def score(self) -> float:
        if not (self.business_passed and self.security_passed):
            return 0.0
        return round(100.0 + (20.0 if self.git_apply_clean else 0.0) - min(15.0, self.diff_lines * 0.2), 3)


def _select_tier(vuln_type: str) -> tuple[int, list[str]]:
    vt = vuln_type.strip().lower()
    if vt in ("multi_hunk", "multi_hunk_zip_extract"):
        return 3, ["minimal-fixer", "defensive-fixer", "failure-analyst", "verifier"]
    if vt in ("cmdi", "ssrf", "idor", "deserialization"):
        return 2, ["minimal-fixer", "defensive-fixer", "verifier"]
    return 1, ["minimal-fixer", "verifier"]


@dataclass
class SwarmRunState:
    session_id: str
    vuln_type: str
    tier: int
    workers: list[str]
    simulate_round1_pass: bool = False
    repair_round: int = 1
    needs_refinement: bool = False
    status: str = "running"
    winner: SwarmCandidate | None = None
    candidates: list[SwarmCandidate] = field(default_factory=list)
    memory_hits_before: int = 0
    memory_hits_after: int = 0
    executed_stages: list[str] = field(default_factory=list)
    transport_published: int = 0


def _init_memory() -> tuple[Any, Scope, Any]:
    api = assemble()
    scope = Scope(org="autovulmine_swarm", agent="repair_rehearsal_v2")
    security = new_request_context(AuthContext(actor=scope), surface=Surface.INTERNAL)
    return api, scope, security


def _init_otel(session_id: str) -> tuple[OtelWorkflowHandler, TracerProvider, InMemorySpanExporter]:
    config = OtelTracerConfig(
        tracer_name="repair_rehearsal_swarm.v2.otel",
        exporter_type="console",
        service_name="repair-rehearsal-swarm",
        sample_rate=1.0,
        redaction_enabled=True,
        global_instrument_enable=False,
    )
    exporter = InMemorySpanExporter()
    provider = TracerProvider(resource=Resource.create({"service.name": config.service_name}))
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    handler = OtelWorkflowHandler(
        otel_tracer=provider.get_tracer(config.tracer_name),
        config=config,
        trace_id=uuid.uuid4().hex,
    )
    handler.set_session_id(session_id)
    return handler, provider, exporter


async def run_dynamic_repair_swarm(
    vuln_type: str,
    *,
    simulate_round1_pass: bool = False,
    output_dir: Path | None = None,
) -> dict[str, Any]:
    """Run the full v1 Dynamic Repair Swarm template on openjiuwen==0.1.21."""
    session_id = f"swarm-{uuid.uuid4().hex[:8]}"
    tier, workers = _select_tier(vuln_type)
    state = SwarmRunState(
        session_id=session_id,
        vuln_type=vuln_type,
        tier=tier,
        workers=workers,
        simulate_round1_pass=simulate_round1_pass,
    )
    board_path = (Path(output_dir) / "swarm_board.jsonl") if output_dir else None
    board = MiniSharedBoard(jsonl_path=board_path)
    for w in ["leader", "human", *workers]:
        board.register_member(w)

    # Real openjiuwen.agent_teams.messager.inprocess.InProcessMessager transport
    cfg = MessagerTransportConfig(
        backend="inprocess",
        team_name=f"repair-swarm-{session_id}",
        node_id=session_id,
    )
    messager = InProcessMessager(config=cfg)
    await messager.start()
    board_topic = TeamTopic.MESSAGE.build(session_id, cfg.team_name)

    async def _on_bus_msg(_event_msg: Any) -> None:
        state.transport_published += 1

    await messager.subscribe(board_topic, _on_bus_msg)

    async def _post_board(agent: str, role: str, content: str) -> SwarmBoardEntry:
        entry = board.post(agent, role, content)
        await messager.publish(
            board_topic,
            EventMessage(event_type="swarm_board_post", payload=entry.__dict__, sender_id=agent),
        )
        return entry

    mem_api, mem_scope, mem_sec = _init_memory()
    otel_handler, otel_provider, otel_exporter = _init_otel(session_id)
    wf_invoke_id = f"wf:{session_id}"

    await otel_handler.on_call_start(
        invoke_id=wf_invoke_id,
        metadata={"workflow_id": session_id, "workflow_name": "repair_rehearsal_swarm_v2", "workflow_version": "2.0"},
        inputs={"vuln_type": vuln_type, "tier": tier},
    )

    async def _trace_stage(name: str, coro_fn) -> dict[str, Any]:
        stage_id = f"stage:{len(state.executed_stages) + 1}:{name}"
        await otel_handler.on_call_start(
            invoke_id=stage_id,
            metadata={"component_id": stage_id, "component_name": name, "component_type": "SwarmStage"},
            inputs={"round": state.repair_round, "tier": state.tier},
            parent_node_id=wf_invoke_id,
        )
        out = await coro_fn()
        state.executed_stages.append(name)
        await otel_handler.on_call_done(invoke_id=stage_id, outputs=out)
        return out

    class LeaderBlueprintComp(WorkflowComponent):
        async def invoke(self, inputs, session, context):
            async def _do() -> dict[str, Any]:
                res = await asyncio.to_thread(
                    mem_api.search,
                    f"{state.vuln_type} parameterized allowlist remediation",
                    Context(scope=mem_scope),
                    security=mem_sec,
                    top_k=3,
                    disclosure=DisclosureLevel.L2,
                )
                state.memory_hits_before = len(getattr(res, "items", []) or [])
                entry = await _post_board(
                    "leader",
                    "leader",
                    f"Blueprint Tier-{state.tier} for {state.vuln_type}: spawning {state.workers}. @minimal-fixer start Round 1.",
                )
                return {"tier": state.tier, "workers": state.workers, "blueprint_seq": entry.seq}

            return await _trace_stage("leader_blueprint", _do)

    class ParallelFixersAndVerifierComp(WorkflowComponent):
        async def invoke(self, inputs, session, context):
            async def _do() -> dict[str, Any]:
                if state.simulate_round1_pass:
                    c1 = SwarmCandidate("r1-min", "minimal-fixer", 1, diff_lines=6, business_passed=True, security_passed=True)
                    state.candidates.append(c1)
                    if state.tier >= 2:
                        c2 = SwarmCandidate("r1-def", "defensive-fixer", 1, diff_lines=18, business_passed=True, security_passed=True)
                        state.candidates.append(c2)
                    winner = sorted(state.candidates, key=lambda c: (-c.score(), c.diff_lines))[0]
                    state.winner = winner
                    state.needs_refinement = False
                    state.status = "awaiting_approval"
                    await _post_board(
                        "verifier",
                        "verifier",
                        f"@leader Round 1 arbitration winner={winner.candidate_id} (score={winner.score()}) from {len(state.candidates)} candidate(s).",
                    )
                    return {"round": 1, "winner": winner.candidate_id, "score": winner.score()}

                # Round 1 fails with synthetic credential in failure log -> security_mask redacts before board post
                c_fail = SwarmCandidate("r1-min", "minimal-fixer", 1, diff_lines=8, business_passed=True, security_passed=False)
                state.candidates.append(c_fail)
                await _post_board(
                    "verifier",
                    "verifier",
                    "@minimal-fixer Round 1 candidate r1-min rejected citing #1: PoC still triggers; "
                    "debug_dsn=postgres://demo_user:DUMMY_PASS_987654@localhost/app "
                    "api_key=TEST_DEMO_TOKEN_ABCDEF123456",
                )
                state.needs_refinement = True
                return {"round": 1, "passed": False, "needs_refinement": True}

            return await _trace_stage("rehearsing", _do)

    class RefiningSwarmComp(WorkflowComponent):
        async def invoke(self, inputs, session, context):
            async def _do() -> dict[str, Any]:
                state.repair_round = 2
                c_min = SwarmCandidate("r2-min", "minimal-fixer", 2, diff_lines=7, business_passed=True, security_passed=True)
                round2 = [c_min]
                if state.tier >= 2:
                    round2.append(
                        SwarmCandidate("r2-def", "defensive-fixer", 2, diff_lines=22, business_passed=True, security_passed=True)
                    )
                state.candidates.extend(round2)
                winner = sorted(round2, key=lambda c: (-c.score(), c.diff_lines))[0]
                state.winner = winner
                state.needs_refinement = False
                state.status = "awaiting_approval"
                await _post_board(
                    "verifier",
                    "verifier",
                    f"@leader Round 2 arbitration winner={winner.candidate_id} by {winner.author} (score={winner.score()}) citing #2.",
                )
                return {"round": 2, "winner": winner.candidate_id, "score": winner.score()}

            return await _trace_stage("refining", _do)

    class HitsInboxComp(WorkflowComponent):
        async def invoke(self, inputs, session, context):
            async def _do() -> dict[str, Any]:
                winner = state.winner
                inbox_available = HumanAgentInbox is not None
                entry = await _post_board(
                    "inbox-bridge",
                    "system",
                    f"@human Verified winner ready for approval: {winner.candidate_id if winner else 'none'} "
                    f"(score={winner.score() if winner else 0.0}). Notify-only; approve via HTTP /approve.",
                )
                return {"notify_only": True, "human_agent_inbox_sdk": inbox_available, "seq": entry.seq}

            return await _trace_stage("hits_inbox", _do)

    workflow = Workflow(card=WorkflowCard(id=session_id, name="repair-rehearsal-swarm-v2"))
    workflow.set_start_comp("start", Start())
    workflow.add_workflow_comp("leader_blueprint", LeaderBlueprintComp(), max_retries=0)
    workflow.add_workflow_comp("rehearsing", ParallelFixersAndVerifierComp(), max_retries=0)

    router = BranchComponent()
    router.add_branch(lambda: bool(state.needs_refinement), ["refining"], branch_id="refine")
    router.add_branch(lambda: not bool(state.needs_refinement), ["hits_inbox"], branch_id="handoff")
    workflow.add_workflow_comp("round_router", router, max_retries=0)
    workflow.add_workflow_comp("refining", RefiningSwarmComp(), max_retries=0)
    workflow.add_workflow_comp("hits_inbox", HitsInboxComp(), max_retries=0)
    workflow.set_end_comp("end", End())

    workflow.add_connection("start", "leader_blueprint")
    workflow.add_connection("leader_blueprint", "rehearsing")
    workflow.add_connection("rehearsing", "round_router")
    workflow.add_connection("refining", "hits_inbox")
    workflow.add_connection("hits_inbox", "end")

    try:
        await workflow.invoke(
            {"session_id": session_id, "vuln_type": vuln_type},
            create_workflow_session(
                session_id=session_id,
                envs={WORKFLOW_EXECUTE_TIMEOUT: WORKFLOW_TIMEOUT_SECONDS},
            ),
        )
    finally:
        await messager.unsubscribe(board_topic)
        await messager.stop()

    # Persist verified repair lesson to JiuwenMemory (off event loop)
    def _record_and_recall() -> int:
        lesson = (
            f"vuln_type: {vuln_type}\n"
            f"tier: {state.tier}\n"
            f"winner: {state.winner.candidate_id if state.winner else 'none'}\n"
            f"fix_pattern: Parameterized/allowlisted remediation verified by Repair Swarm v1"
        )
        mem_api.add(
            lesson,
            mem_scope,
            security=mem_sec,
            tags=[vuln_type, "repair_swarm_v1", "verified"],
            user_metadata={"vuln_type": vuln_type, "tier": state.tier},
        )
        recall = mem_api.search(
            f"{vuln_type} parameterized allowlist remediation",
            Context(scope=mem_scope),
            security=mem_sec,
            top_k=3,
            disclosure=DisclosureLevel.L2,
        )
        return len(getattr(recall, "items", []) or [])

    state.memory_hits_after = await asyncio.to_thread(_record_and_recall)

    await otel_handler.on_call_done(
        invoke_id=wf_invoke_id,
        outputs={"status": state.status, "rounds_executed": state.repair_round, "tier": state.tier},
    )
    otel_provider.force_flush()
    finished_spans = [
        {"name": sp.name, "status": getattr(sp.status.status_code, "name", "UNSET")}
        for sp in otel_exporter.get_finished_spans()
    ]
    otel_provider.shutdown()

    result = {
        "session_id": session_id,
        "status": state.status,
        "vuln_type": vuln_type,
        "tier": state.tier,
        "workers": state.workers,
        "rounds_executed": state.repair_round,
        "winner": state.winner.candidate_id if state.winner else None,
        "winner_score": state.winner.score() if state.winner else 0.0,
        "executed_stages": state.executed_stages,
        "board_message_count": len(board.to_dicts()),
        "transport_published": state.transport_published,
        "shared_memory_sdk": SharedMemoryManager is not None,
        "human_agent_inbox_sdk": HumanAgentInbox is not None,
        "openjiuwen_sdk_version": importlib.metadata.version("openjiuwen"),
        "jiuwen_memory_version": importlib.metadata.version("JiuwenMemory"),
        "openjiuwen_security_version": importlib.metadata.version("openjiuwen-security"),
        "security_masked_count": board.masked_count,
        "memory_hits_before": state.memory_hits_before,
        "memory_hits_after": state.memory_hits_after,
        "otel_span_count": len(finished_spans),
        "board_preview": board.to_dicts(),
    }

    if output_dir is not None:
        out_dir = Path(output_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "otel_spans.json").write_text(
            json.dumps({"session_id": session_id, "spans": finished_spans}, indent=2),
            encoding="utf-8",
        )
        (out_dir / "swarm_result.json").write_text(
            json.dumps(result, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run the openJiuwen 0.1.21 v1 Dynamic Repair Swarm SwarmSkill."
    )
    parser.add_argument("--vuln-type", default="cmdi", help="Vulnerability type (default: cmdi -> Tier 2)")
    parser.add_argument(
        "--simulate-round1-pass",
        action="store_true",
        help="Simulate Round 1 passing (short-circuits BranchComponent directly to hits_inbox)",
    )
    parser.add_argument("--output-dir", default=None, help="Optional output directory")
    args = parser.parse_args(argv)

    result = asyncio.run(
        run_dynamic_repair_swarm(
            args.vuln_type,
            simulate_round1_pass=args.simulate_round1_pass,
            output_dir=Path(args.output_dir) if args.output_dir else None,
        )
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    ok = (
        result["status"] == "awaiting_approval"
        and result["winner"] is not None
        and result["memory_hits_after"] >= 1
        and result["otel_span_count"] >= 4
        and result["board_message_count"] >= 3
        and result["transport_published"] >= 3
    )
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
