# Passive exchanges and trade comparisons

[Open Character in the demo](https://imejaikin.github.io/poe2-atlas/) and select **Respec** or **Trade**. The public examples illustrate a budget check. Change the gold or currency limit to see an offer excluded. Live calculations require a [local Lab](character.md) with a saved XML and the native Windows PoB2 engine configured.

## Move a point without breaking a path

Select one pool (shared, I or II), one or two points, a metric and a skill. Enter the gold cost per point quoted by the game and your available gold. Atlas assumes a flat rate for the selected refunds. Check the in-game quote before spending. A two-point swap refunds both nodes before allocating either replacement.

The planner reads the versioned PoB tree locally. It protects the class start, ascendancy, rewards, sockets, attribute choices, keystones and special unlocks. It preserves the exact saved point count in each pool. It checks that shared paths stay connected to the class start independently and checks each weapon set together with shared nodes after each refund. New nodes must touch the remaining allocation in legal order. Unsupported trees or missing data stop the search.

1. Enumerate legal structural exchanges. Stop above 300,000 routes or 500 distinct marginal probes.
2. Use the PoB calculator to estimate individual additions and removals. Rank by relative change for the selected set or the mean for shared changes. Prefer distinct combinations of stat lines before filling unused places. Interactions can change this order.
3. Reload up to eight shortlisted XML variants in PoB for **both** sets. Check the selected skill, set and every node ID and allocation mode. Report only confirmed variants. The exact results are exhaustive only when every structural candidate was replayed successfully.

The [independent oracle](../tests/test_plans.py) compares the generated exchanges against all possible subsets on 24 small seeded graphs, three allocation pools and two refund counts. This checks structural coverage. It does not measure how often the shortlist contains the global DPS optimum.

```sh
echo '{"skill":"Blade of Night","mode":"1","count":1,"metric":"dps","refund_gold":500,"gold":1500}' | python -m poe2_atlas call respec
```

Metrics include `dps`, `combined`, `poison`, `life`, `es` and `evasion`. PoB can report different values for TotalDPS, CombinedDPS and TotalPoisonDPS. Never add those figures together. Check the other skills affected by a refund.

## Find a replacement and compare offers

```sh
echo '{"league":"Standard","slot":"Boots","movement":30,"life":80,"lightning":20,"chaos_res":15,"budget":2}' | python -m poe2_atlas call trade_search
```

The command creates a link to the public trade website. It encodes your filters, including the saved level, locally. Opening the link shares those filters with the site. No login, listing fetch or purchase happens in Atlas. Check that the site accepts the league, category, price and stat filters. Weapon searches target daggers. You can also specify a base name or enable `cap_attributes` for current attribute ceilings. Those attributes may fall after removing an item.

In **Trade → Compare offers**, paste one to six English rare or unique items including the Item Class line. Use a single currency for all prices and the budget, enter each gold fee separately, and record the time the prices were observed. Enter zero for owned items. The clock field uses your local timezone. The API requires a timestamp with an offset.

```json
{
  "skill": "Blade of Night", "league": "Standard", "slot": "Ring 1",
  "observed": "2026-01-01T10:00:00+00:00", "currency": "chaos", "budget": 2, "gold": 1500,
  "offers": [{
    "item": "Item Class: Rings\nRarity: Rare\nSample Ring\nIron Ring\n--------\nItem Level: 58\n--------\n+80 to maximum Life",
    "price": 1, "gold": 900
  }]
}
```

Pass this example to `python -m poe2_atlas call compare_offers` on standard input. Each offer is an alternative. Currency conversions and availability remain the player's responsibility. For independent weapons, choose a destination with `weapon_slot_set`. Armour and jewellery affect both sets. Price and gold limits, item class and level are checked before simulation. PoB verifies equipment and requirements afterwards. Increased attribute or Spirit shortfalls block a change. Existing deficits and unparsed modifiers require review. Check defence losses even if damage improves.

Both simulation tools require a skill available on both sets. `force` simulates enabling it. `share_weapons` copies **both** weapon slots from I to II for this comparison. `disable_blind` clears the enemy blinded flag. All three default to false. Check the assumptions in the response. The original XML stays untouched.

All three operations are available through MCP and local POST routes under `/api/v1/run/` with the same names, JSON body and `X-Atlas-Lab: 1` header. The example inputs here are illustrative.
