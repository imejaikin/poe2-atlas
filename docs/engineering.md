# From a dagger to a defensible build decision

[Open the lab](https://imejaikin.github.io/poe2-atlas/) · [Watch the 28-second tour](https://github.com/imejaikin/poe2-atlas/releases/download/v2.0.0/atlas-tour.webm) · [Download the offline edition](https://github.com/imejaikin/poe2-atlas/releases/download/v2.0.0/atlas-demo.html)

A player asked whether a ring that converts cold damage to lightning would improve their build. The character used a dagger that freezes enemies on an opening blow. A damage comparison alone misses why the build felt good. Frozen enemies can shatter on death, and shattering with the right attack can trigger Herald of Ice.

That question shaped Atlas. Its retrieval layer locates the wording, a directed graph identifies the conditions, and an optional Path of Building 2 adapter measures changes on a copy of the character. Each stage can stop with insufficient evidence.

![Selecting an effect in the synthetic build](images/lab.png)

## Two mistakes a useful assistant should prevent

**Treating related concepts as interchangeable.** In Interactions, choose Polcirkeln and trace a path to Herald of Ice. The ring permits shattering a chilled enemy. Change the destination to Impale. The sample has no such path. The permission to shatter does not establish that the target is frozen. A missing edge only says the indexed rules could not prove the link.

**Optimizing an infeasible build.** Open Compare upgrades. The four candidate changes give 16 subsets including the baseline. Four subsets require six passive points and exceed the three-point limit. Of the 12 scored examples, ten sit on the Pareto frontier. Select Ring + Life path and set the chaos budget to zero. Six remain. Try strict limits to see why every subset failed. The reader retains the effect as a way back. Its illustrative scores are fixed independently of the selected effect.

![Inspecting cost and defence alongside damage](images/frontier.png)

The demo filters precomputed non-dominated rows. If A dominates B and B passes an upper cost bound and a lower life bound, A must pass both too. This shortcut holds because all four limits follow the objective directions. An arbitrary filter such as “must use this ring” would require a fresh frontier. [The test](../tests/test_showcase.py) checks all 180 selectable settings against exhaustive recomputation.

## Architecture

```mermaid
flowchart TD
  Client[CLI or read-only MCP] --> Router[Route and validate inputs]
  Lab[React and TypeScript lab] --> API[Loopback FastAPI]
  API --> Router
  Router --> Search[SQLite FTS5 and optional ONNX embeddings]
  Router --> Graph[Directed rules with evidence]
  Router --> Planner[Bounded subset search]
  Cache[Cached reference pages] --> Staging[Stage and validate SQLite generation]
  Staging --> Search
  Staging --> Graph
  Planner --> Queue[Serialized native engine calls]
  XML[Opt-in saved XML] --> Queue
  Queue --> Lua[PoB2 Lua adapter on Windows]
  Lua --> Pareto[Constraints and Pareto frontier]
  Fixtures[Synthetic corpus and scored examples] --> Export[Offline export]
  Export --> Reader[Standalone browser lab]
```

- **Retrieval and routing.** A price question requires a live source. A build-specific number needs simulation. For reference questions the optional local index can combine lexical and multilingual dense rankings. [Evaluation](evidence.md) scores the route, retrieval and evidence coverage separately.
- **Interaction graph.** [Rules](../poe2_atlas/mechanics.py) match narrow phrases, retain excerpts and distinguish effects from modifiers, blockers and compatible supports. Discovery can suggest a combination without claiming its numerical benefit.
- **Planning.** The [native planner](planner.md) shortlists paths, evaluates up to 64 combinations and exposes engine warnings. A Pareto result depends on the shortlist, objective set and supplied prices. It cannot certify the best build in the game.
- **Operations.** The [service](operations.md) separates queue time from execution time. Staged index updates retain a verified previous generation. CI exercises restart recovery and checks the synthetic HTTP workload using k6 and a local OpenTelemetry collector.

## What changed and how it was measured

| Experiment | Before | After | Evidence and limits |
|---|---:|---:|---|
| Retrieval, 20 new Reddit-derived scenarios, ten per language | 82.5% Recall@5 in 1.4 | 95% in 1.5 | [Review](evidence.md) found sufficient excerpts for **15/20**. Selection and grading used the same AI assistant. There was no independent review. |
| Index refresh, 1,021 of 20,457 passages changed | 9.8706 s full | 1.4899 s incremental | [Five paired runs](results-1.9.json) on cached pages and vectors, median ratio **6.63×**. Document, labelled graph and compatibility digests matched. |
| Access to the example | Local server or Docker | One offline HTML file in 2.0 | [Playwright](../web/tour.mjs) opens the file with networking disabled at 320, 390, 768, 1024 and 1440 CSS pixels. |

The [1.9 load test](operations.md#load-and-recovery-checks) used Windows, a Ryzen 7 7700X and two fixed queries at ten requests per second each for 30 seconds. Across 602 scheduled iterations the warm HTTP p95 was **16.05 ms** for the graph and **27.48 ms** for lexical retrieval. First calls took 474.66 and 75.00 ms respectively. The experiment excludes generation, simulation and diverse traffic. These historical measurements describe their tagged experiments. They do not measure v2 answer accuracy or browser speed.

## Reproduce the public path

Use Python 3.11+ and Node.js 22+ in a fresh checkout. No credentials, models, personal XML or game installation are needed for this path.

```sh
git clone --branch v2.0.0 https://github.com/imejaikin/poe2-atlas.git
cd poe2-atlas
npm --prefix web ci --ignore-scripts
npm --prefix web run build
python -m pip install ".[lab,tracing]" httpx
python -m unittest discover -s tests -v
python -m poe2_atlas eval --check --out build/eval
python -m poe2_atlas.showcase
cd web
npx playwright install chromium --only-shell
node smoke.mjs
node tour.mjs
node tour.mjs --record
```

Open `build/site/index.html` at the repository root. The optional recording lands in `build/browser/atlas-tour.webm`. To repeat the historical experiments with your own catalogue, follow the [benchmark prerequisites](operations.md#paired-index-benchmark) and [retrieval procedure](evidence.md). Data changes can move those results.

## Design and privacy

I used [Open UI](https://github.com/21ar/open-ui) as an interaction reference for keeping a selection visible while inspecting its details. Atlas uses its own SVG symbols and bundled fonts. Choose a node, then use the image control to replace its symbol with a local PNG or WebP. This choice stays in the browser. Press **?** for help and **Esc** to close.

The [exporter](../poe2_atlas/showcase.py) constructs a temporary sample corpus and serializes only sample traces, ranking results and the example planner. It accepts no personal report or XML path. The file embeds its scripts, styles, fonts and licenses. Links to the repository open only when followed. Live build tools remain in the local app. A browser demo cannot verify a particular character, patch or market price.
