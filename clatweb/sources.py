"""Where the daily material comes from.

Notes are written only from sources whose content may be reused with credit:
  * PIB (Press Information Bureau) English press releases - Government of India
  * Wikipedia "Current events" portal - CC BY-SA 4.0
Newspaper feeds (The Hindu, Al Jazeera, Reuters) are used only to list headlines with links.
"""
import calendar
import html
import re
import time
from datetime import date

import feedparser
import requests

from . import config

HEADERS = {"User-Agent": config.UA, "Accept-Language": "en-IN,en;q=0.9"}


def _get(url: str, attempts: int = 3, **kw) -> requests.Response:
    for attempt in range(attempts):
        try:
            resp = requests.get(url, headers=HEADERS, timeout=40, **kw)
            resp.raise_for_status()
            return resp
        except requests.RequestException:
            if attempt == attempts - 1:
                raise
            time.sleep(3 * (attempt + 1))


def _text(fragment: str) -> str:
    fragment = re.sub(r"<(script|style)\b.*?</\1>", "", fragment, flags=re.S | re.I)
    text = html.unescape(re.sub(r"<[^>]+>", "\n", fragment))
    text = re.sub(r"[ \t\r\xa0]+", " ", text)
    return re.sub(r"\s*\n\s*", "\n", text).strip()


# --- PIB ---
_PIB_ITEM = re.compile(
    r"<h3 class='font104'>(?P<ministry>.*?)</h3>|href='/PressReleaseDetail\.aspx\?PRID=(?P<prid>\d+)'[^>]*>(?P<title>[^<]+)<")


def pib_releases() -> list[dict]:
    """Today's English PIB releases (PIB lists only the current day), grouped by ministry."""
    page = _get(config.PIB_LIST_URL).text
    out, ministry, seen = [], "", set()
    for m in _PIB_ITEM.finditer(page):
        if m.group("ministry"):
            ministry = html.unescape(m.group("ministry")).strip()
        elif m.group("prid") not in seen:
            seen.add(m.group("prid"))
            out.append({"source": "PIB", "ministry": ministry, "prid": m.group("prid"),
                        "title": html.unescape(m.group("title")).strip(),
                        "url": config.PIB_RELEASE_URL.format(prid=m.group("prid"))})
    print(f"[sources] PIB: {len(out)} releases", flush=True)
    return out


def pib_text(prid: str, limit: int = 3500) -> str:
    page = _get(config.PIB_RELEASE_URL.format(prid=prid)).text
    marker = 'class="innner-page-main-about-us-content-right-part"'
    start = page.find(marker)
    if start < 0:
        return ""
    text = _text(page[start + len(marker) + 1:])
    for stop in ("(Release ID", "Visitor Counter", "*****"):
        cut = text.find(stop)
        if cut > 0:
            text = text[:cut]
    return text.strip()[:limit]


# --- Wikipedia "Current events" ---
def _wiki_plain(text: str) -> str:
    text = re.sub(r"<ref[^>]*?/>|<ref.*?</ref>", "", text, flags=re.S)
    text = re.sub(r"\{\{[^{}]*\}\}", "", text)
    text = re.sub(r"\[https?://\S+(?: ([^\]]*))?\]", "", text)      # external source links
    text = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]+)\]\]", r"\1", text)  # [[target|label]] -> label
    text = re.sub(r"'{2,}", "", text)
    return re.sub(r"\s+", " ", text).strip()


def wiki_page_name(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d.year}_{calendar.month_name[d.month]}_{d.day}"


def wiki_events(iso: str) -> list[dict]:
    """Events listed on Wikipedia's Current events page for that (UTC) day.
    Nested bullets are joined to their parent topic: 'Topic: event'."""
    page = wiki_page_name(iso)
    data = _get(config.WIKI_API, params={"action": "parse", "page": f"Portal:Current_events/{page}",
                                         "prop": "wikitext", "format": "json", "formatversion": 2}).json()
    wikitext = (data.get("parse") or {}).get("wikitext", "")
    url = config.WIKI_PORTAL_URL.format(page=page)
    out, heading, parents = [], "", {}
    for line in wikitext.splitlines():
        line = line.rstrip()
        if line.startswith("'''") and line.endswith("'''"):
            heading = _wiki_plain(line)
            parents = {}
            continue
        m = re.match(r"^(\*+)\s*(.*)$", line)
        if not m:
            continue
        depth, text = len(m.group(1)), _wiki_plain(m.group(2))
        if not text:
            continue
        parents[depth] = text
        for deeper in [d for d in parents if d > depth]:
            del parents[deeper]
        # an event is a full sentence; short lines are topic labels
        if len(text) > 60 and text.endswith((".", ")")):
            context = " / ".join(parents[d] for d in sorted(parents) if d < depth)
            out.append({"source": "Wikipedia", "heading": heading, "context": context, "title": text, "url": url})
    print(f"[sources] Wikipedia {page}: {len(out)} events", flush=True)
    return out


# --- newspaper headlines (links only) ---
def press_headlines() -> list[dict]:
    out, seen = [], set()
    for source, url in config.PRESS_FEEDS:
        try:
            entries = feedparser.parse(_get(url).content).entries
        except Exception as exc:  # a broken feed must not stop the run
            print(f"[sources] {source}: {exc}", flush=True)
            continue
        cutoff = time.time() - 30 * 3600
        for e in entries:
            link, title = e.get("link"), _text(e.get("title", "")).replace("\n", " ")
            stamp = e.get("published_parsed") or e.get("updated_parsed")
            if not link or not title or link in seen or (stamp and calendar.timegm(stamp) < cutoff):
                continue
            if "/video/" in link:
                continue
            title = re.sub(rf"\s+-\s+{re.escape(source)}$", "", title)
            seen.add(link)
            out.append({"source": source, "title": title, "url": link})
    # keep the first N per source, in feed order
    kept, count = [], {}
    for item in out:
        n = count.get(item["source"], 0)
        if n < config.PRESS_PER_SOURCE.get(item["source"], 6):
            kept.append(item)
            count[item["source"]] = n + 1
    print(f"[sources] press headlines: {count}", flush=True)
    return kept
