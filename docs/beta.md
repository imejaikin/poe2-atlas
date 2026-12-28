# Atlas 3.5 public beta

[Open Character](https://imejaikin.github.io/poe2-atlas/#diagnose) and expand **Check an answer**. The five questions use the same synthetic snapshot. Open the corresponding character section and compare it with each answer. The offline reader ships precomputed examples. The personal Lab runs a fresh check for typed questions.

## What the agent can verify

`checked_answer` is available via MCP and `POST /api/v1/run/checked_answer` in the Lab. Send the same JSON with the Lab's `X-Atlas-Lab: 1` header.

```json
{"question":"How much Spirit is free?", "planner":"nearest", "max_steps":3, "max_units":512, "timeout_ms":5000}
```

The planner selects one topic. Rules run first. A local nearest-neighbour model compares character trigram sets using cosine similarity when rules are inconclusive. Competing topics, price requests and weak matches can trigger abstention. Boss, clear and defence goals require candidates. The planner has no write, price lookup or command execution action.

The executor extracts references from the audit. A verifier replays the references, checks exact values, text, order, resistance arithmetic and reservation detail, then rechecks the XML digest. Use the returned signature and a subset of citations to check an assistant's draft against the latest save. Include the exact number for each reading. Exclude action text from the request. This example uses the synthetic Lab.

```json
{"question":"Spirit", "citations":[{"ref":"readings.SpiritUnreserved","target":"SpiritUnreserved","quote":"10","value":10}]}
```

Look for `status=review`, `verified=true` and the expected `checked_citations`. A mismatched citation returns `unverified` without claims. A changed XML returns `stale`. References are scoped to one audit. A matching quote confirms what Atlas read. Import mistakes, unsupported effects and in-game uptime still require manual checks.

### Resource boundaries

The default path runs entirely locally with zero paid API calls. Work units count UTF-8 input bytes plus 96 for inspecting and verifying a save. The deadline is checked between stages. An ongoing XML read can finish after the deadline and its result is discarded. The optional CLI planner uses one subprocess with a five-second timeout and a maximum of 48 generated tokens. These limits do not measure electricity or GPU utilization.

```sh
python -m poe2_atlas.planner --demo "anything unassigned?"
python -m poe2_atlas.planner --demo --ollama YOUR_INSTALLED_LOCAL_MODEL "anything unassigned?"
```

Only the second command allows an unresolved question to be sent to a trusted local Ollama service on 127.0.0.1. Use a local-only deployment. The prompt contains the typed question and topic schema. Never put private data into a question you send. MCP and HTTP clients cannot enable this adapter. To plug in another in-process planner pass a callable with a name to `agent.answer`. Its complete output must be a single JSON object with one allowed topic. An invalid action fails closed.

### Reproduce the routing comparison

Run `python -m tests.test_agent` from the repository. The [30 authored cases](../tests/agent_holdout.tsv) are separate from the model examples, cover English and Russian and include nine requests requiring abstention. The comparison evaluates the intent before reading the save.

| Router | Correct topics | Justified abstentions / all abstentions |
| --- | ---: | ---: |
| 3.3 diagnosis | 24/30 | 8/13 |
| Guarded rules | 25/30 | 9/14 |
| Rules + trigram model | 30/30 | 9/9 |

These are developer-authored regression checks on a small known set. They do not measure general accuracy, model-generated prose, or the independent numerical target. Ollama is covered by transport simulations and excluded from this table.

## Voluntary feedback

Click **Join beta** to enable local storage. Rate each example once. A new vote replaces the old one for that task. **Export votes** saves a JSON file for manual sharing. Review it before sharing through a channel agreed with the maintainer. No automatic upload, login or background monitoring. Do not post personal saves. **Erase and leave** removes this browser's session. Delete any downloaded copies separately. Use the same browser and site for follow-up visits.

A record contains a random participant ID, a version, task IDs and content digests, yes/no votes, millisecond delays, relative days and a day-seven vote flag. These are pseudonymous. No XML, item text, free-form question, calendar date or account name is collected by this feature. A participant ID represents a browser profile. Returning on a different device or clearing storage prevents reliable linkage.

### Independent review

Keep submissions outside the repository. Run `python -m poe2_atlas.beta --cases` for the public task manifest. Give a reviewer the corresponding example and the original demo readings without disclosing the player's usefulness vote. Have them inspect the relevant XML or authored demo fixture, judge each numeric field, and decide whether the action or refusal was appropriate. Resolve disagreements before importing one adjudicated record per participant and task.

```json
[{"participant":"<32 lowercase hex digits>","reviewer":"<different 32 lowercase hex digits>","task":"spirit","receipt":"<digest from manifest>","correct":true,"numeric":{"readings.SpiritUnreserved":true,"readings.Spirit":true}}]
```

Use an empty numeric object for nonnumeric examples. Run `python -m poe2_atlas.beta participant1.json participant2.json --reviews reviews.json`. With no files the cohort is empty and rates are null. The importer rejects duplicate reviews, mismatched receipts, unknown fields, missing numeric labels and self-review IDs. Use one latest export per person. The organizer must verify independence and identity separately. A digest only identifies the sample content.

- The targets are **20 testers**, **100 independently reviewed decisions**, and **at least 95% correct numeric readings**. Always show the number of unique examples. Repeating five scenarios across testers cannot demonstrate coverage of 100 distinct builds.
- Numerical accuracy uses individually labeled snapshot readings. Justified refusal rate uses independently reviewed refusals as denominator. Usefulness is self-reported separately.
- Decision time is the median delay from joining or opening a question until the recorded vote. It includes idle time. Day-seven return counts a vote from 168 to 192 hours after enrollment among profiles with an export at least eight days after enrollment. This observed subset has selection bias and cannot estimate retention for all visitors.
