# Updating and operating Atlas

[Raw measurements](results-1.9.json) · [Index benchmark](../poe2_atlas/bench_updates.py) · [Load script](../ops/load.js) · [CI checks](../.github/workflows/test.yml)

## Updating a local catalogue

Use the [optional index](../README.md#optional-reference-index) with a complete page cache. Make a separate backup before migrating. A database by itself lacks the original pages and the vector cache.

```sh
python -m poe2_atlas snapshot before.gz
python -m poe2_atlas sync-db --refresh
python -m poe2_atlas snapshot after.gz
python -m poe2_atlas changes before.gz after.gz --xml build.xml
python -m poe2_atlas lab --personal --snapshots before.gz after.gz
```

- `reindex` uses offline pages. The first run after upgrading migrates via a full build. Later runs fingerprint compressed sources and skip unchanged generations. `--full` bypasses prior parsing and document fingerprints. Both modes reuse cached vectors.
- Changed pages produce fresh facts. Cross-page translations, modifier groups, coverage, recommended supports and compatibility are resolved again. Table digests skip unchanged relational writes. A page reserves a contiguous row ID range so additions or removals can shift later chunks on the same page. Repeated passages still have distinct IDs. Do not retain row IDs as permanent identifiers across upgrades.
- One writer stages a generation in the destination directory. It verifies source stability, SQLite integrity, catalogue minimums, FTS membership and vector lengths, then replaces the active file. Graph and retrieval caches use the generation timestamp. The graph is derived lazily. Close busy readers and retry if Windows refuses replacement.
- `python -m poe2_atlas rollback-index` restores the verified previous generation. One previous index is retained. The command leaves the crawl and cached vectors intact, so rebuilding can reapply the update. Keep enough disk space for the live file, staging, a previous generation and a transient backup.
- Impact checks examine changes before the display limit. They match equipment and enabled skills by name and follow up to four directed effect links in the current graph. The view separates known patch-note transitions from text changes and warns on a snapshot timestamp mismatch. A name match cannot establish an active trigger, an actual damage change or compatible weapon sets. A removed edge may be absent from the current graph.

## Paired index benchmark

```sh
python -m poe2_atlas.bench_updates
```

Run with a complete local page and embedding cache. The test edits Russian aliases in a temporary HTML copy. It refuses to generate missing vectors. It alternates order over five pairs, uses the same baseline each time and compares sorted SHA-256 digests of documents including vectors, labelled effect links and support pairs after every publication. Fingerprinting the output is outside the timer. Publication and validation are included.

| Local 1.0.1 catalogue | Observation |
|---|---|
| Input | 18,293,095 compressed bytes, 286 indexed pages, 20,457 passages |
| Edited | 2 translation pages, 1,021 passages (4.99%), 19,436 reused |
| Full build, seconds | 11.1800, 11.7466, 9.8706, 8.5593, 8.4397 |
| Incremental, seconds | 1.8197, 2.1827, 1.4899, 1.4818, 1.4554 |
| Median speedup | 9.8706 / 1.4899 = **6.63×** |
| Parity | All ten builds matched. Next identical run parsed zero pages and wrote zero documents |
| Peak process working set | 143.25 MiB across the paired run, including verification |

This measures a concentrated localisation change. English text changes can require new vectors, widespread edits can invalidate more pages, and uncached network time is excluded. No reference text, personal XML or model weights are distributed.

## HTTP and deployment

From a clean source checkout with Docker Compose, run `docker compose up --build`. Open [the Lab](http://127.0.0.1:8765). The demo binds the host port to loopback, runs as a non-root user on a read-only filesystem, mounts no player data and cannot run PoB. Stop with `docker compose down`. For a local collector set the environment variable `ATLAS_TRACING=1` and add `--profile tracing` before `up` and `down`. The collector has no published host port.

The [OpenAPI document](http://127.0.0.1:8765/api/v1/openapi.json) describes the versioned operations. Health and stats use GET. For POST supply a JSON body up to 32,000 bytes and the lab header. The legacy `/api/run/` and `/api/stats` paths remain available.

```sh
curl -fsS http://127.0.0.1:8765/api/v1/run/connections -H 'Content-Type: application/json' -H 'X-Atlas-Lab: 1' -d '{"topic":"Freeze","discover":true}'
```

Request definitions are derived from MCP argument schemas. Error responses include a stable code and detail. Codes cover origin (403), oversize (413), invalid (422), busy (429) and unavailable (503). Demo search uses the synthetic lexical index only. In personal mode one PoB request runs at a time with room for two waiting requests. Queue waits expire after 30 seconds. Graph requests have a separate capacity limit. The last 50 events keep tool, status and timing, including separate queue and execution times for PoB. Optional OTLP spans exclude payloads. Treat personal mode and custom evaluation reports as private.

## Load and recovery checks

Install the Lab extra and build web assets, or use the wheel. Run from the repository root with k6 on PATH and port 8765 free.

```sh
python ops/run_load.py
python ops/run_load.py k6 /path/to/isolated-index-directory
```

The second command expects only a copy of `atlas_knowledge.sqlite` in the supplied directory. The harness launches and closes its own server. Both runs issue one initial query per endpoint then schedule two concurrent constant-arrival streams at 10 requests/second **each** for 30 seconds. One asks for Winter's Bite chains, the other uses lexical search for Freeze. k6 validates content. Timings below are HTTP durations in ms, with startup and first requests separated. This repeated-query benchmark does not measure model inference, PoB latency or many different queries.

| Index and endpoint | First | p50 | p95 | p99 |
|---|---:|---:|---:|---:|
| Synthetic graph | 8.99 | 2.90 | 3.61 | 3.73 |
| Synthetic search | 4.85 | 4.41 | 5.19 | 5.66 |
| Local graph | 474.66 | 12.48 | 16.05 | 17.43 |
| Local search | 75.00 | 22.01 | 27.48 | 29.77 |

Windows, Ryzen 7 7700X, Python 3.13.14, k6 1.4.2. The synthetic and local runs completed 601 and 602 scheduled iterations respectively, plus two initial requests per run. Both had zero dropped iterations, HTTP failures and invalid responses. Startup to health was 826 and 748 ms. Peak server working sets were 58.2 and 67.18 MiB. Two simultaneous native PoB requests in a separate smoke test took 2.43 and 2.57 s to execute, the second waited 2.43 s. These two observations are illustrative.

CI exercises the synthetic workload, checks the collector, restarts the container, then publishes `openapi.json` and `load.json` under **atlas-contract-and-load**. Tests also cover a corrupt backup, source races, failed publication, recovery and transport parity.
