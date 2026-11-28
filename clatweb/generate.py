"""Daily run: PIB + Wikipedia -> Gemini -> data/days/<date>.json (the website is built from these)."""
import json
import re
from datetime import date, timedelta

from . import config, llm, prompts, sources

LETTERS = "ABCD"


def _recent_source_titles(today: str, days: int = 4) -> set[str]:
    """Source lines already used in the last few days, so the same event is not repeated."""
    used = set()
    for i in range(1, days + 1):
        path = config.DAYS_DIR / f"{(date.fromisoformat(today) - timedelta(days=i)).isoformat()}.json"
        if path.exists():
            used.update(json.loads(path.read_text(encoding="utf-8")).get("source_titles", []))
    return used


def _collect(today: str) -> list[dict]:
    items = []
    if today == config.today_iso():
        try:
            items += sources.pib_releases()
        except Exception as exc:
            print(f"[generate] PIB failed: {exc}", flush=True)
    else:
        print("[generate] PIB lists only the current day; using Wikipedia only for a past date", flush=True)
    used = _recent_source_titles(today)
    yesterday = (date.fromisoformat(today) - timedelta(days=1)).isoformat()
    for iso in (yesterday, today):  # yesterday's page is complete; today's fills during the day
        try:
            items += [e for e in sources.wiki_events(iso) if e["title"] not in used]
        except Exception as exc:
            print(f"[generate] Wikipedia {iso} failed: {exc}", flush=True)
    unique, seen = [], set()
    for it in items:
        if it["title"] not in seen:
            seen.add(it["title"])
            unique.append(it)
    return unique


def _select(items: list[dict], today: str) -> list[dict]:
    lines = []
    for i, it in enumerate(items):
        if it["source"] == "PIB":
            lines.append(f"{i}. [PIB · {it['ministry']}] {it['title']}")
        else:
            ctx = f" ({it['context']})" if it.get("context") else ""
            lines.append(f"{i}. [Wikipedia · {it['heading']}{ctx}] {it['title']}")
    picked = llm.generate_json(prompts.SELECTOR_SYSTEM, f"Date: {today}\n\n" + "\n".join(lines),
                               prompts.SELECTOR_SCHEMA)
    chosen = []
    for sel in picked.get("selected", []):
        idx = sel.get("index")
        if isinstance(idx, int) and 0 <= idx < len(items) and items[idx] not in chosen:
            chosen.append({**items[idx], "category": sel.get("category")})
    print(f"[generate] selected {len(chosen)} of {len(items)} items", flush=True)
    return chosen


def _source_text(item: dict) -> str:
    if item["source"] == "PIB":
        try:
            body = sources.pib_text(item["prid"])
        except Exception as exc:
            print(f"[generate] PIB release {item['prid']} failed: {exc}", flush=True)
            body = ""
        return body or item["title"]
    ctx = f"{item['context']}: " if item.get("context") else ""
    return f"{item['heading']} - {ctx}{item['title']}"


_PREFIX = re.compile(r"^\s*\(?[A-Da-d][).:]\s+")


def clean_option(text: str) -> str:
    """Drop a leading 'A) ', '(b) ' or 'C. ' that the model sometimes adds despite the prompt."""
    return _PREFIX.sub("", str(text or "")).strip()


def _four(options) -> list[str]:
    return ([clean_option(o) for o in (options or [])] + ["", "", "", ""])[:4]


def _mcq(q: dict, qid: str) -> dict:
    answer = q.get("answer") or q.get("correct") or "A"
    return {"id": qid, "question": q.get("question", ""), "options": _four(q.get("options")),
            "answer": answer if answer in LETTERS else "A", "explanation": q.get("explanation", ""),
            **({"section": q["section"]} if q.get("section") else {}),
            **({"difficulty": q["difficulty"]} if q.get("difficulty") else {})}


def _lines(text) -> list[str]:
    if isinstance(text, list):
        return [str(x).strip(" -•") for x in text if str(x).strip(" -•")]
    return [x.strip(" -•") for x in (text or "").split("\n") if x.strip(" -•")]


def _source_ref(item: dict) -> dict:
    if item.get("source") == "PIB":
        return {"name": f"PIB · {item.get('ministry', '')}".strip(" ·"), "url": item["url"]}
    if item.get("source") == "Wikipedia":
        return {"name": "Wikipedia Current events", "url": item["url"]}
    return {}


def assemble(today: str, chosen: list[dict], part_a: dict, part_b: dict, press: list[dict]) -> dict:
    def item(idx):
        return chosen[idx] if isinstance(idx, int) and 0 <= idx < len(chosen) else {}

    stories = []
    for n, ca in enumerate(part_a.get("current_affairs", []), 1):
        src = item(ca.get("index"))
        stories.append({
            "id": f"{today}-s{n}", "headline": ca.get("headline", ""), "category": ca.get("category", ""),
            "region": ca.get("region", "India"), "notes": _lines(ca.get("notes")),
            "why_it_matters": ca.get("why_it_matters", ""), "static_link": ca.get("static_link", ""),
            "verify": bool(ca.get("verify")), "source": _source_ref(src),
        })
    legal = []
    for n, lg in enumerate(part_a.get("legal", []), 1):
        legal.append({**_mcq(lg, f"{today}-l{n}"), "title": lg.get("title", ""), "area": lg.get("area", ""),
                      "principle": lg.get("principle", ""), "facts": lg.get("facts", ""),
                      "context": lg.get("real_world_context", ""), "source": _source_ref(item(lg.get("index")))})
    rd = part_b.get("reading") or {}
    reading = {
        "title": rd.get("title", ""), "passage": [p.strip() for p in (rd.get("passage") or "").split("\n") if p.strip()],
        "central_argument": rd.get("central_argument", ""), "arguments_for": _lines(rd.get("arguments_for")),
        "counterpoints": _lines(rd.get("counterpoints")), "tone": rd.get("tone", ""),
        "key_terms": _lines(rd.get("key_terms")),
        "questions": [_mcq(q, f"{today}-r{n}") for n, q in enumerate(rd.get("questions", []), 1)],
    } if rd.get("passage") else None
    return {
        "version": 1,
        "date": today,
        "summary": part_a.get("daily_summary", ""),
        "motivation": part_a.get("motivation", ""),
        "stories": stories,
        "gk": [{"fact": g.get("fact", ""), "type": g.get("type", ""), "topic": g.get("topic", ""),
                "verify": bool(g.get("verify"))} for g in part_a.get("gk_facts", [])],
        "legal": legal,
        "reading": reading,
        "vocab": [{"word": v.get("word", "").strip(), "meaning": v.get("meaning", ""),
                   "pos": v.get("part_of_speech", ""), "sentence": v.get("sentence", ""),
                   "synonyms": v.get("synonyms", ""), "antonyms": v.get("antonyms", "")}
                  for v in part_b.get("vocab", []) if v.get("word")],
        "practice": [_mcq(q, f"{today}-q{n}") for n, q in enumerate(part_b.get("quiz", []), 1)],
        "press": press,
        "source_titles": [c["title"] for c in chosen],
    }


def run(day: str | None = None, force: bool = False, reuse: bool = False) -> dict | None:
    today = day or config.today_iso()
    out = config.DAYS_DIR / f"{today}.json"
    if out.exists() and not force:
        print(f"[generate] {out.name} already exists (use --force to redo)", flush=True)
        return None
    cache = config.CACHE_DIR / f"{today}.json"
    if reuse and cache.exists():
        chosen, part_a, part_b, press = json.loads(cache.read_text(encoding="utf-8"))
        print(f"[generate] reusing AI output from {cache}", flush=True)
    else:
        items = _collect(today)
        if len(items) < 5:
            raise RuntimeError(f"only {len(items)} source items found for {today}")
        chosen = _select(items, today)
        numbered = [{"index": i, "source": c["source"], "category": c.get("category"),
                     "ministry": c.get("ministry", ""), "text": _source_text(c)} for i, c in enumerate(chosen)]
        user = f"Date: {today}\n\nItems:\n" + json.dumps(numbered, ensure_ascii=False, indent=1)
        part_a = llm.generate_json(prompts.GEN_A_SYSTEM, user, prompts.GEN_A_SCHEMA)
        part_b = llm.generate_json(prompts.GEN_B_SYSTEM, user, prompts.GEN_B_SCHEMA)
        press = sources.press_headlines()
        config.CACHE_DIR.mkdir(exist_ok=True)
        cache.write_text(json.dumps([chosen, part_a, part_b, press], ensure_ascii=False), encoding="utf-8")
    data = assemble(today, chosen, part_a, part_b, press)
    config.DAYS_DIR.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"[generate] wrote {out} ({len(data['stories'])} stories, {len(data['practice'])} questions)", flush=True)
    return data
