# Character inspection and build audit

[Open the offline-capable demo](https://imejaikin.github.io/poe2-atlas/) and select **Character → Audit**. Follow the support family finding to Blade of Night. Both tiers appear in the same group. Under **Passives**, enter `poison`, press Enter and switch to Set II.

![Demo passive tree and searchable node list](images/passives.png)

The demo is a hand-authored schematic with five findings. It cannot evaluate a real character. The local Lab reads a trusted Path of Building 2 XML each time you refresh Character. It never writes the XML.

## Run locally

Install the [Lab extra](../README.md) with Python 3.11 or later. Set `ATLAS_BUILD` to an absolute save path and `ATLAS_POB` to the local PoB2 directory containing `TreeData` and `Data`. The defaults are `~/.poe2-atlas/build.xml` and `~/.poe2-atlas/pob`.

```sh
python -m poe2_atlas build_audit
python -m poe2_atlas lab --personal
```

Open [the local Lab](http://127.0.0.1:8765) and choose Character. The CLI accepts `--xml PATH` for one run. In an MCP client, call `build_audit` with an empty object. The result includes a save time, support coverage, count of unresolved allocations and findings. Keep the date and demo flag with any advice.

| Local POST endpoint | Response |
| --- | --- |
| `/api/v1/run/build_audit` | Same compact audit as the CLI and MCP for the selected build |
| `/api/v1/run/character` | Character data, visual assets and audit for the Lab |

Both endpoints require the header `X-Atlas-Lab: 1` and JSON body `{}`. Neither accepts file paths. The default Lab stays in demo mode.

## What the evidence means

- **Gear** displays the saved weapon slots, raw modifier text and saved defences. Changing the visible set does not recalculate resistance. The reference is 75%. Compare against your actual cap. PoB templates can include ranges and alternative variants.
- **Skills** shows enabled groups, the leading skill, active supports and saved set flags. Overlapping copies can be legitimate. Verify reservations in game before disabling anything.
- **Passives** uses the saved tree version, orbit radii and angles from PoB2. It shows saved nodes, rewards with coordinates and one hop of context. Drag, use arrow keys, zoom with + or − and press Home to fit. Select a search result to center it. Missing definitions reduce coverage.
- **Audit** reports saved values, checks to make in game and lower-confidence hints. Family checks use the local category record or a shared name after removing tier suffixes. The optional [reference index](../README.md#optional-reference-index) provides compatibility lists. Unknown pairs remain unknown. Skill tags and names can miss triggers, inherited mechanics and shared weapons. A specialization hint is a reason to review a passive before spending gold. It carries no DPS estimate.

## Local artwork

The Lab reads installed PoB2 skill and passive textures locally. Missing files use interface symbols. The public reader, wheel and screenshots contain no game textures.

Item images are optional. If you already have English catalogue pages cached by `sync-db`, run `python -m poe2_atlas sync-icons` in the Lab environment. The command matches base or unique names locally, checks the CDN robots policy and requests matching public WebP files from `cdn.poe2db.tw`. The host sees the requested images and connection metadata. The XML, character name and item modifiers stay local. The command reports cached, downloaded, unmatched and failed counts. Remove the `item-icons` directory under `ATLAS_HOME` to clear the cache. Neither opening the view nor calling MCP downloads images.

Share the synthetic demo when reporting issues. Personal screenshots, cached data and MCP replies may reveal your build.
