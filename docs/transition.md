# From a drop to a build change

## Compare the slots

In personal Lab on Windows, paste an identified English rare or unique in **Loot**. Open the row, select a clear skill and a boss skill, then choose **Compare on my build**. Both must identify a single enabled group. Use damaging skills. The native PoB2 setup is described in the [README](../README.md).

The same operation is available to MCP and at `POST /api/v1/run/compare_drop` with the Lab header. Supply `item` (one item block including Item Class, up to 5,000 characters), `clear_skill` and `boss_skill`. An optional `snapshot` binds it to a SHA-256 digest. The Lab binds each comparison to the save used for screening. A changed XML requires a new appraisal. The journal and JSON download omit the extra simulation payload.

* Rings try either slot. Daggers try each hand separately per weapon set. Armour, amulets and belts use their matching slot. Other weapons, offhands such as shields, jewels, magic bases and unidentified drops fall outside this workflow.
* One worker batch contains at most twelve XML copies. For each enabled profile and set, one baseline and up to two variants share the saved conditions. Clear uses a normal enemy and boss uses the Boss setting. The worker must confirm the item title, skill, part and set. Missing weapons and disabled groups stay visible as skipped runs.
* Inspect `options[].runs` for call IDs, TotalDPS changes, defences, unsupported modifiers and old versus worsening constraints. Higher damage can still break a requirement. Changed effect text is a keyword-based reminder to check mechanics such as conversion or shatter. It cannot establish uptime, combined build damage or survival in game.

To cross-check locally, open a copy of the same XML in PoB2. Select the same group, skill part, enemy and weapon set. Swap a single slot, record TotalDPS and defences, then reload the original before testing the other slot. In the public demo, **Gear → Try a ring swap** uses illustrative numbers.

## Bring a target

Select **Character → Guides → Import JSON**. Paste a target or load a UTF-8 JSON file, enter the game patch and budget, then compare. You can also edit prices and requirements in a preset. For a local PoB2 XML you have permission to use, first run this command with the actual game patch.

```sh
python -X utf8 -m poe2_atlas.targets target.xml --patch 1.0 --name "Dagger route" > target.json
```

The converter extracts enabled groups, supports, gear and passive IDs without XML notes or paths. It matches unique names and rare bases. Rolls, skill levels and interchangeable slots need manual review. Move nonessential entries into `optional`. The built-in guides are curated subsets. No guide URL is fetched.

```json
{
  "name": "Dagger route",
  "patch": "1.0",
  "ascendancy": "Infiltrator",
  "required": [
    {"id": "weapon", "kind": "base", "name": "Storm Dagger", "sets": "1", "price": 5,
     "minimum": {"dex": 70}, "alternative": {"kind": "base", "name": "Charged Dirk", "price": 1}},
    {"kind": "skill", "name": "Whirling Blades", "supports": ["Ricochet II"], "after": ["weapon"], "price": 0}
  ],
  "activation": ["Check the weapon and support on set I"]
}
```

The prices above are examples. For MCP or HTTP `compare_build`, pass the JSON as a string in `guide`, with `patch` and `budget` as separate arguments. The limit is 24,000 characters and 40 steps per list.

1. `after` refers to unique step IDs. The planner rejects cycles and dangling references. `minimum` accepts nonnegative integers for level, str, dex, int and free spirit. All are checked on the current save. Values apply to the whole step including its alternative.
2. `price` is the all-in chaos cost per missing step. Use zero for something already owned. Omit unknown costs. A matched alternative takes priority, followed by the cheapest known choice. Required dependencies count toward the transition total even when listed as optional.
3. `transition.first` identifies the lowest priced independent step within the limit. A class or confirmed patch mismatch prevents that suggestion. Check `transition.gates` before switching. Passive changes require matching tree, patch and ascendancy. IDs show differences only, without inferring a connected path or refund costs.
4. Save again after every change. The planner cannot predict future stats from a base name. A structural match still needs the in-game checks in `activation`. The offline **Budget example** compares two precomputed spending limits.
