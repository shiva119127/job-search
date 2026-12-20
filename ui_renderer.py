"""HTML & CSS renderer for Job Hustle."""
import html
import os

FEEDBACK_EMAIL = "shiva.119127@gmail.com"


def _fmt_age(j):
    h = j.get("age_h")
    if h is None:
        return "date not shown"
    if h < 1:
        return "just now"
    if h < 24:
        return f"{int(h)}h ago"
    d = int(h // 24)
    return "yesterday" if d == 1 else f"{d} days ago"


def _exp_match(j, profile):
    y = j.get("min_years")
    if y is None:
        return True
    lvl = (profile or {}).get("level", "any")
    limits = {"intern": 0, "fresher": 1, "1-3": 3, "3-6": 6, "6+": 99}
    return y <= limits.get(lvl, 99)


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
    age = _fmt_age(j)
    tags = f'<span class="tag">{e(age)}</span>'
    yrs = j.get("min_years")
    if yrs is not None:
        cls = "tag" if _exp_match(j, profile) else "tag y"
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
             f"<div class='brand'>Job Hustle</div>"
             f"<div class='nav-right'>"
             f"<a class='nav-link' href='https://www.linkedin.com/in/shivamsingh2729/' target='_blank' rel='noopener'>LinkedIn</a>"
             f"<a class='nav-link' href='https://www.instagram.com/mainkiskahun/' target='_blank' rel='noopener'>Instagram</a>"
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
</script><footer class="footer">Built by Shivam Singh &middot; <a href="https://www.linkedin.com/in/shivamsingh2729/" target="_blank" rel="noopener">LinkedIn</a> &middot; <a href="https://www.instagram.com/mainkiskahun/" target="_blank" rel="noopener">Instagram</a> &middot; <a href="mailto:""" + FEEDBACK_EMAIL + """?subject=Job%20Hustle%20-%20Improvement%20Suggestion">Need Improvement? Mail me</a></footer></main></body></html>""")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write("".join(parts))

