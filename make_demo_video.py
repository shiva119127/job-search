#!/usr/bin/env python3
"""Generate a narrated Job Hustle demo video (MP4) using headless Chrome, macOS say, and ffmpeg."""
import argparse
import os
import subprocess
import tempfile

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
DEFAULT_RESULTS = os.path.join(os.path.expanduser("~"), ".job-alert", "results.html")

SLIDES = [
    {
        "id": "01_intro",
        "text": "Welcome to Job Hustle. A zero-setup job discovery portal that scans over 145 top tech companies and LinkedIn Jobs in one place.",
        "kind": "card",
        "title": "Job Hustle",
        "heading": "145+ Companies & LinkedIn Jobs.<br>All in one place.",
        "sub": "No accounts. No manual setup. Just open and filter.",
        "badge": "DEMO WALKTHROUGH",
    },
    {
        "id": "02_terminal",
        "text": "Getting started takes one command. Clone the repository and run python3 job_alert.py. Answer three quick questions and it automatically scans every company for you.",
        "kind": "terminal",
        "cmd": "git clone https://github.com/shiva119127/job-search.git\ncd job-search\npython3 job_alert.py",
        "out": "Checking Swiggy... 137 matching job(s)\nChecking Stripe... 741 matching job(s)\nChecking OpenAI... 904 matching job(s)\nChecking Rippling... 432 matching job(s)\nChecking LinkedIn Jobs... 1212 matching job(s)\n\n14589 open job(s) fetched. Opening Job Hustle...",
    },
    {
        "id": "03_portal",
        "text": "Your browser opens directly to Job Hustle, showing all open company roles by default, 100 jobs at a time with Load More pagination.",
        "kind": "results",
        "js": "",
    },
    {
        "id": "04_filters",
        "text": "Use the floating filter card to narrow down by Role, Experience, or Location. Let's filter for Product and Growth roles with Internships only.",
        "kind": "results",
        "js": "fRole.value='product'; tIntern.checked=true; applyFilters(true);",
    },
    {
        "id": "05_city_search",
        "text": "You can also filter by city, like Bangalore, or search by any keyword in real time.",
        "kind": "results",
        "js": "fLoc.value='Bangalore'; q.value='Product'; applyFilters(true);",
    },
    {
        "id": "06_linkedin",
        "text": "Want to see LinkedIn listings? Click the LinkedIn Jobs tab at the top to switch views instantly, with all the same filters.",
        "kind": "results",
        "js": "document.querySelector(\".hero-tab[data-tab='linkedin']\").click();",
    },
    {
        "id": "06b_apply_form",
        "text": "When you find a role you like, click Apply to open the official application form directly.",
        "kind": "apply_clip",
    },
    {
        "id": "06c_referrals",
        "text": "Right below each company's jobs, use the LinkedIn referral buttons to find college alumni, peers in your role, and recruiters, and send a quick note with the job link.",
        "kind": "results",
        "js": "const p = document.querySelector('.people'); if (p) p.scrollIntoView({block:'center'});",
    },
    {
        "id": "07_outro",
        "text": "Click Apply on any role, ask for referrals, or click Need Improvement to send feedback. Happy job hunting!",
        "kind": "card",
        "title": "Job Hustle",
        "heading": "Apply on day one.<br>Get referred faster.",
        "sub": "Feedback: shiva.119127@gmail.com  •  github.com/shiva119127/job-search",
        "badge": "START HUSTLING",
    },
]


def render_html_to_png(html_str, png_path):
    html_path = png_path.replace(".png", ".html")
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(html_str)
    subprocess.run([
        CHROME, "--headless", "--disable-gpu", "--no-sandbox",
        "--window-size=1440,900", f"--screenshot={png_path}", f"file://{html_path}"
    ], check=True, capture_output=True)


def make_card_html(s):
    return f"""<!DOCTYPE html><html><head><meta charset='utf-8'><style>
    body{{margin:0;height:100vh;display:flex;align-items:center;justify-content:center;
         background:linear-gradient(180deg,#F2C99A 0%,#DFD3C8 48%,#98BCE5 100%);
         font-family:-apple-system,BlinkMacSystemFont,'Inter',sans-serif;color:#111;text-align:center}}
    .box{{max-width:860px;padding:40px}}
    .badge{{display:inline-block;border:1.5px solid #111;padding:6px 16px;font-size:12px;font-weight:700;letter-spacing:.08em;margin-bottom:28px}}
    .brand{{font-family:Impact,'Arial Black',sans-serif;font-size:32px;margin-bottom:14px}}
    h1{{font-family:Georgia,serif;font-size:58px;font-weight:400;line-height:1.15;margin:0 0 22px}}
    p{{font-size:20px;color:#2D3748;margin:0}}
    </style></head><body><div class='box'>
    <div class='badge'>{s['badge']}</div>
    <div class='brand'>{s['title']}</div>
    <h1>{s['heading']}</h1>
    <p>{s['sub']}</p>
    </div></body></html>"""


def make_terminal_html(s):
    return f"""<!DOCTYPE html><html><head><meta charset='utf-8'><style>
    body{{margin:0;height:100vh;display:flex;align-items:center;justify-content:center;
         background:linear-gradient(180deg,#F2C99A 0%,#DFD3C8 48%,#98BCE5 100%);
         font-family:-apple-system,BlinkMacSystemFont,'Inter',sans-serif}}
    .term{{width:920px;background:#111827;color:#F9FAFB;border-radius:12px;box-shadow:0 24px 60px rgba(0,0,0,.3);overflow:hidden}}
    .bar{{background:#1F2937;padding:12px 16px;display:flex;gap:8px;align-items:center}}
    .dot{{width:12px;height:12px;border-radius:50%}}
    .r{{background:#EF4444}}.y{{background:#F59E0B}}.g{{background:#10B981}}
    .title{{margin-left:10px;color:#9CA3AF;font-size:13px;font-weight:600}}
    pre{{margin:0;padding:28px 32px;font-family:Menlo,Monaco,monospace;font-size:18px;line-height:1.6;white-space:pre-wrap}}
    .cmd{{color:#93C5FD}}
    .out{{color:#A7F3D0}}
    </style></head><body><div class='term'>
    <div class='bar'><span class='dot r'></span><span class='dot y'></span><span class='dot g'></span><span class='title'>Terminal — Job Hustle</span></div>
    <pre><span class='cmd'>$ {s['cmd']}</span>\n\n<span class='out'>{s['out']}</span></pre>
    </div></body></html>"""


def make_apply_placeholder_html():
    return """<!DOCTYPE html><html><head><meta charset='utf-8'><style>
    body{margin:0;height:100vh;display:flex;align-items:center;justify-content:center;
         background:linear-gradient(180deg,#F2C99A 0%,#DFD3C8 48%,#98BCE5 100%);
         font-family:-apple-system,BlinkMacSystemFont,'Inter',sans-serif;color:#111}
    .win{width:820px;background:#fff;border-radius:10px;box-shadow:0 24px 60px rgba(0,0,0,.18);overflow:hidden;border:1px solid #E5E7EB}
    .chrome{background:#F3F4F6;padding:10px 16px;display:flex;align-items:center;gap:10px;border-bottom:1px solid #E5E7EB;font-size:12px;color:#4B5563}
    .url{flex:1;background:#fff;padding:6px 12px;border-radius:6px;border:1px solid #D1D5DB}
    .form{padding:28px 36px}
    .tag{display:inline-block;background:#DCF5E4;color:#1D6B3B;font-size:11px;font-weight:700;padding:4px 10px;border-radius:4px;margin-bottom:10px}
    h2{margin:0 0 4px;font-size:22px}
    .sub{color:#6B7280;font-size:13px;margin:0 0 22px}
    .grid{display:grid;grid-template-columns:1fr 1fr;gap:14px;margin-bottom:14px}
    label{display:block;font-size:11px;font-weight:700;color:#4B5563;margin-bottom:5px;text-transform:uppercase}
    .inp{width:100%;padding:9px 12px;border:1px solid #D1D5DB;border-radius:6px;font-size:13px;background:#F9FAFB;box-sizing:border-box}
    .btn{margin-top:16px;width:100%;padding:12px;background:#111;color:#fff;border:0;border-radius:6px;font-size:14px;font-weight:700}
    </style></head><body><div class='win'>
    <div class='chrome'><span>&#128274;</span><div class='url'>jobs.smartrecruiters.com/swiggy/product-manager-apply</div></div>
    <div class='form'>
      <div class='tag'>OFFICIAL APPLICATION FORM</div>
      <h2>Associate Product Manager — Swiggy</h2>
      <p class='sub'>Bengaluru, India &middot; Full-time</p>
      <div class='grid'>
        <div><label>Full Name</label><div class='inp'>Your Name</div></div>
        <div><label>Email</label><div class='inp'>you@example.com</div></div>
      </div>
      <div class='grid'>
        <div><label>LinkedIn Profile</label><div class='inp'>linkedin.com/in/your-profile</div></div>
        <div><label>Resume / CV</label><div class='inp'>Resume.pdf (Attached)</div></div>
      </div>
      <button class='btn'>Submit Application &rarr;</button>
    </div></div></body></html>"""


def build_video(results_html, out_mp4, apply_clip=None, voice="Samantha", rate="185"):
    with open(results_html, "r", encoding="utf-8") as f:
        base_results_html = f.read()

    with tempfile.TemporaryDirectory() as tmp:
        clips = []
        for s in SLIDES:
            png_path = os.path.join(tmp, f"{s['id']}.png")
            aiff_path = os.path.join(tmp, f"{s['id']}.aiff")
            mp4_path = os.path.join(tmp, f"{s['id']}.mp4")

            subprocess.run(["say", "-v", voice, "-r", rate, "-o", aiff_path, s["text"]], check=True)
            dur = float(subprocess.check_output([
                "ffprobe", "-v", "error", "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1", aiff_path
            ]).decode().strip()) + 0.7

            if s["kind"] == "apply_clip" and apply_clip and os.path.exists(apply_clip):
                clip_dur = float(subprocess.check_output([
                    "ffprobe", "-v", "error", "-show_entries", "format=duration",
                    "-of", "default=noprint_wrappers=1:nokey=1", apply_clip
                ]).decode().strip())
                final_dur = max(dur, clip_dur)
                subprocess.run([
                    "ffmpeg", "-y", "-i", apply_clip, "-i", aiff_path,
                    "-vf", "scale=1440:900:force_original_aspect_ratio=decrease,pad=1440:900:(ow-iw)/2:(oh-ih)/2:color=white,fps=30,format=yuv420p,tpad=stop_mode=clone:stop_duration=10",
                    "-af", "apad", "-t", f"{final_dur:.2f}",
                    "-c:v", "libx264", "-preset", "fast", "-crf", "20",
                    "-c:a", "aac", "-ar", "44100", "-ac", "2", "-b:a", "192k", mp4_path
                ], check=True, capture_output=True)
            else:
                if s["kind"] == "card":
                    render_html_to_png(make_card_html(s), png_path)
                elif s["kind"] == "terminal":
                    render_html_to_png(make_terminal_html(s), png_path)
                elif s["kind"] == "apply_clip":
                    render_html_to_png(make_apply_placeholder_html(), png_path)
                else:
                    injected = base_results_html.replace("</body></html>", f"<script>{s['js']}</script></body></html>")
                    render_html_to_png(injected, png_path)

                subprocess.run([
                    "ffmpeg", "-y", "-loop", "1", "-i", png_path, "-i", aiff_path,
                    "-t", f"{dur:.2f}", "-vf", "scale=1440:900,fps=30,format=yuv420p",
                    "-c:v", "libx264", "-preset", "fast", "-crf", "20",
                    "-c:a", "aac", "-ar", "44100", "-ac", "2", "-b:a", "192k", "-shortest", mp4_path
                ], check=True, capture_output=True)

            clips.append(mp4_path)
            print(f"Built {s['id']}")

        concat_file = os.path.join(tmp, "concat.txt")
        with open(concat_file, "w") as f:
            for c in clips:
                f.write(f"file '{c}'\n")

        subprocess.run([
            "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", concat_file,
            "-c", "copy", out_mp4
        ], check=True, capture_output=True)
    print(f"Saved demo video to {out_mp4}")


def main():
    p = argparse.ArgumentParser(description="Generate a Job Hustle demo video (MP4).")
    p.add_argument("--results", default=DEFAULT_RESULTS, help="Path to results.html")
    p.add_argument("--out", default="job-hustle-demo.mp4", help="Output MP4 path")
    p.add_argument("--apply-clip", help="Optional screen recording (.mov/.mp4) for the Apply scene")
    p.add_argument("--voice", default="Samantha", help="macOS say voice (default: Samantha)")
    p.add_argument("--rate", default="185", help="Speech rate (default: 185)")
    args = p.parse_args()
    build_video(args.results, args.out, args.apply_clip, args.voice, args.rate)


if __name__ == "__main__":
    main()
