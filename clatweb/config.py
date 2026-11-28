"""Settings for the public website. Secrets come from environment variables (GitHub Actions
secrets) or from a local .env file next to main.py."""
import os
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlparse

try:  # trust the OS certificate store (needed on PCs whose antivirus/proxy inspects HTTPS)
    import truststore
    truststore.inject_into_ssl()
except ImportError:
    pass

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
DAYS_DIR = DATA_DIR / "days"
HANDOUTS_DIR = DATA_DIR / "handouts"
CACHE_DIR = ROOT / "cache"
DIST_DIR = ROOT / "dist"
PKG_DIR = Path(__file__).resolve().parent


def _load_dotenv(path: Path) -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_dotenv(ROOT / ".env")


def get(name: str, required: bool = True, default: str | None = None) -> str | None:
    value = os.environ.get(name, default)
    if required and not value:
        raise SystemExit(f"Missing setting {name}. Add it to .env (local) or GitHub repository secrets.")
    return value


# --- site identity (change freely; nothing else depends on the wording) ---
SITE_NAME = os.environ.get("SITE_NAME") or "ClatBook"
SITE_SLOGAN = os.environ.get("SITE_SLOGAN") or "Your free daily notebook for CLAT"
SITE_TAGLINE = "Free daily current affairs, GK, legal reasoning and English practice for CLAT UG"
# Full public address, e.g. https://<user>.github.io/<repo> . Empty = local preview at the site root.
SITE_URL = (os.environ.get("SITE_URL") or "").rstrip("/")
BASE_PATH = urlparse(SITE_URL).path.rstrip("/") if SITE_URL else ""
CONTACT_EMAIL = os.environ.get("CONTACT_EMAIL", "")

# --- exam countdown (hidden once the date has passed) ---
EXAM_NAME = os.environ.get("EXAM_NAME") or "CLAT 2027"
EXAM_DATE = os.environ.get("EXAM_DATE") or "2026-12-06"

# --- Gemini (same free key as the Notion agent works) ---
GEMINI_MODELS = list(dict.fromkeys(m for m in [
    os.environ.get("GEMINI_MODEL"),
    "gemini-flash-latest",
    "gemini-2.5-flash",
    "gemini-flash-lite-latest",
] if m))

IST = timezone(timedelta(hours=5, minutes=30))


def now_ist() -> datetime:
    return datetime.now(IST)


def today_iso() -> str:
    return now_ist().date().isoformat()


def nice_date(iso: str | None, short: bool = False) -> str:
    """'Saturday, 28 November 2026' (or 'Sat, 28 Nov 2026')."""
    if not iso:
        return ""
    d = datetime.fromisoformat(iso[:10])
    return d.strftime("%a, %d %b %Y" if short else "%A, %d %B %Y").replace(" 0", " ")


def days_to_exam(today: str | None = None) -> int:
    return (date.fromisoformat(EXAM_DATE) - date.fromisoformat((today or today_iso())[:10])).days


# --- sources ---
UA = "Mozilla/5.0 (compatible; ClatBook/1.0; free educational study notes)"

# Notes are written only from these (reuse allowed with credit):
PIB_LIST_URL = "https://pib.gov.in/Allrel.aspx?reg=3&lang=1"          # today's English releases
PIB_RELEASE_URL = "https://pib.gov.in/PressReleasePage.aspx?PRID={prid}"
WIKI_API = "https://en.wikipedia.org/w/api.php"
WIKI_PORTAL_URL = "https://en.wikipedia.org/wiki/Portal:Current_events/{page}"

# Shown only as headline links ("In the press"), never sent to the AI.
_GNEWS = "https://news.google.com/rss/search?hl=en-IN&gl=IN&ceid=IN:en&q="
PRESS_FEEDS = [
    ("The Hindu", "https://www.thehindu.com/opinion/editorial/feeder/default.rss"),
    ("The Hindu", "https://www.thehindu.com/news/national/feeder/default.rss"),
    ("The Hindu", "https://www.thehindu.com/news/international/feeder/default.rss"),
    ("Al Jazeera", "https://www.aljazeera.com/xml/rss/all.xml"),
    ("Reuters", _GNEWS + "site:reuters.com+(world+OR+india)+when:1d"),
]
PRESS_PER_SOURCE = {"The Hindu": 8, "Al Jazeera": 6, "Reuters": 6}

# --- study content ---
CATEGORIES = [
    "Polity", "Judiciary", "Economy", "International", "Environment", "Sci-Tech",
    "Awards & Honours", "Reports & Indices", "Appointments", "Sports", "Government Schemes", "Defence",
]
CATEGORY_EMOJI = {
    "Polity": "🏛️", "Judiciary": "⚖️", "Economy": "💹", "International": "🌍", "Environment": "🌱",
    "Sci-Tech": "🔬", "Awards & Honours": "🏆", "Reports & Indices": "📊", "Appointments": "👤",
    "Sports": "🏅", "Government Schemes": "🏢", "Defence": "🛡️",
}
REGIONS = ["India", "International"]
REVIEW_GAPS = [1, 3, 7, 15, 30]  # days between vocabulary reviews (used by the site's JavaScript)
