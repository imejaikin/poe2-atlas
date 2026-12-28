<p align="center">
  <img src="docs/images/atlas.svg" alt="PoE2 Atlas — local Path of Building 2 analysis with MCP and CLI" width="100%">
</p>

<p align="center">
  <a href="https://github.com/imejaikin/poe2-atlas/actions/workflows/test.yml"><img alt="Core tests" src="https://github.com/imejaikin/poe2-atlas/actions/workflows/test.yml/badge.svg"></a>
  <a href="https://github.com/imejaikin/poe2-atlas/releases/latest"><img alt="Release" src="https://img.shields.io/github/v/release/imejaikin/poe2-atlas?color=238c80"></a>
  <img alt="Python 3.11 or newer" src="https://img.shields.io/badge/Python-3.11%2B-345275">
  <a href="LICENSE"><img alt="License MIT" src="https://img.shields.io/badge/license-MIT-b08a51"></a>
</p>

<p align="center">
  <a href="README.ru.md"><b>Русский</b></a> ·
  <a href="#one-command-codex-setup">Install for Codex</a> ·
  <a href="#connect-a-client-over-stdio">MCP setup</a> ·
  <a href="#optional-reference-index">Reference search</a> ·
  <a href="CONTRIBUTING.md">Contribute</a>
</p>

**Would a new dagger actually improve your build?** Atlas lets an AI assistant compare two weapon sets, try a support gem swap, and explain which effects Path of Building 2 could calculate. Start with a saved XML. Ask a question in your MCP client or run the same check in a terminal.

**[Download for Windows x64](https://github.com/imejaikin/poe2-atlas/releases/download/v3.5.0/PoE2-Atlas-3.5.0-windows-x64.exe)** · **[Try the 3.5 build check](https://imejaikin.github.io/poe2-atlas/#diagnose)** · [How verification works](docs/decisions.md) · [Watch the tour](https://github.com/imejaikin/poe2-atlas/releases/download/v3.5.0/atlas-tour.webm)

### Can I trust the number?

Open **Character → Check an answer** in the [demo](https://imejaikin.github.io/poe2-atlas/#diagnose). The sample has 61% lightning resistance. Compare the source field with the 75% reference, then ask for a boot price. Atlas declines because the snapshot has no market listings. Choose **Join beta** only if you want to rate the five examples locally. [Review protocol and limits](docs/beta.md) · [Watch the walkthrough](https://github.com/imejaikin/poe2-atlas/releases/download/v3.5.0/atlas-tour.webm)

[![Check the sample build against four cited resistance readings](docs/images/checks.png)](https://imejaikin.github.io/poe2-atlas/#diagnose)

**Local routing experiment.** On [30 authored RU/EN questions](tests/agent_holdout.tsv), the original router chose the intended topic 24 times, updated rules 25 times and rules with a trigram fallback 30 times. This measures topic selection. Independent player reviews are pending.

Open **Gear → Try a ring swap**. The second slot keeps the shatter effect and costs 55 life in this illustrative example. In **Guides → Budget example**, move the limit from zero to one chaos and watch the next step change.

[![Compare the ring slots across a clear skill and a boss skill](docs/images/drop.png)](https://imejaikin.github.io/poe2-atlas/#diagnose)

For your own character, open **Loot**, appraise a rare or unique item and choose **Compare on my build**. In **Character → Guides**, load a target JSON or edit a preset. [Import a PoB target and set prices and prerequisites](docs/transition.md).

Start with **Supports**. The sample character has two speed supports in Blade of Night. Inspect the group, return to **Gear**, then choose **Boss damage** to see how changing the goal changes the order of purchases. Try **Spirit** to see Atlas decline a diagnosis when the save gives no evidence.

[![A synthetic character with overlapping speed supports, gear and three upgrade goals](docs/images/diagnosis.png)](https://imejaikin.github.io/poe2-atlas/#diagnose)

In the personal Lab, ask about your save in English or Russian. Add the swaps and prices you want to test, then **Recheck steps in PoB** to replay the numbers. The [optional Rust checker](docs/decisions.md#rust-cross-check) independently computes purchase paths. The browser demo uses example readings.

**[Loot, crafting and sales](#sort-a-batch-of-loot)**

Sell for 3 chaos or risk a recraft? In this example, both recipes have a 50% chance of losing money. Spending 7 chaos puts you 5 chaos ahead on average. Spending 15 puts you 3 behind.

![Atlas compares two recrafts against selling now and shows the break-even chance for Preserved Rib](docs/images/recraft.png)

*The examples use synthetic items and manually entered prices and odds. Open Loot in the local Lab to try your own. The public demo covers build planning.*

**[Upgrade paths and numeric checks](docs/upgrades.md)** In Character → Upgrades, see how a stat requirement changes purchase order. Compare three goals at three budgets. Replay a claim against the same saved build with `verify_claims`.

**[Open the interactive demo](https://imejaikin.github.io/poe2-atlas/)** · [Video walkthrough](https://github.com/imejaikin/poe2-atlas/releases/download/v3.5.0/atlas-tour.webm) · [Engineering case study](docs/engineering.md) · [Offline HTML](https://github.com/imejaikin/poe2-atlas/releases/download/v3.5.0/atlas-demo.html)

**[Build comparison and GraphRAG](docs/routes.md)**

Open **Character → Guides** to check a saved character against three guide presets or import a versioned target. Compare core links, optional changes, manual costs and alternative gear. In **Evidence**, inspect the passages behind each step of a mechanic. The [paired RU/EN study](docs/routes.md#graph-retrieval-study) includes the graph's regressions on new questions and the reason Guided remains the default.

**[Passive exchanges and trade comparisons](docs/planning.md)**

Open **Character → Respec** to try a refund budget, then **Trade** to see how gold and currency limits affect an offer. In the personal Lab, compare a point exchange across both weapon sets, generate a trade link and paste up to six listings. Prices come from you. The public demo uses illustrative values.

The exchange generator matched a brute-force oracle in **144 small-graph cases**. Large builds use marginal estimates to shortlist up to eight variants for full, paired PoB reloads. [See the test](tests/test_plans.py) and [what the metric covers](docs/planning.md).

**[Character and build audit](docs/character.md)**

Open **Character → Audit** and select the Blade of Night warning to inspect its two speed supports. Switch weapon sets in **Gear**, or search for `poison` in **Passives**. The public example has five deliberate findings and a schematic tree. Your local Lab reads a saved build and can show game icons from local files.

[![Character tab with weapon sets, equipment and saved defences](docs/images/character.png)](https://imejaikin.github.io/poe2-atlas/)

**Try the planner without a login, PoB or a save file.** Select Shatter → Compare upgrades. Set the chaos budget to zero to narrow the field to six options. Try strict limits to see why all 16 fail. The browser uses illustrative stats. The local lab runs personal simulations.

[![Atlas tracing a conditional path to Herald of Ice](docs/images/lab.png)](https://imejaikin.github.io/poe2-atlas/)

Use the arrow keys to explore and **?** for help. The image control beside a selected node accepts a local PNG or WebP up to 256 KB. Icons stay in your browser. [Mobile view](docs/images/mobile.png) · [Release notes](CHANGELOG.md) · [Evaluation](docs/field-study.md)

## Atlas Desktop

Choose **Try the demo** or pick a saved PoB2 XML and click **Check my build**. The Windows app includes the Lab and Python. Point it at a trusted local PoB2 installation for engine calculations. The installer is unsigned. [Setup, verification and rollback](docs/desktop.md).

[![Windows launcher with a sample build and dependency checks](docs/images/desktop.png)](https://github.com/imejaikin/poe2-atlas/releases/download/v3.5.0/PoE2-Atlas-3.5.0-windows-x64.exe)

## Try the isolated demo

```sh
docker compose up --build
```

Open [the Lab](http://127.0.0.1:8765) or inspect the [OpenAPI document](http://127.0.0.1:8765/api/v1/openapi.json). The container uses synthetic examples. Personal PoB simulations run in the native Windows app.

| Engineering check | Measured locally |
|---|---|
| Update 1,021 of 20,457 passages | **6.63×** faster by median over five pairs, with identical document, effect and compatibility digests |
| k6, graph and lexical search at 10 requests/s each | **16.05 ms** graph p95, **27.48 ms** search p95 on the local index |
| Data integrity | Staged SQLite publication, rollback and a zero-write repeat run |

[Reproduce the measurements, inspect limitations and try the API](docs/operations.md) · [CI reports](https://github.com/imejaikin/poe2-atlas/actions/workflows/test.yml)

## From a mechanic to a build decision

**1.6 · Discover interactions.** Pick one item or skill. Follow its effects, inspect conditions and check possible blockers. The local 1.0.1 index yielded **329 directed effect links** across 325 nodes. Atlas keeps **18,510 skill–support pairs** separate because compatibility alone cannot establish synergy.

![Discovery from Winter's Bite, with an Elemental Focus warning](docs/images/discovery.png)

**1.7 · Compare trade-offs.** Shortlist passive paths in Path of Building 2, add a gear or support swap, and test up to **64 combinations** against your constraints. The chart lets you inspect DPS, defences and cost. Try it without PoB using the synthetic demo below.

![Interactive Pareto frontier with synthetic data](docs/images/frontier.png)

[Run the planner and reproduce the benchmark](docs/planner.md) · On a local paired benchmark, caching the skill dictionary reduced warm p95 from **60.54 to 12.60 ms**. All 40 paired responses matched.

## Reproduce the ranking experiment

**Version 1.5** raised evidence coverage from 32/40 to 38/40 on the previous questions. On 20 new Russian and English questions, Recall@5 reached 95%. AI review found enough text to answer 15/20. All four requests that needed clarification or outside data were routed correctly. [Inspect the five gaps](docs/evidence.md) or [open the offline report](https://github.com/imejaikin/poe2-atlas/releases/download/v1.5.0/field.html).

**Version 1.4** retrieved every labelled page in the top five for 40 new Reddit questions. Version 1.3 tied that score. Only 32 of 40 sets of excerpts contained enough evidence for a complete answer in our AI review. [Inspect the eight gaps and model tests](docs/quality.md) or [download the offline report](https://github.com/imejaikin/poe2-atlas/releases/download/v1.4.0/field.html).

Check a citation against the actual search results with `python -m poe2_atlas rag Blackheart --page Blackheart --quote "chance to Intimidate"`. A match verifies the excerpt. Review the item's conditions and the wording of the claim separately.

**Version 1.3** found a relevant page first for 33 of 36 fresh Reddit questions, up from 29. [Compare rankers and snapshots](docs/patch-study.md) or [download the offline report](https://github.com/imejaikin/poe2-atlas/releases/download/v1.3.0/field.html). The Changes tab highlights four verified transitions from patch 1.0.1.

**Version 1.2** added 36 chat questions and 110 questions adapted from Reddit. Recall@5 improved on both development sets and stayed at 82.5% on 20 unseen topics. [Download the offline report](https://github.com/imejaikin/poe2-atlas/releases/download/v1.2.0/field.html) or [compare the two releases and review model answers](docs/field-study.md). The new `answers` command checks quotations and collects a separate human judgement for each claim.

From a source checkout with Python 3.11+ and SQLite FTS5, run

```sh
python -X utf8 -m poe2_atlas eval --check --out build/eval
```

Open `build/eval/index.html`. Explore the same questions across methods, inspect the ranked pages and filter for failures. The offline demo uses 54 hand-written reference cards and requires no API key, model or game files. With a [local index](#optional-reference-index), add `--profile local` to compare five methods on your own snapshot.

![Retrieval lab showing two sample ranking methods on 22 questions](docs/images/evaluation.png)

The [engineering case study](docs/evaluation.md) covers the conversion-direction bug, the 76 chat-derived questions, four separate probes, latency and the limits of this small evaluation.

The [reranking experiment](docs/evaluation.md#cross-encoder-experiment) tests whether an extra inference pass helps. For patch-sensitive questions, specify a minimum cache time in UTC with `rag "Winter's Bite" --since 2026-12-23T21:00:00Z`. The command skips undated and older candidate pages and reports insufficient evidence when none remain. It never refreshes data implicitly.

## Explore the local build lab

The lab starts in English. Use **EN / RU** at the top right to change languages. The browser remembers the setting locally. Both languages are searchable in the bundled evaluation. Expand a translated question to see the original used for scoring. Game names and source excerpts stay in their original language.

The [release wheel](https://github.com/imejaikin/poe2-atlas/releases/latest) includes the frontend, interface symbols and fonts. In a Python virtual environment, run

```sh
python -m pip install "poe2-atlas[lab] @ https://github.com/imejaikin/poe2-atlas/releases/download/v3.5.0/poe2_atlas-3.5.0-py3-none-any.whl"
python -m poe2_atlas lab
```

To build from source, use a Python virtual environment and Node.js with npm.

```sh
python -m pip install -e ".[lab]"
npm --prefix web ci --ignore-scripts
npm --prefix web run build
python -m poe2_atlas lab
```

Open [127.0.0.1:8765](http://127.0.0.1:8765). Under **Evaluation**, switch to Test and filter missed targets. Under **Interactions**, trace Winter's Bite to Herald of Ice, then try Polcirkeln to Impale. The synthetic examples run offline. **Advisor** previews the first action in demo mode.

Pass `--report build/eval/report.json` to explore a saved experiment. Add `--personal` to use your configured XML, index and PoB for support comparisons, dated references and optimization. Install the [RAG dependencies](#optional-reference-index) for local search. Edit the example in **Optimizer** to match your skill and support names. Every price comes from your inputs. Only open trusted reports and saves.

The service binds to loopback. **Traces** keeps the last 50 request timings and outcomes in memory. Export is off by default. To send tool names, timings and status to an OTLP HTTP collector, install `.[tracing]`, configure the exporter in your environment and explicitly pass `--otlp`. Review exporter settings and resource metadata before using an external collector. No question text or XML is added to spans.

### Sort a batch of loot

Open [Loot](http://127.0.0.1:8765/#loot) in the running Lab. Paste English or Russian item blocks, or drop multiple UTF-8 TXT or JSON files. JSON accepts an array of strings or objects with a `raw` string, optionally wrapped in `items` or `saved_items`. The personal Lab can read the legacy helper's `ATLAS_HOME/poe2.json` saved list on request. Demo entries are excluded. [GGG's stash API](https://www.pathofexile.com/developer/docs/reference) only covers PoE 1. The search presets copy English filters for manual use.

![A five-item batch with two essence bases, two sale candidates and one item to check](docs/images/loot.png)

The read-only MCP tool `loot_batch` and personal Lab `POST /api/v1/run/loot_batch` accept `text` or `saved: true`, optional `league`, and up to 576 items in input order. Each block needs a rarity line. Use full English advanced modifiers for essence suggestions. The resale screen looks for two compatible affixes on magic gear of item level 65 or higher. That threshold is a preference. Space assumes a standard rare item. Check special bases, conditional mods, attribute dependencies and the final build in PoB.

**Compare recrafts.** Fill out two or more routes for the same item. Use the same current sale value in each. Atlas sorts by expected gain over selling now and shows each route’s loss probability. The break-even spend is the expected proceeds minus the current sale value. A negative ceiling means the gamble loses value even with free materials. The two outcome prices and probability come from you. Ties with selling now count as breaking even.

**Appraisals and sales.** With a league selected, the personal Lab saves appraised items, screening actions and valid price comparisons to `ATLAS_HOME/loot-journal.sqlite`. Disable the local journal or pass `history:false` to skip reading and saving a batch. Demo mode is isolated. The journal stores private item text and notes. Close Atlas before backing up the file. Resetting the live form leaves the journal intact. Search by base or name to enter a confirmed sale in Chaos, Divine or Exalted and optionally hours to sell. Sales inside a set of comparables remain part of that estimate. Atlas does not watch the game or chat.

![The league journal separates estimates and listings from three confirmed sales in two currencies](docs/images/journal.png)

Batch rows include the latest exact observations by kind and up to three similar rares. After matching base, item level and modifier lines, values under ten must agree and larger rolls may differ by up to 15% of the larger value. Journal evidence stays separate from fresh price calculations. Entries at least 48 hours old are marked stale. MCP and personal HTTP `loot_history` accept `league`, optional `query`, `sold`, `offset` (20 rows per page), or `item_id` for full item details and the event timeline. Personal HTTP `loot_record` uses the row's `history.id` as `item_id`. Use a unique stable `token` per sale for retries. No write operation is exposed to MCP.

Search terms match the name and base in any order. The `summary` field counts confirmed sales on **all matching pages**, grouped by original currency. A card can have multiple sales. Market samples and estimates never add revenue. Dates indicate when observations were recorded, which may differ from when an item sold.

Each priced entry needs an explicit currency. A repeated receipt returns `existing`. A new receipt with the same league, item name, amount and currency returns `possible_duplicate` and the matching card without adding revenue. After checking, use **Record a separate sale** or retry with `distinct_sale: true` only for a separate transaction. In batch imports use stable `source` and separate `line` numbers for identical rows on one receipt. A conflicting retry rolls back the batch. Keep the data private.

For explicit local chat imports, pipe one UTF-8 JSON object to `python -X utf8 -m poe2_atlas.journal` with the same ATLAS_HOME as the Lab. Use `text` instead of `item_id` for a new item. An estimate can have just a note. Include `kind: "market"` for comparable prices and specify the essence in `projection` for a projected result.

```json
{"league":"Example","text":"Rarity: Rare\nSample\nDiamond\n12% increased Melee Damage","kind":"sale","amount":2,"currency":"divine","token":"receipt-001"}
```

Run `node web/journal-smoke.mjs` after building the web app to check sale persistence on desktop and mobile layouts against an isolated temporary database. Run `node web/journal-smoke.mjs --screens` to recreate the six English and Russian screenshots in `build/screens/`.

In the personal Lab, Appraise fetches [poe.ninja](https://poe.ninja/docs/api) material prices and exchange rates by default. Only the league and category go into the request. One snapshot per category (Essences, Forgemarks, Abyss, Ritual) serves the batch and is cached for about 30 minutes. Uncheck the option to work offline. Demo mode stays offline.

Open the trade links, check the selected modifiers and paste comparable results into the **finished gear** field. Atlas reads standard `~b/o` and `~price` lines or individual Chaos, Divine and Exalted asks. You can also enter Chaos prices separated by spaces. For the base, enter your cost including extras or paste at least three asks to use their median. Include the essence yourself only when the automatic quote is missing. Identical item text in the same league reuses the numbers for 30 minutes in the current tab. Atlas does not poll the trade site or place orders.

**Buyer profiles.** Atlas checks complementary modifiers for spell wands, physical daggers, ally sceptres, armour, jewellery and selected jewels. It shows core requirements, useful extras, secondary stats and gaps. These are editable screening rules in [appraisal.py](poe2_atlas/appraisal.py). Tier labels carry no weight. For magic bases the profile uses the projected low essence roll. Inspect unrecognised lines separately. The Sanguine Iron filter only flags rare daggers with 250+ physical DPS, +2 attack or +3 melee levels, full suffixes and an isolated mana or life on kill suffix. Check restrictions in game. The replacement is random and excluded from projected profit.

### Rare gear recrafting

Paste full English affix blocks and item level, then choose Recraft in Loot. Atlas screens known standalone weak rolls on supported armour, jewellery, belts, daggers, wands and sceptres. It excludes basic Iron, Hide and Gold above ilvl 64. Apply all [Forgemarks](https://poe2db.tw/us/Forgemarks) before reforging once. Replacements are random and permanent. [Desecration](https://poe2db.tw/us/Desecrated_Modifiers) on a full item can remove a valuable mod. Open-slot options include omens. Selected physical daggers at ilvl 72+ also get a Perfect Essence of Battle scenario with random suffix loss.

For API/MCP, read `rows[].routes` from `loot_batch` and optionally submit `"scenarios":[{"index":1,"route":"incurable_hide","as_is":3,"success":30,"failure":0,"chance_pct":50,"cost":15}]` with the batch. These are illustrative net Chaos values. The total material cost override takes precedence over exchange quotes. The as-is fallback uses comparable prices for the current rare. Each route returns `economics`. Lab exports interactive inputs under `simulation`. Break-even is current proceeds plus incremental cost. Expected gain subtracts this from probability-weighted proceeds. Unknown quotes and chances remain unknown. Supply the probability of the entire result.

**Price evidence.** The `price_signal` tool and the Lab use the same local calculation. Provide comparable `listings` such as `[{"chaos":3,"hours":96}]` and optionally recent completed `sales` such as `[{"chaos":3}]` and a total `cost`. Use a single league and gear profile. In the Lab, paste listings with standard relative times following their prices. Enter verified sale prices in the separate field. The time to sell and turnover remain unknown.

The full median needs three asks. For a test price, split sorted asks at the first 2.5× jump and use the median of up to five cheapest offers in the lower group, requiring three. Two of the cheapest three aged 48h or more bring the target down to the lowest ask. Three recent sales can supply or cap the target. For margin, cap it again at index `min(2, floor((n-1)/4))` of the lower group when at least three asks exist, then subtract cost. A sparse lower group alone can flag a loss but cannot justify positive margin. Prices are heuristics. Check fees separately.

For HTTP or MCP batches, `listings`, `sales` and `costs` are arrays of `{"index":1,"chaos":5}` with one-based input positions. Listings also accept optional `hours`. Supply one all-in cost per item. To add an automatic essence price, pass `exchange: true`, `league` and `base_costs` instead of `costs` for that item. If the feed fails, that margin stays unknown.

## Check sources across patches

For a paired ranking test, [back up the SQLite index too](docs/patch-study.md#reproduce). Save a snapshot of a local reference index before refreshing it. After rebuilding the index, save a second snapshot under another name. These private files contain reference text. Keep them outside version control.

```sh
python -m poe2_atlas snapshot before.gz
# Refresh the index separately, then run the following commands.
python -m poe2_atlas snapshot after.gz
python -m poe2_atlas changes before.gz after.gz --query "Winter's Bite"
python -m poe2_atlas lab --snapshots before.gz after.gz
```

The Changes tab shows up to 100 differences. Coverage, wording and chunk boundaries can all affect this comparison. Verify changes in the game's official patch notes before inferring new behaviour. Run `python -m poe2_atlas audit` on a configured index to check quoted evidence or supply [structured answers for review](docs/evaluation.md#checking-quoted-answers).

## One-command Codex setup

You need **Python 3.11+** with `venv` and pip, curl, and the [Codex CLI](https://developers.openai.com/codex/mcp/) on your PATH. Check that `codex --version` works. Run as your regular user.

**Windows · PowerShell**

```powershell
curl.exe -fsSL https://github.com/imejaikin/poe2-atlas/releases/latest/download/install.py | python -I -
```

**macOS · Linux**

```sh
curl -fsSL https://github.com/imejaikin/poe2-atlas/releases/latest/download/install.py | python3 -I -
```

The command runs the latest [release installer](https://github.com/imejaikin/poe2-atlas/releases/latest). You can download and review `install.py` first, then run `python -I install.py`. It checks the wheel against a pinned SHA-256, installs it in a private environment, tests the 17-tool server and registers it with `codex mcp add`.

**Open a new Codex chat** and ask *“Use poe2-atlas to run brief. Which build did you find?”* You should see a labelled example until you save your own PoB2 XML as `~/.poe2-atlas/build.xml`. Ask again after saving. Both `brief` and `build_audit` can preview labelled examples. Native simulations and the PoE2DB index require [additional setup](#pick-the-tools-you-need).

<details>
<summary><b>Use an existing build, verify the connection or uninstall</b></summary>

- To use an existing save, append `--build "D:\Builds\My Shadow.xml"` to the install command. Atlas reads that file in place. The installer also picks up the [Atlas environment variables](#install-on-windows) listed below.
- Run `codex mcp get poe2-atlas` to check registration. If the client was already running, restart it if the tools do not appear.
- Repeat the same command to check or upgrade the installation. Conflicting entries are preserved. Append `--name atlas-alt` to install alongside one.
- Disconnect with `codex mcp remove poe2-atlas`. To remove the default Python environment, delete only `~/.poe2-atlas/runtime/poe2-atlas` after closing Atlas. Keep your XML and history.

</details>

![Atlas HTML report with character stats, an Ambushing strike and two weapon sets](docs/images/overview.png)

*Synthetic level 75 Infiltrator · Windows · PoB2 0.27.0. In this example, weapon set II has higher Blade of Night DPS at the same mana cost. The numbers cover the selected strike only.*

## What you can ask

| Question | How Atlas checks it |
|---|---|
| Which support should I replace? | Finds compatible candidates, then runs the swaps on copies of the saved build. |
| What's within five passive points? | Compares paths from allocated nodes and shows their cost and stat changes. |
| Can this dagger roll the modifier I want? | Checks the base, item level and occupied modifier groups. |
| Why does a guide use a different setup? | Shows which skills, supports, equipment and weapon sets the XML contains. |

![Guide matches and support gems linked to each skill in the same example](docs/images/links.png)

The HTML report, CLI and MCP tools use English. You can search in English or Russian. Ranking currently focuses on daggers, stealth, freeze and impales.

## Run from source

[Download the source](https://github.com/imejaikin/poe2-atlas/releases/latest) or clone the repository.

```sh
git clone https://github.com/imejaikin/poe2-atlas.git
cd poe2-atlas
```

Use Python 3.11+ from this directory. The core uses only the standard library.

```sh
python -X utf8 -m poe2_atlas demo
python -X utf8 -m unittest discover -s tests
```

The demo is a synthetic level 72 Invoker. Its XML exercises the parser only. Optional integration tests skip when local dependencies are absent.

## Install on Windows

Run in PowerShell. Use absolute paths and replace the example values with your own.

```powershell
python -m venv .venv
$py = (Resolve-Path .venv\Scripts\python.exe).Path
& $py -m pip install .
$env:ATLAS_BUILD = 'D:\Builds\my-build.xml'
& $py -X utf8 -m poe2_atlas brief
```

On Linux or macOS use the same Python module with your own interpreter and exported environment variables. Native PoB simulation currently requires Windows x64.

<details>
<summary><b>Paths for builds, simulation and local data</b></summary>

| Variable | Meaning and default |
|---|---|
| `ATLAS_HOME` | Private cache, history and report directory. Defaults to `~/.poe2-atlas`. Keep it outside your repository. |
| `ATLAS_BUILD` | Manually saved, trusted PoB2 XML. Defaults to `ATLAS_HOME/build.xml`. |
| `ATLAS_POB` | Trusted portable [PoB2 release](https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2/releases) containing GameVersions.lua, Data, TreeData, Launch.lua and lua51.dll. Defaults to `ATLAS_HOME/pob`. |
| `ATLAS_GRAPHICS` | Absolute path to src/_SimpleGraphic.def.lua from the corresponding [PoB2 source](https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2). Defaults to that filename in ATLAS_POB. |
| `ATLAS_MODEL` | Directory containing tokenizer.json and model_quantized.onnx. Defaults to `ATLAS_HOME/atlas-model`. |

</details>

To generate the HTML report shown above for your own character, configure the native engine paths and run `poe2-atlas report`. Open the resulting `Atlas.html` in your private data directory.

### Connect a client over stdio

Configure the interpreter from the virtual environment as the command and `-B -X utf8 -m poe2_atlas serve` as its arguments. The process must receive the settings above. Example for the Codex CLI, using a distinct server name to avoid replacing an existing configuration

```powershell
codex mcp add atlas-example --env "ATLAS_BUILD=$env:ATLAS_BUILD" -- $py -B -X utf8 -m poe2_atlas serve
```

Add separate `--env "ATLAS_POB=..."` and `--env "ATLAS_GRAPHICS=..."` arguments before `--` for native calculations. Pass ATLAS_HOME as well if you changed its default. Keep local MCP configuration out of Git.

### Pick the tools you need

| Tools | Setup |
|---|---|
| `brief`, `diff`, `guides`, `connections` | Saved XML. Use the CLI command `record` to store a baseline for diff. |
| `search`, `craft` | PoB2 data. Run `poe2-atlas index` for keyword search. |
| `loot_batch` | Local item text and saved PoB2 gear. Optional poe.ninja rates, manual listings and costs. |
| `compare_drop`, `simulate`, `paths`, `market` | Native PoB2 plus the XML. Market takes user-supplied offers and never makes trades. |
| `rag`, `support_check`, `knowledge_status`, `mod_tiers` | Optional PoE2DB index. |
| `synergies` | Index and XML. Point budgets and support replacement additionally require native calculations. Set ATLAS_POB to resolve allocated nodes. |

## Optional reference index

Review the source providers’ terms before using this feature. The distribution contains no scraped corpus or model. Only an explicit sync downloads reference pages and the pinned model. The first run uses several hundred HTTP requests with delays. It respects robots.txt paths and stops on HTTP 403 or 429. Use existing local caches where possible.

```powershell
& $py -m pip install ".[rag]"
& $py -X utf8 -m poe2_atlas sync-db
& $py -X utf8 -m poe2_atlas rag "Glory" --kind mechanic --limit 2
& $py -X utf8 -m poe2_atlas synergies --topic Eclipse --goal "Glory gain on bosses"
```

The index combines SQLite FTS5 and CPU ONNX embeddings. Run `reindex` to update from local pages, `reindex --full` to bypass page reuse, `rollback-index` to restore the previous index or `sync-db --refresh` to refresh primary sources. Additional detail pages can be requested with `sync-db --expand skill --limit 10`, also supporting `support` and `unique`. Coverage is selective. A missing compatibility list yields an unknown result. Check original sources, gem categories, requirements, weapon sets and effects marked unparsed before spending currency. Changes to upstream data or markup may require parser updates.

## Trace a conditional interaction

With the optional local index, run

```sh
python -m poe2_atlas trace "Winter's Bite" "Herald of Ice"
python -m poe2_atlas trace "Polcirkeln" "Impale"
```

In MCP, supply `topic` and `goal` to `connections`. A bounded search follows directed relationships extracted from matching descriptions. Each edge carries a condition, a short evidence span, its source and cache time. The first example requires a freeze, a kill while frozen, and the correct non-Herald attack hit. Polcirkeln can enable shattering on chill. This alone cannot establish freeze for impale. Unrecognised wording, missing pages or no path return `unknown`. Coverage is deliberately narrow. Check the current patch before relying on an edge.

## Check a recommendation before spending

The MCP client can supply a scenario to `advise`. A bounded policy checks the active set and reference coverage before a native calculation. Each step reports the tool name, outcome and wall time. The client handles language generation. The policy runs no external model or market request.

```sh
echo '{"question":"Compare these supports","skill":"Blade of Night","weapon_set":1,"replace_support":"Momentum","support":"Elemental Armament II","ambush":true}' | python -m poe2_atlas call advise
```

The `optimize` tool accepts up to four manual changes and four automatic passive paths, with six candidates total. It checks eligible subsets in PoB batches of up to 12. The Pareto frontier compares DPS, life, energy shield, evasion, mana cost, points, Chaos Orbs and gold. Minimum elemental resistances, life, attributes and unreserved Spirit are feasibility checks. An empty change list in the results refers to the current setup. Indices start at one.

```json
{
  "skill": "Blade of Night", "weapon_set": 1, "ambush": true,
  "budget": 3, "gold": 0, "min_life": 1400, "min_resist": 60,
  "changes": [
    {"replace_support":"Momentum","with_support":"Elemental Armament II","chaos":0,"gold":0},
    {"replace_support":"Momentum","with_support":"Heft","chaos":1,"gold":0}
  ]
}
```

Use the example as input to `python -m poe2_atlas call optimize` with a matching save. Prices are illustrative. To include a passive, set `"points": 2` at the top level and add a change such as `{"passive_node":630,"chaos":0,"gold":0}` using an ID returned by `paths` for that build. The optimizer verifies reachability in a separate PoB call. Set `auto_paths` to request automatic candidates. Overlapping travel nodes count once. PoB must confirm the combined allocation. The synthetic [two-set fixture](tests/dual.xml) and [native tests](tests/test_dual.py) exercise this flow. Known support category conflicts are rejected. Inspect `unknown_categories` and PoB warnings before acting.

Greedy and width-two beam results replay feasible subsets, while exhaustive search can find a pair even if each change alone fails a requirement. The replay compares solution quality only.

## Privacy and limitations

The MCP tools are read-only. Atlas does not monitor gameplay, the clipboard or game memory. The CLI can save private data to disk. A connected client receives the tool results and may send them to its model provider. Use only trusted XML files, PoB binaries and Lua sources. The worker runs native code and is not a security sandbox. Never post raw XML, databases or generated HTML in an issue.

The native adapter was tested on Windows with PoB2 0.27.0. Unsupported effects and conditional bonuses can change real performance. Guide matches are curated examples. The HTML report focuses on skills in the Infinite Eclipse setup.

Unofficial community project. See [MIT license](LICENSE) and [notices](NOTICE.md).
