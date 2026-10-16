#!/bin/sh
# Start the MCP server of the installed claude-mem plugin version, for the shared daemon (daemon.py).
dir=$(python3 -c 'import json,os;print(json.load(open(os.path.expanduser("~/.claude/plugins/installed_plugins.json")))["plugins"]["claude-mem@thedotmack"][0]["installPath"])')
exec node "$dir/scripts/mcp-server.cjs"
