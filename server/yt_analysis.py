"""Turn public YouTube channel data into an Arabic report and 3 prioritized recommendations."""
import re
import statistics
from datetime import date, datetime, timedelta

AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


def parse_relative_date(text, today=None):
    """'2 days ago' / 'قبل يومين' / 'منذ ٣ أسابيع' / '2026-12-01' -> date or None."""
    if not text:
        return None
    today = today or date.today()
    s = str(text).strip().translate(AR_DIGITS)
    iso = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", s[:10])
    if iso:
        try:
            return date(int(iso.group(1)), int(iso.group(2)), int(iso.group(3)))
        except ValueError:
            return None
    low = s.lower()
    n = None
    m = re.search(r"(\d+)", low)
    if m:
        n = int(m.group(1))
    words = {"second": 0, "minute": 0, "hour": 0, "day": 1, "week": 7, "month": 30, "year": 365,
             "ثانية": 0, "دقيقة": 0, "ساعة": 0, "يوم": 1, "أسبوع": 7, "اسبوع": 7, "شهر": 30, "سنة": 365, "عام": 365}
    arabic_n = {"يومين": 2, "أسبوعين": 14, "اسبوعين": 14, "شهرين": 60, "سنتين": 730, "عامين": 730,
                "ساعة": 0, "ساعتين": 0}
    for w, days in arabic_n.items():
        if w in s:
            return today - timedelta(days=days)
    for w, days in words.items():
        if w in low:
            if n is None:
                n = 1
            return today - timedelta(days=days * n)
    return None


def _fmt(n):
    if n is None:
        return "-"
    return "{:,}".format(int(n))


def _pct(a, b):
    if not b:
        return None
    return round((a - b) / b * 100.0, 1)


def analyze(data, limit=10):
    meta = data.get("meta", {})
    videos = data.get("videos", [])[:limit]
    today = date.today()

    for v in videos:
        d = parse_relative_date(v.get("published"), today)
        v["published_date"] = d.isoformat() if d else None
        if d:
            age = max(1, (today - d).days)
            v["age_days"] = age
            v["views_per_day"] = round(v["views"] / age, 1)
        else:
            v["age_days"] = None
            v["views_per_day"] = None

    views = [v["views"] for v in videos if v.get("views")]
    stats = {
        "videos_analyzed": len(videos),
        "avg_views": round(statistics.fmean(views), 1) if views else None,
        "median_views": round(statistics.median(views), 1) if views else None,
        "max_views": max(views) if views else None,
        "min_views": min(views) if views else None,
    }
    top = max(videos, key=lambda v: v["views"]) if views else None
    stats["top_video"] = top

    # trend: the 5 newest against the 5 before them, by publish order
    trend = None
    if len(videos) >= 4:
        half = min(5, len(videos) // 2)
        recent = [v["views"] for v in videos[:half]]
        prev = [v["views"] for v in videos[half:half * 2]]
        if recent and prev:
            ra, pa = statistics.fmean(recent), statistics.fmean(prev)
            trend = {"recent_avg": round(ra, 1), "previous_avg": round(pa, 1),
                     "change_pct": _pct(ra, pa), "recent_n": len(recent), "previous_n": len(prev)}
    stats["trend"] = trend

    # cadence from dated uploads
    dated = sorted([v for v in videos if v.get("published_date")], key=lambda v: v["published_date"], reverse=True)
    if len(dated) >= 3:
        gaps = []
        for a, b in zip(dated, dated[1:]):
            da = datetime.fromisoformat(a["published_date"]).date()
            db = datetime.fromisoformat(b["published_date"]).date()
            gaps.append((da - db).days)
        stats["upload_gap_days"] = round(statistics.fmean(gaps), 1)
    else:
        stats["upload_gap_days"] = None

    subs = meta.get("subscribers")
    stats["views_per_subscriber"] = round(statistics.fmean(views) / subs, 3) if views and subs else None
    if meta.get("video_count") and meta.get("views"):
        stats["lifetime_avg_views"] = round(meta["views"] / meta["video_count"], 1)

    shorts = [v for v in videos if v.get("length") and _is_short(v["length"])]
    stats["shorts_in_sample"] = len(shorts)

    return {"channel": meta, "videos": videos, "stats": stats,
            "source": data.get("source"), "input": data.get("input"), "url": data.get("url"),
            "recommendations": recommend(meta, stats, videos)}


def _is_short(length):
    m = re.match(r"(\d+):(\d+)", length or "")
    if not m:
        return False
    return int(m.group(1)) == 0 and int(m.group(2)) <= 60


def recommend(meta, stats, videos):
    """Exactly three prioritized, actionable recommendations grounded in the numbers."""
    recs = []
    avg = stats.get("avg_views") or 0
    subs = meta.get("subscribers") or 0
    trend = stats.get("trend") or {}
    gap = stats.get("upload_gap_days")

    # 1) the biggest lever first
    if trend.get("change_pct") is not None and trend["change_pct"] <= -15:
        recs.append({
            "title": "وقف النزيف: آخر فيديوهاتك بتجيب أقل من اللي قبلها",
            "why": "متوسط آخر %s فيديو %s مشاهدة مقابل %s للـ%s اللي قبلهم (%s%%)." % (
                trend["recent_n"], _fmt(trend["recent_avg"]), _fmt(trend["previous_avg"]),
                trend["previous_n"], trend["change_pct"]),
            "do": "خد الفيديو الأعلى في العينة (%s) وحلّل أول ٣٠ ثانية والتصميم بتاعه، واعمل الفيديو الجاي بنفس الوصفة: نفس نوع الهوك ونفس شكل الصورة المصغّرة." % (
                (stats.get("top_video") or {}).get("title", "")[:60] or "الأعلى"),
            "metric": "متوسط مشاهدات يرجع فوق %s" % _fmt(trend["previous_avg"]),
        })
    elif stats.get("views_per_subscriber") is not None and stats["views_per_subscriber"] < 0.05 and subs > 1000:
        recs.append({
            "title": "مشتركينك مش بيتفرجوا: المشكلة في الصورة المصغّرة والعنوان",
            "why": "متوسط المشاهدات %s ومشتركينك %s، يعني %s%% بس من المشتركين بيوصلوا للفيديو." % (
                _fmt(avg), _fmt(subs), round(stats["views_per_subscriber"] * 100, 1)),
            "do": "اعمل اختبار على ٣ فيديوهات: صورة مصغّرة بوش أوضح وأقل كلام، وعنوان فيه فايدة صريحة، وقارن نسبة النقر بينهم.",
            "metric": "متوسط مشاهدات لكل فيديو يزيد ٢٥٪",
        })
    elif (stats.get("max_views") or 0) > 2.5 * (stats.get("median_views") or 1):
        recs.append({
            "title": "عندك فيديو شغّال أحسن من الباقي بكتير: استغله",
            "why": "الفيديو الأعلى (%s) جاب %s مشاهدة، والوسيط %s، يعني أعلى %.1f ضعف." % (
                (stats.get("top_video") or {}).get("title", "")[:50],
                _fmt(stats.get("max_views")), _fmt(stats.get("median_views")),
                (stats.get("max_views") or 0) / max(1, stats.get("median_views") or 1)),
            "do": "اعمل منه سلسلة: ٣ فيديوهات بنفس الموضوع والزاوية، وحط لينك الفيديو الأصلي في الوصف والكارت.",
            "metric": "فيديو جديد من السلسلة يجيب ٥٠٪ من مشاهدات الفيديو الأصلي على الأقل",
        })
    else:
        recs.append({
            "title": "ثبّت أداء ثابت بدل ما تسيب الحظ يقرر",
            "why": "متوسط المشاهدات %s والوسيط %s، يعني الأداء مش متذبذب بشكل خطر." % (
                _fmt(avg), _fmt(stats.get("median_views"))),
            "do": "اختار فورمات واحد ناجح وكرّره أسبوعين متتاليين، وبعدها غيّر عنصر واحد بس في كل فيديو.",
            "metric": "الحفاظ على متوسط مشاهدات فوق %s" % _fmt(stats.get("median_views")),
        })

    # 2) cadence
    if gap is not None and gap > 14:
        recs.append({
            "title": "إيقاع النشر بطيء: %s يوم بين الفيديو واللي بعده" % ("%.0f" % gap),
            "why": "آخر %s فيديو بينهم %s يوم في المتوسط، والخوارزمية بتكافئ القنوات المنتظمة." % (
                stats.get("videos_analyzed"), "%.0f" % gap),
            "do": "انزل بفيديو كل ٧-١٠ أيام لمدة شهر، ولو مش قادر قلّل الطول مش العدد.",
            "metric": "٤ فيديوهات في ٣٠ يوم",
        })
    elif gap is not None:
        recs.append({
            "title": "إيقاع النشر كويس، استغله في السلسلة",
            "why": "بتنشر كل %s يوم في المتوسط، وده إيقاع مناسب." % ("%.0f" % gap),
            "do": "حوّل الإيقاع لسلسلة باسم ثابت يتكرر، عشان المشاهد يعرف يستنى إيه.",
            "metric": "٣ فيديوهات على الأقل من نفس السلسلة",
        })
    else:
        recs.append({
            "title": "مفيش تواريخ نشر واضحة في البيانات: اشتغل على انتظام النشر",
            "why": "الصفحة العامة مش بترجّع تواريخ كل الفيديوهات، فمش بنقدر نقيس الإيقاع بدقة.",
            "do": "حدد يوم نشر ثابت في الأسبوع والتزم بيه ٤ أسابيع، وبعدها قارن.",
            "metric": "٤ فيديوهات في ٤ أسابيع",
        })

    # 3) format / shorts or top-video pattern
    if stats.get("shorts_in_sample"):
        recs.append({
            "title": "خلي الشورتس بوابة للفيديوهات الطويلة",
            "why": "من آخر %s فيديو فيه %s شورت، والشورتس بتجيب مشاهدين جداد أسرع." % (
                stats.get("videos_analyzed"), stats["shorts_in_sample"]),
            "do": "كل شورت يخلّص بسؤال مفتوح، وأول كومنت فيه لينك الفيديو الطويل اللي بيجاوب عليه.",
            "metric": "تحويل ١٠٪ من مشاهدات الشورتس لزيارات للفيديو الطويل",
        })
    elif subs and avg and avg < subs * 0.1:
        recs.append({
            "title": "جرّب فورمات أقصر لجذب مشاهدين جداد",
            "why": "المشاهدات مش بتعدّي %s%% من المشتركين، فمحتاج جمهور جديد مش بس القديم." % round(avg / subs * 100, 1),
            "do": "انزل ٣ فيديوهات قصيرة (٤٥-٩٠ ثانية) على نفس المواضيع، وقيس عدد المشاهدين الجدد.",
            "metric": "زيادة ٢٠٪ في المشاهدين الجدد",
        })
    else:
        recs.append({
            "title": "كرر أعلى فيديو بصيغة أوضح",
            "why": "الفيديو الأعلى جاب %s مشاهدة، وده أقوى دليل عندك على اللي الجمهور عايزه." % _fmt(stats.get("max_views")),
            "do": "اعمل نسخة محدّثة منه بعد ٣-٤ أسابيع بعنوان أوضح وصورة أقوى.",
            "metric": "النسخة الجديدة تجيب ٧٠٪ من مشاهدات الأصل",
        })

    return recs[:3]


def render(result, language="ar"):
    meta = result["channel"]
    stats = result["stats"]
    videos = result["videos"]
    out = []
    a = out.append

    a("# تحليل قناة يوتيوب: %s" % (meta.get("title") or result.get("input") or "قناة"))
    a("")
    a("| المؤشر | القيمة |")
    a("|---|---|")
    a("| المشتركين | %s |" % _fmt(meta.get("subscribers")))
    a("| إجمالي المشاهدات | %s |" % _fmt(meta.get("views")))
    a("| عدد الفيديوهات | %s |" % _fmt(meta.get("video_count")))
    a("| متوسط المشاهدات لكل فيديو (طول العمر) | %s |" % _fmt(stats.get("lifetime_avg_views")))
    a("| متوسط آخر %s فيديو | %s |" % (stats.get("videos_analyzed"), _fmt(stats.get("avg_views"))))
    a("| وسيط آخر %s فيديو | %s |" % (stats.get("videos_analyzed"), _fmt(stats.get("median_views"))))
    if meta.get("joined"):
        a("| تاريخ الإنشاء | %s |" % meta["joined"])
    a("")

    trend = stats.get("trend")
    if trend:
        a("## اتجاه النمو")
        a("")
        a("- آخر %s فيديو: متوسط %s مشاهدة، والـ%s اللي قبلهم: %s، يعني **%s%%**." % (
            trend["recent_n"], _fmt(trend["recent_avg"]), trend["previous_n"],
            _fmt(trend["previous_avg"]), trend["change_pct"]))
        a("")

    a("## آخر %s فيديو" % len(videos))
    a("")
    a("| الفيديو | المشاهدات | النشر | مشاهدات/يوم |")
    a("|---|---|---|---|")
    for v in videos:
        a("| %s | %s | %s | %s |" % (
            (v["title"] or "")[:60].replace("|", "/"), _fmt(v.get("views")),
            v.get("published") or "-", _fmt(v.get("views_per_day")) if v.get("views_per_day") else "-"))
    a("")

    top = stats.get("top_video")
    if top:
        a("**الفيديو الأعلى:** %s (%s مشاهدة) %s" % (top["title"][:80], _fmt(top.get("views")), top.get("url", "")))
        a("")

    a("## التوصيات بالترتيب")
    a("")
    for i, r in enumerate(result["recommendations"], 1):
        a("%d. **%s**" % (i, r["title"]))
        a("   - ليه: %s" % r["why"])
        a("   - اعمل إيه: %s" % r["do"])
        a("   - مقياس النجاح: %s" % r["metric"])
    a("")
    a("_بيانات عامة من صفحة القناة%s. مفيش وصول لتحليلات يوتيوب الخاصة (وقت المشاهدة، نسبة النقر، ديموغرافيا). النتيجة تحليل أولي مش تقرير استوديو._" % (
        " وRSS العام" if result.get("source") == "public RSS feed" else ""))
    return "\n".join(out)
