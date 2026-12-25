"""Fetch and parse public YouTube channel data (no API key, no paid service)."""
import json
import re
import urllib.error
import urllib.request

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36")
HEADERS = {
    "User-Agent": UA,
    "Accept-Language": "ar,en-US;q=0.9,en;q=0.8",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}
TIMEOUT = 25


def _get(url, timeout=TIMEOUT):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read()
        charset = r.headers.get_content_charset() or "utf-8"
    return raw.decode(charset, "replace")


def normalize_input(text):
    """Turn a URL, @handle or channel id into a canonical channel URL."""
    s = (text or "").strip()
    if not s:
        raise ValueError("EMPTY_INPUT")
    if re.fullmatch(r"UC[A-Za-z0-9_-]{20,24}", s):
        return "https://www.youtube.com/channel/" + s, s
    m = re.search(r"youtube\.com/channel/(UC[A-Za-z0-9_-]{20,24})", s)
    if m:
        return "https://www.youtube.com/channel/" + m.group(1), m.group(1)
    m = re.search(r"youtube\.com/(?:c/|user/)?@?([A-Za-z0-9_.\-]{2,})", s)
    handle = None
    if s.startswith("@"):
        handle = s[1:]
    elif m:
        handle = m.group(1)
    if handle:
        handle = handle.strip("/")
        return "https://www.youtube.com/@" + handle, None
    raise ValueError("BAD_INPUT")


def extract_initial_data(html):
    m = re.search(r"var ytInitialData\s*=\s*(\{.*?\});</script>", html, re.S)
    if not m:
        m = re.search(r'window\["ytInitialData"\]\s*=\s*(\{.*?\});', html, re.S)
    if not m:
        return None
    try:
        return json.loads(m.group(1))
    except json.JSONDecodeError:
        return None


def _walk(node, key):
    """Yield every value stored under `key` anywhere in the tree."""
    if isinstance(node, dict):
        for k, v in node.items():
            if k == key:
                yield v
            yield from _walk(v, key)
    elif isinstance(node, list):
        for v in node:
            yield from _walk(v, key)


def parse_count(text):
    """'1.2M subscribers' / '٧٥ ألف مشترك' / '1,234 views' -> number."""
    if text is None:
        return None
    s = str(text)
    s = s.translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789"))
    m = re.search(r"([\d.,]+)\s*([KMB])?", s, re.I)
    if not m:
        return None
    num = m.group(1).replace(",", "")
    try:
        val = float(num)
    except ValueError:
        return None
    suffix = (m.group(2) or "").upper()
    if suffix == "K" or re.search(r"(ألف|الف|k)\b", s, re.I):
        val *= 1_000
    elif suffix == "M" or re.search(r"(مليون|M)\b", s, re.I):
        val *= 1_000_000
    elif suffix == "B" or re.search(r"(مليار|B)\b", s, re.I):
        val *= 1_000_000_000
    return int(round(val))


def channel_meta(html, data):
    meta = {}
    title = None
    for t in _walk(data, "channelMetadataRenderer"):
        title = t.get("title")
        if title:
            meta["channel_id"] = t.get("externalId")
            meta["title"] = title
            meta["description"] = (t.get("description") or "")[:400]
            break
    if not title:
        m = re.search(r'<meta property="og:title" content="([^"]+)"', html)
        if m:
            meta["title"] = m.group(1)
    if not meta.get("channel_id"):
        m = re.search(r'"externalId":"(UC[A-Za-z0-9_-]{20,24})"', html)
        if m:
            meta["channel_id"] = m.group(1)

    for about in _walk(data, "aboutChannelViewModel"):
        meta["views"] = parse_count(about.get("viewCountText"))
        meta["subscribers"] = parse_count(about.get("subscriberCountText"))
        meta["video_count"] = parse_count(about.get("videoCountText"))
        joined = (about.get("joinedDateText") or {}).get("content")
        if joined:
            import re as _re
            joined = joined.replace("\u200f", "").replace("\u200e", "")
            m2 = _re.search(r"(\d{1,4}[/.-]\d{1,2}[/.-]\d{2,4})", joined)
            meta["joined"] = m2.group(1) if m2 else joined
        meta["country"] = about.get("country")
        break

    # fallback: the new page header carries "532M subscribers" / "1K videos"
    if meta.get("subscribers") is None or meta.get("video_count") is None:
        for ph in _walk(data, "pageHeaderViewModel"):
            for row in _walk(ph, "metadataRows"):
                for part in row.get("metadataParts", []) if isinstance(row, dict) else []:
                    txt = ((part.get("text") or {}).get("content") or "")
                    if re.search(r"(subscriber|مشترك)", txt, re.I) and meta.get("subscribers") is None:
                        meta["subscribers"] = parse_count(txt)
                    elif re.search(r"(video|فيديو)", txt, re.I) and meta.get("video_count") is None:
                        meta["video_count"] = parse_count(txt)
            if meta.get("subscribers") is not None:
                break

    if meta.get("subscribers") is None:
        for s in _walk(data, "subscriberCountText"):
            label = None
            if isinstance(s, dict):
                label = (s.get("accessibility") or {}).get("accessibilityData", {}).get("label") \
                    or s.get("simpleText")
            if label:
                meta["subscribers"] = parse_count(label)
                break
    if meta.get("views") is None:
        for v in _walk(data, "viewCountText"):
            label = v.get("simpleText") if isinstance(v, dict) else None
            if label and re.search(r"(views|مشاهدة)", label, re.I):
                meta["views"] = parse_count(label)
                break
    return meta


def parse_videos(data, limit=10):
    """Recent videos from the channel's Videos tab."""
    out = []
    seen = set()
    for grid in _walk(data, "richGridRenderer"):
        for item in grid.get("contents", []):
            renderer = None
            for key in ("richItemRenderer",):
                if key in item:
                    content = item[key].get("content", {})
                    renderer = content.get("videoRenderer") or content.get("reelItemRenderer")
            if not renderer:
                continue
            vid = renderer.get("videoId")
            if not vid or vid in seen:
                continue
            title = None
            t = renderer.get("title") or {}
            if isinstance(t, dict):
                if t.get("runs"):
                    title = "".join(r.get("text", "") for r in t["runs"])
                elif t.get("simpleText"):
                    title = t["simpleText"]
            views_txt = (renderer.get("viewCountText") or {}).get("simpleText") or ""
            published = (renderer.get("publishedTimeText") or {}).get("simpleText") or ""
            length = (renderer.get("lengthText") or {}).get("simpleText") or ""
            seen.add(vid)
            out.append({
                "video_id": vid,
                "title": title or "(بدون عنوان)",
                "views": parse_count(views_txt) or 0,
                "views_text": views_txt,
                "published": published,
                "length": length,
                "url": "https://www.youtube.com/watch?v=" + vid,
            })
            if len(out) >= limit:
                return out
        if out:
            break
    return out


def rss_videos(channel_id, limit=10):
    """Fallback: the public RSS feed carries the latest ~15 uploads with view counts."""
    url = "https://www.youtube.com/feeds/videos.xml?channel_id=" + channel_id
    xml = _get(url)
    out = []
    for entry in re.findall(r"<entry>(.*?)</entry>", xml, re.S)[:limit]:
        vid = re.search(r"<yt:videoId>([^<]+)</yt:videoId>", entry)
        title = re.search(r"<title>([^<]*)</title>", entry)
        published = re.search(r"<published>([^<]+)</published>", entry)
        views = re.search(r'views="(\d+)"', entry)
        if vid:
            out.append({
                "video_id": vid.group(1),
                "title": (title.group(1) if title else "(بدون عنوان)"),
                "views": int(views.group(1)) if views else 0,
                "views_text": views.group(1) if views else "",
                "published": (published.group(1)[:10] if published else ""),
                "length": "",
                "url": "https://www.youtube.com/watch?v=" + vid.group(1),
            })
    return out


def fetch_channel(text, limit=10):
    """Channel facts from the public About page, videos from the public RSS feed."""
    url, cid = normalize_input(text)
    about_url = url.rstrip("/") + "/about"
    html = _get(about_url)
    data = extract_initial_data(html)
    meta = channel_meta(html, data or {})
    if not meta.get("channel_id") and cid:
        meta["channel_id"] = cid
    if meta.get("subscribers") is None and meta.get("channel_id"):
        try:
            retry_html = _get("https://www.youtube.com/channel/%s/about" % meta["channel_id"])
            retry_data = extract_initial_data(retry_html)
            retry_meta = channel_meta(retry_html, retry_data or {})
            for k, v in retry_meta.items():
                if v is not None and meta.get(k) is None:
                    meta[k] = v
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError):
            pass
    videos, source = [], "channel page"
    if meta.get("channel_id"):
        try:
            alt = rss_videos(meta["channel_id"], limit)
            if alt:
                videos, source = alt, "public RSS feed"
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError):
            pass
    if len(videos) < 3 and data:
        page_videos = parse_videos(data, limit)
        if len(page_videos) > len(videos):
            videos, source = page_videos, "channel page"
    if not meta.get("title") and not videos:
        raise ValueError("CHANNEL_NOT_FOUND")
    return {"input": text, "url": url, "source": source, "meta": meta, "videos": videos}
