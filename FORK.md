# danyiimp/claude-mem — fork workflow

This is a fork of [thedotmack/claude-mem](https://github.com/thedotmack/claude-mem).

| Branch | Purpose | Rules |
|---|---|---|
| `main` | Mirror of `upstream/main` plus upstreamable fixes (currently none: no plugin source patches are carried). | No fork-specific files here. Rebase onto `upstream/main`; fixes already merged upstream drop out on their own. |
| `dany/custom` | `main` + `ops/` (the operations layer of this fork's owner). | Rebase onto `main` after every upstream sync. |
| `fix/*`, `feat/*` | One topic per branch, cut from `upstream/main`, used for pull requests. | Deleted after merge. |

## Syncing

```sh
git fetch upstream
git checkout main && git rebase upstream/main
git checkout dany/custom && git rebase main
git push --force-with-lease origin main dany/custom
```

## What `ops/` contains

No plugin source is modified. Everything lives next to the plugin:

- `ops/shared-mcp/` — one shared stateless streamable-HTTP MCP daemon (`daemon.py`, a FastMCP proxy over the plugin's `mcp-server.cjs`) plus a ~4 MB per-session stdio shim (`shim.py`) that forwards the session's working directory. It replaces one ~25–30 MB `node mcp-server.cjs` per Claude session; measured on a machine running ~40 sessions at once. `install.py --shared` repoints the plugin's `.mcp.json`; a plugin update restores the stock launcher, so re-run it.
- `ops/recommended-settings.json` — settings that reduced observer load: wider `CLAUDE_MEM_SKIP_TOOLS`, two concurrent observers, folder `CLAUDE.md` and transcript ingestion off.
