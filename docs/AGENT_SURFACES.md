# Agent surfaces — DRAFT data contract

> **DRAFT / PROPOSAL.** The real location and format of bot transcripts and
> receipts is **still unspecified**. This document and `cortex/agent_surfaces.py`
> propose a layout so the gather/connect pass and organism pulse have a typed,
> labelled slot for bot-surface metrics. Nothing here is a ratified interface.

Context: Thalamus has an `agents` lane (`thalamus/router.py`), but today it is a
routing weight only; no indexer reads bot data. This contract is separate from
that lane.

## Source

Configured by the caller; **absent by default**. Pass it as
`gather_connect_metrics(..., agent_surfaces_source=path)` or put
`agent_surfaces_source` in the packet context. There is no environment variable
and no default path. No existing activation path sets it yet.

Draft layout:

```text
<source>/
  <bot-name>/
    transcripts/        # any files; newest mtime = last-turn proxy
    receipts/in_flight/ # one entry per review in flight
```

## Metrics

Each metric is `{value, claim_label, claim_boundary}` (plus `open_reason` when
Open).

| Metric | Label | Derivation |
|---|---|---|
| `bot_count` | Exact | literal count of bot subdirectories in the source listing |
| `in_flight_reviews` | Exact | literal count of entries in `receipts/in_flight/` (summed over bots where that directory exists) |
| `last_turn_at` | Observed | newest transcript file mtime (epoch s); contents never read |
| `active_bots` | Observed | bots with newest transcript mtime within 3600 s |
| `running_bots` / `idle_bots` | Observed | newest transcript mtime within / older than 300 s |
| per-bot `status` | Observed | `running` / `idle` from the same recency rule |

Label rules:

* **Exact** only for literal counts from a directory listing.
* **Observed** when derived from timestamps or listings. mtime recency is not
  liveness proof.
* **Open** (value `null`) when the source is unconfigured, missing, empty
  (no bot subdirectories), unreadable, or the layout is not followed (e.g. a bot
  with no transcripts has Open `last_turn_at`/`status`; no `receipts/in_flight/`
  gives Open `in_flight_reviews`). A bot whose `in_flight/` directory exists but
  is empty reports Exact `0`.

## Wiring

* `cortex/organism.py` — `build_organism()` adds `body["agent_surfaces"]`
  alongside `immune`, `metabolism` (surprise/efficiency) etc., so it is part of
  the pulse hash. With a source configured, recency-derived values change the
  pulse over time; with none, the block is a constant all-Open block.
* `cortex/connect_pass.py` — `gather_connect_metrics()` adds
  `metrics["agent_surfaces"]`, reusing the organism's block when present.

## Authority

Read-only (`scandir`/`stat` only; symlinks not followed; scans bounded) and
recommend-only. It never mutates transcripts or receipts and grants no
authorization or mutation authority. It is advisory telemetry, not bot health.

## Still Open

* Real source location and file formats (transcripts, receipts).
* Meaning of "in-flight review" and "active" beyond the draft heuristics.
* Whether to read transcript contents (currently never).
* Persisting agent-surface metrics into the metric graph / ledger (not done).
* Setting the source from CLI/config in activate/organism paths.
* Whether the Thalamus `agents` lane should index this data.
