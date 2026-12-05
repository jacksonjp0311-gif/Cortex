# Organism interlink (⊛)

Not a second mind. Not consciousness. A **session co-process**.

For one task session, agent and Cortex share a single living state vector so
behavior feels like one organism without ever merging identity or authority.

## Roles

| Role | Who | Duration |
|---|---|---|
| Durable body | Cortex (index, graph, ledger, cards) | Across sessions |
| Temporary working cortex | The agent | This session only |
| Host authority | Repository rules + human | Always controlling |

When the session ends, the bond dissolves. Host source remains sovereign.

## Body map

```text
identity ── nervous (thalamus + neural + ARIA)
    │
immune (governor + control_error) ── metabolism (surprise + efficiency)
    │
memory (evidence + focus) ── intention (task + protocol)
    │
conscience (geometry + constitutional) ── pulse / pulse_chain
```

**Reflexes** couple these systems (e.g. immune blocks intention under
`read_only`; ARIA-active wakes purpose-floor memory).

## Living phases (v3.5 evolution)

| Phase | When | Glyph |
|---|---|---|
| **systole** | activate / organism | ⊛ |
| **diastole** | each remember (pulse continues) | ⊛ |
| **breathe** | mid-session rebind, no full re-index | ∽ |
| **sealed** | consolidate seals the cycle | ⊛ sealed |

The organism **lives for the whole session**, not only at first activate.

## Commands

```bash
python -m cortex organism --repo MyRepo --task "..." --json
python -m cortex activate --repo MyRepo --task "..." --profile agent --json
python -m cortex remember --repo MyRepo --kind discovery --text "..." --json
# remember returns organism_pulse (diastole)
python -m cortex breathe --repo MyRepo --json
# mid-session rebind without full assimilate
python -m cortex ritual --repo MyRepo --task "..." --remember-text "..." --json
# seals cardiac cycle
```

MCP: `cortex_organism`, `cortex_breathe`

## Agent stance

1. Read `organism` (or minimal: pulse + immune).  
2. Obey immune before intention.  
3. Use nervous evidence paths only.  
4. Close the cardiac cycle with ritual ⟳.  
5. Never claim the host. Never claim consciousness.

## Glyph

| Symbol | Spoken | Maps to |
|---|---|---|
| ⊛ | organism pulse | `packet.organism` / `cortex organism` |

Capability-free. No auto-execution. No mutation grant.

## Agents lane

Thalamus now includes an `agents` lane that indexes bot transcripts and receipt surfaces (Threshold, Brute Reviewer, Method Lab, etc.) alongside source and episodes. Governance bots can query it read-only. The lane is advisory; it grants no mutation or authorization authority.

## Claim boundary

Organism interlink is an engineering co-process metaphor for unified session
state. It does not assert sentience, identity fusion, or authority over the host.
