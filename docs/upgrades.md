# Verified measurements and upgrade paths

Open **Character → Upgrades** in the [offline-compatible demo](https://imejaikin.github.io/poe2-atlas/). The example uses clearly labelled synthetic readings. Gloves need the Dexterity supplied by the boots. A budget of four chaos can reach both in that order. Select **Boss** to see a cheaper route. No account or network is needed after loading.

## Reproduce locally

The personal Lab and native simulations require a trusted PoB2 installation on Windows and your saved XML. Follow the [setup guide](../README.md). Support replacement also needs the local compatibility index. All three tools are available through MCP, the JSON CLI and POST /api/v1/run/{tool}. The UI exposes the first two. No market orders, save edits or passive refunds are issued.

1. Call `check_snapshot` with `{}`. Atlas holds out the original PlayerStat labels, then replays the saved main group and weapon set. Compare overlapping metrics with absolute tolerance 0.001. A mismatch or incomplete core reference prevents a passing result. This checks agreement with previously saved PoB outputs. It cannot catch errors shared by both versions of PoB or validate gameplay.
2. Call `upgrade_plan` with the exact active skill names, sets and manually priced changes. Example input for a matching save follows.

```json
{
  "clear_skill": "Blade of Night", "clear_set": 1,
  "boss_skill": "Shadow Assault", "boss_set": 1,
  "boss_metric": "TotalDPS", "defence_metric": "Life",
  "budget": 4, "gold": 500, "strict": true,
  "min_life": 1000, "min_resist": 50,
  "changes": [
    {"skill": "Blade of Night", "replace_support": "Rapid Attacks I", "with_support": "Rapid Attacks II", "chaos": 1, "gold": 0},
    {"slot": "Ring 1", "item": "Item Class: Rings\nRarity: Rare\nTrial Ring\nIron Ring\n--------\nRequires: Level 45\n--------\n+50 to maximum Life", "chaos": 2, "gold": 150}
  ]
}
```

3. For each adjacent pair in a returned route, look up the same lane in both states. Pass the original request to `verify_claims` with the original `snapshot` and an additional `claims` array. Use real IDs from the response. This Python example checks one absolute difference.

```python
from poe2_atlas.service import call

plan = call("upgrade_plan", request)
path = next(r["path"] for r in plan["routes"] if len(r["path"]) > 1)
a, b = [plan["states"][str(i)]["clear"] for i in path[:2]]
claim = dict(before_id=a["call_id"], after_id=b["call_id"], lane="clear",
             kind="delta", metric="TotalDPS", value=round(b["values"]["TotalDPS"]-a["values"]["TotalDPS"], 3))
print(call("verify_claims", dict(request, snapshot=plan["snapshot"], claims=[claim])))
```

A call ID hashes the scenario XML, worker options and raw output. It identifies a replayable measurement and is not an authentication token. Each verification runs PoB again. Claims require matching skill, group, part, set, enemy, PoB version and snapshot. Supported kinds are before, after, delta and percent (positive baseline only). Use full precision or round to three decimals. The absolute tolerance is 0.0005. The verifier rejects unstructured statements, missing metrics and edges outside returned routes. Prices, interpretations and gameplay outcomes are outside its scope.

## Search and limits

- Up to four replacements yield at most 16 subsets, 32 native scenarios and 65 ordered prefixes including the starting state. Each state key is a bitmask. Bit zero denotes the first input. Costs inside states and changes are integer hundredths of chaos. Route budgets use chaos. Fees use whole gold.
- Score the final objective, then prefer lower chaos, gold and step count, then stronger early prefixes and stable input order. The baseline is always available. The comparison uses half, full and double chaos with gold fixed. Half budgets round down to a hundredth. Separate alternatives for one slot cannot coexist.
- Clear uses TotalDPS against a normal enemy. Boss uses TotalDPS or TotalPoisonDPS against a Boss. Defence maximizes the lower Life, EnergyShield, Armour or Evasion reading. These are proxies. Inspect other metrics and skill coverage before acting. No summing of hit and poison.
- Life and elemental floors apply after each change. Newly introduced or worsened attribute and Spirit deficits relative to the import block a state. Inherited problems and unparsed modifiers require review. Strict mode excludes uncertain changes. Missing active skills, ambiguous groups and missing weapons fail closed. No gear sharing is inferred. A weapon replacement needs the same set for both profiles.
- Other saved conditions remain active unless explicitly overridden. Verify actual links, triggers, unparsed lines and character requirements in game. Manual prices are hypothetical until confirmed. The planner verifies only the two selected scenarios.

Run `python -m unittest tests.test_upgrades` for hand-labelled fixtures covering arithmetic, tampered evidence, missing labels, budget boundaries, conflicts and unreachable paths. Those checks evaluate deterministic contracts, not human-rated recommendation quality.
