# Job Hustle

A personal job-hunting portal with a sunset-gradient web UI. Clone and run it once—no setup questions asked—and it scans 145+ companies and LinkedIn Jobs directly, letting you filter everything live in your browser:

- the jobs they **posted today** that fit your role and experience, with the **Apply** link
- LinkedIn searches for **people at that company** to ask for a referral: alumni from your college, people in your role, and recruiters

Apply on day one, not three weeks later. Runs locally on your computer with zero accounts or external dependencies—just Python.

![Job Hustle UI](ui-preview.jpg)

> **[Watch the Demo Video (`job-hustle-demo.mp4`)](job-hustle-demo.mp4)**

## 0. Get this folder

On the GitHub page, click the green **Code** button, then **Download ZIP**, and unzip it. If you use git, you can also run `git clone` on the repository link instead.

**Shortcut:** if you use an AI coding assistant that runs on your computer, such as Claude Code or Codex, open this folder in it and say **"set this up for me"**. It asks you the questions in chat and does the rest. A chatbot in your browser can't do this, because it can't run anything on your computer.

## 1. Install Python (skip if you have it)

- **Windows:** download it from [python.org/downloads](https://www.python.org/downloads/). In the installer, **tick "Add python.exe to PATH"**.
- **Mac:** Python is usually already there. If not, download it from [python.org/downloads](https://www.python.org/downloads/).

## 2. Start it

Open Terminal in this folder and run:

```bash
python3 job_alert.py
```

When you run **Job Hustle** for the first time, it automatically loads all companies from `companies.json` (including **LinkedIn Jobs**) and opens your browser with interactive filters:

1. **Company Jobs / LinkedIn Jobs** tabs
2. **Search by title** + **Roles**, **Experience**, and **Locations** filters
3. **Remote jobs only** & **Internships only** toggles
4. **100-per-page Load More** pagination and **LinkedIn referral** buttons for alumni, peers, and recruiters

## Getting a referral

Each company has buttons that open LinkedIn searches:

- **Alumni from your college** who work there. These are your best bet.
- **People in your role** at that company
- **Recruiters** at that company

Pick 2 or 3 people. Send a short connection note: who you are, the exact job link, and one line on why you fit. Do it the same day the job is posted.

## Which companies work?

## Which companies & platforms work?

**145+ companies** are built into `companies.json` (plus **LinkedIn Jobs**), including Google, Amazon, NVIDIA, Salesforce, Adobe, Intel, JPMorgan, Oracle, PayPal, Visa, Cisco, Mastercard, Target, Stripe, Databricks, Rippling, Swiggy, PhonePe, Razorpay, Meesho, CRED, Paytm, Lenskart, Offlyn, and more.

- **Supported ATS & job boards:** Workday, Greenhouse, Lever, Ashby, SmartRecruiters, Oracle Recruiting, Rippling ATS, Recruitee, Workable, Amazon Jobs, Google Careers, and **LinkedIn Jobs**.
- **Independent startup websites:** Any custom company career page is also supported via the generic scraper (with headless Chrome fallback for JS-rendered pages).
- **Add your own:** Run `python3 job_alert.py add "<Company>" --url "<careers-or-job-url>"` to add any company not in `companies.json`.

## More commands (optional)

On a Mac, type `python3`. On Windows, type `python`. Run these from this folder:

| Command | What it does |
|---|---|
| `python3 job_alert.py search Akamai --exp fresher` | One-off search for any company |
| `python3 job_alert.py today --days 7` | Jobs from the past week instead of today |
| `python3 job_alert.py add Rubrik, Zscaler` | Watch more companies |
| `python3 job_alert.py find Zepto` | Look up a company that isn't built in |
| `python3 job_alert.py add Zepto --url <job link>` | Watch it using a job link from its careers site |
| `python3 job_alert.py remove Rubrik` | Stop watching a company |
| `python3 job_alert.py setup` | Change your role, experience, cities or college |
| `python3 job_alert.py setup --role 1 --exp fresher --loc india --college "NIT Trichy" --companies "Google, Amazon" --background yes` | All the setup answers in one line |
| `python3 job_alert.py uninstall` | Stop the background checks |
| `python3 job_alert.py test-notify` | Send yourself a test alert |

Use quotes or commas for names with spaces: `search "Goldman Sachs"`.

## Good to know

- Your settings and alerts are saved in a folder called `.job-alert` in your home folder. Every alert you've received is listed, with links, in `.job-alert/alerts.html`.
- "Posted today" means roughly the last 24 hours. Some sites only give the date, so you may also see jobs from yesterday.
- **Workday** (used by NVIDIA, Walmart, Adobe and others) stops answering for a while if it gets too many requests from one internet connection. The script waits a few seconds between requests. If Workday still says "slow down", the script tries again at the next check, usually within the hour. The more Workday companies you watch, the more likely this is.
- The experience filter reads job titles and lines like "3+ years of experience". It isn't perfect, so if a job looks close, open it.
- On a Mac, if alerts don't pop up, allow notifications for **Script Editor** in System Settings > Notifications.

---

### Project Structure

- `job_alert.py` — CLI entrypoint, job-board scrapers, notifications, and background scheduler
- `ui_renderer.py` — Sunset-gradient HTML/CSS/JS UI, live filters, and pagination
- `storage.py` — Local configuration and state persistence (`~/.job-alert/`)
- `companies.json` — Directory of 145+ companies and LinkedIn Jobs (auto-synced via `DIRECTORY_URL`)

### Feedback & Connect

- **Suggestions / Bug Reports:** [shiva.119127@gmail.com](mailto:shiva.119127@gmail.com?subject=Job%20Hustle%20-%20Improvement%20Suggestion)
- **LinkedIn:** [shivamsingh2729](https://www.linkedin.com/in/shivamsingh2729/)
- **Instagram:** [@mainkiskahun](https://www.instagram.com/mainkiskahun/)
