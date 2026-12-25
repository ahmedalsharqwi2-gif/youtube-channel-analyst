---
name: youtube-channel-analysis
description: Analyze a YouTube channel from its public page and return an Arabic report with subscribers, views, average performance, the last videos, the growth trend and three prioritized recommendations. Use when someone shares a channel link or asks how a channel is doing or what to do next.
---

# YouTube channel analysis

Reads a channel's public numbers and answers one question: what should the owner do next.

## When to use it

- The user shares a channel link, `@handle` or `UC...` id, or names a channel.
- The user asks how a channel is doing, why views dropped, what to post next, or to compare channels (تحليل قناة، أداء القناة، مشتركين، مشاهدات).
- Before planning a content calendar for a channel.

## How to call it

One tool: `analyze_youtube_channel`.

| Argument | Use |
|---|---|
| `channel` | Channel URL, `@handle`, or `UC...` id. Required. |
| `videos` | How many recent videos to analyze, 3–20, default 10. |
| `language` | `ar` (default) or `en`. |
| `save_report_to` | Optional path to also write the Markdown report. |

## What comes back

The first text block is the Arabic Markdown report. `structuredContent` carries the same data: channel facts (subscribers, total views, video count, join date, country), the analyzed videos with views and views-per-day, the trend (recent average against the previous batch), and three recommendations with a reason, an action and a success metric.

## How to present it

1. Show the report. Keep the numbers exactly as returned.
2. Lead with the headline: subscribers, average views, and whether the trend is up or down.
3. Offer the next step: rerun after the next upload, compare with a competitor channel, or turn the three recommendations into a content plan.

## Guardrails

- Every number comes from YouTube's public page and public RSS feed. Never estimate or invent figures.
- This is public data only: no watch time, no click-through rate, no demographics, no revenue. Say so if the user asks for those.
- YouTube rounds large counts ("532M subscribers"), so treat big numbers as approximate and never present them as exact.
- If the tool returns `isError`, the link is probably wrong or YouTube did not answer. Ask for the channel link again instead of guessing.
- No API key and no login: the plugin reads public pages only. Say so if the user asks about their data.
