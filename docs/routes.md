# Moving towards a guide

**Character → Guides** compares a saved build against the core of a route, one socket group at a time. **Missing only** hides steps that already match. Each missing step shows the affected weapon set and whether to find a skill, assign it, change a link or equip an item. Ascendancy, patch and audit warnings remain separate even with a perfect skill match.

![A synthetic character compared to a guide](images/guides.png)

### What the presets mean

These are small, hand-authored interpretations of public guides for patch 1.0, with links back to the authors. Their required and optional labels describe the particular route Atlas models. They do not assert that every other configuration fails.

* [KingPinUwU](https://mobalytics.gg/poe-2/builds/infinite-eclipse-blade-of-night-speedfarmer) uses stealth, a freezing dagger and Blade of Night for mapping. Atlas treats the Herald package and the second-set attack as separate upgrades.
* [Waggle](https://mobalytics.gg/poe-2/builds/waggle-whirling-blades-infiltrator) uses Whirling Blades, with a second attack for mobility and Darkness. The author emphasises a Storm Dagger. Atlas additionally suggests checking a Charged Dirk because the local catalogue lists the same electrified impale implicit. This is a candidate base, with no price or performance guarantee.
* [Perma Eclipse Assassin](https://mobalytics.gg/poe-2/builds/scorpius-shadow-league-starter) has a distinct ascendancy requirement. The preset focuses on the dagger setup and poison finisher.

No remote build is fetched. The source link is attribution. The engine never executes a guide or imports URLs. Personal saves and external guide content stay out of public fixtures.

### Bring a local target

Use your own or an authorised PoB2 XML. The converter reads the enabled groups from a trusted local file. It omits free text, account details and rare item rolls. Enter the game patch yourself. Use UTF-8 output redirection.

```sh
python -X utf8 -m poe2_atlas.targets reference.xml --patch 1.0.1 --name "Dagger route" > target.json
```

By default enabled groups are required, unique names and rare bases are optional. Review this draft. Remove irrelevant groups and move optional links out of the core. The comparison only reads assigned, enabled skills, and never combines supports across groups. It checks each requested set independently. A missing swap weapon stays missing. The passive diff requires matching ascendancy, tree revision and confirmed compatible patch. It lists changed IDs by pool and does not spend points. Use Respec to evaluate individual exchanges.

Paste the edited plan under **Import JSON** in the local Lab. For MCP, pass its compact JSON string as `guide` to `compare_build`, or supply a preset key (`kingpin`, `waggle`, `assassin`). Limit input to 24,000 characters, 40 entries per role and 32 KB per HTTP request. This example uses illustrative prices.

```json
{
  "name": "Dagger route",
  "patch": "1.0",
  "ascendancy": "Infiltrator",
  "required": [
    {"kind":"skill", "name":"Whirling Blades", "sets":"1", "supports":["Ricochet II"]},
    {"kind":"base", "name":"Storm Dagger", "price":5,
     "alternative":{"kind":"base", "name":"Charged Dirk", "price":1}}
  ],
  "optional": [{"kind":"item", "name":"Belmund's Bane", "sets":"1"}]
}
```

A rule may request sets `1` (default), `2` or `12`. Item and base rules accept a slot or count of two. Use one price per outstanding step in chaos, including both copies if needed. Unknown prices remain unknown. The cheaper route selects the lowest known cost per step, including owned alternatives at zero. Steps are independent, so check for competing slots. Compare real item rolls with **Trade** before changing equipment. Review both sets, poison, attributes, Spirit and unparsed modifiers. No gear is purchased or changed.

# Graph retrieval study

**Character → Evidence** runs `graph_rag`. Choose Guided for the established rules, Hybrid for the baseline, or GraphRAG for paths. Example input follows.

```json
{"question":"How does Grim Bargain feed Eclipse?", "mode":"graph", "limit":5}
```

The graph arm starts with BM25 and multilingual E5 on CPU. It resolves bilingual entity names, expands directed relationships for at most three hops and merges bridge sources, mechanic definitions and ranked passages. Restriction edges stop expansion. A displayed path requires the evidence of every edge in the returned passages. Verify the conditions and any constraints on the same hit. A link alone proves neither compatibility nor a DPS change. Local gear and link labels are added after ranking. Demo mode uses a synthetic lexical index. The offline HTML ships two replayable queries.

### Reproduce the comparison

Install the rag extra and prepare the local index as described in the [README](../README.md). Run `python -X utf8 -m poe2_atlas.graph_eval` to print the full paired report. The [development set](../poe2_atlas/graph_cases.tsv) contains 20 answerable questions and six negatives. The [second set](../poe2_atlas/graph_holdout.tsv) contains 12 answerable questions and four negatives. Both are half English and half Russian. The second set was written after the first tuning pass. The same AI authored both from local references. The questions are distinct but some entities overlap. There is no independent human review.

| Second set | Page recall@5 | All pages | Evidence checks | RU / EN checks | Correct refusals | False refusals | p50 / p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| Hybrid | 86.11% | 9/12 | 9/12 | 5 / 4 | 4/4 | 0/12 | 37.7 / 59.8 |
| Guided | **90.28%** | **10/12** | **10/12** | 6 / 4 | 4/4 | 0/12 | 45.0 / 77.2 |
| Hybrid + names | 86.11% | 9/12 | 8/12 | 5 / 3 | 4/4 | 0/12 | 47.4 / 66.5 |
| GraphRAG | 86.11% | 9/12 | 8/12 | 5 / 3 | 4/4 | 0/12 | 56.4 / 72.5 |

On development questions the four arms passed 9, 19, 18 and 20 of 20 evidence checks respectively. The graph recovered missing links there, but lost that lead on new questions. It missed the implicit ice explosion chain, the definition of Blind, an Evasion explanation and the duration of Electrocution. **Guided remains the default for general retrieval.** Use GraphRAG to inspect conditions. [Per-question measurements](graph-study.tsv) include the missing evidence labels.

Page recall averages each question's fraction of required slugs found. The stricter evidence proxy requires all annotated phrases for each page together in a returned excerpt. It can miss paraphrases or accept irrelevant context. These are retrieval checks, not answer accuracy. The four modes share a refusal gate. An abstention on a positive counts as zero. Latencies cover warm answerable queries, one run per mode per case with rotated order, on the same local PoE2DB 1.0.1 snapshot. They exclude indexing, warm-up, XML enrichment, network and answer generation. No LLM judge was used.
