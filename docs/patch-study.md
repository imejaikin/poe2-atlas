# Which changed the results, the ranker or the index?

The 1.3 ranker put a relevant page first for **33 of 36** new Reddit questions. Version 1.2 managed 29. Repeating the 1.3 run on a newly crawled reference index left both Hit@1 and Recall@5 unchanged across all four cohorts, even though several descriptions changed.

[Ranking report](https://github.com/imejaikin/poe2-atlas/releases/download/v1.3.0/field.html) · [Index report](https://github.com/imejaikin/poe2-atlas/releases/download/v1.3.0/corpus.html) · [Questions and source links](../poe2_atlas/field.tsv)

## Experiment A · Same corpus, two rankers

We compared the v1.2.0 search code and [frozen candidate](https://github.com/imejaikin/poe2-atlas/commit/6d10f517e75a8cb9a3a6053fc2a76530ea1f4239) using the same 1.3 evaluation harness, E5 weights and December 23 index (20,319 passages). The new ranker resolves variants against keyword titles, boosts explicit multiword names and follows a single hop from a definition to a related mechanic.

| Cohort | Ranked / all | Hit@1 | Recall@5 | MRR@10 |
| --- | ---: | ---: | ---: | ---: |
| Chat | 21 / 36 | 95.24 → 95.24% | 97.62 → 97.62% | .976 → .976 |
| Reddit development | 99 / 100 | 86.87 → 89.90% | 91.41 → 97.98% | .909 → .938 |
| Prior holdout, now regression tests | 20 / 20 | 80 → 95% | 85 → 100% | .863 → .975 |
| Fresh Reddit | 36 / 36 | 80.56 → 91.67% | 87.50 → 88.89% | .879 → .939 |

The 46 additions are paraphrases from separate December 2026 discussions. Ten went into development. The other 36 were selected from a new search after freezing the code. Their thread IDs are distinct from earlier questions. Related mechanics and recurring topics can overlap. The same assistant selected and labelled cases, sometimes restoring a name implied by the post. No independent adjudication or claim of population-level accuracy. Community replies do not enter the index. The combined datasets now contain 268 discussion-derived cases plus four probes.

Nine prior labels changed after checking what each URL actually described. R016 and R033 pointed to an ascendancy stat rather than the Shock definition. R017 and R032 matched unrelated names. R045 and R071 relied on speed stat nodes. H002 and H018 pointed to an Oracle stat. H010 pointed to a spell damage stat. See the [previous labels](https://github.com/imejaikin/poe2-atlas/blob/v1.2.0/poe2_atlas/field.tsv). Both rankers use the corrected labels. Do not compare the old published absolute scores directly.

**Failures and wins.** Hit@1 improved on F015, F018, F028 and F036 with no new first-position misses. Per-question Recall@5 improved for F004, F008 and F016 but fell on [F009](https://www.reddit.com/r/PathOfExile2/comments/1yq87lm). The query about a character's stun threshold retrieved stun support gems first. [F014](https://www.reddit.com/r/PathOfExile2/comments/1yr5ijr) also missed both pages on moving socketed augments. Each question contributes equal weight to Recall@5, with partial credit for multi-page answers. Median guided latency on fresh questions was 33.0 → 33.4 ms on one warm CPU run. These figures measure page retrieval only.

## Experiment B · Same ranker, two corpora

The December 24 refresh fetched all 276 indexed pages and produced 20,414 passages. The corpus hash changed from `f73067a88c28…` to `bf4f934091f4…`. Both snapshots show Version 1.0.1. The old home page already linked the release while some individual descriptions still showed earlier mechanics. A version link cannot identify the exact game build behind each page.

We found 93 added, 15 removed and 170 modified text groups. The Changes tab highlights four transitions checked against the official [1.0.1 notes](https://pathofexile2.com/ru/community/post/24252) ([alternate locale](https://pathofexile2.com/jp/community/post/24252)). These cover the once-per-enemy guarantee on Winter's Bite, the higher default trap limit, the cooldown penalty on Multitrap and poison spread to multiple targets on Contagion. A match requires the correct category, source catalogue, entity, previous wording and new wording. Rules are curated for this patch. Other changes may reflect coverage or formatting. No patch inference relies on the headline version alone.

## Reproduce

Use two local indexes built with the same model. Keep a copy of the old SQLite file before syncing. For the default home directory:

```sh
python -m poe2_atlas snapshot before.gz
python -c "from poe2_atlas.knowledge import INDEX; import sqlite3; a=sqlite3.connect(INDEX.as_uri()+'?mode=ro', uri=True); b=sqlite3.connect('before.sqlite'); a.backup(b); b.close(); a.close()"
python -m poe2_atlas sync-db --refresh
python -m poe2_atlas snapshot after.gz
python -m poe2_atlas changes before.gz after.gz
python -m poe2_atlas eval --profile local --suite field --previous-index before.sqlite --out build/corpus --check
python -m poe2_atlas lab --report build/corpus/report.json --snapshots before.gz after.gz
```

Use a new backup filename for each run. Text snapshots serve the Changes view. Ranking comparisons use the SQLite indexes including vectors. `--index` overrides the current database. The previous report is written under `previous/`. The comparison holds the ranker, labels and model fixed. `--baseline` separately requires an unchanged corpus. To repeat Experiment A, follow the [two-checkout instructions](field-study.md#reproduce-the-comparison) using v1.2.0 as the baseline and the 1.3 harness. Run both against the same local index. Site updates can change results.

The release includes standalone HTML and JSON reports. Local databases, raw caches, exports and model weights stay private.
