# Mechanics and build planning

## Try the two workflows

Install the [Lab wheel](../README.md) and run `python -m poe2_atlas lab`. In **Interactions**, choose **Discover from Winter's Bite**. Inspect the condition on Freeze and the warning about Elemental Focus. In **Optimizer**, toggle **Frontier only**. Two of the 12 synthetic observations disappear. Select a row to distinguish points that overlap in the projection.

The following commands target a configured personal installation with an existing index, a saved XML and local Windows PoB 2. Run `python -m poe2_atlas lab --personal` for the form, or send the same requests over MCP or stdin.

```sh
echo '{"topic":"Freeze","discover":true,"depth":4}' | python -m poe2_atlas call connections
echo '{"skill":"Blade of Night","weapon_set":1,"ambush":true,"points":3,"auto_paths":2,"focus":"balanced","budget":0,"gold":0,"changes":[]}' | python -m poe2_atlas call optimize
```

Use a skill enabled for that set. Omit `ambush` for other skills. Add quoted items with a destination slot or explicit support swaps in `changes`. Supply prices yourself. No trade requests or character edits are involved.

## Where the graph stops

```mermaid
flowchart LR
  A[Local SQLite snapshot] --> B[Typed relations]
  A --> C[Support compatibility]
  B --> D[Bounded traversal]
  D --> E[Chains and conditional warnings]
  C --> E
  F[Saved XML] --> G[PoB path scoring]
  G --> H[Shortlist]
  I[User changes and costs] --> J[Subset search]
  H --> J
  J --> K[PoB verification]
  K --> L[Constraints and Pareto frontier]
```

The [extractor](../poe2_atlas/mechanics.py) uses rules over reference passages. Follow up to four edges without revisiting a node. Result lists stop at 12. Restrictions and scaling modifiers appear separately from activation chains. For example, an effect that allows shattering a chilled enemy supplies no evidence that the enemy was frozen. The graph suggests possibilities. The user chooses which changes to simulate.

On the December 24, 2026 local 1.0.1 index there were **325 nodes and 329 effect edges**, including 286 scaling relations, 8 blockers and 5 redirects. **18,510** separate skill–support pairs describe catalogue compatibility. These counts describe the extraction scope. They do not measure correctness or game coverage.

## Reproduce the timing measurement

With an existing local index run `python -m poe2_atlas.benchmark`. The [benchmark](../poe2_atlas/benchmark.py) reports index version and timestamp, graph counts, first call, median and nearest-rank p95. It checks full result equality for each pair and fails on a mismatch. No model or game client is needed.

| Windows, Python 3.13.14 | Queries | Median | p95 |
|---|---:|---:|---:|
| Rebuild the skill dictionary per query | 40 | 56.86 ms | 60.54 ms |
| Reuse it for the same index timestamp | 40 | 11.13 ms | 12.60 ms |

The first call took 560.47 ms and was excluded. Eight topics repeat five times. Each pair clears the dictionary cache, queries once, then repeats with cache reuse. The effect graph stays warm in both conditions. All 40 responses matched. This single-machine microbenchmark excludes HTTP, UI and PoB. Fixed order can favour the second run. Absolute times vary with machine load and index contents.

## Search and failure modes

1. PoB scores reachable shared passive paths of at most 10 points on the original build. Select up to four improving endpoints, ranked by DPS, life, energy shield or evasion. Balanced mode rotates through those metrics in that order. Ties prefer shorter paths, then lower node IDs.
2. Combine with up to four manual candidates, at most six total. Enumerate at most 64 subsets including the original build. Reject conflicting slots, duplicate allocations, known support category conflicts and budget violations. A union counts shared travel nodes once.
3. Recalculate eligible combinations in batches of at most 12. Verify skill, weapon set, applied changes, shared nodes and the save fingerprint. Enforce minimum life, elemental resistances, free Spirit and attribute requirements. Review missing modifier and category information.
4. Keep a result if no other feasible result is at least as good on all eight objectives and strictly better on one. Maximize DPS, life, energy shield and evasion. Minimize mana cost, points, chaos and gold. Changing the chart axis changes only the projection.

Search is exhaustive within the shortlist. A route that only becomes strong after an item change can be missed. The planner does not respec existing allocations, optimize weapon-specific paths or assign a market price. PoB omissions and stale imports can change feasibility.

## Integration checks

Local Windows PoB 2 0.26.0, Blade of Night, set 1, Ambushing, three points, two automatic candidates. The second case also included a synthetic ring and a support swap. Both XML digests were unchanged. Private saves are excluded from the repository.

| Case | Paths screened | Subsets | Pruned on points | Simulated | Feasible | Pareto |
|---|---:|---:|---:|---:|---:|---:|
| Save A, insufficient Spirit and attributes in PoB | 293 | 4 | 1 | 3 | 0 | 0 |
| Save B, mixed changes, warnings to review | 158 | 16 | 4 | 12 | 12 | 6 |

These are integration observations on different saves. The [synthetic tests](../tests/test_optimizer_auto.py) reproduce the search invariants without player data. Run `python -m unittest tests.test_optimizer_auto tests.test_optimizer tests.test_discovery`. The [browser tests](../web/smoke.mjs) exercise both languages at 390 and 1280 pixels.
