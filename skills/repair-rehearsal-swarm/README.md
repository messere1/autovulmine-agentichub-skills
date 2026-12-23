# repair-rehearsal-swarm v2.0.0 (openJiuwen Agentic Hub SwarmSkill)

Reusable **v1 Dynamic Repair Swarm** template built natively on the openJiuwen ecosystem:

- **`openjiuwen==0.1.21` (`core.workflow`)**: `Workflow`, `WorkflowCard`, `BranchComponent`, `WorkflowComponent`, `Start`, `End`, `create_workflow_session`, `WORKFLOW_EXECUTE_TIMEOUT`
- **`openjiuwen==0.1.21` (`agent_teams`)**: `InProcessMessager` (pure asyncio, Windows/Linux safe), `interaction.router.parse_mention` (`@mention` doorbell), `SharedMemoryManager`, `HumanAgentInbox` (notify-only HITS approval handoff)
- **`openjiuwen.extensions.tracer_otel`**: `OtelTracerConfig`, `OtelWorkflowHandler` (`otel_spans.json`)
- **`JiuwenMemory==0.2.1`**: `LocalMemoryAPI` (`assemble`, `Scope`, `AuthContext`, `Context`, `DisclosureLevel`) via `asyncio.to_thread()`
- **`openjiuwen-security==0.0.2`**: `security_mask.mask_complete` redacting secrets before board posts

## Dependencies

```bash
pip install "openjiuwen==0.1.21" "JiuwenMemory==0.2.1" "openjiuwen-security==0.0.2"
```

## Quick Start

```bash
# Tier-2 parallel swarm (cmdi: minimal-fixer + defensive-fixer, Round 1 reject -> BranchComponent -> Round 2 pass)
python workflow_template.py --vuln-type cmdi

# Tier-1 single-fixer fast path (sqli: Round 1 pass -> BranchComponent -> hits_inbox)
python workflow_template.py --vuln-type sqli --simulate-round1-pass
```

## Packaging for openJiuwen Agentic Hub

```bash
agentichub validate ./repair-rehearsal-swarm
agentichub pack ./repair-rehearsal-swarm -o ./dist
agentichub publish ./repair-rehearsal-swarm --plugin-version 2.0.0
```
