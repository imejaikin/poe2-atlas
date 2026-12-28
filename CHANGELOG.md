# PoE2 Atlas 3.5.0

- **3.4** adds checked_answer across the local Lab, HTTP API and MCP. Review exact numeric readings, replay proposed citations against an XML signature and reject stale or mismatched evidence. The default router is local. A separate CLI accepts an optional local Ollama planner.
- **3.5** opens a five-question synthetic beta in English and Russian. Ratings are opt-in and exported manually. The offline aggregator separates usefulness, reviewer checks, abstentions, timing and observed return visits.
- [Evaluation and review protocol](docs/beta.md). Windows upgrade and rollback tests use the published 3.3.0 installer.

# PoE2 Atlas 3.3.0

- Atlas Desktop for Windows x64 opens the build check in a Tauri 2 window. Choose English or Russian, run the demo or select a local PoB2 XML.
- The per-user installer includes an isolated Python runtime. Rust starts the Lab on loopback, checks dependencies and owns the process tree.
- The Windows rehearsal checks the first rendered recommendation and verifies XML, settings and journal preservation across an upgrade and rollback using a previous-version fixture. [Desktop guide](docs/desktop.md).

# PoE2 Atlas 3.2.0

- **3.1** connects personal Loot rows to `compare_drop`. Run clear and boss comparisons on both eligible sets, test either ring or dagger slot and inspect lost defences, changed modifiers and unmet requirements.
- **3.2** adds dependencies, current attribute and Spirit checks, missing passive groups and a first affordable step to **Guides**. Load a local JSON target or adapt a preset. The offline demo includes a two-slot example and an interactive budget.
- [Import and verification guide](docs/transition.md). Existing builds and journal data stay local.

# PoE2 Atlas 3.0.0

- **2.9** opens personal Lab on the saved character, adds keyboard paths to findings and ships checked journal backup and restore. The offline wheel rehearsal tests clean installation and upgrades from 2.8.1.
- **3.0** connects focused questions in English and Russian to findings, clear, boss and defence goals. Recheck step deltas in PoB. An optional Rust solver independently verifies the selected paths.
- The [walkthrough](docs/decisions.md) covers limitations, refusal cases, recovery and local verification.

# PoE2 Atlas 2.8.1

- Sort up to 576 pasted or imported items in the local Lab. Inspect relevant affixes, essence candidates and recrafting options.
- Compare recrafts against a sale today. Enter costs, prices and probabilities to see expected returns and downside risk.
- Keep estimates, comparable listings and confirmed sales separate in a local journal for each league.
- Add three read-only MCP tools, `loot_batch`, `price_signal` and `loot_history`. Cover the journal with desktop and mobile browser checks and reproducible screenshots in English and Russian.

# PoE2 Atlas 2.8.0

- **2.7 · Numeric checks.** Replay saved PoB values with the reference labels withheld. Bind claims to a snapshot and two native calculations. Refuse missing evidence, unsupported metrics and stale comparisons.
- **2.8 · Ordered upgrades.** Compare up to four changes for clear, boss damage and defence. Check both profiles at every step with fixed gold and three chaos budgets.
- Three read-only tools, HTTP contracts, bilingual UI and a synthetic offline walkthrough. [Method and limits](docs/upgrades.md).

# PoE2 Atlas 2.6.0

- **2.5 · Build comparison.** Compare per-set skill links, equipment and optional upgrades with three reference routes or a versioned local target. Inspect passive differences and alternative costs.
- **2.6 · GraphRAG.** Explore source-backed paths from the saved character and reproduce a paired bilingual retrieval study. General lookup keeps the guided ranker.
- New read-only tools `compare_build` and `graph_rag`, versioned HTTP endpoints, bilingual Lab views and offline examples. [Read the guide](docs/routes.md).

# PoE2 Atlas 2.4.0

- **2.3 · Passive exchanges.** Move one or two points within the same pool. Check connectivity, refund order and cost. Verify the shortlist by reloading both sets in PoB and matching node IDs and allocation modes. Review hit and poison results separately.
- **2.4 · Trade.** Generate a public trade search link locally. Compare up to six manually supplied offers across both sets, with a price timestamp, a single currency, gold fees and requirement checks.
- [Usage and evaluation](docs/planning.md). Available in Character, CLI, HTTP and MCP as `respec`, `trade_search` and `compare_offers`.

# PoE2 Atlas 2.2.0

- **2.1 · Character.** Inspect gear, skill groups and both weapon sets. Explore allocated and adjacent nodes with search, pan, zoom and keyboard controls. The personal Lab reads local PoB2 textures. Optional `sync-icons` caches matching item images from PoE2DB.
- **2.2 · Build audit.** Inspect Spirit, resistance gaps, requirements, support families, known incompatibilities and weapon-set assignments. Follow a finding to the relevant slot, group or node. The same rules power the Lab, CLI, HTTP and the read-only MCP tool `build_audit`.
- [Setup and limitations](docs/character.md). The public demo, screenshots and video use a synthetic build. No game images or private saves are included.

# PoE2 Atlas 2.0.0

- [Open the standalone Build Lab](https://imejaikin.github.io/poe2-atlas/). The downloadable HTML bundles a synthetic reference graph, planner and retrieval report. It works offline without keys or personal files.
- Navigate paths by keyboard, inspect evidence and return to the selected effect after comparing upgrades. Change cost, life and passive limits or inspect every rejection. Mobile results keep labels next to each value.
- Personalise nodes with browser-local icons. Switch between English and Russian. Press **?** for keyboard help.
- [Engineering case study](docs/engineering.md) with reproducible commands, benchmark conditions and evidence gaps. The [browser checks](web/tour.mjs) exercise five offline viewport widths and can record a silent walkthrough.

# PoE2 Atlas 1.9.0

- **1.8 · Incremental indexing.** Reuse parsed pages and unchanged documents, verify a staged SQLite generation, and restore the previous index with `rollback-index`. Inspect direct build matches and conditional dependencies with `changes BEFORE AFTER --xml BUILD`.
- **1.9 · Operations.** Start the synthetic demo with `docker compose up --build`. Explore the versioned FastAPI schema, opt into a local OpenTelemetry collector and inspect queue and execution times separately for native PoB requests.
- **Measurements.** Five paired rebuilds on a local corpus, 6.63× median speedup on a 4.99% localisation edit. The warm graph p95 was 16.05 ms under concurrent lexical search. [Conditions and reproduction](docs/operations.md).

# PoE2 Atlas 1.7.0

This release includes both milestones.

- **1.6 · Knowledge graph.** Explore from one topic, inspect conditions and flag possible conflicts. Skill–support compatibility stays separate from effect chains.
- **1.7 · Build optimizer.** Combine automatic passive routes with gear and support changes in up to 64 subsets. Count overlapping travel once and check what PoB actually applied. Explore trade-offs or inspect failed constraints in English and Russian.
- **Reproducibility.** Run `python -m poe2_atlas.benchmark` against a local index. See the [method, results and limits](docs/planner.md). The default Lab demo uses synthetic scenarios.

# PoE2 Atlas 1.5.0

- Guided search joins overlapping descriptions, selects skill details and retrieves resource sources. AI review found sufficient evidence for 38 of the previous 40 questions, up from 32.
- On a separate set of 20 English and Russian questions, Recall@5 improved from 82.5% to 95%. Evidence was sufficient for 15. Four additional requests needing clarification or live information were routed correctly.
- Build Lab opens the bilingual evaluation when available. Inspect both the translated question and the original. Download field.html for the offline report.
- Use eval --export-passages to create a private review packet and --min-coverage to enforce complete reviews. Use rag --claim with --page and --quote to flag possible attribution, numeric range and condition errors. These warnings require review.

# PoE2 Atlas 1.4.0

- Search distinguishes player and enemy thresholds, handles shorthand and linked mechanics, and limits repeated support tiers. Recall@5 on the previous 36 questions rose from 88.89% to 100%.
- Both rankers found all labelled pages on 40 new Reddit questions. AI review found enough evidence in 32 of 40 cases. Download field.html to inspect all eight gaps offline.
- Use `eval --suite field --profile local --split unseen --min-recall5 0.95` to enforce the target. Passage reviews are bound to the exact excerpts.
- Verify citations with `rag --page ... --quote ...`. Compare model responses with direct excerpts using the answers command. Local routing raised the focused 9B audit from 9 to 16 passes out of 26. Both runs passed 9 of 19 factual tasks.

# PoE2 Atlas 1.3.0

- Compare two local reference indexes with `eval --profile local --suite field --previous-index before.sqlite --out build/comparison`. The two runs share the ranker and question set.
- Changes now highlights four transitions checked against the official 1.0.1 notes. The site label uses the newest version link, even when a league countdown appears first.
- Added 46 questions from separate Reddit threads. Corrected nine reference labels for both rankers. On 36 fresh questions Hit@1 rose from 29/36 to 33/36. Recall@5 increased from 87.50% to 88.89%, with one regression on player stun threshold.
- Download field.html for the ranking comparison or corpus.html for the index comparison. Both work offline.

# PoE2 Atlas 1.2.0

This release combines the 1.1 retrieval work and the 1.2 answer evaluation tools.

- Search now handles short skill names, augment names, support tiers and related mechanics. The router asks for missing context more often on ambiguous requests.
- Compare rankings on the same corpus with `eval --suite field --profile local --baseline previous.json`. Build Lab links to source discussions and shows which questions gained or lost relevant results.
- The new dataset adds 36 anonymized chat cases and 110 paraphrased Reddit questions. On 20 topics held out after development, Recall@5 stayed at 82.5% and Hit@1 fell from 85% to 80%. Development gains have yet to generalize.
- Export 26 prompts with `answers`, import predictions or run an installed local Ollama model. Check quotations against supplied passages and review each claim. Independent model accuracy remains unmeasured.

# PoE2 Atlas 1.0.1

- Build Lab now opens on a skill map. Select a step to inspect its conditions and evidence.
- Switch between English and Russian without losing your current inputs. The language setting stays in your browser.
- Search the bundled evaluation in either language. Translations affect display only. Scoring uses the original questions.
- The release wheel bundles the web client with local Literata and Golos Text fonts. Install the lab extra to run it without a Node.js build.

# PoE2 Atlas 1.0.0

A local companion for Path of Building 2 and MCP clients. Start with the portable demo, inspect a retrieval failure, then run a native comparison on a trusted save.

## Since 0.4.0

- Reproduce a [ranking experiment](docs/evaluation.md) on 76 de-identified player questions and four diagnostic probes. Compare BM25, multilingual E5, hybrid ranking, domain rules and an optional cross-encoder. A separate 26-case audit checks source attribution, reference phrases and abstention.
- Inspect directed interactions with source dates and conditions. Save private snapshots before and after refreshing the reference index and compare text changes.
- Use `advise` for bounded evidence collection. Use `optimize` to compare combinations of item, support and shared passive changes. Check constraints and outstanding warnings before spending currency.
- Explore the optional local React and FastAPI lab. Try the synthetic graph, compare experiments and inspect request timings. OTLP export is opt-in.
- Validate both weapon sets against a synthetic native fixture, including Spirit reservations, support categories and the zero attribute requirement case.

## Installation and scope

See the [setup instructions](README.md#one-command-codex-setup). Existing users can reuse their managed Atlas installation with the same settings. The wheel contains the CLI, MCP server and portable evaluation. The optional web app requires a source checkout and npm. Native simulations require Windows x64 and a separate trusted PoB2 installation. No game files, personal build exports, reference database or model weights are bundled.

Scores measure retrieval, routing and supporting passages on small samples. Generalisation and free-form model answer quality require independent evaluation. Atlas does not control the game or submit trades.
