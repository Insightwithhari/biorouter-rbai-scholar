# RBAi Scholar

Search RBAi Scholar's more than 24 million biomedical journal abstracts by meaning, by exact terms or both, look up papers by PubMed ID or DOI, find similar papers, and list a paper's references and citing papers. Your key goes only to scholar.thedreamlabinnovations.com.

Current version: **0.1.0**

RBAi Scholar is a search service for biomedical literature that The Dream Lab Innovations runs. It holds more than 24 million biomedical journal abstracts, more than 20 million of them in PubMed. Paper records, citation counts, references and citing papers come from OpenAlex. This extension gives Biorouter five read-only tools for it: `scholar_search`, `scholar_papers`, `scholar_similar`, `scholar_references` and `scholar_citing`, beside the kit's `scholar_status`. Hariom Chaudhary of The Dream Lab Innovations wrote the extension with the Baranzini Lab's BRXT adapter kit. A free key gives 20 searches a day: https://thedreamlabinnovations.com/rbai-scholar#quickstart

The Dream Lab Innovations wrote this extension and maintains it. The BRXT adapter kit writes the credit lines in "Provenance and credits" below. The kit has no wording yet for an extension written by the company that runs the service, so those lines name the Baranzini Lab as the extension's author. We have asked the Biorouter team how they would like it credited.

This is a Biorouter extension (a `.brxt` bundle) built on the BRXT adapter kit
1.2.2. Install it from BAAM in Biorouter, or from a file:

```bash
biorouter extension install dist/rbaischolar.brxt
```

## Tools

- `scholar_status`: shows which targets are configured, their routes and which settings are present. It never shows a value and makes no network call.
- The adapter's own typed tools, each making the requests its description names. A tool marked read only runs without asking in Smart approval; a tool that changes data is marked destructive. Whether Biorouter asks the person first depends on their permission mode: Manual and Smart approval ask unless the person chose Always allow for this tool, and Completely Autonomous runs it without asking.

## Targets

| Target | Base URL | Credential | Reads | Writes |
| --- | --- | --- | --- | --- |
| `scholar` | `https://scholar.thedreamlabinnovations.com/v1/corpus` | `RBAI_SCHOLAR_KEY` (header) | POST `/search`, POST `/papers`, POST `/similar`, POST `/references`, POST `/citing` | none |

## Settings

| Variable | Required | Secret | Purpose |
| --- | --- | --- | --- |
| `RBAI_SCHOLAR_KEY` | yes | yes | RBAi Scholar API key, which starts with rbai_sk_. It is sent only to scholar.thedreamlabinnovations.com. A free key gives 20 searches a day: https://thedreamlabinnovations.com/rbai-scholar#quickstart |
| `RBAI_SCHOLAR_LOG_LEVEL` | no | no | Logging level |

## How it protects your credentials

- Each credential is attached only to requests for its own target's host. A full URL
  that names another host, a path starting with `//`, plain `http` and a redirect to
  another host are all refused, so a prompt that names a URL cannot move a key off
  the service it belongs to.
- Reads use `GET`, or `POST` on the routes declared as reads. Writes go through a
  separate tool marked as changing data, and only to declared routes. Whether
  Biorouter asks you first depends on your permission mode: Manual and Smart
  approval ask unless you chose Always allow for the tool, and Completely
  Autonomous runs it without asking.
- The extension connects only to public addresses, reads no proxy or certificate
  setting from the environment, and runs only on a Biorouter at or above the
  version this release declares.
- The extension never runs a local command. Use Biorouter's Developer shell for that.
- Credential values never appear in tool results, error messages or logs.

## Develop and release

```bash
uv sync --locked                                          # installs exactly what uv.lock names
uv run --frozen python -m unittest discover -s tests -v   # contract tests and leak suite
uv run --frozen python scripts/build_brxt.py              # writes dist/rbaischolar.brxt and SHA256SUMS
uv run --frozen python scripts/version.py X.Y.Z           # moves every version string together
uv lock                                                   # after a version or dependency change
```

Keep the extension's own icon in `icon.svg` beside `manifest.json`. The build puts it
at the top of the bundle, where Biorouter reads it.

Push a tag `vX.Y.Z` equal to the manifest version to publish a release. The release
workflow refuses any other tag. Do not edit `src/rbaischolar/_kit/` or `tests/kit_testing/`:
they are vendored from the kit in the Biorouter repository
(`scripts/brxt-adapter-kit/`, documented in `docs/extensions/brxt-adapter-kit.md`).

## Provenance and credits

<!-- Generated from provenance.json by the Biorouter BRXT adapter kit. Do not edit by hand: scripts/build_brxt.py refuses a section that differs (PV17). -->

Bridges to RBAi Scholar by The Dream Lab Innovations; extension by the Baranzini Lab.

The service below, run by its publisher, does the work; the Baranzini Lab wrote the extension that forwards calls to it.

### Sources

| Source | Version or commit | Licence | Credit and people | Use and what |
| --- | --- | --- | --- | --- |
| [RBAi Scholar](https://thedreamlabinnovations.com/rbai-scholar) | not recorded | LicenseRef-RBAi-Scholar-Terms | The Dream Lab Innovations | run by its publisher, which the extension forwards calls to: the hosted search service of biomedical journal abstracts that every tool call is forwarded to, at scholar.thedreamlabinnovations.com/v1/corpus |
| [FastMCP](https://github.com/PrefectHQ/fastmcp) | version 4.2.3 | Apache-2.0 | Jeremiah Lowin, Nate Nowack and Prefect | installed as a dependency: Python dependency: the MCP server framework the adapter runs on |
| [HTTPX](https://github.com/encode/httpx) | version 0.28.1 | BSD-3-Clause | Encode OSS Ltd | installed as a dependency: Python dependency: the HTTP client the kit's safe_http sends every request with |
| [Pydantic](https://github.com/pydantic/pydantic) | version 2.14.4 | MIT | Pydantic Services Inc. and individual contributors | installed as a dependency: Python dependency: the schemas of the tools' arguments |
| [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk) | version 2.3.0 | MIT | Anthropic, PBC | installed as a dependency: Python dependency: the MCP types (mcp.types) the kit's tools return and annotate; FastMCP installs it |

Changes for Biorouter: Packaging only: The Dream Lab Innovations wrote this extension on the Biorouter BRXT adapter kit, and BAAM lists it as released.

### Data and services

| Data or service | Kind | Provider | Terms | How it is used | Citation |
| --- | --- | --- | --- | --- | --- |
| [RBAi Scholar API (scholar.thedreamlabinnovations.com)](https://scholar.thedreamlabinnovations.com/v1/corpus) | service | The Dream Lab Innovations | Used with the person's own RBAi Scholar key. A free key gives 20 searches a day and resets at 00:00 UTC, and The Dream Lab Innovations' terms of service apply (https://thedreamlabinnovations.com/terms-of-service, read 2026-12-18). | read at run time |  |
| [OpenAlex](https://openalex.org) | dataset | OurResearch | OpenAlex releases every record under CC0, in the public domain (https://help.openalex.org/data/licenses/). RBAi Scholar's paper records, citation counts, references and citing papers come from it. | read at run time, through RBAi Scholar |  |

### Contributors

- Hariom Chaudhary, The Dream Lab Innovations: author
- The Dream Lab Innovations: maintainer

The copyright lines and licences of the components above are in `NOTICE`.

Curated and organized by Wanjun Gu, Baranzini Lab, UCSF.

## License

Apache-2.0. See `LICENSE` and `NOTICE`.
