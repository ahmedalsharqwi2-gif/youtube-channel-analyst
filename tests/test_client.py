#!/usr/bin/env python3
"""Speak real MCP to the server over stdio, exactly like a client does.

Usage: python3 tests/test_client.py <channel-url-or-handle> [ar|en]
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.join(HERE, "..", "server", "yt_mcp.py")


class Client:
    def __init__(self):
        self.p = subprocess.Popen([sys.executable, SERVER], stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, bufsize=1)
        self.next_id = 0

    def send(self, method, params=None, notify=False):
        msg = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            msg["params"] = params
        if not notify:
            self.next_id += 1
            msg["id"] = self.next_id
        self.p.stdin.write(json.dumps(msg) + "\n")
        self.p.stdin.flush()
        if notify:
            return None
        return json.loads(self.p.stdout.readline())

    def close(self):
        self.p.stdin.close()
        self.p.wait(timeout=5)
        return self.p.stderr.read()


def main():
    channel = sys.argv[1] if len(sys.argv) > 1 else "@MrBeast"
    lang = sys.argv[2] if len(sys.argv) > 2 else "ar"
    c = Client()
    init = c.send("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                 "clientInfo": {"name": "test-client", "version": "0"}})
    print("== initialize ==")
    print(json.dumps(init["result"], ensure_ascii=False)[:400])
    c.send("notifications/initialized", {}, notify=True)

    tools = c.send("tools/list")
    names = [t["name"] for t in tools["result"]["tools"]]
    print("\n== tools/list ==", names, "count=%d" % len(names))
    print("schema keys:", sorted(tools["result"]["tools"][0]["inputSchema"]["properties"]))
    print("\n== ping ==", c.send("ping")["result"])

    res = c.send("tools/call", {"name": "analyze_youtube_channel",
                                "arguments": {"channel": channel, "language": lang, "videos": 10}})
    if "error" in res:
        print("ERROR", res["error"])
        return 1
    out = res["result"]
    print("\n== tools/call isError ==", out.get("isError"))
    print(out["content"][0]["text"])
    sc = out.get("structuredContent", {})
    print("\n== structuredContent ==")
    print("channel:", json.dumps(sc.get("channel"), ensure_ascii=False))
    print("stats:", json.dumps({k: v for k, v in sc.get("stats", {}).items() if k != "top_video"}, ensure_ascii=False))
    print("recommendations:", len(sc.get("recommendations", [])))

    bad = c.send("tools/call", {"name": "analyze_youtube_channel",
                                "arguments": {"channel": "https://www.youtube.com/@this-channel-should-not-exist-zzz9"}})
    print("\n== bad channel ==", bad["result"]["isError"], bad["result"]["content"][0]["text"][:120])
    unknown = c.send("tools/call", {"name": "nope", "arguments": {}})
    print("== unknown tool ==", unknown.get("error"))
    print("\n== server stderr ==", c.close().strip())
    return 0


if __name__ == "__main__":
    sys.exit(main())
