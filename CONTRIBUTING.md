# Contributing

Start with a small synthetic example and a failing regression test. Run the core suite from the checkout with `python -X utf8 -m unittest discover -s tests -v`. The core suite must run without network access, user credentials or a game installation. Tests for the optional native adapter and the reference index require trusted local dependencies. Document which ones you ran.

When reporting a calculation mismatch, include the PoB version, skill, weapon set, enemy mode and a minimal redacted example. Avoid raw exports, player identifiers, absolute private paths, saved reports, API responses, passwords and tokens. Do not include third-party archives, scraped data, models or game assets in patches.

Keep network refreshes and state changes behind explicit CLI commands. Do not expose filesystem paths, remote URLs, shell commands or arbitrary code as MCP tool inputs. Treat item text and reference pages as untrusted data.

Before a release, review the source archive and wheel, install the wheel in a fresh virtual environment and check both the demo and the stdio handshake. Document changes to data coverage and parser assumptions.
