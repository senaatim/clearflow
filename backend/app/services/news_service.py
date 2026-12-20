import asyncio
import hashlib
import html
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
from email.utils import parsedate_to_datetime
from typing import Any, Dict, List

import httpx

RSS_FEEDS = [
    {"source": "Nairametrics", "url": "https://nairametrics.com/feed/"},
    {"source": "BusinessDay", "url": "https://businessday.ng/category/markets/feed/"},
    {"source": "BusinessDay", "url": "https://businessday.ng/category/companies/feed/"},
    {"source": "The Punch", "url": "https://punchng.com/topics/business/feed/"},
]

SYMBOL_KEYWORDS: Dict[str, List[str]] = {
    "DANGCEM": ["dangote cement", "dangcem"],
    "BUACEMENT": ["bua cement", "buacement"],
    "BUAFOODS": ["bua foods", "buafoods"],
    "GTCO": ["gtco", "guaranty trust", "gtbank"],
    "ZENITHBANK": ["zenith bank", "zenithbank"],
    "ACCESSCORP": ["access holdings", "access bank", "accesscorp"],
    "UBA": ["united bank for africa", "uba"],
    "FBNH": ["fbn holdings", "first bank", "fbnh", "firstholdco"],
    "STANBIC": ["stanbic ibtc", "stanbic"],
    "MTNN": ["mtn nigeria", "mtnn", "momo psb"],
    "AIRTELAFRI": ["airtel africa", "airtel nigeria", "airtelafri"],
    "SEPLAT": ["seplat energy", "seplat"],
    "OANDO": ["oando"],
    "TRANSCORP": ["transcorp", "transnational corporation"],
    "NESTLE": ["nestle nigeria", "nestlé nigeria", "nestle"],
    "NB": ["nigerian breweries"],
    "OKOMUOIL": ["okomu oil", "okomuoil"],
    "PRESCO": ["presco"],
    "WAPCO": ["lafarge africa", "wapco"],
    "GEREGU": ["geregu power", "geregu"],
    "ARADEL": ["aradel"],
}

POSITIVE_WORDS = {
    "surge", "surges", "climb", "climbs", "gain", "gains", "profit", "growth",
    "record", "rally", "rallies", "dividend", "approve", "approved", "boost",
    "rise", "rises", "jump", "jumps", "expand", "expansion", "strong", "beat",
    "beats", "soar", "soars", "upgrade", "bullish", "recover", "recovery",
}

NEGATIVE_WORDS = {
    "drop", "drops", "fall", "falls", "loss", "losses", "decline", "declines",
    "weaken", "weakens", "depreciate", "depreciates", "slump", "slumps", "cut",
    "cuts", "inflation", "default", "downgrade", "bearish", "plunge", "plunges",
    "headwind", "headwinds", "crash", "crisis", "fine", "fined", "suspend",
}

_FALLBACK_ARTICLES: List[Dict[str, Any]] = [
    {
        "id": "fallback-1",
        "title": "NGX Market & Macro Briefing Unavailable Offline",
        "source": "ClearFlow",
        "url": "",
        "category": "market",
        "sentiment": "neutral",
        "sentiment_score": 0.50,
        "summary": "Live news feeds could not be reached right now. Check your network connection or try refreshing in a few minutes.",
        "related_symbols": [],
        "published_at": datetime.utcnow().isoformat(),
        "read_time": 1,
    }
]

_CACHE: Dict[str, Any] = {
    "articles": [],
    "expires_at": datetime.min,
}
_CACHE_TTL = timedelta(minutes=15)


def _clean_html(raw: str) -> str:
    if not raw:
        return ""
    text = re.sub(r"<[^>]+>", " ", raw)
    text = html.unescape(text)
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > 320:
        text = text[:317].rsplit(" ", 1)[0] + "..."
    return text


def _detect_symbols(text: str) -> List[str]:
    lowered = text.lower()
    matched = []
    for symbol, keywords in SYMBOL_KEYWORDS.items():
        if any(re.search(rf"\b{re.escape(kw)}\b", lowered) for kw in keywords):
            matched.append(symbol)
    return matched


def _detect_category(text: str) -> str:
    lowered = text.lower()
    if any(k in lowered for k in ["profit", "revenue", "dividend", "q1", "q2", "q3", "q4", "h1", "fy", "earnings", "ebitda"]):
        return "earnings"
    if any(k in lowered for k in ["cbn", "mpc", "mpr", "sec", "regulation", "policy", "federal government", "fg ", "tax", "tariff"]):
        return "policy"
    if any(k in lowered for k in ["inflation", "gdp", "naira", "fx", "nafem", "imf", "world bank", "economy", "cpi"]):
        return "economy"
    if any(k in lowered for k in ["ngx", "all-share", "asi", "equities", "stock market", "bullish", "bearish", "index"]):
        return "market"
    return "company"


def _score_sentiment(text: str) -> tuple[str, float]:
    words = re.findall(r"[a-z]+", text.lower())
    pos = sum(1 for w in words if w in POSITIVE_WORDS)
    neg = sum(1 for w in words if w in NEGATIVE_WORDS)

    if pos == 0 and neg == 0:
        return "neutral", 0.50

    raw_score = 0.50 + (pos - neg) * 0.12
    score = round(max(0.10, min(0.95, raw_score)), 2)

    if score >= 0.60:
        return "positive", score
    if score <= 0.40:
        return "negative", score
    return "neutral", score


def _parse_date(pub_date: str) -> datetime:
    if not pub_date:
        return datetime.utcnow()
    try:
        dt = parsedate_to_datetime(pub_date)
        return dt.replace(tzinfo=None)
    except Exception:
        return datetime.utcnow()


def _parse_feed_xml(xml_text: str, source: str) -> List[Dict[str, Any]]:
    items: List[Dict[str, Any]] = []
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return items

    for item in root.findall(".//item")[:20]:
        title = _clean_html(item.findtext("title") or "")
        link = (item.findtext("link") or "").strip()
        desc = _clean_html(item.findtext("description") or "")
        pub_raw = (item.findtext("pubDate") or "").strip()

        if not title:
            continue

        combined_text = f"{title}. {desc}"
        published_dt = _parse_date(pub_raw)
        sentiment, sentiment_score = _score_sentiment(combined_text)
        word_count = max(1, len(combined_text.split()))
        read_time = max(1, min(8, round(word_count / 45)))

        article_id = hashlib.md5(f"{source}:{title}".encode("utf-8")).hexdigest()[:12]

        items.append({
            "id": article_id,
            "title": title,
            "source": source,
            "url": link,
            "category": _detect_category(combined_text),
            "sentiment": sentiment,
            "sentiment_score": sentiment_score,
            "summary": desc or title,
            "related_symbols": _detect_symbols(combined_text),
            "published_at": published_dt.isoformat(),
            "_sort_dt": published_dt,
            "read_time": read_time,
        })

    return items


async def _fetch_single_feed(client: httpx.AsyncClient, feed: Dict[str, str]) -> List[Dict[str, Any]]:
    try:
        resp = await client.get(feed["url"])
        resp.raise_for_status()
        return _parse_feed_xml(resp.text, feed["source"])
    except Exception as e:
        print(f"Failed fetching news feed {feed['url']}: {e}")
        return []


async def get_live_news(force_refresh: bool = False) -> List[Dict[str, Any]]:
    now = datetime.utcnow()
    if not force_refresh and _CACHE["articles"] and now < _CACHE["expires_at"]:
        return _CACHE["articles"]

    headers = {
        "User-Agent": "Mozilla/5.0 (compatible; ClearFlowAnalytics/1.0)"
    }
    async with httpx.AsyncClient(timeout=10.0, follow_redirects=True, headers=headers) as client:
        results = await asyncio.gather(*[_fetch_single_feed(client, f) for f in RSS_FEEDS])

    seen_titles = set()
    merged: List[Dict[str, Any]] = []
    for batch in results:
        for article in batch:
            norm_title = article["title"].lower()
            if norm_title in seen_titles:
                continue
            seen_titles.add(norm_title)
            merged.append(article)

    merged.sort(key=lambda a: a["_sort_dt"], reverse=True)
    for article in merged:
        article.pop("_sort_dt", None)

    if merged:
        _CACHE["articles"] = merged
        _CACHE["expires_at"] = now + _CACHE_TTL
        return merged

    if _CACHE["articles"]:
        return _CACHE["articles"]

    return list(_FALLBACK_ARTICLES)