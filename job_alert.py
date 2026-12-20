#!/usr/bin/env python3
"""
Job Alert: see the jobs a company posted today that fit you, with the apply
link and LinkedIn searches for people there who could refer you.

Run it with no arguments. The first time, it asks a few questions (about a
minute). After that it shows today's jobs and opens them in your browser.

    Mac / Linux:  python3 job_alert.py
    Windows:      python job_alert.py

Other commands
    search <company> [<company> ...]   one-off search, e.g.  search Akamai --exp fresher
    today [--days N]                   jobs posted in the last N days at your companies
    add <company> [...]                start watching more companies
    add <company> --url <job link>     watch a company that isn't built in
    find <company>                     look a company up (changes nothing)
    remove <company> [...]             stop watching a company
    companies                          list the companies you watch
    setup                              answer the setup questions again
    setup --role 1 --exp fresher --loc india --college "..." --companies "Google, Amazon" --background yes
                                       the same, in one line
    install                            check every 30 min in the background and alert you
    uninstall                          stop the background checks
    run                                check once and alert about new jobs
    watch                              keep checking in this window (instead of install)
    test-notify                        send a test alert

Company names with spaces: use quotes or commas, e.g.  search "Goldman Sachs", Stripe
Needs Python 3.8+ and nothing else.
"""

import argparse
import difflib
import html
import json
import os
import pathlib
import platform
import random
import re
import shutil
import ssl
import string
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

# Optional, for whoever hands this script out: put a link to your own copy of
# companies.json here (for example a GitHub "raw" link). Every copy of the
# script then picks up the companies you add, once a day.
DIRECTORY_URL = "https://raw.githubusercontent.com/shiva119127/job-search/main/companies.json"

HERE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.environ.get("JOB_ALERT_HOME") or os.path.join(os.path.expanduser("~"), ".job-alert")
CONFIG_PATH = os.path.join(DATA_DIR, "config.json")
STATE_PATH = os.path.join(DATA_DIR, "state.json")
RESULTS_HTML = os.path.join(DATA_DIR, "results.html")
ALERTS_HTML = os.path.join(DATA_DIR, "alerts.html")
FEEDBACK_EMAIL = "your-email@example.com"
LOG_PATH = os.path.join(DATA_DIR, "log.txt")
REMOTE_DIRECTORY = os.path.join(DATA_DIR, "companies.remote.json")

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
TIMEOUT = 30
WORKDAY_GAP = 4.0           # seconds between Workday requests; Workday blocks fast clients
WORKDAY_MAX_PAGES = 5       # 20 jobs a page, newest first
MAX_DETAIL_FETCHES = 12     # per company per check, to read "X+ years" from descriptions
ALERT_MAX_AGE_DAYS = 1      # for sites we only read the newest jobs of, alert on jobs this fresh

DEFAULT_CONFIG = {
    "profile": {},
    "companies": [],
    "check_every_minutes": 30,
    "notify": {"desktop": True, "ntfy_topic": "", "telegram_bot_token": "", "telegram_chat_id": ""},
}

# --------------------------------------------------------------------------- #
# What students pick from
# --------------------------------------------------------------------------- #
# (menu label, title keywords, short name used in LinkedIn searches)
ROLE_PRESETS = [
    ("Software engineering (SDE, developer, backend, frontend, full stack, mobile)",
     ["software engineer", "software developer", "software development engineer",
      "software dev engineer", "sde", "swe", "developer", "programmer",
      "member of technical staff", "mts", "backend engineer", "back end engineer",
      "frontend engineer", "front end engineer", "full stack", "fullstack",
      "mobile engineer", "android engineer", "ios engineer", "web engineer",
      "application engineer", "applications engineer", "platform engineer"],
     "software engineer"),
    ("Data / ML / AI (data scientist, analyst, data engineer, ML engineer)",
     ["data scientist", "data analyst", "data engineer", "machine learning", "ml engineer",
      "ai engineer", "applied scientist", "research scientist", "analytics engineer",
      "business intelligence", "bi engineer", "deep learning", "nlp", "computer vision",
      "genai", "llm", "ai ml", "ml ops", "mlops"],
     "data scientist"),
    ("DevOps / Cloud / SRE / Security",
     ["devops", "site reliability", "sre", "cloud engineer", "infrastructure engineer",
      "platform engineer", "systems engineer", "network engineer", "security engineer",
      "devsecops", "cloud architect"],
     "devops engineer"),
    ("QA / Testing",
     ["qa", "quality assurance", "quality engineer", "test engineer", "sdet",
      "automation engineer", "tester", "test automation"],
     "qa engineer"),
    ("Product / Business / Analyst",
     ["product manager", "associate product manager", "apm", "business analyst",
      "product analyst", "program manager", "technical program manager"],
     "product manager"),
    ("Hardware / VLSI / Embedded",
     ["vlsi", "asic", "design engineer", "verification engineer", "physical design", "rtl",
      "embedded", "firmware", "hardware engineer", "silicon", "analog", "dft", "fpga"],
     "hardware engineer"),
]

SENIOR = ["senior", "sr", "staff", "principal", "lead", "manager", "director", "head",
          "architect", "vp", "vice president", "chief", "distinguished", "fellow"]
ENTRY = ["intern", "internship", "new grad", "graduate", "fresher", "trainee",
         "apprentice", "entry level", "junior", "jr"]

LEVELS = {
    "intern": {"label": "Internship",
               "need": ["intern", "internship", "trainee", "apprentice", "co op"],
               "skip": [], "max_years": None},
    "fresher": {"label": "Fresher (0-1 year)",
                "skip": SENIOR + ["ii", "iii", "iv", "2", "3", "4", "sde2", "sde3", "swe2",
                                  "swe3", "intern", "internship", "experienced"],
                "max_years": 1},
    "1-3": {"label": "1-3 years",
            "skip": SENIOR + ["iii", "iv", "3", "4", "sde3", "swe3", "intern", "internship"],
            "max_years": 3},
    "3-6": {"label": "3-6 years",
            "skip": ["principal", "staff", "director", "vp", "vice president", "chief", "head",
                     "distinguished", "fellow"] + ENTRY,
            "max_years": 6},
    "6+": {"label": "6+ years", "skip": ENTRY + ["associate"], "max_years": None},
    "any": {"label": "Any experience", "skip": [], "max_years": None},
}
LEVEL_ORDER = ["intern", "fresher", "1-3", "3-6", "6+", "any"]

INDIA_PLACES = [
    "india", "ind", "bangalore", "bengaluru", "hyderabad", "pune", "mumbai", "chennai",
    "gurgaon", "gurugram", "noida", "delhi", "new delhi", "ncr", "kolkata", "ahmedabad",
    "kochi", "cochin", "trivandrum", "thiruvananthapuram", "jaipur", "chandigarh",
    "coimbatore", "indore", "mysore", "mysuru", "mangalore", "nagpur", "vadodara",
    "bhubaneswar", "lucknow", "visakhapatnam", "vizag", "goa", "karnataka", "telangana",
    "maharashtra", "tamil nadu", "haryana", "uttar pradesh", "kerala", "gujarat",
    "west bengal", "hyd", "blr",
]
PLACE_ALIASES = {
    "india": INDIA_PLACES,
    "bangalore": ["bangalore", "bengaluru", "blr"], "bengaluru": ["bangalore", "bengaluru", "blr"],
    "gurgaon": ["gurgaon", "gurugram"], "gurugram": ["gurgaon", "gurugram"],
    "mumbai": ["mumbai", "bombay"], "bombay": ["mumbai", "bombay"],
    "chennai": ["chennai", "madras"],
    "delhi": ["delhi", "new delhi", "ncr", "gurgaon", "gurugram", "noida"],
    "ncr": ["delhi", "new delhi", "ncr", "gurgaon", "gurugram", "noida"],
    "hyderabad": ["hyderabad", "hyd"],
    "kochi": ["kochi", "cochin"], "trivandrum": ["trivandrum", "thiruvananthapuram"],
    "remote": ["remote", "work from home", "wfh", "anywhere"],
}


# --------------------------------------------------------------------------- #
# Small helpers
# --------------------------------------------------------------------------- #
class FetchError(Exception):
    pass


def now_utc():
    return datetime.now(timezone.utc)


def _norm(s):
    return " " + re.sub(r"[^a-z0-9+#]+", " ", (s or "").lower()).strip() + " "


def _words(s):
    return _norm(s).split()


def has_phrase(text, phrase):
    """Whole-word, in-order match: 'sde' doesn't match 'inside'."""
    p = _norm(phrase)
    return p.strip() != "" and p in _norm(text)


def has_words(text, phrase):
    """Every word of phrase is in text, any order; 'engineer' also matches 'engineering'."""
    tw = set(_words(text))
    pw = _words(phrase)
    return bool(pw) and all(any(v in tw for v in (w, w + "s", w + "es", w + "ing")) for w in pw)


def html_to_text(s):
    s = re.sub(r"(?is)<(script|style).*?</\1>", " ", s or "")
    s = re.sub(r"(?i)<br\s*/?>|</p>|</li>|</div>|</h\d>", "\n", s)
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"[ \t\r\f\v]+", " ", html.unescape(s)).strip()


def slugify(s):
    return re.sub(r"[^a-z0-9]+", "-", (s or "").lower()).strip("-")


def parse_iso(s):
    """ISO-8601 to an aware UTC datetime. Works on Python 3.8 (no 'Z' support there)."""
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2})(?::(\d{2}))?(?:\.\d+)?)?"
                 r"\s*(Z|[+-]\d{2}:?\d{2})?", s or "")
    if not m:
        return None
    y, mo, d, hh, mi, ss, tz = m.groups()
    dt = datetime(int(y), int(mo), int(d), int(hh or 0), int(mi or 0), int(ss or 0))
    if tz and tz != "Z":
        t = tz[1:].replace(":", "")
        off = timedelta(hours=int(t[:2]), minutes=int(t[2:]))
        dt = dt.replace(tzinfo=timezone(off if tz[0] == "+" else -off))
    else:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


NUM_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
             "eight": 8, "nine": 9, "ten": 10, "twelve": 12, "fifteen": 15}
YEARS_RE = re.compile(r"(?<![\d.$])(\d{1,2})\s*(?:\+|plus)?\s*(?:(?:-|–|—|to)\s*\d{1,2}\s*\+?\s*)?"
                      r"(?:years?|yrs?)\b", re.I)


def min_years(text):
    """Smallest 'N years of experience' a description asks for, or None."""
    if not text:
        return None
    t = re.sub(r"\b(%s)\b" % "|".join(NUM_WORDS),
               lambda m: str(NUM_WORDS[m.group(1).lower()]), text, flags=re.I)
    found = []
    for m in YEARS_RE.finditer(t):
        n = int(m.group(1))
        around = t[max(0, m.start() - 40): m.end() + 80].lower()
        if n <= 20 and re.search(r"experience|\bexp\b|working|industry|professional", around):
            found.append(n)
    return min(found) if found else None


def mkjob(jid, title, location, url, posted=None, age_days=None, text=None):
    if posted is not None:
        age_h, precision = max(0.0, (now_utc() - posted).total_seconds() / 3600), "time"
    elif age_days is not None:
        age_h, precision = max(0, age_days) * 24.0, "day"
    else:
        age_h, precision = None, "time"
    return {"id": str(jid), "title": (title or "").strip(), "location": (location or "").strip(),
            "url": url or "", "age_h": age_h, "precision": precision, "text": text}


def age_label(j):
    h = j.get("age_h")
    if h is None:
        return "date not shown"
    if j.get("precision") == "day" or h >= 24:
        d = int(round(h / 24)) if j.get("precision") == "day" else int(h // 24)
        return "today" if d == 0 else "yesterday" if d == 1 else f"{d} days ago"
    if h < 1:
        return "just now" if h * 60 < 5 else f"{int(h * 60)} min ago"
    return f"{int(h)} hour{'s' if int(h) != 1 else ''} ago"


def log(msg):
    line = f"[{datetime.now():%Y-%m-%d %H:%M}] {msg}"
    if sys.stdout is not None and sys.stdout.isatty():
        print(line)
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        if os.path.exists(LOG_PATH) and os.path.getsize(LOG_PATH) > 300000:
            with open(LOG_PATH, encoding="utf-8", errors="replace") as f:
                tail = f.read()[-100000:]
            with open(LOG_PATH, "w", encoding="utf-8") as f:
                f.write(tail)
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError:
        pass


def interactive():
    return sys.stdin is not None and sys.stdin.isatty()


def ask(prompt, default=""):
    try:
        ans = input(f"{prompt}{f' [{default}]' if default else ''}: ").strip()
    except EOFError:
        ans = ""
    return ans or default


def ask_yes(prompt, default=True):
    ans = ask(f"{prompt} ({'Y/n' if default else 'y/N'})").lower()
    return default if not ans else ans.startswith("y")


# --------------------------------------------------------------------------- #
# HTTP (standard library only; falls back to the system's curl if Python's
# own certificates are missing, which happens with python.org installs on Mac)
# --------------------------------------------------------------------------- #
_state = {"curl": False, "last_workday": 0.0, "workday_blocked": False}


def _via_urllib(url, method, data, headers):
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, b""


def _via_curl(url, method, data, headers):
    cmd = ["curl", "-sS", "-L", "--max-time", str(TIMEOUT), "-X", method, "-w", "\n%{http_code}"]
    for k, v in headers.items():
        cmd += ["-H", f"{k}: {v}"]
    if data is not None:
        cmd += ["--data-binary", "@-"]
    cmd.append(url)
    p = subprocess.run(cmd, input=data, capture_output=True, timeout=TIMEOUT + 15, **_no_window())
    if p.returncode != 0:
        raise OSError(p.stderr.decode("utf-8", "replace").strip() or f"curl exit {p.returncode}")
    body, _, code = p.stdout.rpartition(b"\n")
    return int(code or 0), body


def _is_cert_error(e):
    reason = getattr(e, "reason", e)
    return isinstance(reason, ssl.SSLCertVerificationError) or "CERTIFICATE_VERIFY_FAILED" in str(e)


def http(url, method="GET", body=None, want="json", workday=False):
    host = urllib.parse.urlparse(url).netloc
    if workday and _state["workday_blocked"]:
        raise FetchError("Workday asked us to slow down; trying again at the next check")
    data = json.dumps(body).encode() if body is not None else None
    headers = {"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9",
               "Accept": "application/json" if want == "json" else "text/html,*/*"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    err = None
    for attempt in range(3):
        if workday:
            wait = _state["last_workday"] + WORKDAY_GAP - time.time()
            if wait > 0:
                time.sleep(wait)
            _state["last_workday"] = time.time()
        try:
            fn = _via_curl if _state["curl"] else _via_urllib
            code, raw = fn(url, method, data, headers)
        except Exception as e:
            if not _state["curl"] and _is_cert_error(e) and shutil.which("curl"):
                _state["curl"] = True
                continue
            if _is_cert_error(e):
                raise FetchError("Python can't check secure connections on this computer. On a Mac, "
                                 "open Applications > Python 3.x and double-click "
                                 "'Install Certificates.command', then try again.")
            err = e
            time.sleep(2 * (attempt + 1))
            continue
        if code == 200:
            text = raw.decode("utf-8", "replace")
            if want != "json":
                return text
            try:
                return json.loads(text)
            except ValueError:
                raise FetchError(f"{host} sent back a page instead of job data (it may be blocking scripts)")
        if code == 429:
            if workday:
                _state["workday_blocked"] = True
                raise FetchError("Workday asked us to slow down; trying again at the next check")
            err = FetchError(f"{host} is rate-limiting us")
            time.sleep(5)
            continue
        if code in (400, 401, 403, 404, 405, 410, 422):
            raise FetchError(f"HTTP {code} from {host}")
        err = FetchError(f"HTTP {code} from {host}")
        time.sleep(2 * (attempt + 1))
    raise FetchError(f"couldn't reach {host}: {err}")


def _no_window():
    if platform.system() == "Windows":
        return {"creationflags": 0x08000000}  # CREATE_NO_WINDOW
    return {}


# --------------------------------------------------------------------------- #
# Career sites. detect_source() turns a careers link into a source dict;
# FETCHERS[ats](src, ctx) returns a list of jobs (see mkjob);
# DETAILS[ats](src, job) returns (description text, full location or "").
# --------------------------------------------------------------------------- #
LOCALE_RE = re.compile(r"^[a-z]{2}(-[A-Za-z]{2})?$")


def detect_source(url):
    url = (url or "").strip()
    if not re.match(r"^https?://", url, re.I):
        url = "https://" + url
    u = urllib.parse.urlparse(url)
    host = (u.netloc or "").lower().split(":")[0]
    parts = [p for p in u.path.split("/") if p]
    query = urllib.parse.parse_qs(u.query)

    if host.endswith(".myworkdayjobs.com") or host.endswith(".myworkdaysite.com"):
        locale = parts[0] if parts and LOCALE_RE.match(parts[0]) else ""
        if locale:
            parts = parts[1:]
        if host.endswith(".myworkdaysite.com"):
            if len(parts) < 3 or parts[0] != "recruiting":
                raise ValueError("Workday link should look like https://wd1.myworkdaysite.com/recruiting/<company>/<site>")
            tenant, site = parts[1], parts[2]
            web = f"https://{host}/{locale + '/' if locale else ''}recruiting/{tenant}/{site}"
        else:
            if not parts:
                raise ValueError("Workday link is missing the site name, e.g. "
                                 "https://company.wd1.myworkdayjobs.com/en-US/External")
            tenant, site = host.split(".")[0], parts[0]
            web = f"https://{host}/{locale + '/' if locale else ''}{site}"
        return {"ats": "workday", "key": f"workday:{tenant}/{site}", "label": "Workday",
                "api": f"https://{host}/wday/cxs/{tenant}/{site}", "web": web}

    if host.endswith("greenhouse.io"):
        slug = (query.get("for") or [None])[0] or (parts[0] if parts and parts[0] != "embed" else None)
        if slug:
            api = "boards-api.eu.greenhouse.io" if ".eu." in host else "boards-api.greenhouse.io"
            return {"ats": "greenhouse", "key": f"greenhouse:{slug.lower()}", "label": "Greenhouse",
                    "slug": slug, "api": api}
    if host in ("jobs.lever.co", "jobs.eu.lever.co") and parts:
        api = "api.eu.lever.co" if ".eu." in host else "api.lever.co"
        return {"ats": "lever", "key": f"lever:{parts[0].lower()}", "label": "Lever",
                "slug": parts[0], "api": api}
    if host == "jobs.ashbyhq.com" and parts:
        return {"ats": "ashby", "key": f"ashby:{parts[0].lower()}", "label": "Ashby", "slug": parts[0]}
    if host in ("jobs.smartrecruiters.com", "careers.smartrecruiters.com") and parts:
        return {"ats": "smartrecruiters", "key": f"smartrecruiters:{parts[0].lower()}",
                "label": "SmartRecruiters", "slug": parts[0]}
    if host.endswith("oraclecloud.com") and "sites" in parts and parts.index("sites") + 1 < len(parts):
        site = parts[parts.index("sites") + 1]
        return {"ats": "oracle", "key": f"oracle:{host.split('.')[0]}/{site}", "label": "Oracle",
                "host": host, "site": site}
    if host.endswith("amazon.jobs"):
        return {"ats": "amazon", "key": "amazon", "label": "amazon.jobs"}
    if host == "careers.google.com" or (host.endswith("google.com") and "careers" in u.path):
        return {"ats": "google", "key": "google", "label": "Google Careers"}

    if host.endswith("linkedin.com") and "/jobs" in u.path:
        return {"ats": "linkedin", "url": url, "key": f"linkedin:{url}", "label": "LinkedIn Jobs"}
    if host.endswith(".recruitee.com"):
        return {"ats": "recruitee", "host": host, "key": f"recruitee:{host}", "label": "Recruitee"}
    if host == "apply.workable.com" and parts:
        return {"ats": "workable", "slug": parts[0], "key": f"workable:{parts[0]}", "label": "Workable"}
    if host == "ats.rippling.com" and parts:
        return {"ats": "rippling", "board": parts[0], "key": f"rippling:{parts[0]}", "label": "Rippling ATS"}
    if host.endswith("rippling.com") and "careers" in u.path:
        return {"ats": "rippling", "board": "rippling", "key": "rippling:rippling", "label": "Rippling ATS"}
    if u.scheme in ("http", "https") and host:
        return {"ats": "generic", "url": url, "key": url, "label": host}

    raise ValueError("Please provide a valid http(s) URL for the careers page.")


def workday_days(s):
    s = (s or "").lower()
    if "today" in s:
        return 0
    if "yesterday" in s:
        return 1
    m = re.search(r"(\d+)\+?\s*day", s)
    return int(m.group(1)) if m else None


def _workday_location_filter(data, places):
    """Pick the Workday location facet (countries, cities...) that matches the
    student's places, so we only download jobs there. {} if none fits."""
    groups = []

    def walk(f):
        leaves = [v for v in f.get("values") or [] if v.get("id") and "values" not in v]
        param = f.get("facetParameter") or ""
        if leaves and re.search(r"loc|country|site|region|city", param, re.I):
            ids = [v["id"] for v in leaves if strict_place_match(v.get("descriptor"), places)]
            total = sum(v.get("count") or 0 for v in leaves if v["id"] in ids)
            if ids:
                groups.append((total, -len(ids), param, ids))
        for v in f.get("values") or []:
            if "values" in v:
                walk(v)

    for f in data.get("facets") or []:
        walk(f)
    if not groups:
        return {}
    _, _, param, ids = max(groups)
    return {param: ids}


def fetch_workday(src, ctx):
    out, seen = [], set()
    places = [p for p in ctx.get("places") or [] if " ".join(_words(p)) != "remote"]
    use_filter = bool(places) and len(places) == len(ctx.get("places") or [])
    cache = ctx.get("cache", {}).setdefault("workday_filters", {})
    sig = ",".join(sorted(" ".join(_words(p)) for p in places))
    cached = cache.get(src["key"])
    facets = cached["facets"] if (use_filter and cached and cached.get("sig") == sig
                                  and time.time() - cached.get("t", 0) < 7 * 86400) else None

    def get(offset, applied):
        return http(src["api"] + "/jobs", "POST",
                    {"appliedFacets": applied, "limit": 20, "offset": offset, "searchText": ""},
                    workday=True)

    try:
        first = get(0, facets or {})
    except FetchError as e:
        if not facets or "HTTP 4" not in str(e):
            raise
        facets, first = None, get(0, {})   # saved filter went stale
    if use_filter and facets is None:
        facets = _workday_location_filter(first, places)
        cache[src["key"]] = {"sig": sig, "facets": facets, "t": int(time.time())}
        if facets:
            first = get(0, facets)
    for page in range(WORKDAY_MAX_PAGES):
        data = first if page == 0 else get(page * 20, facets or {})
        posts = data.get("jobPostings") or []
        ages = []
        for p in posts:
            path = p.get("externalPath") or ""
            if not path or path in seen:
                continue
            seen.add(path)
            days = workday_days(p.get("postedOn"))
            ages.append(99 if days is None else days)
            out.append(mkjob(path, p.get("title"), p.get("locationsText"), src["web"] + path,
                             age_days=days))
        # Most companies list newest first: then stop once a page reaches older jobs
        # than we need. A few sort differently; for those, read up to the page limit.
        # (one out-of-order job is allowed: some sites pin an old "featured" job on top)
        newest_first = sum(1 for a, b in zip(ages, ages[1:]) if b < a - 1) <= 1
        if len(posts) < 20 or (ages and newest_first and max(ages) > ctx["days"]):
            break
    return out


def detail_workday(src, job):
    d = http(src["api"] + job["id"], workday=True)
    info = d.get("jobPostingInfo") or {}
    locs = [info.get("location") or ""] + list(info.get("additionalLocations") or [])
    return html_to_text(info.get("jobDescription")), " | ".join(l for l in locs if l)


def fetch_greenhouse(src, ctx):
    data = http(f"https://{src['api']}/v1/boards/{src['slug']}/jobs")
    return [mkjob(j["id"], j.get("title"), (j.get("location") or {}).get("name"),
                  j.get("absolute_url"),
                  posted=parse_iso(j.get("first_published") or j.get("updated_at")))
            for j in data.get("jobs") or []]


def detail_greenhouse(src, job):
    d = http(f"https://{src['api']}/v1/boards/{src['slug']}/jobs/{job['id']}")
    return html_to_text(html.unescape(d.get("content") or "")), ""


def fetch_lever(src, ctx):
    data = http(f"https://{src['api']}/v0/postings/{src['slug']}?mode=json")
    out = []
    for j in data if isinstance(data, list) else []:
        cats = j.get("categories") or {}
        locs = cats.get("allLocations") or [cats.get("location") or ""]
        text = " ".join([j.get("descriptionPlain") or "", j.get("additionalPlain") or ""] +
                        [f"{l.get('text', '')} {html_to_text(l.get('content'))}" for l in j.get("lists") or []])
        created = j.get("createdAt")
        out.append(mkjob(j["id"], j.get("text"), ", ".join(l for l in locs if l), j.get("hostedUrl"),
                         posted=datetime.fromtimestamp(created / 1000, timezone.utc) if created else None,
                         text=text))
    return out


def fetch_ashby(src, ctx):
    data = http(f"https://api.ashbyhq.com/posting-api/job-board/{src['slug']}")
    out = []
    for j in data.get("jobs") or []:
        if j.get("isListed") is False:
            continue
        locs = [j.get("location") or ""] + [s.get("location") or "" for s in j.get("secondaryLocations") or []]
        if j.get("isRemote"):
            locs.append("Remote")
        out.append(mkjob(j["id"], j.get("title"), ", ".join(l for l in locs if l), j.get("jobUrl"),
                         posted=parse_iso(j.get("publishedAt")), text=j.get("descriptionPlain") or ""))
    return out


def fetch_smartrecruiters(src, ctx):
    out, offset = [], 0
    while offset < 1000:
        data = http(f"https://api.smartrecruiters.com/v1/companies/{src['slug']}/postings"
                    f"?limit=100&offset={offset}")
        content = data.get("content") or []
        for j in content:
            loc = j.get("location") or {}
            where = ", ".join(x for x in (loc.get("city"), loc.get("region"), loc.get("country")) if x)
            if loc.get("remote"):
                where = (where + ", Remote").strip(", ")
            out.append(mkjob(j["id"], j.get("name"), where,
                             f"https://jobs.smartrecruiters.com/{src['slug']}/{j['id']}",
                             posted=parse_iso(j.get("releasedDate"))))
        offset += 100
        if len(content) < 100:
            break
    return out


def detail_smartrecruiters(src, job):
    d = http(f"https://api.smartrecruiters.com/v1/companies/{src['slug']}/postings/{job['id']}")
    sections = ((d.get("jobAd") or {}).get("sections") or {})
    return " ".join(html_to_text((sections.get(k) or {}).get("text"))
                    for k in ("jobDescription", "qualifications", "additionalInformation")), ""


def fetch_amazon(src, ctx):
    out, seen = [], set()
    today = now_utc().date()
    for page in range(3):
        params = {"base_query": "", "sort": "recent", "result_limit": 100, "offset": page * 100}
        if ctx.get("country") == "IND":
            params["country"] = "IND"
        data = http("https://www.amazon.jobs/en/search.json?" + urllib.parse.urlencode(params))
        jobs = data.get("jobs") or []
        ages = []
        for j in jobs:
            jid = str(j.get("id_icims") or j.get("id"))
            if jid in seen:
                continue
            seen.add(jid)
            try:
                posted = datetime.strptime(re.sub(r"\s+", " ", j.get("posted_date") or ""), "%B %d, %Y").date()
                days = (today - posted).days
            except ValueError:
                days = None
            ages.append(99 if days is None else days)
            out.append(mkjob(jid, j.get("title"), j.get("normalized_location") or j.get("location"),
                             "https://www.amazon.jobs" + (j.get("job_path") or ""), age_days=days,
                             text=html_to_text(j.get("basic_qualifications"))))
        if len(jobs) < 100 or (ages and min(ages) > ctx["days"]):
            break
    return out


def fetch_oracle(src, ctx):
    """Oracle Recruiting Cloud (JPMorgan, Oracle, Texas Instruments...). Newest first."""
    out, seen = [], set()
    today = now_utc().date()
    base = (f"https://{src['host']}/hcmRestApi/resources/latest/recruitingCEJobRequisitions"
            f"?onlyData=true&expand=requisitionList.secondaryLocations&finder=findReqs;"
            f"siteNumber={src['site']},sortBy=POSTING_DATES_DESC,limit=100,offset=")
    for page in range(5):
        items = http(base + str(page * 100)).get("items") or [{}]
        reqs = items[0].get("requisitionList") or []
        ages = []
        for j in reqs:
            jid = str(j.get("Id"))
            if jid in seen:
                continue
            seen.add(jid)
            try:
                days = (today - datetime.strptime((j.get("PostedDate") or "")[:10], "%Y-%m-%d").date()).days
            except ValueError:
                days = None
            ages.append(99 if days is None else days)
            locs = [j.get("PrimaryLocation") or ""] + [s.get("Name") or "" for s in j.get("secondaryLocations") or []]
            out.append(mkjob(jid, j.get("Title"), " | ".join(dict.fromkeys(l for l in locs if l)),
                             f"https://{src['host']}/hcmUI/CandidateExperience/en/sites/{src['site']}/job/{jid}",
                             age_days=days,
                             text=f"{j.get('ExternalQualificationsStr') or ''} {j.get('ShortDescriptionStr') or ''}"))
        if len(reqs) < 100 or (ages and max(ages) > ctx["days"]):
            break
    return out


def _at(row, *idx):
    for i in idx:
        if not isinstance(row, list) or i >= len(row):
            return None
        row = row[i]
    return row


def fetch_google(src, ctx):
    out, seen = [], set()
    for page in range(1, 4):
        params = {"sort_by": "date", "page": page}
        if ctx.get("country") == "IND":
            params["location"] = "India"
        page_html = http("https://www.google.com/about/careers/applications/jobs/results?"
                         + urllib.parse.urlencode(params), want="text")
        m = re.search(r"AF_initDataCallback\(\{key: 'ds:1'.*?data:(.*?), sideChannel: \{\}\}\);</script>",
                      page_html, re.S)
        try:
            rows = json.loads(m.group(1))[0] or []
        except (AttributeError, ValueError, IndexError, TypeError):
            raise FetchError("Google changed its careers page; this script needs an update")
        ages = []
        for r in rows:
            jid, title = _at(r, 0), _at(r, 1)
            if not jid or jid in seen:
                continue
            seen.add(jid)
            ts = _at(r, 13, 0) or _at(r, 12, 0)
            posted = datetime.fromtimestamp(ts, timezone.utc) if isinstance(ts, (int, float)) else None
            locs = [l[0] for l in (_at(r, 9) or []) if isinstance(l, list) and l and l[0]]
            quals = " ".join(x for x in (_at(r, 4, 1), _at(r, 19, 1)) if isinstance(x, str))
            job = mkjob(jid, title, " | ".join(locs),
                        f"https://www.google.com/about/careers/applications/jobs/results/{jid}-{slugify(title)}",
                        posted=posted, text=html_to_text(quals))
            out.append(job)
            ages.append(99 if job["age_h"] is None else job["age_h"] / 24)
        if len(rows) < 20 or (ages and max(ages) > ctx["days"]):
            break
    return out


def _render_dom(url):
    """Render a JS-heavy career page using headless Chrome if installed."""
    import subprocess
    chrome = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
    if not os.path.exists(chrome):
        return ""
    try:
        res = subprocess.run(
            [chrome, "--headless", "--disable-gpu", "--no-sandbox",
             "--virtual-time-budget=10000", "--dump-dom", url],
            capture_output=True, text=True, timeout=20
        )
        return res.stdout or ""
    except Exception:
        return ""


def _extract_generic_jobs(page, base_url):
    from urllib.parse import urljoin
    jobs = []
    seen_urls = set()

    # 1. Check JSON-LD JobPosting schema if present
    for m in re.finditer(r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', page, re.S | re.I):
        try:
            data = json.loads(m.group(1))
            items = data if isinstance(data, list) else [data]
            for item in items:
                if isinstance(item, dict) and item.get("@type") == "JobPosting":
                    title = (item.get("title") or "").strip()
                    jurl = urljoin(base_url, item.get("url") or base_url)
                    loc = ""
                    jl = item.get("jobLocation")
                    if isinstance(jl, dict):
                        addr = jl.get("address") or {}
                        if isinstance(addr, dict):
                            loc = ", ".join(filter(None, [addr.get("addressLocality"), addr.get("addressCountry")]))
                    if title and jurl not in seen_urls:
                        seen_urls.add(jurl)
                        jobs.append(mkjob(jid=jurl, title=title, url=jurl, location=loc,
                                          posted=parse_iso(item.get("datePosted"))))
        except Exception:
            pass

    if jobs:
        return jobs

    # 2. Fallback: scan <a> tags for career/job links
    job_kw = re.compile(r"\b(engineer|developer|intern|software|ai|ml|data|product|design|analyst|backend|frontend|fullstack|devops|sre|qa|manager|architect|scientist|consultant)\b", re.I)
    links = re.findall(r'<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', page, re.S | re.I)
    for href, text in links:
        clean_text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text)).strip()
        if not clean_text or len(clean_text) < 4 or len(clean_text) > 250:
            continue
        if job_kw.search(clean_text) or any(k in href.lower() for k in ("/job", "/career", "/position", "/role", "/opening", "/requisition")):
            jurl = urljoin(base_url, href)
            if jurl not in seen_urls and jurl.startswith("http"):
                seen_urls.add(jurl)
                jobs.append(mkjob(jid=jurl, title=clean_text, url=jurl, location=""))
    return jobs


def fetch_generic(src, ctx):
    """Best-effort scraper for independent & JS-rendered career pages."""
    from urllib.parse import urljoin, urlparse
    base_url = src["url"]
    try:
        page = http(base_url, want="text")
    except Exception:
        page = ""

    if page:
        jobs = _extract_generic_jobs(page, base_url)
        if jobs:
            return jobs

        # If this looks like a homepage, try following a /careers or /jobs link once
        career_kw = re.compile(r"(career|jobs|openings|positions|join-us|hiring)", re.I)
        if not career_kw.search(urlparse(base_url).path):
            links = re.findall(r'<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', page, re.S | re.I)
            for href, text in links:
                clean_text = re.sub(r"<[^>]+>", " ", text).strip()
                if career_kw.search(href) or career_kw.search(clean_text):
                    cand = urljoin(base_url, href)
                    if urlparse(cand).netloc == urlparse(base_url).netloc and cand != base_url:
                        try:
                            sub_page = http(cand, want="text")
                            jobs = _extract_generic_jobs(sub_page, cand)
                            if jobs:
                                return jobs
                            base_url = cand
                            break
                        except Exception:
                            pass

    # Fallback: render JS with headless Chrome
    dom = _render_dom(base_url)
    if dom:
        return _extract_generic_jobs(dom, base_url)
    return []


def fetch_rippling(src, ctx):
    data = http(f"https://api.rippling.com/platform/api/ats/v1/board/{src['board']}/jobs", want="json")
    if not isinstance(data, list):
        return []
    return [mkjob(jid=j["uuid"], title=j["name"], url=j["url"],
                  location=(j.get("workLocation") or {}).get("label") or "")
            for j in data if j.get("uuid") and j.get("name") and j.get("url")]


def fetch_linkedin(src, ctx):
    from urllib.parse import urlparse, parse_qs, quote
    qs = parse_qs(urlparse(src["url"]).query)
    kws = qs.get("keywords") or [
        "Software Engineer", "AI ML Data", "Product Manager", "Technical Product Manager",
        "Growth Manager", "Intern", "Backend", "Frontend", "Full Stack",
        "Data Scientist", "DevOps", "Designer", "Analyst"
    ]
    loc_q = (qs.get("location") or ["India"])[0]
    jobs, seen = [], set()
    for kw in kws:
        for start in range(0, 100, 10):
            api = (f"https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"
                   f"?keywords={quote(kw)}&location={quote(loc_q)}&start={start}")
            try:
                page = http(api, want="text")
            except Exception:
                break
            cards = re.findall(r'<li[^>]*>(.*?)</li>', page, re.S)
            if not cards:
                break
            for c in cards:
                t = re.search(r'base-search-card__title[^>]*>(.*?)</h3>', c, re.S)
                comp = re.search(r'base-search-card__subtitle[^>]*>(.*?)</h4>', c, re.S)
                loc = re.search(r'job-search-card__location[^>]*>(.*?)</span>', c, re.S)
                href = re.search(r'href="(https://[^"]*linkedin\.com/jobs/view/[^"]+)"', c)
                dt = re.search(r'<time[^>]+datetime="([^"]+)"', c)
                if not (t and href):
                    continue
                jurl = href.group(1).split("?")[0]
                if jurl in seen:
                    continue
                seen.add(jurl)
                title = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t.group(1))).strip()
                cname = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", comp.group(1))).strip() if comp else ""
                jloc = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", loc.group(1))).strip() if loc else ""
                full_title = f"{title} ({cname})" if cname else title
                jobs.append(mkjob(jid=jurl, title=full_title, url=jurl, location=jloc,
                                  posted=parse_iso(dt.group(1)) if dt else None))
    return jobs


def fetch_recruitee(src, ctx):
    data = http(f"https://{src['host']}/api/offers/", want="json")
    return [mkjob(jid=str(o["id"]), title=o["title"], url=o["careers_url"],
                  location=o.get("location") or "", posted=parse_iso(o.get("published_at")))
            for o in (data or {}).get("offers", []) if o.get("id") and o.get("title") and o.get("careers_url")]


def fetch_workable(src, ctx):
    data = http(f"https://apply.workable.com/api/v3/accounts/{src['slug']}/jobs",
                method="POST", body={"query": "", "location": [], "department": [], "worktype": [], "remote": []}, want="json")
    return [mkjob(jid=j["shortcode"], title=j["title"],
                  url=f"https://apply.workable.com/{src['slug']}/j/{j['shortcode']}/",
                  location=(j.get("location") or {}).get("city") or (j.get("location") or {}).get("country") or "",
                  posted=parse_iso(j.get("published")))
            for j in (data or {}).get("results", []) if j.get("shortcode") and j.get("title")]


FETCHERS = {"workday": fetch_workday, "greenhouse": fetch_greenhouse, "lever": fetch_lever,
            "ashby": fetch_ashby, "smartrecruiters": fetch_smartrecruiters,
            "oracle": fetch_oracle, "amazon": fetch_amazon, "google": fetch_google,
            "rippling": fetch_rippling, "recruitee": fetch_recruitee, "workable": fetch_workable,
            "linkedin": fetch_linkedin, "generic": fetch_generic}
DETAILS = {"workday": detail_workday, "greenhouse": detail_greenhouse,
           "smartrecruiters": detail_smartrecruiters}
# Sites where we read every open job (so any job we haven't seen is new).
FULL_BOARD = {"greenhouse", "lever", "ashby", "smartrecruiters", "rippling", "recruitee", "workable", "linkedin", "generic"}


# --------------------------------------------------------------------------- #
# Matching a job to the student
# --------------------------------------------------------------------------- #
def expand_place(p):
    key = " ".join(_words(p))
    return PLACE_ALIASES.get(key, [key])


def is_multi_location(loc):
    return bool(re.match(r"^\s*\d+\s+locations?\s*$", loc or "", re.I))


def strict_place_match(loc, wanted):
    n = _norm(loc)
    return bool(loc) and any(_norm(v) in n for w in wanted for v in expand_place(w))


def loc_ok(loc, wanted):
    if not wanted or not loc or is_multi_location(loc):
        return True
    return strict_place_match(loc, wanted)


def title_ok(title, profile):
    roles = profile.get("roles") or []
    matched = [r for r in roles if has_words(title, r)]
    if roles and not matched:
        return False
    level = LEVELS.get(profile.get("level") or "any", LEVELS["any"])
    if level.get("need") and not any(has_phrase(title, n) for n in level["need"]):
        return False
    # A word that's part of the role itself isn't a reason to skip it:
    # "manager" in "Product Manager", "staff" in "Member of Technical Staff".
    role_words = {w for r in matched for w in _words(r)}
    for x in level.get("skip", []):
        if set(_words(x)) <= role_words:
            continue
        if has_phrase(title, x):
            return False
    return True


def years_ok(job, profile):
    mx = LEVELS.get(profile.get("level") or "any", LEVELS["any"]).get("max_years")
    y = job.get("min_years")
    return mx is None or y is None or y <= mx


def country_hint(profile):
    locs = profile.get("locations") or []
    if locs and all(any(_norm(v) in _norm(" ".join(INDIA_PLACES)) for v in expand_place(l))
                    for l in locs if " ".join(_words(l)) not in ("remote",)):
        return "IND"
    return None


def enrich(src, jobs, profile, state):
    """Read descriptions (only for the few jobs that already match) to find
    'N+ years' and, for Workday's '3 Locations', the actual cities."""
    need_years = LEVELS.get(profile.get("level") or "any", LEVELS["any"]).get("max_years") is not None
    fetches = 0
    for j in jobs:
        ckey = f"{src['key']}|{j['id']}"
        cached = state["details"].get(ckey)
        if cached:
            j["min_years"] = cached.get("y")
            if cached.get("loc"):
                j["location"] = cached["loc"]
            continue
        if j.get("text") is not None:
            j["min_years"] = min_years(j["text"])
            j["text"] = None
            continue
        multi = is_multi_location(j["location"])
        limit = 5 if src["ats"] == "workday" else MAX_DETAIL_FETCHES  # Workday blocks heavy use
        if not (need_years or multi) or src["ats"] not in DETAILS or fetches >= limit:
            continue
        try:
            text, locs = DETAILS[src["ats"]](src, j)
        except FetchError:
            continue
        fetches += 1
        j["min_years"] = min_years(text)
        if locs:
            j["location"] = locs
        state["details"][ckey] = {"y": j["min_years"], "loc": locs, "t": int(time.time())}


def company_urls(c):
    return list(c.get("urls") or ([c["url"]] if c.get("url") else ([c["careers"]] if c.get("careers") else [])))


def check_source(src, profile, days, state, only_new):
    unfiltered = bool(profile.get("unfiltered"))
    ctx = {"days": days,
           "country": None if unfiltered else country_hint(profile),
           "places": [] if unfiltered else (profile.get("locations") or []),
           "cache": state}
    raw = FETCHERS[src["ats"]](src, ctx)
    seen = state["seen"].get(src["key"])
    first = seen is None

    def recent(j, max_days):
        if max_days >= 3650:
            return True
        if j["age_h"] is not None:
            return j["age_h"] <= max_days * 24
        # The site doesn't show a date: use when we first saw the job (not on our first look).
        t = None if first else seen.get(j["id"])
        return not first and (t is None or time.time() - t <= max_days * 86400)

    if only_new:
        pool = [] if first else [j for j in raw if j["id"] not in seen]
        if src["ats"] not in FULL_BOARD:
            pool = [j for j in pool if recent(j, ALERT_MAX_AGE_DAYS)]
    else:
        pool = [j for j in raw if recent(j, days)]
    if unfiltered:
        mark_seen(state, src["key"], raw)
        return pool, first
    locs = profile.get("locations") or []
    cand = [j for j in pool if title_ok(j["title"], profile) and loc_ok(j["location"], locs)]
    enrich(src, cand, profile, state)
    final = [j for j in cand if years_ok(j, profile) and loc_ok(j["location"], locs)]
    mark_seen(state, src["key"], raw)
    return final, first


def check_company(company, profile, days, state, only_new=False):
    """Checks every job site of a company. Returns (site names, matching jobs,
    whether this was the first look at all of them)."""
    labels, jobs, firsts, errors = [], {}, [], []
    for url in company_urls(company):
        try:
            src = detect_source(url)
            found, first = check_source(src, profile, days, state, only_new)
        except (FetchError, ValueError) as e:
            errors.append(e)
            continue
        labels.append(src["label"])
        firsts.append(first)
        for j in found:
            jobs.setdefault(j["url"] or j["id"], j)
    if errors and not labels:
        raise errors[0]
    final = sorted(jobs.values(), key=lambda j: j["age_h"] if j["age_h"] is not None else 1e9)
    return " + ".join(dict.fromkeys(labels)), final, all(firsts)


# --------------------------------------------------------------------------- #
# LinkedIn: links the student opens while signed in (we don't scrape LinkedIn)
# --------------------------------------------------------------------------- #
def people_links(company, profile):
    q = lambda s: "https://www.linkedin.com/search/results/people/?keywords=" + urllib.parse.quote(s)
    role = profile.get("role_label") or "software engineer"
    region = "India" if country_hint(profile) == "IND" else ((profile.get("locations") or [""])[0])
    links = []
    if profile.get("college"):
        links.append((f"Alumni from {profile['college']}", q(f"{company} {profile['college']}")))
    nice = " ".join(w.upper() if len(w) <= 3 and w not in ("and", "of") else w.capitalize() for w in role.split())
    links.append((f"{nice}s at {company}", q(f"{company} {role} {region}".strip())))
    links.append((f"Recruiters at {company}", q(f"{company} recruiter {region}".strip())))
    return links


# --------------------------------------------------------------------------- #
# Finding a company's job board from its name
# --------------------------------------------------------------------------- #
SUFFIXES = r"\b(inc|incorporated|ltd|limited|llc|llp|pvt|private|corp|corporation|co|company|plc|the|india)\b"


def norm_name(s):
    s = (s or "").lower().replace("&", "and")
    short = re.sub(r"[^a-z0-9]", "", re.sub(SUFFIXES, " ", s))
    return short or re.sub(r"[^a-z0-9]", "", s)


def _refresh_remote_directory():
    if not DIRECTORY_URL:
        return
    try:
        if os.path.exists(REMOTE_DIRECTORY) and time.time() - os.path.getmtime(REMOTE_DIRECTORY) < 86400:
            return
        data = http(DIRECTORY_URL)
        if isinstance(data, dict) and data.get("companies"):
            save_json(REMOTE_DIRECTORY, data)
    except Exception:
        pass


def load_directory():
    _refresh_remote_directory()
    entries = {}
    for path in (os.path.join(HERE, "companies.json"), REMOTE_DIRECTORY):
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError):
            continue
        for e in data.get("companies") or []:
            if e.get("name"):
                entries[norm_name(e["name"])] = e
    index = {}
    for e in entries.values():
        for n in [e["name"]] + list(e.get("aliases") or []):
            index.setdefault(norm_name(n), e)
    return index


def slug_variants(name):
    words = re.findall(r"[a-z0-9]+", re.sub(SUFFIXES, " ", name.lower().replace("&", "and"))) \
        or re.findall(r"[a-z0-9]+", name.lower())
    out = ["".join(words), "-".join(words)]
    return [s for s in dict.fromkeys(out) if s]


def _probe(ats, slug):
    """Light check: does this board exist, how many jobs, a few examples."""
    try:
        if ats == "greenhouse":
            jobs = http(f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs").get("jobs") or []
            sample = [(j.get("title"), (j.get("location") or {}).get("name")) for j in jobs[:3]]
            count, url = len(jobs), f"https://job-boards.greenhouse.io/{slug}"
        elif ats == "lever":
            jobs = http(f"https://api.lever.co/v0/postings/{slug}?mode=json")
            jobs = jobs if isinstance(jobs, list) else []
            sample = [(j.get("text"), (j.get("categories") or {}).get("location")) for j in jobs[:3]]
            count, url = len(jobs), f"https://jobs.lever.co/{slug}"
        elif ats == "ashby":
            jobs = http(f"https://api.ashbyhq.com/posting-api/job-board/{slug}").get("jobs") or []
            sample = [(j.get("title"), j.get("location")) for j in jobs[:3]]
            count, url = len(jobs), f"https://jobs.ashbyhq.com/{slug}"
        else:
            d = http(f"https://api.smartrecruiters.com/v1/companies/{slug}/postings?limit=3")
            sample = [(j.get("name"), (j.get("location") or {}).get("city")) for j in d.get("content") or []]
            count, url = d.get("totalFound") or 0, f"https://jobs.smartrecruiters.com/{slug}"
    except FetchError:
        return None
    return {"ats": ats, "url": url, "count": count, "sample": sample} if count else None


def guess_boards(name):
    tasks = [(ats, s) for s in slug_variants(name) for ats in ("greenhouse", "lever", "ashby", "smartrecruiters")]
    with ThreadPoolExecutor(8) as ex:
        hits = [h for h in ex.map(lambda t: _probe(*t), tasks) if h]
    uniq = {h["url"].lower(): h for h in hits}
    return sorted(uniq.values(), key=lambda h: -h["count"])


def resolve_company(name, directory, ask_user=True):
    """Company name -> {"name", "url" (None if we can't read its jobs), "careers"?}."""
    key = norm_name(name)
    entry = directory.get(key)
    if not entry and ask_user:
        close = difflib.get_close_matches(key, list(directory), n=1, cutoff=0.82)
        if close and ask_yes(f"  Did you mean {directory[close[0]]['name']}?", True):
            entry = directory[close[0]]
    if entry:
        c = {"name": entry["name"], "url": entry.get("url"), "careers": entry.get("careers", "")}
        if entry.get("urls"):
            c["urls"] = list(entry["urls"])
        return c
    if not ask_user:
        return None

    print(f"  {name} isn't in the built-in list. Looking for its job board...")
    for hit in guess_boards(name)[:2]:
        print(f"  Found a board on {hit['ats'].title()} with {hit['count']} open jobs, for example:")
        for t, l in hit["sample"]:
            print(f"     - {t}" + (f" ({l})" if l else ""))
        if ask_yes(f"  Is this {name}?", True):
            return {"name": name, "url": hit["url"]}

    print(f"\n  Couldn't find {name} automatically. Open {name}'s careers page, click any job,")
    print("  then click Apply. Copy the link from your browser's address bar and paste it here.")
    link = ask("  Job link (or press Enter to skip)")
    if "." not in link or " " in link.strip():
        print(f"  Skipped. You'll still get LinkedIn links for {name}.")
        return {"name": name, "url": None, "careers": ""}
    try:
        detect_source(link)
        return {"name": name, "url": link}
    except ValueError:
        print(f"  That careers site isn't one this script can read, so it can't check {name}'s jobs.")
        print(f"  You'll still get LinkedIn links for {name}.")
        return {"name": name, "url": None, "careers": link}


# --------------------------------------------------------------------------- #
# Config / state
# --------------------------------------------------------------------------- #
def load_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def save_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    os.replace(tmp, path)


def load_config():
    cfg = load_json(CONFIG_PATH, None) or json.loads(json.dumps(DEFAULT_CONFIG))
    for k, v in DEFAULT_CONFIG.items():
        cfg.setdefault(k, json.loads(json.dumps(v)))
    return cfg


def load_state():
    st = load_json(STATE_PATH, {})
    st.setdefault("seen", {})
    st.setdefault("details", {})
    st.setdefault("alerts", [])
    return st


def mark_seen(state, key, jobs):
    now = int(time.time())
    seen = state["seen"].setdefault(key, {})
    for j in jobs:
        seen.setdefault(j["id"], now)


def save_state(state):
    cutoff = time.time() - 120 * 86400
    for key, ids in state["seen"].items():
        if len(ids) > 6000 or any(t < cutoff for t in ids.values()):
            keep = sorted(((t, i) for i, t in ids.items() if t >= cutoff), reverse=True)[:6000]
            state["seen"][key] = {i: t for t, i in keep}
    det_cut = time.time() - 60 * 86400
    state["details"] = {k: v for k, v in state["details"].items() if v.get("t", 0) >= det_cut}
    state["alerts"] = state["alerts"][-300:]
    save_json(STATE_PATH, state)


def split_names(items):
    joined = " ".join(items)
    names = joined.split(",") if "," in joined else items
    return [n.strip() for n in names if n.strip()]


# --------------------------------------------------------------------------- #
# Notifications
# --------------------------------------------------------------------------- #
def notify_desktop(title, msg):
    system = platform.system()
    try:
        if system == "Darwin":
            esc = lambda s: s.replace("\\", "\\\\").replace('"', '\\"')
            subprocess.run(["osascript", "-e", f'display notification "{esc(msg)}" with title '
                                               f'"{esc(title)}" sound name "Glass"'],
                           check=False, timeout=10, capture_output=True)
        elif system == "Windows":
            esc = lambda s: s.replace("'", "''")
            ps = ("Add-Type -AssemblyName System.Windows.Forms;"
                  "$n=New-Object System.Windows.Forms.NotifyIcon;"
                  "$n.Icon=[System.Drawing.SystemIcons]::Information;"
                  f"$n.BalloonTipTitle='{esc(title)}';$n.BalloonTipText='{esc(msg)}';"
                  "$n.Visible=$true;$n.ShowBalloonTip(10000);Start-Sleep -Seconds 8;$n.Dispose()")
            subprocess.run(["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps],
                           check=False, timeout=30, capture_output=True, **_no_window())
        else:
            subprocess.run(["notify-send", title, msg], check=False, timeout=10, capture_output=True)
    except Exception as e:
        log(f"(desktop notification failed: {e})")


def _ascii(s):
    return s.encode("ascii", "ignore").decode()


def notify_ntfy(topic, title, msg, url, actions=()):
    headers = {"Title": _ascii(title), "Click": url, "Tags": "briefcase", "User-Agent": UA}
    if actions:
        headers["Actions"] = "; ".join(f"view, {_ascii(label)[:40]}, {link}" for label, link in actions[:2])
    req = urllib.request.Request(f"https://ntfy.sh/{urllib.parse.quote(topic)}",
                                 data=msg.encode("utf-8"), headers=headers, method="POST")
    urllib.request.urlopen(req, timeout=TIMEOUT).read()


def notify_telegram(token, chat_id, text):
    body = urllib.parse.urlencode({"chat_id": chat_id, "text": text,
                                   "disable_web_page_preview": "true"}).encode()
    urllib.request.urlopen(f"https://api.telegram.org/bot{token}/sendMessage",
                           data=body, timeout=TIMEOUT).read()


def send_alerts(cfg, company, jobs, people):
    n = cfg.get("notify") or {}
    if n.get("desktop", True):
        first = jobs[0]
        more = f" (+{len(jobs) - 1} more)" if len(jobs) > 1 else ""
        notify_desktop(f"New job at {company}", f"{first['title']}{more}. Open alerts.html for links.")
    for j in jobs[:5]:
        msg = f"{j['title']}\n{j['location']}".strip()
        if n.get("ntfy_topic"):
            try:
                notify_ntfy(n["ntfy_topic"], f"New job at {company}", msg, j["url"], people[:2])
            except Exception as e:
                log(f"(ntfy failed: {e})")
        if n.get("telegram_bot_token") and n.get("telegram_chat_id"):
            try:
                ppl = "\n".join(f"{label}: {link}" for label, link in people)
                notify_telegram(n["telegram_bot_token"], n["telegram_chat_id"],
                                f"New job at {company}\n{msg}\nApply: {j['url']}\n\n{ppl}")
            except Exception as e:
                log(f"(telegram failed: {e})")


# --------------------------------------------------------------------------- #
# Output: terminal + an HTML page with clickable links
# --------------------------------------------------------------------------- #
CSS = """
:root {
  --bg: #FFFFFF;
  --surface: #FFFFFF;
  --border: #E5E7EB;
  --text: #111111;
  --muted: #6B7280;
  --accent: #111111;
}
* { box-sizing: border-box; }
body {
  font: 14px/1.55 -apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
  margin: 0;
  background: var(--bg);
  color: var(--text);
  min-height: 100vh;
}
.hero-band {
  background: linear-gradient(180deg, #F2C99A 0%, #DFD3C8 48%, #98BCE5 100%);
  color: var(--text);
  padding-bottom: 104px;
}
.navbar {
  max-width: 1120px;
  margin: 0 auto;
  padding: 20px 28px;
  display: grid;
  grid-template-columns: 1fr auto 1fr;
  align-items: center;
  gap: 16px;
}
@media (max-width: 720px) {
  .navbar { grid-template-columns: 1fr; text-align: center; justify-items: center; }
}
.nav-left, .nav-right {
  display: flex;
  align-items: center;
  gap: 22px;
  flex-wrap: wrap;
}
.nav-right { justify-content: flex-end; }
.nav-link {
  background: none;
  border: 0;
  padding: 0;
  color: #111111;
  font-size: 13px;
  font-weight: 500;
  text-decoration: none;
  cursor: pointer;
}
.nav-link:hover { text-decoration: underline; }
.brand {
  font-family: Impact, "Arial Black", "Helvetica Neue", sans-serif;
  font-size: 28px;
  font-weight: 900;
  letter-spacing: -0.03em;
  color: #111111;
  text-transform: none;
}
.hero-inner {
  max-width: 780px;
  margin: 42px auto 0;
  padding: 0 24px;
  text-align: center;
}
h1 {
  font-family: Georgia, "Times New Roman", serif;
  font-size: 46px;
  font-weight: 400;
  line-height: 1.18;
  letter-spacing: -0.01em;
  margin: 0 0 28px;
  color: #111111;
}
@media (max-width: 680px) { h1 { font-size: 32px; } }
.hero-tabs {
  display: inline-flex;
  align-items: center;
  gap: 14px;
}
.hero-tab {
  background: none;
  border: 1.5px solid transparent;
  padding: 10px 22px;
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  color: #111111;
  cursor: pointer;
  transition: all 0.15s ease;
}
.hero-tab:hover { background: rgba(255, 255, 255, 0.25); }
.hero-tab.active {
  border-color: #111111;
  background: rgba(255, 255, 255, 0.18);
}
main {
  max-width: 980px;
  margin: -68px auto 0;
  padding: 0 20px 80px;
}
.filter-card {
  background: #FFFFFF;
  border: 1px solid #ECECEC;
  border-radius: 4px;
  padding: 26px 28px 22px;
  box-shadow: 0 12px 34px rgba(0, 0, 0, 0.09);
  margin-bottom: 22px;
}
.filter-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 22px;
  flex-wrap: wrap;
}
.filter-title {
  font-size: 18px;
  font-weight: 700;
  color: #111111;
  margin: 0;
}
.search-input-wrap {
  position: relative;
  width: 300px;
  max-width: 100%;
}
.search-icon {
  position: absolute;
  left: 12px;
  top: 50%;
  transform: translateY(-50%);
  color: #6B7280;
  font-size: 14px;
  pointer-events: none;
}
#q {
  width: 100%;
  padding: 9px 12px 9px 34px;
  border: 1px solid #D1D5DB;
  border-radius: 4px;
  background: #fff;
  color: #111111;
  font-size: 13px;
  outline: none;
}
#q:focus { border-color: #111111; }
.filter-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 20px;
  margin-bottom: 22px;
}
@media (max-width: 720px) {
  .filter-grid { grid-template-columns: 1fr; }
}
.flt-group label {
  display: block;
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  color: #6B7280;
  margin-bottom: 6px;
}
.flt {
  width: 100%;
  padding: 7px 2px;
  border: 0;
  border-bottom: 1.5px solid #111111;
  border-radius: 0;
  background: transparent;
  color: #111111;
  font-size: 13px;
  font-weight: 600;
  outline: none;
}
.flt::placeholder { color: #9CA3AF; font-weight: 400; }
.filter-bottom {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
  font-size: 12px;
  color: #4B5563;
}
.toggles {
  display: flex;
  align-items: center;
  gap: 20px;
  flex-wrap: wrap;
}
.toggle-label {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  cursor: pointer;
  user-select: none;
  font-weight: 500;
}
.toggle-label input {
  appearance: none;
  width: 34px;
  height: 18px;
  background: #D1D5DB;
  border-radius: 999px;
  position: relative;
  cursor: pointer;
  transition: background 0.15s ease;
  margin: 0;
}
.toggle-label input::after {
  content: "";
  position: absolute;
  top: 2px;
  left: 2px;
  width: 14px;
  height: 14px;
  border-radius: 50%;
  background: #fff;
  transition: transform 0.15s ease;
}
.toggle-label input:checked { background: #111111; }
.toggle-label input:checked::after { transform: translateX(16px); }
.clear-btn {
  background: none;
  border: 0;
  color: #4B5563;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  padding: 0;
}
.clear-btn:hover { color: #111111; text-decoration: underline; }
.mail-link {
  color: #4B5563;
  font-size: 12px;
  font-weight: 500;
  text-decoration: none;
}
.mail-link:hover { color: #111111; text-decoration: underline; }
.toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin: 0 2px 16px;
  font-size: 13px;
  font-weight: 600;
  color: #111111;
  flex-wrap: wrap;
  gap: 10px;
}
section {
  background: #FFFFFF;
  border: 1px solid var(--border);
  border-radius: 4px;
  padding: 18px 22px;
  margin: 0 0 14px;
}
h2 {
  font-size: 17px;
  font-weight: 700;
  margin: 0 0 10px;
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px;
  color: #111111;
}
h2 small {
  font-weight: 500;
  color: var(--muted);
  font-size: 12px;
}
.job {
  border-top: 1px solid #F3F4F6;
  padding: 14px 0;
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 16px;
}
.job:first-of-type { border-top: 0; padding-top: 4px; }
@media (max-width: 600px) { .job { flex-direction: column; } }
.job-main { flex: 1; }
.t { font-weight: 600; font-size: 15px; color: #111111; }
.meta { color: var(--muted); font-size: 12px; margin-top: 3px; }
.tags { margin-top: 7px; display: flex; flex-wrap: wrap; gap: 6px; }
.tag {
  display: inline-block;
  border-radius: 4px;
  padding: 2px 8px;
  font-size: 11px;
  font-weight: 500;
  background: #F3F4F6;
  color: #374151;
}
.tag.y { background: #FEF3C7; color: #92400E; }
.job-side {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-shrink: 0;
}
a.b {
  display: inline-block;
  margin: 6px 8px 0 0;
  padding: 5px 11px;
  border-radius: 4px;
  border: 1px solid #D1D5DB;
  background: #fff;
  text-decoration: none;
  color: #111111;
  font-size: 12px;
  font-weight: 500;
}
a.b:hover { background: #F9FAFB; border-color: #111111; }
a.b.apply {
  margin: 0;
  padding: 7px 16px;
  background: #111111;
  border-color: #111111;
  color: #fff;
  font-size: 12px;
  font-weight: 600;
}
a.b.apply:hover { background: #374151; border-color: #374151; }
.people {
  margin-top: 12px;
  padding-top: 10px;
  border-top: 1px dashed var(--border);
  font-size: 12px;
  color: var(--muted);
}
.none { color: var(--muted); font-size: 13px; }
.none a, .err a { color: #111111; text-decoration: underline; font-weight: 600; }
.err { color: #B91C1C; font-size: 13px; }
.load-more-wrap { text-align: center; margin: 24px 0 0; }
#load-more {
  padding: 11px 28px;
  border-radius: 4px;
  border: 1.5px solid #111111;
  background: #111111;
  color: #fff;
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.05em;
  text-transform: uppercase;
  cursor: pointer;
}
#load-more:hover { background: #374151; border-color: #374151; }
.footer {
  margin-top: 48px;
  padding-top: 20px;
  border-top: 1px solid var(--border);
  text-align: center;
  color: var(--muted);
  font-size: 12px;
}
.footer a { color: #111111; font-weight: 600; text-decoration: underline; }
"""


def _job_html(j, profile):
    e = html.escape
    age = age_label(j)
    tags = f'<span class="tag">{e(age)}</span>'
    yrs = j.get("min_years")
    if yrs is not None:
        cls = "tag" if years_ok(j, profile) else "tag y"
        tags += f'<span class="{cls}">asks for {yrs}+ yrs</span>'
    loc = j.get("location") or "Location not shown"
    return (f'<div class="job" data-title="{e(j["title"].lower())}" data-loc="{e(loc.lower())}" '
            f'data-yrs="{yrs if yrs is not None else ""}">'
            f'<div class="job-main">'
            f'<div class="t">{e(j["title"])}</div>'
            f'<div class="meta">{e(loc)}</div>'
            f'<div class="tags">{tags}</div>'
            f'</div>'
            f'<div class="job-side">'
            f'<a class="b apply" href="{e(j["url"])}" target="_blank" rel="noopener">Apply</a>'
            f'</div></div>')


def _people_html(people):
    e = html.escape
    links = "".join(f'<a class="b" href="{e(u)}" target="_blank" rel="noopener">{e(l)}</a>' for l, u in people)
    return f'<div class="people">Ask for a referral (opens LinkedIn):<br>{links}</div>'


def write_results_html(path, heading, subtitle, blocks, profile):
    e = html.escape
    with_jobs = [b for b in blocks if b["jobs"]]
    without = [b for b in blocks if not b["jobs"]]
    total_cos = len(blocks)
    total_jobs_all = sum(len(b["jobs"]) for b in blocks)
    mailto = f"mailto:{e(FEEDBACK_EMAIL)}?subject=Job%20Alert%20-%20Improvement%20Suggestion"
    parts = [f"<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'>"
             f"<meta name='viewport' content='width=device-width,initial-scale=1'>"
             f"<title>{e(heading)}</title><style>{CSS}</style></head><body>"
             f"<div class='hero-band'>"
             f"<header class='navbar'>"
             f"<div class='nav-left'>"
             f"<button class='nav-link tab-trigger' data-tab='companies'>Companies</button>"
             f"<button class='nav-link tab-trigger' data-tab='linkedin'>LinkedIn Jobs</button>"
             f"</div>"
             f"<div class='brand'>Job Alert</div>"
             f"<div class='nav-right'>"
             f"<a class='nav-link' href='{mailto}'>Need Improvement?</a>"
             f"</div></header>"
             f"<div class='hero-inner'>"
             f"<h1>{total_cos} Companies. {total_jobs_all:,} Jobs.<br>Let&#39;s get to work.</h1>"
             f"<div class='hero-tabs'>"
             f"<button class='hero-tab active' data-tab='companies'>COMPANY JOBS</button>"
             f"<button class='hero-tab' data-tab='linkedin'>LINKEDIN JOBS</button>"
             f"</div></div></div>"
             f"<main>"
             f"<div class='filter-card'>"
             f"<div class='filter-top'>"
             f"<h3 class='filter-title'>Filter jobs by skills and more</h3>"
             f"<div class='search-input-wrap'>"
             f"<span class='search-icon'>&#128269;</span>"
             f"<input id='q' type='search' placeholder='Search by title'>"
             f"</div></div>"
             f"<div class='filter-grid'>"
             f"<div class='flt-group'><label>ROLES</label>"
             f"<select id='f-role' class='flt'>"
             f"<option value=''>All Roles</option>"
             f"<option value='software'>Software Engineer</option>"
             f"<option value='ai'>AI / ML / Data</option>"
             f"<option value='product'>Product &amp; Growth</option>"
             f"<option value='design'>Design / UX</option>"
             f"<option value='devops'>DevOps / Cloud</option>"
             f"<option value='qa'>QA / Security</option>"
             f"<option value='business'>Business / Ops</option>"
             f"</select></div>"
             f"<div class='flt-group'><label>EXPERIENCE</label>"
             f"<select id='f-exp' class='flt'>"
             f"<option value=''>All Experience</option>"
             f"<option value='intern'>Internship</option>"
             f"<option value='fresher'>Fresher / Entry (0-1 yr)</option>"
             f"<option value='mid'>1-3 yrs</option>"
             f"<option value='senior'>3+ yrs</option>"
             f"</select></div>"
             f"<div class='flt-group'><label>LOCATIONS</label>"
             f"<input id='f-loc' class='flt' type='search' placeholder='Select (e.g. Bangalore, Delhi)...'>"
             f"</div></div>"
             f"<div class='filter-bottom'>"
             f"<div class='toggles'>"
             f"<label class='toggle-label'><input id='t-remote' type='checkbox'> Remote jobs only</label>"
             f"<label class='toggle-label'><input id='t-intern' type='checkbox'> Internships only</label>"
             f"<button id='clear-all' class='clear-btn' type='button'>Clear filters</button>"
             f"</div>"
             f"<a class='mail-link' href='{mailto}'>Need Improvement? Mail me</a>"
             f"</div></div>"
             f"<div class='toolbar'><span id='count'></span></div>"]
    for b in with_jobs:
        jobs_sorted = sorted(b["jobs"], key=lambda j: str(j.get("posted") or ""), reverse=True)
        src_type = "linkedin" if b["name"].lower() == "linkedin jobs" else "companies"
        parts.append(f"<section data-company='{e(b['name'].lower())}' data-source='{src_type}'><h2>{e(b['name'])} <small>{len(jobs_sorted)} job(s) &middot; "
                     f"{e(b.get('label', ''))}</small></h2>")
        parts += [_job_html(j, profile) for j in jobs_sorted]
        parts.append(_people_html(b["people"]) + "</section>")
    for b in without:
        src_type = "linkedin" if b["name"].lower() == "linkedin jobs" else "companies"
        parts.append(f"<section data-company='{e(b['name'].lower())}' data-source='{src_type}'><h2>{e(b['name'])} <small>{e(b.get('label', ''))}</small></h2>")
        link = (f" <a href='{e(b['careers'])}' target='_blank' rel='noopener'>Open their careers page</a>"
                if b.get("careers") else "")
        if b.get("error"):
            parts.append(f"<div class='err'>Couldn't check: {e(b['error'])}.{link}</div>")
        elif b.get("unsupported"):
            parts.append(f"<div class='none'>This script can't read {e(b['name'])}'s careers site.{link}</div>")
        else:
            parts.append("<div class='none'>No matching jobs in this period.</div>")
        parts.append(_people_html(b["people"]) + "</section>")
    parts.append("""<div class="load-more-wrap"><button id="load-more" style="display:none">Load More Jobs</button></div>
<script>
const q = document.getElementById('q');
const fRole = document.getElementById('f-role');
const fExp = document.getElementById('f-exp');
const fLoc = document.getElementById('f-loc');
const tRemote = document.getElementById('t-remote');
const tIntern = document.getElementById('t-intern');
const countEl = document.getElementById('count');
const loadMoreBtn = document.getElementById('load-more');
const clearAllBtn = document.getElementById('clear-all');
const PAGE_SIZE = 100;
let pageLimit = PAGE_SIZE;
let activeTab = 'companies';

const ROLE_RX = {
  software: /\\b(software|swe|sde|developer|engineer|backend|frontend|full[- ]?stack|mobile|ios|android|web)\\b/i,
  ai: /\\b(ai|ml|machine learning|deep learning|data scientist|data engineer|analytics|nlp|llm|genai|research)\\b/i,
  product: /\\b(product|pm|tpm|growth|strategy|program manager)\\b/i,
  design: /\\b(design|ux|ui|figma|creative)\\b/i,
  devops: /\\b(devops|sre|cloud|infra|kubernetes|platform|reliability)\\b/i,
  qa: /\\b(qa|test|sdet|quality|security|appsec|infosec)\\b/i,
  business: /\\b(sales|marketing|business|operations|ops|finance|hr|recruit|account|customer)\\b/i
};

function matchExp(title, yrs, exp) {
  if (!exp) return true;
  const isIntern = /\\b(intern|internship|co-op|trainee|apprentice)\\b/i.test(title);
  if (exp === 'intern') return isIntern;
  if (exp === 'fresher') return /\\b(fresher|entry|junior|new grad|graduate|associate)\\b/i.test(title) || (yrs !== '' && Number(yrs) <= 1);
  if (exp === 'mid') return yrs !== '' ? (Number(yrs) >= 1 && Number(yrs) <= 3) : !isIntern;
  if (exp === 'senior') return /\\b(senior|staff|principal|lead|manager|director|head)\\b/i.test(title) || (yrs !== '' && Number(yrs) >= 3);
  return true;
}

function applyFilters(resetPage = true) {
  if (resetPage) pageLimit = PAGE_SIZE;
  const term = q.value.trim().toLowerCase();
  const role = fRole.value;
  const exp = tIntern.checked ? 'intern' : fExp.value;
  const remoteOnly = tRemote.checked;
  const cities = fLoc.value.split(',').map(s => s.trim().toLowerCase()).filter(Boolean);
  let totalMatches = 0, shownJobs = 0, shownCos = 0;

  document.querySelectorAll('section').forEach(sec => {
    const src = sec.dataset.source || 'companies';
    if (src !== activeTab) {
      sec.style.display = 'none';
      return;
    }
    const comp = sec.dataset.company || '';
    const jobs = sec.querySelectorAll('.job');
    if (!jobs.length) {
      const showEmpty = !term && !role && !exp && !remoteOnly && !cities.length && totalMatches < pageLimit;
      sec.style.display = (showEmpty || (term && comp.includes(term) && !role && !exp && !remoteOnly && !cities.length)) ? '' : 'none';
      return;
    }
    let anyVisible = false;
    jobs.forEach(j => {
      const title = j.dataset.title || '';
      const loc = j.dataset.loc || '';
      const yrs = j.dataset.yrs || '';
      const okTerm = !term || comp.includes(term) || j.textContent.toLowerCase().includes(term);
      const okRole = !role || ROLE_RX[role].test(title);
      const okExp = matchExp(title, yrs, exp);
      const okRemote = !remoteOnly || loc.includes('remote') || title.includes('remote');
      const okLoc = !cities.length || cities.some(c => loc.includes(c) || (c === 'bangalore' && loc.includes('bengaluru')) || (c === 'bengaluru' && loc.includes('bangalore')));
      const match = okTerm && okRole && okExp && okRemote && okLoc;
      if (match) {
        totalMatches++;
        if (shownJobs < pageLimit) {
          j.style.display = '';
          shownJobs++;
          anyVisible = true;
        } else {
          j.style.display = 'none';
        }
      } else {
        j.style.display = 'none';
      }
    });
    sec.style.display = anyVisible ? '' : 'none';
    if (anyVisible) shownCos++;
  });

  countEl.textContent = `${shownJobs} of ${totalMatches} jobs`;
  const remaining = totalMatches - shownJobs;
  if (remaining > 0) {
    const nextBatch = Math.min(PAGE_SIZE, remaining);
    loadMoreBtn.textContent = `Load More Jobs (next ${nextBatch} of ${remaining} remaining)`;
    loadMoreBtn.style.display = '';
  } else {
    loadMoreBtn.style.display = 'none';
  }
}

loadMoreBtn.addEventListener('click', () => {
  pageLimit += PAGE_SIZE;
  applyFilters(false);
});
clearAllBtn.addEventListener('click', () => {
  q.value = ''; fRole.value = ''; fExp.value = ''; fLoc.value = '';
  tRemote.checked = false; tIntern.checked = false;
  applyFilters(true);
});
document.querySelectorAll('.hero-tab, .tab-trigger').forEach(btn => {
  btn.addEventListener('click', () => {
    activeTab = btn.dataset.tab;
    document.querySelectorAll('.hero-tab').forEach(b => b.classList.toggle('active', b.dataset.tab === activeTab));
    applyFilters(true);
  });
});
[q, fRole, fExp, fLoc].forEach(el => el.addEventListener('input', () => applyFilters(true)));
[fRole, fExp, tRemote, tIntern].forEach(el => el.addEventListener('change', () => applyFilters(true)));
applyFilters(true);
</script><footer class="footer">Have a suggestion or found a bug? <a href="mailto:""" + FEEDBACK_EMAIL + """?subject=Job%20Alert%20-%20Improvement%20Suggestion">Need Improvement? Mail me</a></footer></main></body></html>""")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write("".join(parts))

def write_alerts_html(state, profile):
    by_company = []
    for a in reversed(state["alerts"]):
        by_company.append({"name": f"{a['company']} - {a['when']}", "label": "",
                           "jobs": [a["job"]], "people": [tuple(p) for p in a["people"]]})
    write_results_html(ALERTS_HTML, "New job alerts", "Newest first. Click Apply as early as you can.",
                       by_company or [{"name": "No alerts yet", "jobs": [], "people": []}], profile)


def print_block(b, show_empty):
    if not b["jobs"] and not show_empty:
        return
    print(f"\n== {b['name']} ==  " + (f"{len(b['jobs'])} job(s)" if b["jobs"] else
                                      ("could not check" if b.get("error") else
                                       "can't read this careers site" if b.get("unsupported") else
                                       "no matching jobs")))
    if b.get("error"):
        print(f"   {b['error']}")
    if (b.get("unsupported") or b.get("error")) and b.get("careers"):
        print(f"   Careers page: {b['careers']}")
    for j in b["jobs"]:
        extra = f"  |  asks for {j['min_years']}+ yrs" if j.get("min_years") is not None else ""
        print(f" * {j['title']}")
        print(f"   {j['location'] or 'Location not shown'}  |  {age_label(j)}{extra}")
        print(f"   Apply: {j['url']}")
    print("   Ask for a referral (LinkedIn):")
    for label, url in b["people"]:
        print(f"     {label}: {url}")


def open_file(path):
    try:
        webbrowser.open(pathlib.Path(path).resolve().as_uri())
    except Exception:
        pass


def run_checks(companies, profile, days, state, progress=True):
    blocks = []
    for c in companies:
        b = {"name": c["name"], "jobs": [], "people": people_links(c["name"], profile)}
        urls = company_urls(c)
        if not urls:
            b.update(unsupported=True, careers=c.get("careers", ""))
            blocks.append(b)
            continue
        if progress:
            print(f"Checking {c['name']}...", end="", flush=True)
        try:
            label, jobs, _ = check_company(c, profile, days, state)
            b.update(jobs=jobs, label=label)
            if progress:
                print(f" {len(jobs)} matching job(s)")
        except (FetchError, ValueError) as e:
            b.update(error=str(e), careers=c.get("careers") or urls[0])
            if progress:
                print(" couldn't check")
        blocks.append(b)
    return blocks


def describe_profile(profile, days):
    level = LEVELS.get(profile.get("level") or "any", LEVELS["any"])["label"]
    where = ", ".join(profile.get("locations") or []) or "anywhere"
    period = "all open postings" if days >= 3650 else ("the last 24 hours" if days == 1 else f"the last {days} days")
    return f"{profile.get('role_label', 'Jobs').title()} roles, {level.lower()}, in {where}, posted in {period}."


# --------------------------------------------------------------------------- #
# Commands
# --------------------------------------------------------------------------- #
def cmd_today(args, cfg):
    if not cfg["companies"]:
        print("You're not watching any companies yet. Add some with:  add Google, Amazon, Stripe")
        return
    state = load_state()
    days = max(1, args.days)
    unfiltered_profile = {**cfg["profile"], "unfiltered": True}
    blocks = run_checks(cfg["companies"], unfiltered_profile, days, state)
    save_state(state)
    total = sum(len(b["jobs"]) for b in blocks)
    for b in blocks:
        print_block(b, show_empty=False)
    print(f"\n{total} open job(s) fetched across {len(cfg['companies'])} companies.")
    write_results_html(RESULTS_HTML, "All Open Jobs", "Filter by role, experience, city, or keyword below.", blocks, cfg["profile"])
    print(f"Clickable version: {RESULTS_HTML}")
    if not args.no_open:
        open_file(RESULTS_HTML)


def cmd_search(args, cfg):
    profile = dict(cfg.get("profile") or {})
    if args.role:
        profile["roles"] = [r.strip() for r in args.role.split(",") if r.strip()]
        profile["role_label"] = profile["roles"][0]
    if args.exp:
        profile["level"] = parse_level(args.exp) or profile.get("level", "any")
    if args.loc:
        profile["locations"] = parse_locations(args.loc)
    profile.setdefault("locations", ["india"])
    profile.setdefault("roles", ROLE_PRESETS[0][1])
    profile.setdefault("role_label", ROLE_PRESETS[0][2])
    profile.setdefault("level", "any")
    directory = load_directory()
    companies = []
    for name in split_names(args.company):
        known = next((c for c in cfg["companies"] if norm_name(c["name"]) == norm_name(name)), None)
        c = known or resolve_company(name, directory, ask_user=interactive())
        if c is None:
            print(f"{name}: not in the built-in list. Run this in a terminal to set it up.")
            continue
        companies.append(c)
    if not companies:
        return
    state = load_state()
    days = max(1, args.days)
    blocks = run_checks(companies, profile, days, state)
    save_state(state)
    for b in blocks:
        print_block(b, show_empty=True)
    print(f"\n{describe_profile(profile, days)}")
    if not any(b["jobs"] for b in blocks):
        print("Nothing in that period. Try  --days 7  to see the past week.")
    write_results_html(RESULTS_HTML, "Search results", describe_profile(profile, days), blocks, profile)
    print(f"Clickable version: {RESULTS_HTML}")
    if not args.no_open:
        open_file(RESULTS_HTML)
    new = [c for c in companies if norm_name(c["name"]) not in {norm_name(x["name"]) for x in cfg["companies"]}]
    if new and cfg.get("profile") and interactive():
        names = ", ".join(c["name"] for c in new)
        if ask_yes(f"\nWatch {names} for new jobs from now on?", True):
            cfg["companies"] += new
            save_json(CONFIG_PATH, cfg)
            print("Added.")


def cmd_run(args, cfg):
    if not cfg["companies"]:
        log("No companies to check. Run setup first.")
        return
    state = load_state()
    profile = cfg["profile"]
    found = 0
    for c in cfg["companies"]:
        if not company_urls(c):
            continue
        try:
            _, new, first = check_company(c, profile, ALERT_MAX_AGE_DAYS, state, only_new=True)
        except (FetchError, ValueError) as e:
            log(f"{c['name']}: couldn't check ({e})")
            continue
        if first:
            log(f"{c['name']}: started watching. You'll be alerted about jobs posted from now on.")
            continue
        log(f"{c['name']}: {len(new)} new matching job(s)")
        if new:
            people = people_links(c["name"], profile)
            when = datetime.now().strftime("%d %b, %I:%M %p")
            for j in new:
                log(f"  NEW {j['title']} | {j['location']} | {j['url']}")
                state["alerts"].append({"company": c["name"], "when": when, "job": j, "people": people})
            write_alerts_html(state, profile)
            send_alerts(cfg, c["name"], new, people)
            found += len(new)
        save_state(state)
    save_state(state)
    return found


def cmd_watch(args, cfg):
    mins = max(10, int(cfg.get("check_every_minutes", 30)))
    print(f"Checking every {mins} minutes. Keep this window open (Ctrl+C to stop).")
    while True:
        cmd_run(args, load_config())
        time.sleep(mins * 60)


def parse_level(s):
    s = (s or "").strip().lower()
    if s.isdigit() and 1 <= int(s) <= len(LEVEL_ORDER):
        return LEVEL_ORDER[int(s) - 1]
    aliases = {"internship": "intern", "fresh": "fresher", "0": "fresher", "0-1": "fresher",
               "new grad": "fresher", "1": "1-3", "2": "1-3", "3": "3-6", "6": "6+", "senior": "6+"}
    return s if s in LEVELS else aliases.get(s)


def parse_locations(s):
    locs = [l.strip() for l in (s or "").split(",") if l.strip()]
    return [] if any(l.lower() in ("any", "anywhere", "all", "worldwide") for l in locs) else locs


def parse_roles(ans):
    picks = [x.strip() for x in ans.split(",") if x.strip()]
    if picks and all(x.isdigit() and 1 <= int(x) <= len(ROLE_PRESETS) for x in picks):
        roles, label = [], ROLE_PRESETS[int(picks[0]) - 1][2]
        for x in picks:
            roles += ROLE_PRESETS[int(x) - 1][1]
        return list(dict.fromkeys(roles)), label
    return picks, (picks[0] if picks else "software engineer")


def add_companies(names, cfg):
    directory = load_directory()
    have = {norm_name(c["name"]) for c in cfg["companies"]}
    for name in names:
        if norm_name(name) in have:
            print(f"  {name}: already watching")
            continue
        c = resolve_company(name, directory, ask_user=interactive())
        if not c:
            print(f"  {name}: not in the built-in list. Run  find \"{name}\"  to look for its job board.")
            continue
        cfg["companies"].append(c)
        have.add(norm_name(c["name"]))
        status = (f"OK ({detect_source(company_urls(c)[0])['label']})" if company_urls(c)
                  else "LinkedIn links only (its careers site isn't supported)")
        print(f"  {c['name']}: {status}")
    save_json(CONFIG_PATH, cfg)


def cmd_add(args, cfg):
    if not args.url:
        add_companies(split_names(args.company), cfg)
        return
    # One company with a link the student gave (any job page from its careers site).
    name = " ".join(args.company).strip(" ,")
    try:
        src = detect_source(args.url)
        c = {"name": name, "url": args.url.strip()}
    except ValueError as e:
        print(f"  {e}")
        print(f"  Saved {name} with LinkedIn links only; the script can't read that careers site.")
        c = {"name": name, "url": None, "careers": args.url.strip()}
        src = None
    if src:
        try:
            jobs = FETCHERS[src["ats"]](src, {"days": 1, "country": country_hint(cfg.get("profile") or {}),
                                             "places": (cfg.get("profile") or {}).get("locations") or []})
            print(f"  {name}: OK ({src['label']}), the link works ({len(jobs)} jobs read).")
        except FetchError as e:
            print(f"  {name}: saved, but checking the link failed right now ({e}).")
    cfg["companies"] = [x for x in cfg["companies"] if norm_name(x["name"]) != norm_name(name)] + [c]
    save_json(CONFIG_PATH, cfg)


def cmd_find(args, cfg):
    """Look a company up without changing anything; prints what to run next."""
    directory = load_directory()
    for name in split_names(args.company):
        e = directory.get(norm_name(name))
        if e:
            if company_urls(e):
                print(f"{name}: built in as {e['name']} ({detect_source(company_urls(e)[0])['label']}). "
                      f"Add it with:  add \"{e['name']}\"")
            else:
                print(f"{name}: built in as {e['name']}, but its careers site can't be read "
                      f"({e.get('careers') or 'no link'}). Adding it still gives LinkedIn links:  add \"{e['name']}\"")
            continue
        close = difflib.get_close_matches(norm_name(name), list(directory), n=3, cutoff=0.75)
        if close:
            print(f"{name}: not built in. Did you mean: {', '.join(directory[c]['name'] for c in close)}?")
        hits = guess_boards(name)
        if not hits:
            print(f"{name}: no job board found automatically. Get one job link from {name}'s careers "
                  f"site (click a job, then Apply), then run:  add \"{name}\" --url \"<link>\"")
        for h in hits[:3]:
            print(f"{name}: possible match on {h['ats'].title()} with {h['count']} open jobs, for example:")
            for t, l in h["sample"]:
                print(f"    - {t}" + (f" ({l})" if l else ""))
            print(f"  It may be a different company with the same name. If it's right:  "
                  f"add \"{name}\" --url {h['url']}")


def cmd_remove(args, cfg):
    gone = {norm_name(n) for n in split_names(args.company)}
    before = len(cfg["companies"])
    cfg["companies"] = [c for c in cfg["companies"] if norm_name(c["name"]) not in gone]
    save_json(CONFIG_PATH, cfg)
    print(f"Removed {before - len(cfg['companies'])} compan{'y' if before - len(cfg['companies']) == 1 else 'ies'}.")


def cmd_companies(args, cfg):
    if not cfg["companies"]:
        print("No companies yet. Add some with:  add Google, Amazon, Stripe")
    for c in cfg["companies"]:
        how = detect_source(company_urls(c)[0])["label"] if company_urls(c) else "LinkedIn links only"
        print(f"  {c['name']:30} {how}")


SETUP_FLAGS = ("role", "exp", "loc", "college", "companies", "background")


def setup_from_flags(args, cfg):
    """Setup in one line (for scripts and AI assistants), e.g.
    setup --role 1 --exp fresher --loc india --college "NIT Trichy" --companies "Google, Amazon" --background yes"""
    p = dict(cfg.get("profile") or {})
    if args.role:
        p["roles"], p["role_label"] = parse_roles(args.role)
    if args.exp:
        level = parse_level(args.exp)
        if not level:
            print(f"Unknown --exp '{args.exp}'. Use one of: {', '.join(LEVEL_ORDER)}")
            return False
        p["level"] = level
    if args.loc is not None:
        p["locations"] = parse_locations(args.loc)
    if args.college is not None:
        p["college"] = args.college.strip()
    p.setdefault("roles", ROLE_PRESETS[0][1])
    p.setdefault("role_label", ROLE_PRESETS[0][2])
    p.setdefault("level", "fresher")
    p.setdefault("locations", ["india"])
    p.setdefault("college", "")
    cfg["profile"] = p
    save_json(CONFIG_PATH, cfg)
    level = LEVELS.get(p["level"], LEVELS["any"])["label"]
    print(f"Saved: {p['role_label']} roles, {level}, in {', '.join(p['locations']) or 'anywhere'}"
          + (f", college {p['college']}." if p["college"] else "."))
    if args.companies:
        add_companies(split_names([args.companies]), cfg)
    if args.background == "yes":
        if cfg["companies"]:
            cmd_install(args, cfg)
        else:
            print("Background checks not set up: add companies first.")
    return True


def cmd_setup(args, cfg):
    if any(getattr(args, k, None) is not None for k in SETUP_FLAGS):
        if setup_from_flags(args, cfg) and cfg["companies"]:
            print("\nHere's what was posted recently:\n")
            args.days = 3650
            args.no_open = getattr(args, "no_open", False)
            cmd_today(args, cfg)
        return
    p = cfg.get("profile") or {}
    print("\nJob Alert setup. Press Enter to accept the answer in [brackets].\n")
    print("1) What kind of role do you want?")
    for i, (label, _, _) in enumerate(ROLE_PRESETS, 1):
        print(f"   {i}. {label}")
    roles, label = parse_roles(ask("   Pick numbers (e.g. 1 or 1,2) or type your own keywords", "1"))
    print("\n2) How much work experience do you have?")
    for i, key in enumerate(LEVEL_ORDER, 1):
        print(f"   {i}. {LEVELS[key]['label']}")
    default_level = str(LEVEL_ORDER.index(p["level"]) + 1) if p.get("level") in LEVEL_ORDER else "2"
    level = None
    while not level:
        level = parse_level(ask("   Pick a number", default_level))
    print("\n3) Where? Type cities separated by commas, e.g. bangalore, hyderabad, remote.")
    print("   'india' means anywhere in India.")
    locs = ask("   Locations", ", ".join(p.get("locations") or ["india"]))
    locations = parse_locations(locs)
    print("\n4) Your college name, to find alumni who work there (optional).")
    college = ask("   College", p.get("college", ""))
    cfg["profile"] = {"roles": roles, "role_label": label, "level": level,
                      "locations": locations, "college": college}
    save_json(CONFIG_PATH, cfg)

    print("\n5) Which companies? Separate with commas, e.g. Google, Amazon, NVIDIA, Stripe")
    have = ", ".join(c["name"] for c in cfg["companies"])
    if have:
        print(f"   You already watch: {have}")
    names = ask("   Companies to add")
    if names:
        add_companies(split_names([names]), cfg)

    n = cfg["notify"]
    if not n.get("ntfy_topic") and ask_yes("\n6) Also get alerts on your phone? (uses the free ntfy app)", False):
        n["ntfy_topic"] = "jobs-" + "".join(random.choice(string.ascii_lowercase + string.digits) for _ in range(12))
        save_json(CONFIG_PATH, cfg)
        print("   Install 'ntfy' from the App Store or Play Store, tap +, and subscribe to:")
        print(f"      {n['ntfy_topic']}")
        input("   Press Enter once you've subscribed, and I'll send a test alert...")
        try:
            notify_ntfy(n["ntfy_topic"], "Job Alert is set up", "You'll get new jobs here.", "https://ntfy.sh")
        except Exception as e:
            print(f"   (couldn't send the test: {e})")

    if cfg["companies"] and ask_yes("\n7) Check every 30 minutes in the background and alert you about new jobs?", True):
        cmd_install(args, cfg)

    print("\nAll set. Here's what was posted recently:\n")
    args.days = getattr(args, "days", 3650) or 3650
    args.no_open = getattr(args, "no_open", False)
    cmd_today(args, cfg)
    print("\nNext time, just run the script again to see today's jobs.")


# --------------------------------------------------------------------------- #
# Background checks (launchd on Mac, Task Scheduler on Windows, cron on Linux).
# The script is copied to the data folder so it keeps working if the
# downloaded folder is moved, and so macOS lets the background job read it.
# --------------------------------------------------------------------------- #
PLIST = os.path.expanduser("~/Library/LaunchAgents/com.jobalert.check.plist")
TASK = "JobAlert"


def cmd_install(args, cfg):
    app = os.path.join(DATA_DIR, "app")
    os.makedirs(app, exist_ok=True)
    script = os.path.join(app, "job_alert.py")
    if os.path.abspath(__file__) != script:
        shutil.copy2(os.path.abspath(__file__), script)
        if os.path.exists(os.path.join(HERE, "companies.json")):
            shutil.copy2(os.path.join(HERE, "companies.json"), os.path.join(app, "companies.json"))
    mins = min(59, max(10, int(cfg.get("check_every_minutes", 30))))
    system = platform.system()
    # A stable path (e.g. /opt/homebrew/bin/python3) survives Python upgrades better.
    py = sys.executable if system == "Windows" else (shutil.which("python3") or sys.executable)
    if system == "Darwin":
        plist = f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>com.jobalert.check</string>
  <key>ProgramArguments</key><array>
    <string>{html.escape(py)}</string><string>{html.escape(script)}</string><string>run</string>
  </array>
  <key>StartInterval</key><integer>{mins * 60}</integer>
  <key>RunAtLoad</key><false/>
  <key>WorkingDirectory</key><string>{html.escape(app)}</string>
  <key>StandardOutPath</key><string>{html.escape(os.path.join(DATA_DIR, 'background.txt'))}</string>
  <key>StandardErrorPath</key><string>{html.escape(os.path.join(DATA_DIR, 'background.txt'))}</string>
</dict></plist>
"""
        os.makedirs(os.path.dirname(PLIST), exist_ok=True)
        subprocess.run(["launchctl", "unload", PLIST], capture_output=True)
        with open(PLIST, "w", encoding="utf-8") as f:
            f.write(plist)
        r = subprocess.run(["launchctl", "load", "-w", PLIST], capture_output=True, text=True)
        ok = r.returncode == 0
    elif system == "Windows":
        pyw = os.path.join(os.path.dirname(py), "pythonw.exe")
        exe = pyw if os.path.exists(pyw) else py
        r = subprocess.run(["schtasks", "/Create", "/F", "/SC", "MINUTE", "/MO", str(mins), "/TN", TASK,
                            "/TR", f'"{exe}" "{script}" run'], capture_output=True, text=True)
        ok = r.returncode == 0
    else:
        line = f"*/{mins} * * * * \"{py}\" \"{script}\" run >> \"{os.path.join(DATA_DIR, 'background.txt')}\" 2>&1 # job-alert"
        cur = subprocess.run(["crontab", "-l"], capture_output=True, text=True)
        lines = [l for l in (cur.stdout if cur.returncode == 0 else "").splitlines() if "# job-alert" not in l]
        r = subprocess.run(["crontab", "-"], input="\n".join(lines + [line]) + "\n", capture_output=True, text=True)
        ok = r.returncode == 0
    if ok:
        print(f"   Done. Your computer will check every {mins} minutes while it's on, "
              f"and pop up an alert for new jobs.")
        print(f"   Every alert is also saved in {ALERTS_HTML}")
    else:
        print(f"   Couldn't set up background checks ({(r.stderr or '').strip()}).")
        print("   Instead, keep a window open running:  python3 job_alert.py watch")


def cmd_uninstall(args, cfg):
    system = platform.system()
    if system == "Darwin":
        subprocess.run(["launchctl", "unload", PLIST], capture_output=True)
        if os.path.exists(PLIST):
            os.remove(PLIST)
    elif system == "Windows":
        subprocess.run(["schtasks", "/Delete", "/F", "/TN", TASK], capture_output=True)
    else:
        cur = subprocess.run(["crontab", "-l"], capture_output=True, text=True)
        if cur.returncode == 0:
            lines = [l for l in cur.stdout.splitlines() if "# job-alert" not in l]
            subprocess.run(["crontab", "-"], input="\n".join(lines) + "\n", capture_output=True, text=True)
    print("Background checks stopped.")


def cmd_test_notify(args, cfg):
    job = mkjob("test", "Software Engineer (test alert)", "Bengaluru", "https://example.com", age_days=0)
    send_alerts(cfg, "Test Company", [job], people_links("Test Company", cfg.get("profile") or {}))
    print("Sent. If nothing popped up: on a Mac, allow notifications for 'Script Editor' in "
          "System Settings > Notifications; on Windows, check that Focus / Do Not Disturb is off.")


def main():
    if sys.stdout is not None:
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    parser = argparse.ArgumentParser(description="See jobs posted today, with apply and referral links.")
    sub = parser.add_subparsers(dest="cmd")
    s = sub.add_parser("search", help="one-off search, e.g. search Akamai --exp fresher")
    s.add_argument("company", nargs="+")
    s.add_argument("--role", help="keywords, comma separated (default: your setup, or software engineer)")
    s.add_argument("--exp", help="intern, fresher, 1-3, 3-6, 6+ or any")
    s.add_argument("--loc", help="cities, comma separated (default india = anywhere in India; 'anywhere' = no filter)")
    for p in (s, sub.add_parser("today", help="jobs posted recently at the companies you watch")):
        p.add_argument("--days", type=int, default=3650, help="how many days back to look (default: all open jobs)")
        p.add_argument("--no-open", action="store_true", help="don't open the results in the browser")
    st = sub.add_parser("setup", help="answer the setup questions, or give the answers as options")
    st.add_argument("--role", help="menu numbers (e.g. 1 or 1,2) or your own keywords, comma separated")
    st.add_argument("--exp", help="intern, fresher, 1-3, 3-6, 6+ or any")
    st.add_argument("--loc", help="cities, comma separated (india = anywhere in India; 'anywhere' = no filter)")
    st.add_argument("--college", help="for LinkedIn alumni searches")
    st.add_argument("--companies", help="comma separated, e.g. \"Google, Amazon, NVIDIA\"")
    st.add_argument("--background", choices=["yes", "no"], help="check every 30 min and pop up alerts")
    st.add_argument("--no-open", action="store_true", help="don't open the results in the browser")
    a = sub.add_parser("add", help="start watching companies")
    a.add_argument("company", nargs="+")
    a.add_argument("--url", help="a job link from the company's careers site (for one company)")
    sub.add_parser("find", help="look a company up without changing anything").add_argument("company", nargs="+")
    sub.add_parser("remove").add_argument("company", nargs="+")
    for name in ("companies", "install", "uninstall", "run", "watch", "test-notify"):
        sub.add_parser(name)
    args = parser.parse_args()
    cfg = load_config()

    cmd = args.cmd
    if cmd is None:
        cmd = "today" if cfg.get("profile") and cfg.get("companies") else "setup"
        args.days, args.no_open = 3650, False
    if cmd in ("today", "run", "watch") and not cfg.get("profile"):
        if not interactive():
            log("Not set up yet. Run the script in a terminal first.")
            return
        cmd = "setup"
        args.days, args.no_open = 3650, False
    commands = {"search": cmd_search, "today": cmd_today, "add": cmd_add, "find": cmd_find, "remove": cmd_remove,
                "companies": cmd_companies, "setup": cmd_setup, "install": cmd_install,
                "uninstall": cmd_uninstall, "run": cmd_run, "watch": cmd_watch,
                "test-notify": cmd_test_notify}
    try:
        commands[cmd](args, cfg)
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
