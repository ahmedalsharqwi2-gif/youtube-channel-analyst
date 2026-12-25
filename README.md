# YouTube Channel Analyst

An MCP plugin for Grok Build, Cursor and any Agent Plugins client: point it at a YouTube channel and get an Arabic report with the numbers that decide what to post next, plus three prioritized recommendations.

Ask: *"حلل قناة يوتيوب دي وقولي أعمل إيه الأسبوع الجاي"* with a channel link, and it calls one tool, `analyze_youtube_channel`.

## What it answers

- Subscribers, total views, number of videos, join date, country
- Average and median views across the last N videos
- The last 10 videos with views, publish date and views per day
- The single best-performing video and how far ahead of the median it is
- The growth trend: the newest batch against the one before it
- Whether shorts appear in the sample, and the upload cadence in days
- Three recommendations, in priority order, each with the number behind it, an action and a success metric

## Data source and limits

It reads **public data only**: the channel's public About page and the channel's public RSS feed (`youtube.com/feeds/videos.xml`). No API key, no login, no paid service, no telemetry.

Network endpoints it calls: `www.youtube.com` (channel page) and `www.youtube.com/feeds/videos.xml` (RSS). Nothing else.

What it cannot see: watch time, click-through rate, traffic sources, demographics, revenue. Those need the channel owner's own YouTube Studio. Treat the output as a first-pass public audit, not a studio report.

YouTube rounds large counts ("532M subscribers"), so large figures are approximate by nature.

## Install

**Grok Build / Cursor:** install the plugin from the marketplace, or add this repo as a local plugin. The MCP server appears as `plugin-youtube-channel-analyst-youtube` in approval prompts.

**Any MCP client, manually:**

```json
{
  "mcpServers": {
    "youtube": {
      "type": "stdio",
      "command": "python3",
      "args": ["/absolute/path/to/youtube-channel-analyst/server/yt_mcp.py"]
    }
  }
}
```

**Requirements:** Python 3.8 or newer, standard library only. Nothing to `pip install`.

## The tool

`analyze_youtube_channel`

| Argument | Type | Notes |
|---|---|---|
| `channel` | string | Channel URL, `@handle` or `UC...` id. Required. |
| `videos` | integer 3–20 | Default 10. |
| `language` | `ar` \| `en` | Default `ar`. |
| `save_report_to` | string | Optional path to write the Markdown report. |

## Test it locally

```bash
python3 tests/test_client.py @MrBeast
python3 tests/test_client.py https://www.youtube.com/channel/UCjHSOe5zk8zKVyEXHkEaxnw
```

`tests/test_client.py` speaks real MCP over stdio: `initialize`, `tools/list`, `ping`, `tools/call`, and the error paths.

## License

MIT. See `LICENSE`.
