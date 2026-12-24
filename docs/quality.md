# Do the retrieved passages support the answer?

Atlas 1.4 found the labelled pages for all 40 new questions. Eight questions still needed more evidence. A page can mention the right skill without describing its interaction with a second skill.

[Inspect the 40 judgements](review-1.4.tsv) · [Read the questions and follow the discussions](../poe2_atlas/field.tsv) · [Download the interactive report](https://github.com/imejaikin/poe2-atlas/releases/download/v1.4.0/field.html)

## Retrieval

The [ranker was frozen](https://github.com/imejaikin/poe2-atlas/commit/e6ea67ae869ed2e19cdd10817f38c187da786ab0) before collecting N001–N040. Each English paraphrase comes from a distinct recent public Reddit thread or its replies. Search results indicated a posting age of up to six days. We selected reference questions with identifiable pages, checked the labels against the local catalogue and retained all 40. Twenty-one questions have two labels. This is a convenience sample rich in explicit names. Topics and pages can recur across releases. Neither the selection nor the annotations have an independent human review.

Both versions used the same field table, evaluation code and 20,414 indexed passages (site marker 1.0.1, corpus digest `bf4f934091f4`, E5 revision `761b726d`). Hit@1 requires one labelled page at rank one. Recall@5 averages the fraction of labelled pages found among the first five distinct pages per question. First action is scored separately.

| Questions | Hit@1, 1.3 → 1.4 | Recall@5, 1.3 → 1.4 |
|---|---:|---:|
| Chat, 21 ranked | 95.24% → 95.24% | 97.62% → 97.62% |
| Reddit development, 99 ranked | 89.90% → 91.92% | 97.98% → 98.99% |
| Earlier holdout, 20 | 95% → 95% | 100% → 100% |
| 1.3 regression set, 36 | 91.67% → 94.44% | 88.89% → 100% |
| New Reddit, 40 | 97.5% → 97.5% | 100% → 100% |

Six old cases gained coverage (F009, F010, F014, F021, F024, F032). They informed development. On the new questions BM25 scored 81.25% Recall@5, dense search 75%, hybrid 95% and both rule-assisted methods 100%. The old guided ranker also reached 100%. The new cohort cannot establish an improvement over 1.3. N038 missed first place. N036 was routed to simulation instead of reference lookup. A small, selected sample cannot guarantee 95% on future queries.

### Reading the evidence

Codex reviewed the first five guided excerpts, including available continuations. Full coverage requires support for every part of the paraphrased reference question. The review does not certify bug reports or gameplay. Select **Evidence gaps** in the HTML report. The lab groups gaps and routing errors under **Misses only**.

- [Gas clouds](https://www.reddit.com/r/pathofexile2builds/comments/1yrhdfg) illustrate why extra pages matter. The two labels are Gas Arrow and Poison. The decisive restriction appears in the fourth result, [Necrotic Poison](https://poe2db.tw/us/Necrotic_Poison).
- [Shade extraction](https://www.reddit.com/r/pathofexile2builds/comments/1ymvhhk) illustrates a page collision. The returned Impale support describes a restriction on supported hits. It cannot settle how a Shade extracts an impale. [Impale](https://poe2db.tw/us/Impale)
- For [Eclipse sustain](https://www.reddit.com/r/pathofexile2builds/comments/1yolimw), the top five explain the drain. A follow-up lookup of [Grim Bargain](https://poe2db.tw/us/Grim_Bargain) gives a conditional recovery mechanism. That follow-up was excluded from the score.

Other gaps concern the poison eruption, weapon stat transfer, Ball Lightning's specific modifier, aura curse propagation, ignite mitigation and maximum Rage. For these eight cases a partial answer should identify the missing condition.

```sh
python -m poe2_atlas eval --profile local --suite field --split unseen --min-recall5 0.95 --check --out build/new
python -m poe2_atlas eval --profile local --suite field --passage-review docs/review-1.4.tsv --out build/review
```

The threshold checks each selected cohort before rounding. Passage reviews use a SHA-256 digest of the question and ordered excerpt text. Changed evidence requires a new review. Omit the review argument for a different index. To compare versions, use the same evaluation module, CLI and field table in a separate v1.3.0 checkout and pass its report to 1.4 with `--baseline`.

## Answer verification

A separate [26-question audit](../poe2_atlas/audit.tsv) covers 19 reference tasks and seven questions requiring live information or clarification. The models received no reference answers. Codex assessed each statement against the visible context and judged completeness. This is an AI review against the indexed text, with access to the rubric. It is neither blind human validation nor an in-game test. The [case decisions](answer-review-1.4.tsv) include failures and omissions. Raw excerpts and model output stay local.

| Method | Supported claims | Complete with valid citations, reference tasks | Correct routing, guard tasks | Overall pass |
|---|---:|---:|---:|---:|
| Qwen3.5 9B, three excerpts | 65/76 | 9/19 | 0/7 | 9/26 |
| Same model, focused | 10/15 | 9/19 | 7/7 | 16/26 |
| Qwen2.5 0.5B CPU, original | No claims | 0/19 | 6/7 | 6/26 |
| Same CPU model, shorter prompt | 9/12 | 0/19 | 1/7 | 1/26 |
| Direct first excerpt with routing | 19/19 | 19/19 | 7/7 | 26/26 |

All 76 citations from the first 9B run appeared in context. Two statements contradicted it and nine lacked support. For example, A13 turned a charge probability into a price. The focused run used local routing before generation and requested a concise answer from one record. All seven additional passes came from routing. Four empty replies counted as failures. The focused prompt and CPU prompt variant were developed after looking at errors on the same set. Use them as diagnostics. Direct excerpts work well here because the reference tasks were designed around short explicit facts. No generative model runs by default.

### Reproduce locally

The default audit uses lexical guided retrieval. Ollama weights were `qwen3.5:9b` (digest `56671c2ab938`), temperature zero, seed 42, thinking disabled. The optional [CPU model](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF) used Q4_K_M weights (`74a4da8c9fdb`), llama-cpp-python 0.3.38, one thread and a one-claim grammar. Model installation is separate. Use a fresh directory per run.

```sh
python -m poe2_atlas answers --out build/base --ollama qwen3.5:9b
python -m poe2_atlas answers --out build/focused --ollama qwen3.5:9b --focused
python -m poe2_atlas answers --out build/excerpts --extractive
python -m poe2_atlas answers --out build/cpu
python -m docs.cpu_answers /path/to/weights.gguf build/cpu --original
python -m poe2_atlas answers --out build/cpu --predictions build/cpu/cpu.json
```

For the short CPU variant omit `--original` and grade `short.json`. Read `review-input.json` without scores, model names or expected answers. Copy `review-template.json` to `review.json`, identify the reviewer and grade every claim in order. Record completeness and the reason for every case including refusals. Preserve the run digest. For focused runs keep `--focused` when grading.

```sh
python -m poe2_atlas answers --out build/base --predictions build/base/ollama.json --reviews build/base/review.json
```

`claim_precision` measures support among emitted claims. It is undefined when there are none. `semantic_accuracy` requires the right action, completeness and all claims supported. `accuracy` also requires the reference phrase and valid citations in context. Check one excerpt via MCP or CLI using `rag Blackheart --page Blackheart --quote "chance to Intimidate"`. The match ignores case and whitespace and respects the result limit and cache cutoff.
