<p align="center">
  <img src="docs/images/atlas.svg" alt="PoE2 Atlas — local Path of Building 2 analysis with MCP and CLI" width="100%">
</p>

<p align="center">
  <a href="https://github.com/imejaikin/poe2-atlas/actions/workflows/test.yml"><img alt="Core tests" src="https://github.com/imejaikin/poe2-atlas/actions/workflows/test.yml/badge.svg"></a>
  <a href="https://github.com/imejaikin/poe2-atlas/releases/latest"><img alt="Release" src="https://img.shields.io/github/v/release/imejaikin/poe2-atlas?color=238c80"></a>
  <img alt="Python 3.11 or newer" src="https://img.shields.io/badge/Python-3.11%2B-345275">
  <a href="LICENSE"><img alt="License MIT" src="https://img.shields.io/badge/license-MIT-b08a51"></a>
</p>

<p align="center">
  <a href="README.ru.md"><b>Русский</b></a> ·
  <a href="#one-command-codex-setup">Install for Codex</a> ·
  <a href="#connect-a-client-over-stdio">MCP setup</a> ·
  <a href="#optional-reference-index">Reference search</a> ·
  <a href="CONTRIBUTING.md">Contribute</a>
</p>

**Would a new dagger actually improve your build?** Atlas lets an AI assistant compare two weapon sets, try a support gem swap, and explain which effects Path of Building 2 could calculate. Start with a saved XML. Ask a question in your MCP client or run the same check in a terminal.

## One-command Codex setup

You need **Python 3.11+** with `venv` and pip, curl, and the [Codex CLI](https://developers.openai.com/codex/mcp/) on your PATH. Check that `codex --version` works. Run as your regular user.

**Windows · PowerShell**

```powershell
curl.exe -fsSL https://github.com/imejaikin/poe2-atlas/releases/latest/download/install.py | python -I -
```

**macOS · Linux**

```sh
curl -fsSL https://github.com/imejaikin/poe2-atlas/releases/latest/download/install.py | python3 -I -
```

The command runs the latest [release installer](https://github.com/imejaikin/poe2-atlas/releases/latest). You can download and review `install.py` first, then run `python -I install.py`. It checks the wheel against a pinned SHA-256, installs it in a private environment, tests the 14-tool server and registers it with `codex mcp add`.

**Open a new Codex chat** and ask *“Use poe2-atlas to run brief. Which build did you find?”* You should see a labelled example until you save your own PoB2 XML as `~/.poe2-atlas/build.xml`. Ask again after saving. Only `brief` can preview the example. Native simulations and the PoE2DB index require [additional setup](#pick-the-tools-you-need).

<details>
<summary><b>Use an existing build, verify the connection or uninstall</b></summary>

- To use an existing save, append `--build "D:\Builds\My Shadow.xml"` to the install command. Atlas reads that file in place. The installer also picks up the [Atlas environment variables](#install-on-windows) listed below.
- Run `codex mcp get poe2-atlas` to check registration. If the client was already running, restart it if the tools do not appear.
- Repeat the same command to check or upgrade the installation. Conflicting entries are preserved. Append `--name atlas-alt` to install alongside one.
- Disconnect with `codex mcp remove poe2-atlas`. To remove the default Python environment, delete only `~/.poe2-atlas/runtime/poe2-atlas` after closing Atlas. Keep your XML and history.

</details>

![Atlas HTML report with character stats, an Ambushing strike and two weapon sets](docs/images/overview.png)

*Synthetic level 75 Infiltrator · Windows · PoB2 0.27.0. In this example, weapon set II has higher Blade of Night DPS at the same mana cost. The numbers cover the selected strike only.*

## What you can ask

| Question | How Atlas checks it |
|---|---|
| Which support should I replace? | Finds compatible candidates, then runs the swaps on copies of the saved build. |
| What's within five passive points? | Compares paths from allocated nodes and shows their cost and stat changes. |
| Can this dagger roll the modifier I want? | Checks the base, item level and occupied modifier groups. |
| Why does a guide use a different setup? | Shows which skills, supports, equipment and weapon sets the XML contains. |

![Guide matches and support gems linked to each skill in the same example](docs/images/links.png)

The HTML report, CLI and MCP tools use English. You can search in English or Russian. Ranking currently focuses on daggers, stealth, freeze and impales.

## Run from source

[Download the source](https://github.com/imejaikin/poe2-atlas/releases/latest) or clone the repository.

```sh
git clone https://github.com/imejaikin/poe2-atlas.git
cd poe2-atlas
```

Use Python 3.11+ from this directory. The core uses only the standard library.

```sh
python -X utf8 -m poe2_atlas demo
python -X utf8 -m unittest discover -s tests
```

The demo is a synthetic level 72 Invoker. Its XML exercises the parser only. Optional integration tests skip when local dependencies are absent.

## Install on Windows

Run in PowerShell. Use absolute paths and replace the example values with your own.

```powershell
python -m venv .venv
$py = (Resolve-Path .venv\Scripts\python.exe).Path
& $py -m pip install .
$env:ATLAS_BUILD = 'D:\Builds\my-build.xml'
& $py -X utf8 -m poe2_atlas brief
```

On Linux or macOS use the same Python module with your own interpreter and exported environment variables. Native PoB simulation currently requires Windows x64.

<details>
<summary><b>Paths for builds, simulation and local data</b></summary>

| Variable | Meaning and default |
|---|---|
| `ATLAS_HOME` | Private cache, history and report directory. Defaults to `~/.poe2-atlas`. Keep it outside your repository. |
| `ATLAS_BUILD` | Manually saved, trusted PoB2 XML. Defaults to `ATLAS_HOME/build.xml`. |
| `ATLAS_POB` | Trusted portable [PoB2 release](https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2/releases) containing GameVersions.lua, Data, TreeData, Launch.lua and lua51.dll. Defaults to `ATLAS_HOME/pob`. |
| `ATLAS_GRAPHICS` | Absolute path to src/_SimpleGraphic.def.lua from the corresponding [PoB2 source](https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2). Defaults to that filename in ATLAS_POB. |
| `ATLAS_MODEL` | Directory containing tokenizer.json and model_quantized.onnx. Defaults to `ATLAS_HOME/atlas-model`. |

</details>

To generate the HTML report shown above for your own character, configure the native engine paths and run `poe2-atlas report`. Open the resulting `Atlas.html` in your private data directory.

### Connect a client over stdio

Configure the interpreter from the virtual environment as the command and `-B -X utf8 -m poe2_atlas serve` as its arguments. The process must receive the settings above. Example for the Codex CLI, using a distinct server name to avoid replacing an existing configuration

```powershell
codex mcp add atlas-example --env "ATLAS_BUILD=$env:ATLAS_BUILD" -- $py -B -X utf8 -m poe2_atlas serve
```

Add separate `--env "ATLAS_POB=..."` and `--env "ATLAS_GRAPHICS=..."` arguments before `--` for native calculations. Pass ATLAS_HOME as well if you changed its default. Keep local MCP configuration out of Git.

### Pick the tools you need

| Tools | Setup |
|---|---|
| `brief`, `diff`, `guides`, `connections` | Saved XML. Use the CLI command `record` to store a baseline for diff. |
| `search`, `craft` | PoB2 data. Run `poe2-atlas index` for keyword search. |
| `simulate`, `paths`, `market` | Native PoB2 plus the XML. Market takes user-supplied offers and never makes trades. |
| `rag`, `support_check`, `knowledge_status`, `mod_tiers` | Optional PoE2DB index. |
| `synergies` | Index and XML. Point budgets and support replacement additionally require native calculations. Set ATLAS_POB to resolve allocated nodes. |

## Optional reference index

Review the source providers’ terms before using this feature. The distribution contains no scraped corpus or model. Only an explicit sync downloads reference pages and the pinned model. The first run uses several hundred HTTP requests with delays. It respects robots.txt paths and stops on HTTP 403 or 429. Use existing local caches where possible.

```powershell
& $py -m pip install ".[rag]"
& $py -X utf8 -m poe2_atlas sync-db
& $py -X utf8 -m poe2_atlas rag "Glory" --kind mechanic --limit 2
& $py -X utf8 -m poe2_atlas synergies --topic Eclipse --goal "Glory gain on bosses"
```

The index combines SQLite FTS5 and CPU ONNX embeddings. Run `reindex` to rebuild from local pages or `sync-db --refresh` to refresh primary sources. Additional detail pages can be requested with `sync-db --expand skill --limit 10`, also supporting `support` and `unique`. Coverage is selective. A missing compatibility list yields an unknown result. Check original sources, gem categories, requirements, weapon sets and effects marked unparsed before spending currency. Changes to upstream data or markup may require parser updates.

## Privacy and limitations

The 14 MCP tools are read-only. Atlas does not monitor gameplay, the clipboard or game memory. The CLI can save private data to disk. A connected client receives the tool results and may send them to its model provider. Use only trusted XML files, PoB binaries and Lua sources. The worker runs native code and is not a security sandbox. Never post raw XML, databases or generated HTML in an issue.

The native adapter was tested on Windows with PoB2 0.27.0. Unsupported effects and conditional bonuses can change real performance. Guide matches are curated examples. The HTML report focuses on skills in the Infinite Eclipse setup.

Unofficial community project. See [MIT license](LICENSE) and [notices](NOTICE.md).
