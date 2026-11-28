"""Weekly / monthly revision handouts written from the site's own daily notes (data/days)."""
import calendar
import json
from datetime import date, timedelta

from . import config, llm, prompts
from .generate import _mcq

MAX_INPUT_CHARS = 300_000


def period(kind: str, end: date) -> tuple[date, date]:
    if kind == "weekly":
        return end - timedelta(days=6), end
    # monthly: run in the first days of a month -> the previous calendar month
    if end.day <= 3:
        last = end.replace(day=1) - timedelta(days=1)
        return last.replace(day=1), last
    return end.replace(day=1), end


def _days(start: date, end: date) -> list[dict]:
    out = []
    for path in sorted(config.DAYS_DIR.glob("*.json")):
        if start.isoformat() <= path.stem <= end.isoformat():
            out.append(json.loads(path.read_text(encoding="utf-8")))
    return out


def _notes(days: list[dict]) -> str:
    lines = []
    for d in days:
        lines.append(f"=== {d['date']} ===")
        for s in d.get("stories", []):
            lines.append(f"- ({s['category']}, {s['region']}) {s['headline']}: " + " | ".join(s["notes"])
                         + f" | Static: {s['static_link']}")
        lines += [f"- GK: {g['fact']}" for g in d.get("gk", [])]
        lines += [f"- Legal: {lg['title']} - {lg['principle']} ({lg['context']})" for lg in d.get("legal", [])]
        lines += [f"- Word: {v['word']} - {v['meaning']}" for v in d.get("vocab", [])]
    return "\n".join(lines)


def run(kind: str, end_iso: str | None = None, force: bool = False) -> dict | None:
    end = date.fromisoformat(end_iso) if end_iso else config.now_ist().date()
    start, end = period(kind, end)
    if kind == "weekly":
        hid = f"weekly-{end.isoformat()}"
        title = (f"Weekly revision · {config.nice_date(start.isoformat(), short=True)} – "
                 f"{config.nice_date(end.isoformat(), short=True)}")
    else:
        hid = f"monthly-{start.strftime('%Y-%m')}"
        title = f"Monthly revision · {calendar.month_name[start.month]} {start.year}"
    out = config.HANDOUTS_DIR / f"{hid}.json"
    if out.exists() and not force:
        print(f"[handout] {out.name} already exists; skipped", flush=True)
        return None
    days = _days(start, end)
    if not days:
        print(f"[handout] no daily notes between {start} and {end}; skipped", flush=True)
        return None
    label = "WEEKLY" if kind == "weekly" else "MONTHLY"
    user = f"Handout type: {label}\nPeriod: {start} to {end}\n\nNOTES\n{_notes(days)}"[:MAX_INPUT_CHARS]
    print(f"[handout] {kind} {start}..{end} from {len(days)} days", flush=True)
    text = llm.generate_text(prompts.HANDOUT_SYSTEM, user).strip()
    test = llm.generate_json(prompts.HANDOUT_TEST_SYSTEM, f"Handout type: {label}\n\n{text}",
                             prompts.HANDOUT_TEST_SCHEMA).get("questions", [])
    data = {"version": 1, "id": hid, "kind": kind, "title": title, "start": start.isoformat(),
            "end": end.isoformat(), "markdown": text,
            "test": [_mcq(q, f"{hid}-t{n}") for n, q in enumerate(test, 1)]}
    config.HANDOUTS_DIR.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"[handout] wrote {out} ({len(data['test'])} test questions)", flush=True)
    return data
