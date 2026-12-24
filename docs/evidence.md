# Evidence coverage in Atlas 1.5

A search can find the right page and still omit the line that decides the answer. In the [Rapid Shot case](https://www.reddit.com/r/PathOfExile2/comments/1yk0xhr), both target pages appeared. Neither excerpt explained how an extra projectile affects a clip. The retrieval score was perfect for that question. The evidence review marked it partial.

[Download the offline report](https://github.com/imejaikin/poe2-atlas/releases/download/v1.5.0/field.html) and select **bilingual** and the evidence gap filter. In Build Lab, choose **Evaluation → RU / EN 1.5 → Misses only**. Build Lab also includes incorrect first actions in that view.

## Results

| Set | Questions | 1.4 Recall@5 | 1.5 Recall@5 | 1.5 sufficient evidence |
| --- | ---: | ---: | ---: | ---: |
| Previous Reddit set, now used for development | 40 | 100% | 100% | 38/40 |
| New Reddit scenarios, ten in each language | 20 | 82.5% | 95% | 15/20 |

Four additional cases cover missing context and outside information. Routing got all four right, up from two. Across all 24 cases, first-action accuracy rose from 20/24 to 22/24. P003 went to build suggestions and P004 to simulation. We ran retrieval separately for every labelled question, including these two. A correct route does not test generated refusals.

These are small, purposively selected samples. Each new question moves evidence coverage by five percentage points. The same AI assistant selected, paraphrased, labelled and reviewed the questions. No independent human review has taken place. Neither metric measures the accuracy of generated answers.

## What changed

Guided search can follow a definition into overlapping chunks or a linked skill tooltip, prefer a mechanic over a namesake support, and look up ways to replenish a resource. It also recognises more Russian game shorthand. Ten additional skill pages were cached. A larger visible context contributes to the gain. This was not a fixed token budget comparison.

The [previous review](review-1.4.tsv) had 32 sufficient cases. We retained judgments where the evidence still supported them and revisited the eight gaps on the expanded index. The [updated review](review-1.5.tsv) records conditional reasoning as sufficient when the stated rules answer the question under explicit assumptions. It does not certify game behaviour in undocumented edge cases.

| Previous gap | Evidence now visible |
| --- | --- |
| N013 | Shade Dash attack hits and the exclusion for hits capable of impaling. The answer must state that condition. |
| N015 | Stored damage added to a hit versus an area eruption that hits targets. Another poison application is not guaranteed. |
| N016 | Eclipse drain, an ascendancy-specific source of regeneration and a conditional alternative. |
| N021 | The active talisman, form and weapon set rules. |
| N028 | The skill-specific shock multiplier in the [Ball Lightning tooltip](https://poe2db.tw/us/Ball_Lightning). |
| N035 | The distinction between base ignite magnitude and target mitigation. |
| N031 and N038 | Still partial. Aura curse propagation and a suspected maximum rage interaction need direct confirmation. |

## New cases

The [retrieval commit](https://github.com/imejaikin/poe2-atlas/commit/979de7493c2131e05ea1dada35e801fdd227a40e) preceded the new sample. We searched Reddit for discussions after December 16, 2026, adapted the mechanics into short questions, and removed context for the clarification cases. The [dataset](../poe2_atlas/field.tsv) links each P case to a distinct discussion. Prior topics may recur. The IDs and URLs are checked for duplicates. Neither URLs nor target labels feed the ranker.

In the [new review](review-bilingual.tsv), seven of ten Russian and eight of ten English cases had sufficient evidence. P003 lacked a specific combo restriction, P009 lacked the ammunition interaction, P010 lacked mixed-minion costs, and P011 did not state ownership rules in parties. P018 missed [Stone Charm](https://www.reddit.com/r/PathOfExile2/comments/1ymvgeg) entirely. All five stay in the published sample.

Both ranking versions ran against the same 20,457 chunks from the 1.0.1 index with the same evaluation harness. The historical 32/40 was measured on the original 1.4 index. Recall@5 averages the fraction of labelled pages found per question after deduplicating the top ten hits by page. Reviewers see the first five actual hits, including repeated pages and continuations. Only full judgments count. Guided p95 was 54.7 ms on the bilingual set after warmup. Lexical search with rules tied guided Recall@5 there and returned a correct first result on 18/20 versus 19/20.

## Reproduce the review

From a checkout with the local index and encoder configured, run each command on one line. The first command creates a new file containing excerpts. Keep this file private. The public reports contain labels, hashes and review notes.

```sh
python -m poe2_atlas eval --profile local --suite field --split bilingual --export-passages private-review.json --min-recall5 0.95
python -m poe2_atlas eval --profile local --suite field --split unseen --passage-review docs/review-1.5.tsv --min-coverage 0.95
python -m poe2_atlas eval --profile local --suite field --passage-review docs/review-1.5.tsv --passage-review docs/review-bilingual.tsv --out build/field
```

For an independent review, copy the TSV header and use the ID and SHA-256 from the private packet. Record the reviewer, coverage (`full`, `partial` or `none`) and short reasons in English and Russian. Grade before reading existing notes. A changed snapshot can invalidate a review. Re-read the new excerpts before issuing new judgments. The coverage gate requires every ranked case in each selected cohort and excludes action-only rows. The new cohort currently fails a 95% coverage gate.

## Citation warnings

```sh
python -m poe2_atlas rag Blackheart --page Blackheart --quote "Adds 1 to 4 Physical Damage to Attacks" --claim "Blackheart adds 3 to 6 physical damage"
```

A literal match can coexist with a warning. Use `--subject` for the expected page slug. Without it, Atlas can infer one multiword subject from the claim and returned page names. Warnings cover selected conditions, possible roll confusion, absent numbers and possible misattribution. They cannot establish entailment or spot every error.

We replayed 76 stored claims from the [1.4 broad 9B run](quality.md) against their original prompts and verdicts. The checks flagged 8 of 11 contradicted or insufficient claims and 5 of 65 supported claims. These examples informed the rules, so this is a development check. No new generation was measured. Warnings never change the reviewer verdict or the evidence gate.
