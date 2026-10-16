#!/usr/bin/env python3
"""Per-session stdio end of the shared claude-mem daemon (daemon.py on :8847): ~4 MB of python
instead of a node mcp-server.cjs (~24 MB) in every Claude session .

Every request is one stateless HTTP POST carrying this session's cwd in X-Caller-Cwd, in its own thread so a slow call never
holds another. initialize and tools/list are answered at once from claude-mem-shim-cache.json (refreshed in the background), so a
slow or restarting daemon never fails Claude's 30 s MCP connect; a call while the daemon is down gets an error, nothing is retried."""
from __future__ import annotations

import json
import os
import socket
import sys
import threading
from urllib.parse import quote

DAEMON = ("127.0.0.1", int(os.environ.get("CLAUDE_MEM_SHARED_MCP_PORT", "8847")))
CACHE = os.path.expanduser(os.environ.get("CLAUDE_MEM_SHIM_CACHE", "~/.claude-mem/shared-mcp-shim-cache.json"))
# A raw socket instead of urllib: urllib pulls in ssl and email, 15 MB of RSS per session instead of ~4.
HEADERS = (b"POST /mcp HTTP/1.1\r\nHost: 127.0.0.1\r\nContent-Type: application/json\r\nAccept: application/json, text/event-stream\r\n"
           b"Connection: close\r\nX-Caller-Cwd: " + quote(os.getcwd()).encode() + b"\r\n")
CACHED = {"initialize": "initialize", "tools/list": "tools"}

output = threading.Lock()


def emit(message: dict) -> None:
    with output:
        sys.stdout.buffer.write(json.dumps(message).encode() + b"\n")
        sys.stdout.buffer.flush()


def load_cache() -> dict:
    try:
        return json.load(open(CACHE))
    except (OSError, ValueError):
        return {}


def store_cache(key: str, result: dict) -> None:
    cache = load_cache()
    if cache.get(key) == result:
        return
    cache[key] = result
    tmp = f"{CACHE}.{os.getpid()}"
    json.dump(cache, open(tmp, "w"))
    os.replace(tmp, CACHE)


def dechunk(data: bytes) -> bytes:
    body = b""
    while data:
        size, _, rest = data.partition(b"\r\n")
        length = int(size.split(b";")[0], 16)
        if not length:
            break
        body, data = body + rest[:length], rest[length + 2:]
    return body


def post(message: dict) -> list[dict]:
    payload = json.dumps(message).encode()
    with socket.create_connection(DAEMON, timeout=600) as sock:
        sock.sendall(HEADERS + b"Content-Length: %d\r\n\r\n" % len(payload) + payload)
        raw = b"".join(iter(lambda: sock.recv(65536), b""))
    head, _, body = raw.partition(b"\r\n\r\n")
    head = head.lower()
    if b"transfer-encoding: chunked" in head:
        body = dechunk(body)
    if not head.split(b" ")[1].startswith(b"2"):
        raise OSError(f"HTTP {head.split(b' ')[1].decode()}: {body[:200].decode(errors='replace')}")
    text = body.decode()
    if b"text/event-stream" in head:
        return [json.loads(line[5:]) for line in text.splitlines() if line.startswith("data:")]
    return [json.loads(text)] if text.strip() else []


def forward(message: dict, visible: bool) -> None:
    key = CACHED.get(message["method"])
    try:
        for reply in post(message):
            if key and reply.get("id") == message["id"] and "result" in reply:
                store_cache(key, reply["result"])
            if visible:
                emit(reply)
    except Exception as error:  # noqa: BLE001  any transport failure is the caller's error, never a retry
        if visible:
            emit({"jsonrpc": "2.0", "id": message["id"], "error": {"code": -32603, "message": f"claude-mem shared daemon unavailable: {error}"}})


def main() -> None:
    for line in sys.stdin.buffer:
        try:
            message = json.loads(line)
        except ValueError:
            continue
        if not isinstance(message, dict) or "id" not in message or "method" not in message:
            continue
        cached = load_cache().get(CACHED.get(message["method"], ""))
        if cached:
            emit({"jsonrpc": "2.0", "id": message["id"], "result": cached})
        threading.Thread(target=forward, args=(message, not cached), daemon=True).start()


if __name__ == "__main__":
    main()
