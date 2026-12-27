# From a build question to a checked purchase

[Open the offline example](https://imejaikin.github.io/poe2-atlas/#diagnose) or [run the personal Lab](../README.md#explore-the-local-build-lab). The demo uses an authored character and fixed readings. The personal workflow uses a saved PoB2 XML. Native calculations require the Windows PoB2 installation described in the [upgrade guide](upgrades.md).

## Try a decision

1. Open Character → Gear. Select Supports and follow the link to Blade of Night. Inspect the two speed supports. In the demo, Spirit has insufficient evidence for a diagnosis.
2. Return to Gear and choose Boss damage. Compare the three budgets, then switch to Clear. The example gloves depend on Dexterity from the boots. Inspect excluded combinations before changing the purchase order.
3. In personal mode, ask a short question such as “Why is my Spirit low?” or “Что с резистами?” The local router matches supported topics to findings. Ambiguous questions and missing evidence return an inconclusive result. No language model runs inside the Lab. An MCP client can use the same evidence in a conversation.
4. Choose a goal, confirm the skills and sets, enter up to four candidates, prices and fees. Use the poison metric if the selected boss skill relies on poison. A hit estimate alone cannot establish clear speed or poison damage.
5. For the current budget, choose **Recheck steps in PoB**. Editing the plan clears the result. Refresh the character after saving XML changes. A successful replay confirms the measured differences under the selected assumptions. Check overlapping skills, unparsed effects, attributes and reservations in game before buying.

## Client contract

Call `build_audit` with an optional `question`. Read `diagnosis.evidence` as indices into the same response's findings. The router can request candidate inputs. When comparing upgrades, send the [plan request](upgrades.md) with the current snapshot signature. Read `answers.clear`, `answers.boss` or `answers.defence` for the full budget. Step indices refer to the zero-based changes array.

Pass the same request, snapshot and the chosen answer's nonempty claims to `verify_claims`. Each claim identifies a pair of adjacent calls, profile and metric. Defence checks both profiles because the limiting one may change. Do not describe a review result as a guaranteed upgrade. A rerun checks numeric deltas, not game mechanics, market availability or prose.

## Rust cross-check

The Python planner enumerates valid prefixes. The optional [Rust executable](../native/route-check/src/main.rs) computes the best feasible prefix for each subset by dynamic programming. Both use the same tie order, favouring lower cost, less gold, fewer changes, better intermediate scores and finally a stable mask order. Rust receives prices in hundredths of chaos, gold, three scores per subset and nulls for excluded subsets. It receives neither item text nor the proposed route. It trusts PoB readings and feasibility labels.

If configured, a timeout, mismatch or launch failure stops the plan. If unconfigured, `route_check` is `off`. This is a second implementation for correctness. No speedup is claimed. The release includes an optional Windows x64 binary. Use a trusted executable and check its digest against the release. To build it yourself from the repo in PowerShell, run

```powershell
cargo build --release --locked --manifest-path native/route-check/Cargo.toml
$env:ATLAS_ROUTE_CHECKER = (Resolve-Path native/route-check/target/release/atlas-route-check.exe).Path
python -m unittest tests.test_decisions -v
python -m poe2_atlas lab --personal
```

Set the same absolute environment variable on the MCP server to opt in. The differential test uses 48 seeded tables and checks nine cost and goal combinations per table. This exercises the solver independently of the game.

## Private journal recovery

Close the Lab before restoring. Keep the backup private. Use a new destination on a local filesystem that supports hard links. These commands do not overwrite existing files. The archive covers the SQLite journal only. Back up your XML separately.

```powershell
python -m poe2_atlas journal-backup backup.sqlite
$env:ATLAS_HOME = Join-Path $PWD 'restored-atlas'
python -m poe2_atlas journal-restore backup.sqlite
```

The CLI takes a SQLite snapshot, checks the schema, database integrity and foreign keys, then publishes the completed file. The write commands are unavailable through MCP. For a release rehearsal, use two downloaded wheels and run

```sh
python tools/rehearse.py poe2_atlas-3.0.0-py3-none-any.whl --previous poe2_atlas-2.8.1-py3-none-any.whl
```

The rehearsal installs in temporary environments without contacting PyPI, upgrades a synthetic profile, verifies its XML digest and restores a journal into a fresh home. It leaves Codex settings untouched.
