#!/usr/bin/env python3
"""Point the claude-mem plugin's .mcp.json at the shared daemon (--shared) or back at a direct per-session stdio server (default).

A plugin update restores the stock launcher; re-run this afterwards. The Codex entry always stays direct stdio.
"""
import glob, json, os, shutil, sys

HERE = os.path.dirname(os.path.abspath(__file__))
NODE = shutil.which("node")
SHARED = {"type": "stdio", "command": "/usr/bin/python3", "args": [os.path.join(HERE, "shim.py")]}
claude = glob.glob(os.path.expanduser("~/.claude/plugins/cache/thedotmack/claude-mem/*/.mcp.json"))
codex = glob.glob(os.path.expanduser("~/.codex/plugins/cache/claude-mem-local/claude-mem/*/.mcp.json"))
for path in claude + codex:
    server = os.path.join(os.path.dirname(path), "scripts", "mcp-server.cjs")
    data = json.load(open(path))
    direct = {"type": "stdio", "command": NODE, "args": [server]}
    entry = SHARED if path in claude and "--shared" in sys.argv else direct
    if not os.path.exists(server) or data["mcpServers"]["mcp-search"] == entry:
        continue
    data["mcpServers"]["mcp-search"] = entry
    json.dump(data, open(path, "w"), indent=2)
    print(entry["type"], path)
