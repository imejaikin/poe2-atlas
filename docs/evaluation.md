# Which way does damage flow?

This case study covers the original evaluation through 1.0.1. See the [1.2 field study](field-study.md) for the expanded dataset, paired rankings and claim review.

A player asked which ring converts **cold to lightning**. The first hybrid retriever put Call of the Brotherhood in second place. That ring converts lightning to cold. The intended item, Whisper of the Brotherhood, came sixth. Both descriptions contain almost identical words. Their order changes the answer.

Atlas now looks for explicit conversion language and two ordered damage types. It rewards a matching direction and penalises the reverse. It also recognises mentions of several entities in one question and keeps their separate reference pages in the candidate pool. The rules use terms and indexed names. They never read the relevance labels.

## Run the experiment

From the repository root, try the portable profile with Python 3.11+ and SQLite FTS5.

```sh
python -X utf8 -m poe2_atlas eval --check --out build/sample
```

Open `build/sample/index.html` in a browser. It embeds its data and loads no scripts, fonts or styles from the network. The matching `report.json` contains per-case rankings, predicted first actions, latencies, missing labels and the dataset and document fingerprints. This profile builds a temporary index from [54 hand-written cards](../poe2_atlas/sample.tsv). It checks the pipeline and known failure cases on every CI run. Its scores do not estimate performance on the full catalogue.

With the [optional local index](../README.md#optional-reference-index) already built, run

```sh
python -X utf8 -m poe2_atlas eval --profile local --check --out build/local
python -X utf8 -m poe2_atlas eval --profile local --split dev
python -X utf8 -m poe2_atlas rag "какое кольцо переводит холод в молнию" --mode lexical_guided
python -X utf8 -m poe2_atlas route "сколько стоят перчатки на трейде?"
```

The last command returns `external`. No trade request or tool invocation occurs. The MCP client still chooses which tool to call.

## Data card

The [dataset](../poe2_atlas/questions.tsv) comes from one Russian-speaking player's questions about a dagger build, often mixing Russian slang and English item names. The unit is a single question. There are no chat logs, attachments, player names or private XML exports in the fixture.

| Origin | Count | Treatment |
|---|---:|---|
| verbatim | 14 | Short original snippets with surrounding whitespace stripped |
| edited | 36 | Spelling, punctuation, slang or a long request shortened |
| context | 26 | Reconstructed with a linked item, screenshot or prior message |
| probe | 4 | Developer reformulations of previously observed misses |

Each case has one proposed first action. `external` asks for current evidence beyond local tools. `clarify` marks a missing referent or constraint. A question may require several actions. The evaluation checks the first suggestion alone. Many preferences are judgement calls.

Only cases with nonempty `targets` contribute to retrieval metrics. The labels are page slugs for relevant evidence. A correct page can still be insufficient to answer a question, especially one about a new patch. Multiple required pages share the weight of a single query equally. Different pages can use the same name. Chunks pointing to the same slug count once in the returned list.

| Split | First actions | Ranked questions | Use |
|---|---:|---:|---|
| dev | 37 | 25 | Explore failures and tune heuristics |
| test | 39 | 22 | Regression comparison across different scenario families |
| diagnostic | 4 | 4 | Replay the four known misses separately |

The validator rejects duplicate canonical questions and scenario families crossing splits. Individual skills and items can recur. These are small, hand-labelled regression sets. We inspected test failures during development, so this is not a blind estimate. Future claims about generalisation need new questions collected after the rules are frozen, other builds and independent label review.

## Local results

One Windows CPU run over **20,319 chunks**, site marker `Version_1.0.1`, indexed 2026-12-23 at 20:12 UTC+3. This marker comes from a link on the source home page. It cannot certify that each underlying record matches the patch. SQLite 3.50.4, quantized multilingual-e5-small revision `761b726d`. Dataset SHA-256 starts with `7e3bced5b946`, document fingerprint with `f73067a88c28`. Rebuilding from changing web pages can yield different results.

| Method | Hit@1 | Recall@5 | MRR@10 | p50 ms | p95 ms |
|---|---:|---:|---:|---:|---:|
| BM25 | 54.55% | 63.64% | 0.636 | 2.8 | 9.8 |
| Dense E5 | 18.18% | 36.36% | 0.312 | 9.8 | 13.9 |
| Original hybrid | 63.64% | 79.55% | 0.750 | 25.8 | 36.2 |
| Lexical + rules | 81.82% | 86.36% | 0.864 | 5.6 | 13.1 |
| Hybrid + rules | 81.82% | 84.09% | 0.864 | 16.3 | 23.4 |

On the 22 ranked test questions both guided variants found a relevant first result **18 times**, up from **14**. The lexical variant also had slightly better recall here. On dev, hybrid + rules achieved 96.00% recall against 92.67% for lexical + rules. We kept both modes. Adding another model should earn its latency by helping on new questions, especially descriptions that omit item names.

The first-action rules matched 38 of 39 test labels. They routed the question about red Leylines text to a build snapshot while the label requests reference evidence. All 11 test cases marked for clarification or external evidence were routed to one of these two actions. These figures do not measure an LLM's tool calls, generated answers or citation faithfulness.

The four diagnostic probes went from zero to four first-place hits. Those failures informed the implementation, so they are excluded from both tables of quality scores.

## What changed and what failed

1. **Freeze the baseline.** The top ten source URLs for the 51 ranked cases matched before and after extracting the original ranking function from the build-specific code.
2. **Compare like with like.** BM25 and E5 use the original bilingual expansion. The hybrid combines reciprocal ranks with term, intent and exact-name bonuses. Guided variants add longest entity spans, inferred categories, an extra typed lexical pool and directional checks. An explicit kind filter always wins.
3. **Check regressions.** Boosting every ring mention pushed Whirling Blades from second to fourth in a question about attacking with an equipped ring. We restricted the boost to lookup cues or mechanical constraints. Expanding extraction terms unconditionally displaced Excision, so we limited that expansion to typed searches.
4. **Keep the failure list visible.** Use the case explorer's missing-reference and lower-rank filters. Inspect the top pages, proposed action and provenance before changing rules.

Hit@1 counts any relevant top result. Recall@5 averages the fraction of labelled pages found per question. MRR@10 averages reciprocal first relevant rank, assigning zero to misses. Latencies are nearest-rank percentiles from one timed pass after warm-up. Method order is fixed and caches are shared, so the latency figures are indicative. The `--check` policy rejects missing target pages, action accuracy below 90%, a guarded case routed to a local answer, a known probe missing first place, or a drop over 0.03 in a ranked metric compared with the profile baseline.

## Cross-encoder experiment

We tested multilingual MiniLM on the guided top ten. The model sees each original question paired with a candidate name and evidence text. The experimental ordering uses the logit alone. Its input has a maximum of 256 tokens per pair. Inference uses ONNX Runtime on two CPU threads.

| Same run, 22 ranked test questions | Hit@1 | Recall@5 | MRR@10 | p50 ms |
|---|---:|---:|---:|---:|
| Guided | 81.82% | 84.09% | 0.864 | 16.7 |
| Guided candidates reordered by MiniLM | 63.64% | 75.00% | 0.730 | 175.0 |

This version lost four correct first hits and took roughly ten times as long. It stays opt-in for evaluation. The model was trained for general relevance, and these results apply only to this snapshot, sample and scoring policy.

With the optional RAG dependencies and an existing local index, fetch the model explicitly. This downloads about 136 MB, verifies both SHA-256 digests and stores the files under `ATLAS_HOME/reranker` or `ATLAS_RERANKER`. The following evaluation is local. The quality gate applies to the shipped guided method, allowing a negative experiment to be recorded.

```sh
python -m poe2_atlas fetch-reranker
python -X utf8 -m poe2_atlas eval --profile local --cross-encoder --out build/experiment
```

In the case explorer, choose `cross_encoder` and filter for lower reciprocal rank to find losses relative to guided. For the other methods the comparison is relative to the original hybrid, or BM25 on the sample profile.

## Patch-sensitive lookups

Atlas records each source cache file's modification time. A reindex can assign a new site marker to old pages. On the example corpus, the site marker already read 1.0.1 before the restart. Filtering for Winter's Bite with a minimum time of 2026-12-23T21:00:00Z returned `insufficient_evidence`. Supply `since` to the MCP rag tool or `--since` to the CLI. This filter checks the candidate pool and suppresses undated advice. A cache date alone cannot verify a patch change.

## Checking quoted answers

The [secondary audit](../poe2_atlas/audit.tsv) uses the frozen 0.9 ranking and routing policy. Its 26 prompts were kept separate from the 76 player questions. Ten are newly authored probes about items from the conversation, four reconstruct trading questions, and twelve are synthetic probes covering other play styles and abstention. They are a targeted check from the same development cycle. A prospective test on fresh players and independent review remain open.

Run `python -m poe2_atlas audit --mode guided` on a configured local index. The extractive baseline takes the first passage, or abstains when the router requires clarification or external evidence. Scores require the labelled page and a reference phrase in the same quote. Every quote has to appear in the cited page, ignoring whitespace and case. A correct abstention must have zero claims. No generative model was scored.

| Group | BM25 | Hybrid + rules |
|---|---:|---:|
| Item probes | 5/10 | 9/10 |
| Reconstructed trade requests | 4/4 | 4/4 |
| Synthetic | 10/12 | 11/12 |

On the same 20,319-passage snapshot, all 19 returned excerpts in the guided run matched their sources, yet two failed the task. A08 retrieved the generic Soul Core page and B06 retrieved Chain instead of Arc. This illustrates why quotation validity and relevance need separate checks.

For an external answer set, pass `--predictions answers.json`. Provide a JSON object keyed by every audit ID. Each value uses either `{"status":"external","claims":[]}`, `{"status":"clarify","claims":[]}` or `{"status":"answer","claims":[{"page":"Arc","quote":"Chains on to other nearby"}]}`. The command checks quoted facts. It cannot verify paraphrases, unrelated text outside this schema or causal reasoning. Inspect the individual failures before accepting a recommendation.

## Adding a case

Choose a stable ID and a scenario family. Add the question and provenance to the TSV, then review the action and each required page separately. Use an empty target field for action-only examples. Add short original sample cards and plausible distractors where needed. Keep development probes separate. Never copy entire conversations, private paths, raw item exports or scraped pages into fixtures.
