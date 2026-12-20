# Job Hustle

**One command to scan 145+ tech companies, startups, and LinkedIn Jobs—with live browser filters and instant referral links.**

![Job Hustle UI](ui-preview.jpg)

> **[Watch the Walkthrough Video (`job-hustle-demo.mp4`)](job-hustle-demo.mp4)**

---

## Why Job Hustle?

Most openings get flooded within days. **Job Hustle** runs locally on your machine with zero external Python dependencies and pulls live roles straight from company career portals—so you can filter, apply, and message alumni/recruiters on **day one**.

- **145+ Built-in Companies + LinkedIn Jobs:** Scans top tech giants, startups, and LinkedIn in one sweep.
- **Interactive Web Portal:** Filter in real time by **Role**, **Experience**, **City**, **Remote-only**, **Internships-only**, or **Keyword**, with 100-per-page pagination.
- **Referral Shortcuts:** Every company card includes direct LinkedIn search links for your **college alumni**, **employees in your target roles**, and **recruiters**.
- **Background Alerts:** Checks every 30 minutes and pops up desktop notifications when new roles drop.

---

## How It Works

1. **Discover & Fetch:** `job_alert.py` reads your watchlist from `companies.json` (plus **LinkedIn Jobs**) and queries each company's ATS API or career page in parallel—falling back to headless Chrome for JavaScript-rendered startup websites.
2. **Track Seen Roles:** `storage.py` saves seen job IDs locally in `~/.job-alert/state.json` so background checks only alert you on brand-new postings.
3. **Render the Portal:** `ui_renderer.py` builds a self-contained static web page (`~/.job-alert/results.html`) with client-side **Role**, **Experience**, **City**, **Remote**, **Internship**, and **Keyword** filters plus 100-per-page pagination.
4. **Apply & Get Referred:** Every job links straight to the company's official application page, while each company card includes LinkedIn referral searches for your college alumni, peers in your target roles, and recruiters.

---

## Quick Start

**Requirements:** Python 3 (built-in on macOS; install from [python.org](https://www.python.org/downloads/) on Windows with *"Add python.exe to PATH"* checked).

```bash
git clone https://github.com/shiva119127/job-search.git
cd job-search
python3 job_alert.py
```

On first launch, **Job Hustle** asks **3 quick questions**:
1. **Your college name** *(used only for LinkedIn alumni referral links)*
2. **Roles you're interested in** *(supports multiple, comma-separated — e.g. `Software Engineer, AI/ML, Product Manager`)*
3. **Enable 30-minute background alerts?** *(Y/n)*

It then loads every company from `companies.json` (plus **LinkedIn Jobs**) and opens your browser with all open roles ready to filter.

---

## Supported Platforms

- **ATS & Job Boards:** Workday, Greenhouse, Lever, Ashby, SmartRecruiters, Oracle Recruiting, Rippling ATS, Recruitee, Workable, Amazon Jobs, Google Careers, and **LinkedIn Jobs**.
- **Custom Startup Sites:** Independent career pages are supported automatically via the generic scraper with headless Chrome DOM rendering.

---

## CLI Commands

Use `python3` on macOS/Linux or `python` on Windows:

| Command | Description |
|---|---|
| `python3 job_alert.py` | Fetch all open jobs and open the web portal |
| `python3 job_alert.py search "Goldman Sachs" --exp fresher` | Run a targeted search for one company |
| `python3 job_alert.py add Rubrik, Zscaler` | Add companies to your watchlist |
| `python3 job_alert.py add Offlyn --url https://offlyn.life/` | Add a custom startup career page |
| `python3 job_alert.py remove Rubrik` | Remove a company from your watchlist |
| `python3 job_alert.py today --days 7` | Limit results to the past 7 days |
| `python3 job_alert.py uninstall` | Stop the 30-minute background scheduler |
| `python3 job_alert.py test-notify` | Send a test desktop notification |

---

## Architecture

- `job_alert.py` — CLI, ATS/LinkedIn scrapers, notifications, and scheduler
- `ui_renderer.py` — Web UI HTML/CSS/JS generator, filters, and pagination
- `storage.py` — Local config and state persistence (`~/.job-alert/`)
- `companies.json` — Directory of 145+ companies and LinkedIn Jobs
- `make_demo_video.py` — Script to generate a narrated MP4 walkthrough

---

## Notes

- Config, logs, and generated pages (`results.html`, `alerts.html`) live in `~/.job-alert/`.
- Workday-hosted boards throttle heavy traffic; any rate-limited companies are retried automatically on the next check.
- On macOS, ensure notifications are allowed for **Script Editor** in **System Settings → Notifications**.

---

## Contact & Feedback

- **Email:** [shiva.119127@gmail.com](mailto:shiva.119127@gmail.com?subject=Job%20Hustle%20-%20Improvement%20Suggestion)
- **LinkedIn:** [shivamsingh2729](https://www.linkedin.com/in/shivamsingh2729/)
- **Instagram:** [@mainkiskahun](https://www.instagram.com/mainkiskahun/)
