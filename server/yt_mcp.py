#!/usr/bin/env python3
"""YouTube Channel Analyst — a stdio MCP server exposing one tool: analyze_youtube_channel.

Protocol: MCP over stdio, newline-delimited JSON-RPC 2.0. Python 3 standard library only.
It reads only public YouTube pages and the public RSS feed: no API key, no paid service,
no login, no telemetry.
"""
import json
import os
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from yt_http import fetch_channel           # noqa: E402
from yt_analysis import analyze, render     # noqa: E402

SERVER_NAME = "youtube-channel-analyst"
SERVER_VERSION = "1.0.0"
PROTOCOL_VERSIONS = ("2025-06-18", "2025-03-26", "2024-11-05")

TOOL = {
    "name": "analyze_youtube_channel",
    "title": "YouTube channel analysis (Arabic)",
    "description": (
        "Analyze a YouTube channel from its public page and return an Arabic report: subscribers, total views, "
        "average views per video, the last 10 videos with their performance, the top video, the growth trend, and "
        "three prioritized recommendations. Accepts a channel URL, an @handle, or a UC... channel id. "
        "Reads only public data (channel page and public RSS feed): no API key, no paid service, no login. "
        "Use when someone wants to know how a YouTube channel is doing or what to do next "
        "(تحليل قناة يوتيوب، أداء القناة، مشتركين، مشاهدات، توصيات)."
    ),
    "inputSchema": {
        "type": "object",
        "properties": {
            "channel": {
                "type": "string",
                "description": "Channel URL (https://www.youtube.com/@handle), @handle, or UC... channel id.",
            },
            "videos": {
                "type": "integer",
                "minimum": 3,
                "maximum": 20,
                "default": 10,
                "description": "How many recent videos to analyze. Default 10.",
            },
            "language": {
                "type": "string",
                "enum": ["ar", "en"],
                "default": "ar",
                "description": "Report language. Default Arabic.",
            },
            "save_report_to": {
                "type": "string",
                "description": "Optional path to also write the Markdown report to.",
            },
        },
        "required": ["channel"],
        "additionalProperties": False,
    },
    "annotations": {
        "title": "YouTube channel analysis (Arabic)",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": True,
    },
}

INSTRUCTIONS = (
    "This plugin turns a YouTube channel's public numbers into a decision: a short Arabic report plus three "
    "prioritized recommendations. Call analyze_youtube_channel with the channel the user names. Show the returned "
    "Markdown report. Every number comes from YouTube's public page; never invent figures, and say the report is "
    "based on public data only when the user asks about private analytics."
)


def log(msg):
    sys.stderr.write("[%s] %s\n" % (SERVER_NAME, msg))
    sys.stderr.flush()


def _error(message):
    return {"content": [{"type": "text", "text": "YouTube analysis error: %s" % message}], "isError": True}


def run_tool(args):
    channel = (args.get("channel") or "").strip()
    if not channel:
        return _error("NO_CHANNEL: pass a channel URL, @handle or UC... id")
    try:
        limit = int(args.get("videos") or 10)
    except (TypeError, ValueError):
        limit = 10
    limit = max(3, min(20, limit))
    language = args.get("language") or "ar"

    try:
        data = fetch_channel(channel, limit)
        result = analyze(data, limit)
        report = render(result, language)
        if args.get("save_report_to"):
            path = os.path.expanduser(args["save_report_to"])
            with open(path, "w", encoding="utf-8") as f:
                f.write(report)
            result["report_saved_to"] = path
        return {
            "content": [{"type": "text", "text": report}],
            "structuredContent": result,
            "isError": False,
        }
    except ValueError as exc:
        hints = {
            "EMPTY_INPUT": "No channel given.",
            "BAD_INPUT": "Could not read a channel from that input. Pass the channel URL, @handle or UC... id.",
            "CHANNEL_NOT_FOUND": "YouTube returned no channel for that input.",
        }
        return _error("%s. %s" % (exc, hints.get(str(exc), "")))
    except Exception as exc:  # network or parse failure: never crash the server
        log(traceback.format_exc())
        return _error("FETCH_FAILED: %s (check the channel link and the network)" % exc)


def handle(msg):
    if not isinstance(msg, dict):
        return _err(None, -32600, "Invalid Request")
    method = msg.get("method")
    mid = msg.get("id")
    params = msg.get("params") or {}
    if method is None or mid is None:
        return None
    if method == "initialize":
        asked = params.get("protocolVersion")
        version = asked if asked in PROTOCOL_VERSIONS else PROTOCOL_VERSIONS[0]
        return _ok(mid, {
            "protocolVersion": version,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
            "instructions": INSTRUCTIONS,
        })
    if method == "ping":
        return _ok(mid, {})
    if method == "tools/list":
        return _ok(mid, {"tools": [TOOL]})
    if method == "tools/call":
        if params.get("name") != TOOL["name"]:
            return _err(mid, -32602, "Unknown tool: %s" % params.get("name"))
        return _ok(mid, run_tool(params.get("arguments") or {}))
    if method in ("resources/list", "prompts/list"):
        return _ok(mid, {method.split("/")[0]: []})
    return _err(mid, -32601, "Method not found: %s" % method)


def _ok(mid, result):
    return {"jsonrpc": "2.0", "id": mid, "result": result}


def _err(mid, code, message):
    return {"jsonrpc": "2.0", "id": mid, "error": {"code": code, "message": message}}


def main():
    log("ready (v%s, stdio)" % SERVER_VERSION)
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            sys.stdout.write(json.dumps(_err(None, -32700, "Parse error")) + "\n")
            sys.stdout.flush()
            continue
        try:
            resp = handle(msg)
        except Exception as exc:
            log(traceback.format_exc())
            resp = _err(msg.get("id") if isinstance(msg, dict) else None, -32603, "Internal error: %s" % exc)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
