# Submission pack — YouTube Channel Analyst

## Listing copy

**Name:** YouTube Channel Analyst
**One line (EN):** Point it at any YouTube channel and get an Arabic report on how the channel is doing, plus three prioritized recommendations. Public data only, no API key.
**One line (AR):** حلّل أي قناة يوتيوب بالعربي: مشتركين، مشاهدات، أداء آخر الفيديوهات، اتجاه النمو، و٣ توصيات مرتبة بالأولوية. بيانات عامة بدون مفتاح API.

**What it does (EN):** Analyzes a channel's public page and public RSS feed: subscribers, total views, video count, average and median views across the last N videos, each video's views per day, the best-performing video, the growth trend of the newest batch against the one before it, shorts presence and upload cadence. Then returns three recommendations in priority order, each with the number behind it, an action and a success metric. No API key, no login, no paid service, no telemetry. Network endpoints: www.youtube.com only.

**What it does (AR):** يقرأ صفحة القناة العامة وملف RSS العام: المشتركين، إجمالي المشاهدات، عدد الفيديوهات، متوسط ووسيط مشاهدات آخر الفيديوهات، مشاهدات كل فيديو في اليوم، أعلى فيديو، اتجاه النمو، وجود الشورتس، وإيقاع النشر. وبعدها ٣ توصيات مرتبة بالأولوية، كل واحدة برقمها وخطوة تنفيذ ومقياس نجاح. بدون مفتاح API، بدون تسجيل دخول، بدون خدمة مدفوعة، وبدون تتبع.

**Keywords:** youtube, youtube channel analysis, channel audit, تحليل قناة يوتيوب, مشاهدات, content strategy
**Domains:** youtube.com
**Category:** analytics
**Homepage:** https://www.mongezai.online
**Logo URL:** https://raw.githubusercontent.com/ahmedalsharqwi2-gif/youtube-channel-analyst/main/assets/logo.svg

## Test steps

1. Clone the repo (Python 3.8+, standard library only).
2. Register the stdio server at `server/yt_mcp.py`.
3. `python3 tests/test_client.py @MrBeast` and `python3 tests/test_client.py https://www.youtube.com/channel/UCjHSOe5zk8zKVyEXHkEaxnw`.
4. In the app: "حلل قناة يوتيوب دي" with a channel link.

## Verified before submitting

- `grok plugin validate` → valid manifest (1 skill dir + MCP servers)
- `grok plugin install --trust` → installed
- `grok mcp doctor` → server started, handshake OK (2025-06-18), 1 tool discovered
- `grok mcp list-tools` → analyze_youtube_channel (channel, videos, language, save_report_to)
- Real runs on three channels: @MrBeast, @ElzeroWebSchool, and نغمة جديدة (Ahmed's channel)
