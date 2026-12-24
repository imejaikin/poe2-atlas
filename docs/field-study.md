# Retrieval and answer evaluation

This is the 1.2 experiment. See [the 1.3 study](patch-study.md) for updated labels and the fresh cohort.

Can Atlas find the right mechanic when a question names both a skill and an item? We compared the 1.0.1 and 1.2.0 guided rankers on the same local PoE2DB snapshot. **The gains on questions used during development did not carry over to the small held-out set.** One new query placed the wrong skill first.

## Questions and labels

The [original table](../poe2_atlas/questions.tsv) keeps its 76 chat questions and four diagnostic probes. The [field table](https://github.com/imejaikin/poe2-atlas/blob/v1.2.0/poe2_atlas/field.tsv) adds 36 anonymized, context-reconstructed questions and 110 English questions adapted from different public Reddit threads. There are 222 questions derived from discussions, plus the four probes. These are curated tasks. Several item questions reconstruct information from surrounding messages. Some scenarios overlap with earlier questions.

Each Reddit row links to its source. For example, the [Armour Break discussion](https://www.reddit.com/r/PathOfExile2/comments/1yqc0of) asks whether an attack needs an existing source of armour break. The [Tempest Bell discussion](https://www.reddit.com/r/PathOfExile2/comments/1tqortp) concerns which weapon supplies the damage after a swap. We kept the intent, rephrased it and sometimes made an implicit skill explicit. No post bodies, answers, usernames or character exports are included. Thread age and game versions vary. Community replies are excluded from the reference index and answer key.

The first 90 Reddit questions and the new chat questions were examined during development. The last 20 threads were selected and labelled after the ranking code was frozen at [d9daa29](https://github.com/imejaikin/poe2-atlas/commit/d9daa29258c8d799a7430b90b6a3fcd2bb360df6). Their family labels are disjoint from the other field cohorts. The same assistant chose questions and assigned relevance labels. Independent review is pending. The holdout is small, deliberately covers different mechanics and mostly tests reference lookup. Its first-action score says little about routing a production mix of tasks.

## Results

A target is a useful reference page for the question. Several pages may be necessary. Scores measure retrieval, even where an excerpt cannot settle the gameplay question. The figures below use one warm CPU run per case with deduplicated page slugs. The index contains 20,319 passages, site stamp `Version_1.0.1`, corpus hash prefix `f73067a88c28`. The two guided ranker hashes start with `5b1d52bd5d8a` and `17db6b8246c0`. Higher is better for all columns except median latency.

| Cohort | Ranked / total | Hit@1 | Recall@5 | MRR@10 | First action | Median ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Chat | 21 / 36 | 85.71 → 95.24% | 85.71 → 97.62% | .905 → .976 | 77.78 → 97.22% | 17.0 → 22.5 |
| Reddit development | 89 / 90 | 83.15 → 86.52% | 87.64 → 91.57% | .885 → .902 | 96.67 → 97.78% | 35.5 → 38.3 |
| Reddit holdout | 20 / 20 | 85 → 80% | 82.50 → 82.50% | .888 → .863 | 95 → 95% | 29.7 → 29.9 |

The first run before field-driven refinements scored 88.10% Recall@5 on chat and 89.33% on Reddit development. The original 22 ranked regression questions reached 100% Recall@5, up from 84.09%. Their mistakes informed development. Do not extrapolate that number to new questions.

For H003, the [strength requirement question](https://www.reddit.com/r/PathOfExile2/comments/1ypxaep), Atlas returned Maul before Giant's Blood. Both runs included the correct page in the top five. In H015 neither version retrieved the target page for sanctifying jewels within the first five results. Future work should test whether distinguishing a weapon noun from a named skill improves ranking on a new set of topics.

## Reproduce the comparison

Download [the baseline JSON](https://github.com/imejaikin/poe2-atlas/releases/download/v1.2.0/baseline.json) and [the candidate JSON](https://github.com/imejaikin/poe2-atlas/releases/download/v1.2.0/field-report.json) to inspect the paired results. With the lab extra installed, run `python -m poe2_atlas lab --report field-report.json`. In Evaluation choose Holdout, then search for H003. The interface links back to each Reddit discussion. [Standalone HTML](https://github.com/imejaikin/poe2-atlas/releases/download/v1.2.0/field.html) works offline as well.

To run on a different configured local index from a checkout with the baseline commit available, use two working directories. Set the same absolute ATLAS_HOME and ATLAS_MODEL for both. The baseline uses its own retrieval stack with just the newer evaluation harness, CLI and field data copied in. The new directory must be empty or absent.

```sh
git worktree add --detach ../atlas-baseline 4bf5f63798bc28eb693e1adced7aa5dcba0fbae8
python -c "from shutil import copyfile; from pathlib import Path; [copyfile(Path('poe2_atlas') / n, Path('../atlas-baseline/poe2_atlas') / n) for n in ('__main__.py', 'evaluation.py', 'field.tsv')]"
python -c "import subprocess, sys; subprocess.run([sys.executable, '-m', 'poe2_atlas', 'eval', '--profile', 'local', '--suite', 'field', '--out', 'build/base'], cwd='../atlas-baseline', check=True)"
python -m poe2_atlas eval --profile local --suite field --baseline ../atlas-baseline/build/base/report.json --out build/field --check
```

The comparator rejects differences in the corpus hash, dataset hash, embedding model or included cases. It recomputes paired gains and losses from the rankings. `--check` retains the regression gates against the same-run hybrid method. Inspect the paired report separately for regressions against a previous release. Latency is hardware and load dependent.

## Reviewing generated answers

A sentence may quote the correct source while reversing its meaning. For the 26 [audit cases](../poe2_atlas/audit.tsv), Atlas checks citations mechanically and collects a separate verdict on every statement. The answer set covers items, skills across several archetypes, live prices and one ambiguous question. It does not evaluate arbitrary character simulations.

```sh
python -m poe2_atlas answers --out build/answers
python -m poe2_atlas answers --out build/answers --predictions build/answers/predictions.json
python -m poe2_atlas answers --out build/answers --predictions build/answers/predictions.json --reviews build/answers/review.json
```

1. The first call creates `prompts.json` with three passages per question and prints a packet hash. It excludes labels and does not send anything to a model. The default lexical guided mode only needs the reference index.
2. Run your own model, or use `python -m poe2_atlas answers --out build/answers --ollama NAME:TAG` with an installed local tag. The optional [Ollama generate API](https://docs.ollama.com/api/generate) adapter sends only these prompts to loopback. It can load a large model. It runs sequentially and checkpoints replies in `ollama.json`. Use that filename for subsequent review. Keep a separate output directory per model and retrieval configuration.
3. Predictions require a model identifier, the exact packet hash and one result per ID. The example below shows the shape for one illustrative ID. Use the actual IDs and excerpts from the packet. All natural-language output belongs inside claims.
4. The second call checks every quotation against both the supplied context and the local index. It also checks the expected reference and key phrase, or an external/clarification decision. This literal gate can reject a correct answer supported by an alternate passage. Without review, semantic accuracy stays null.
5. Copy `review-template.json` to `review.json`. Set a reviewer identifier. For each case, set `complete` to true only if the answer addresses the question and all material conditions. Supply a short `note` and one verdict per claim in order. Use `supported` for full support, `contradicted` for a conflicting statement and `insufficient` for missing evidence. A review is bound to the exact prompts, answers and labels. The final call produces `reviewed.json`. A pass requires the evidence gate, completeness and all verdicts supported.

```json
{
  "model": "example-model",
  "packet_sha256": "replace-with-the-printed-hash",
  "answers": {
    "example": {
      "status": "answer",
      "claims": [{"text": "The skill costs ten mana.", "page": "Example", "quote": "Costs ten mana."}]
    }
  }
}
```

Use empty claims for `external`, `clarify` and `unknown`. An unknown response is counted as a miss for an answerable question. A refusal with a factual assertion is invalid.

The guided extractive baseline passed 26/26, including the previous failures A08 and B06. The structured workflow also processed 19 assistant-written cited examples and seven abstentions with self-review and access to labels. This verifies the pipeline only. No independent model accuracy is reported. The automated tests include a false answer paired with a real quote, a quote absent from the model context and a changed answer with a stale review.
