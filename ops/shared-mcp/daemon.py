#!/usr/bin/env python3
"""claude-mem mcp-search shared by every Claude session over streamable HTTP: each session ran
its own scripts/mcp-server.cjs (~30 MB).

Only smart_search, smart_outline and smart_unfold depend on the caller: they resolve paths against the session cwd. Each session
runs shim.py (install.py --shared), which sends its cwd as the X-Caller-Cwd header; here a relative path, or a
smart_search without one, is resolved against it. Stateless HTTP: every request stands alone, no MCP session to lose on a restart.
If the child dies the daemon exits and launchd KeepAlive restarts it.

usage: daemon.py <port> -- <command> [args...]
"""
import asyncio
import os
import sys
from urllib.parse import unquote

from fastmcp import Client, FastMCP
from fastmcp.client.transports import StdioTransport
from fastmcp.server.dependencies import get_http_headers
from fastmcp.server.middleware import Middleware, MiddlewareContext

PATH_ARGUMENTS = {"smart_search": "path", "smart_outline": "file_path", "smart_unfold": "file_path"}


class CallerCwd(Middleware):
    async def on_call_tool(self, context: MiddlewareContext, call_next):
        key = PATH_ARGUMENTS.get(context.message.name)
        cwd = unquote(get_http_headers().get("x-caller-cwd", ""))
        if key and os.path.isabs(cwd):
            arguments = context.message.arguments
            if key == "path" and not arguments.get(key):
                arguments[key] = cwd
            elif arguments.get(key) and not os.path.isabs(arguments[key]):
                arguments[key] = os.path.join(cwd, arguments[key])
        return await call_next(context)


async def main(port: int, argv: list[str]) -> None:
    transport = StdioTransport(command=argv[0], args=argv[1:], env=dict(os.environ), keep_alive=True)
    async with Client(transport, timeout=None) as backend:
        proxy = FastMCP.as_proxy(backend, name="claude-mem")
        proxy.add_middleware(CallerCwd())
        server = asyncio.create_task(proxy.run_http_async(host="127.0.0.1", port=port, path="/mcp", stateless_http=True, json_response=True,
                                                          show_banner=False, log_level="warning"))
        while not server.done():
            await asyncio.sleep(15)
            await backend.ping()
        await server


if __name__ == "__main__":
    sep = sys.argv.index("--")
    asyncio.run(main(int(sys.argv[1]), sys.argv[sep + 1:]))
