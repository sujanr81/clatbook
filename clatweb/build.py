"""Builds the static website (dist/) from data/days/*.json and data/handouts/*.json."""
import calendar
import json
import re
import shutil
from collections import OrderedDict
from datetime import datetime, timezone
from email.utils import format_datetime
from xml.sax.saxutils import escape

import markdown
from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup

from . import config
from .generate import clean_option


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", (text or "").lower().replace("&", "and")).strip("-")


def _load(folder) -> list[dict]:
    out = []
    for path in sorted(folder.glob("*.json"), reverse=True):
        try:
            out.append(json.loads(path.read_text(encoding="utf-8")))
        except json.JSONDecodeError as exc:
            print(f"[build] skipped {path.name}: {exc}", flush=True)
    return out


def _env() -> Environment:
    env = Environment(loader=FileSystemLoader(config.PKG_DIR / "templates"),
                      autoescape=select_autoescape(["html", "xml"]), trim_blocks=True, lstrip_blocks=True)
    env.filters["nice_date"] = config.nice_date
    env.filters["short_date"] = lambda iso: config.nice_date(iso, short=True)
    env.filters["slug"] = slug
    env.filters["md"] = lambda text: Markup(markdown.markdown(text or "", extensions=["sane_lists"]))
    env.filters["emoji"] = lambda cat: config.CATEGORY_EMOJI.get(cat or "", "📰")
    env.filters["opt"] = clean_option
    env.filters["story_page"] = story_page
    return env


class Site:
    def __init__(self):
        self.env = _env()
        self.pages: list[str] = []  # site-relative paths, for the sitemap
        base = config.BASE_PATH
        self.globals = {
            "site": {"name": config.SITE_NAME, "slogan": config.SITE_SLOGAN, "tagline": config.SITE_TAGLINE, "url": config.SITE_URL,
                     "base": base, "contact": config.CONTACT_EMAIL},
            "exam": {"name": config.EXAM_NAME, "date": config.EXAM_DATE},
            "categories": config.CATEGORIES,
            "letters": "ABCD",
            "review_gaps": json.dumps(config.REVIEW_GAPS),
            "year": datetime.now().year,
            "days_left": config.days_to_exam(),
        }

    def url(self, path: str) -> str:
        return f"{config.BASE_PATH}/{path}" if path else f"{config.BASE_PATH}/"

    def page(self, path: str, template: str, sitemap: bool = True, **ctx) -> None:
        """path '' -> dist/index.html; 'day/2026-11-28/' -> dist/day/2026-11-28/index.html."""
        html = self.env.get_template(template).render(
            **self.globals, path=path, canonical=(config.SITE_URL + "/" + path) if config.SITE_URL else "", **ctx)
        target = config.DIST_DIR / path / "index.html" if not path.endswith(".html") else config.DIST_DIR / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(html, encoding="utf-8")
        if sitemap:
            self.pages.append(path)

    def write(self, path: str, text: str) -> None:
        target = config.DIST_DIR / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")


# (key, icon, title, tone) in reading order; a section page is made only when the day has content for it
SECTIONS = [
    ("india", "🏛️", "India", "saffron"),
    ("world", "🌏", "World", "teal"),
    ("gk", "🧠", "GK facts", "violet"),
    ("legal", "⚖️", "Legal reasoning", "gold"),
    ("reading", "📖", "Reading practice", "rose"),
    ("words", "🔤", "Words of the day", "emerald"),
    ("practice", "✍️", "Today's 10", "indigo"),
    ("press", "🗞️", "In the press", "slate"),
]


def story_page(story: dict) -> str:
    return "india" if story.get("region") == "India" else "world"


def day_sections(d: dict) -> list[dict]:
    india = [s for s in d.get("stories", []) if story_page(s) == "india"]
    world = [s for s in d.get("stories", []) if story_page(s) == "world"]
    rd = d.get("reading") or {}
    words = len(" ".join(rd.get("passage", [])).split())
    info = {
        "india": (len(india), f"{len(india)} stories that matter for the exam"),
        "world": (len(world), f"{len(world)} international developments"),
        "gk": (len(d.get("gk", [])), f"{len(d.get('gk', []))} quick facts to say aloud"),
        "legal": (len(d.get("legal", [])), f"{len(d.get('legal', []))} principle-based puzzles"),
        "reading": (1 if rd else 0, f"A {words}-word passage + {len(rd.get('questions', []))} questions"),
        "words": (len(d.get("vocab", [])), f"{len(d.get('vocab', []))} new words to learn"),
        "practice": (len(d.get("practice", [])), f"{len(d.get('practice', []))} mixed questions to test yourself"),
        "press": (len(d.get("press", [])), "Headlines for further reading"),
    }
    return [{"key": k, "icon": i, "title": t, "tone": tone, "count": info[k][0], "desc": info[k][1]}
            for k, i, t, tone in SECTIONS if info[k][0]]


def _vocab_index(days: list[dict]) -> list[dict]:
    words: "OrderedDict[str, dict]" = OrderedDict()
    for d in reversed(days):  # oldest first, so a word keeps the date it first appeared
        for v in d.get("vocab", []):
            key = v["word"].strip().lower()
            if key and key not in words:
                words[key] = {**v, "date": d["date"], "key": key}
    return sorted(words.values(), key=lambda v: v["key"])


def _search_index(days: list[dict], handouts: list[dict], words: list[dict], site: Site) -> list[dict]:
    out = []
    for d in days:
        day_url = site.url(f"day/{d['date']}/")
        for s in d.get("stories", []):
            out.append({"t": s["headline"], "x": " ".join(s.get("notes", []))[:300],
                        "u": f"{day_url}{story_page(s)}/#{s['id']}", "d": d["date"], "k": s.get("category", "")})
        for lg in d.get("legal", []):
            out.append({"t": lg["title"], "x": lg.get("principle", "")[:300], "u": f"{day_url}legal/#set-{lg['id']}",
                        "d": d["date"], "k": "Legal reasoning"})
        for g in d.get("gk", []):
            out.append({"t": g["fact"], "x": "", "u": f"{day_url}gk/", "d": d["date"], "k": "GK"})
    for h in handouts:
        out.append({"t": h["title"], "x": "", "u": site.url(f"handouts/{h['id']}/"), "d": h["end"], "k": "Handout"})
    for v in words:
        out.append({"t": v["word"], "x": v["meaning"], "u": site.url(f"vocabulary/#w-{slug(v['word'])}"),
                    "d": v["date"], "k": "Vocabulary"})
    return out


def _rss(days: list[dict]) -> str:
    base = config.SITE_URL or ""
    items = []
    for d in days[:30]:
        link = f"{base}/day/{d['date']}/"
        stamp = format_datetime(datetime.fromisoformat(d["date"]).replace(hour=18, tzinfo=timezone.utc))
        items.append(f"<item><title>{escape(config.SITE_NAME + ' – ' + config.nice_date(d['date']))}</title>"
                     f"<link>{escape(link)}</link><guid>{escape(link)}</guid><pubDate>{stamp}</pubDate>"
                     f"<description>{escape(d.get('summary', ''))}</description></item>")
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel>'
            f"<title>{escape(config.SITE_NAME)}</title><link>{escape(base + '/')}</link>"
            f"<description>{escape(config.SITE_TAGLINE)}</description><language>en-in</language>"
            + "".join(items) + "</channel></rss>\n")


def run() -> None:
    days = _load(config.DAYS_DIR)
    handouts = sorted(_load(config.HANDOUTS_DIR), key=lambda h: h["end"], reverse=True)
    if config.DIST_DIR.exists():
        shutil.rmtree(config.DIST_DIR)
    config.DIST_DIR.mkdir(parents=True)
    shutil.copytree(config.PKG_DIR / "static", config.DIST_DIR / "static")
    site = Site()
    site.globals["first_date"] = days[-1]["date"] if days else ""
    site.globals["last_date"] = days[0]["date"] if days else ""
    words = _vocab_index(days)

    # home + day pages
    site.page("", "home.html", day=days[0] if days else None, sections=day_sections(days[0]) if days else [],
              recent=days[1:8], handout=handouts[0] if handouts else None,
              older=days[1]["date"] if len(days) > 1 else None, newer=None)
    for i, d in enumerate(days):
        newer = days[i - 1]["date"] if i > 0 else None
        older = days[i + 1]["date"] if i + 1 < len(days) else None
        sections = day_sections(d)
        site.page(f"day/{d['date']}/", "day.html", day=d, sections=sections, newer=newer, older=older)
        for n, sec in enumerate(sections):
            site.page(f"day/{d['date']}/{sec['key']}/", "day_section.html", day=d, sections=sections, sec=sec,
                      prev_sec=sections[n - 1] if n > 0 else None,
                      next_sec=sections[n + 1] if n + 1 < len(sections) else None)

    # archive, grouped by month
    months: "OrderedDict[str, list]" = OrderedDict()
    for d in days:
        months.setdefault(datetime.fromisoformat(d["date"]).strftime("%B %Y"), []).append(d)
    have = {d["date"]: d for d in days}
    cals = {}
    for name, mdays in months.items():
        first = datetime.fromisoformat(mdays[0]["date"]).date()
        weeks = calendar.Calendar(firstweekday=0).monthdatescalendar(first.year, first.month)
        cals[name] = [[{"n": dt.day, "iso": dt.isoformat(), "in": dt.month == first.month,
                        "day": have.get(dt.isoformat())} for dt in week] for week in weeks]
    site.page("archive/", "archive.html", months=months, cals=cals)

    # topics
    by_cat: dict[str, list] = {c: [] for c in config.CATEGORIES}
    for d in days:
        for s in d.get("stories", []):
            by_cat.setdefault(s.get("category") or "Other", []).append({**s, "date": d["date"]})
    site.page("topics/", "topics.html", by_cat=by_cat)
    for cat, stories in by_cat.items():
        site.page(f"topics/{slug(cat)}/", "topic.html", category=cat, stories=stories)

    # handouts
    site.page("handouts/", "handouts.html", handouts=handouts)
    for h in handouts:
        site.page(f"handouts/{h['id']}/", "handout.html", handout=h)

    # vocabulary, progress, search, static pages
    site.page("vocabulary/", "vocabulary.html", words=words)
    site.page("progress/", "progress.html")
    site.page("search/", "search.html")
    for name in ("about", "privacy", "terms"):
        site.page(f"{name}/", f"{name}.html")
    site.page("404.html", "404.html", sitemap=False)

    # data files used by the browser
    site.write("vocab.json", json.dumps([{"w": v["word"], "k": v["key"], "m": v["meaning"], "d": v["date"],
                                          "u": site.url(f"vocabulary/#w-{slug(v['word'])}")} for v in words],
                                        ensure_ascii=False))
    site.write("days.json", json.dumps([d["date"] for d in days]))
    site.write("search.json", json.dumps(_search_index(days, handouts, words, site), ensure_ascii=False))

    # SEO and feeds
    base = config.SITE_URL or ""
    site.write("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n'
               '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
               + "".join(f"<url><loc>{escape(base + '/' + p)}</loc></url>" for p in site.pages) + "</urlset>\n")
    site.write("robots.txt", "User-agent: *\nAllow: /\n" + (f"Sitemap: {base}/sitemap.xml\n" if base else ""))
    site.write("feed.xml", _rss(days))
    site.write(".nojekyll", "")
    print(f"[build] {len(site.pages)} pages, {len(days)} days, {len(handouts)} handouts, {len(words)} words "
          f"-> {config.DIST_DIR}", flush=True)
