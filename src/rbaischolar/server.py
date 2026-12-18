"""RBAi Scholar MCP server.

The service surface (targets, credentials, routes, instructions and any notice)
is declared in adapter.json. The HTTP rules live in the vendored kit under
_kit/; never edit those files here, change the kit and vendor it again.

Add typed tools for this service in register_extra_tools, each registered with
the kit's tools.typed_tool and making its requests through the SafeHttpClient it
is handed, inside tools.run_request so a failure is redacted. The client refuses
a request from a tool registered any other way, and a write from a tool
registered as a read (writes=False). Never use httpx or requests directly, and
no tool runs a local command: the Developer shell is the one command runner in
Biorouter.

Changed by The Dream Lab Innovations from the kit's template: register_extra_tools
registers RBAi Scholar's five read-only tools from scholar_tools.py.
"""

import logging
import os
from importlib import resources

from fastmcp import FastMCP

from rbaischolar import __version__
from rbaischolar._kit.safe_http import SafeHttpClient
from rbaischolar._kit.spec import AdapterSpec, load_adapter_spec
from rbaischolar._kit.tools import build_server, make_client
from rbaischolar.scholar_tools import register_scholar_tools

LOG_LEVEL_ENV = "RBAI_SCHOLAR_LOG_LEVEL"


def load_spec() -> AdapterSpec:
    text = resources.files("rbaischolar").joinpath("adapter.json").read_text(encoding="utf-8")
    return load_adapter_spec(text)


def register_extra_tools(mcp: FastMCP, spec: AdapterSpec, http: SafeHttpClient) -> None:
    """RBAi Scholar's typed tools, all read only."""
    register_scholar_tools(mcp, spec, http)


def create_server() -> FastMCP:
    spec = load_spec()
    if not spec.targets:
        return build_server(spec, version=__version__)
    http = make_client(spec, __version__)
    mcp = build_server(spec, version=__version__, client=http)
    register_extra_tools(mcp, spec, http)
    return mcp


def main() -> None:
    level = os.getenv(LOG_LEVEL_ENV, "WARNING").upper() if LOG_LEVEL_ENV else "WARNING"
    logging.basicConfig(level=getattr(logging, level, logging.WARNING))
    create_server().run(transport="stdio", show_banner=False)


if __name__ == "__main__":
    main()
