# Contributing

Start with a small synthetic example and a failing regression test. Run the core suite from the checkout with `python -X utf8 -m unittest discover -s tests -v`. The core suite must run without network access, user credentials or a game installation. Tests for the optional native adapter and the reference index require trusted local dependencies. Document which ones you ran.

When reporting a calculation mismatch, include the PoB version, skill, weapon set, enemy mode and a minimal redacted example. Avoid raw exports, player identifiers, absolute private paths, saved reports, API responses, passwords and tokens. Do not include third-party archives, scraped data, models or game assets in patches.

Keep network refreshes and state changes behind explicit CLI commands. Do not expose filesystem paths, remote URLs, shell commands or arbitrary code as MCP tool inputs. Treat item text and reference pages as untrusted data.

Before a release, review the source archive and wheel, install the wheel in a fresh virtual environment and check both the demo and the stdio handshake. Document changes to data coverage and parser assumptions.

## Publishing the one-command installer

1. Update the version in `pyproject.toml`, the MCP handshake and `install.py`. Finish the English README before building because its text goes into the wheel.
2. Build once with `python -m pip wheel . --no-deps --wheel-dir dist`. Pin that file's SHA-256 in `install.py` and keep the script ASCII for PowerShell pipelines. The installer lives outside the wheel.
3. Run the tests and publish that exact wheel, `install.py`, the source archive and checksums together as a GitHub release. The README uses the latest release asset.
4. Verify the README command with a fresh `CODEX_HOME` and `ATLAS_HOME`. Check the registration, repeat the install and switch from the demo to a synthetic save. Never use a personal Codex configuration for these checks.
