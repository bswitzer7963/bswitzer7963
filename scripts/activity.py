"""Draws the streak + activity panel and adds the glitch effect to the snake.

Runs inside .github/workflows/profile.yml. Standard library only.
Needs two environment variables: GITHUB_TOKEN and GITHUB_USER.
"""
import json
import os
import random
import re
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "generated"
FONT = (ROOT / "scripts" / "font.css").read_text().strip()
THEMES = {"dark": ("#000", "#fff"), "light": ("#fff", "#000")}

QUERY = """query($login:String!){user(login:$login){contributionsCollection{
contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}}}}"""


def fetch_calendar(user, token):
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": user}}).encode(),
        headers={"Authorization": f"bearer {token}", "User-Agent": user},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        body = json.load(response)
    if body.get("errors"):
        raise RuntimeError(body["errors"])
    return body["data"]["user"]["contributionsCollection"]["contributionCalendar"]


def streaks(counts):
    """Return (current, longest). A quiet day so far today doesn't end the current streak."""
    longest = run = 0
    for count in counts:
        run = run + 1 if count else 0
        longest = max(longest, run)
    past = counts[:-1] if counts and counts[-1] == 0 else counts
    current = 0
    for count in reversed(past):
        if not count:
            break
        current += 1
    return current, longest


def diagonal_slices(width, height, x0=0, y0=0, count=8, amp=6, seconds=8, seed=2, fade=False):
    """Clip paths + CSS that cut the group #q into diagonal strips and jolt each one in bursts."""
    rng = random.Random(seed)
    slant = height * 0.6
    step = (width + slant) / count
    clips, css, uses = "", "", ""
    for i in range(count):
        left = x0 - slant + i * step - (60 if i == 0 else 0)
        right = x0 - slant + (i + 1) * step + (60 if i == count - 1 else 0.3)
        top, bottom = y0 - 20, y0 + height + 20
        clips += (f'<clipPath id="q{i}"><path d="M{left + slant:.1f} {top}L{right + slant:.1f} {top}'
                  f'L{right:.1f} {bottom}L{left:.1f} {bottom}Z"/></clipPath>')
        frames, at = "0%{transform:none;opacity:1}", rng.uniform(6, 25)
        for _ in range(3):
            for _ in range(3):
                shift = rng.uniform(0.3, 1) * amp * rng.choice((-1, 1))
                dim = f";opacity:{rng.uniform(.25, .8):.2f}" if fade else ""
                frames += f"{at:.1f}%{{transform:translate({-shift * .55:.1f}px,{shift:.1f}px){dim}}}"
                at += rng.uniform(1.2, 2.2)
            frames += f"{at:.1f}%{{transform:none;opacity:1}}"
            at += rng.uniform(14, 22)
        css += f"@keyframes q{i}{{{frames}}}.q{i}{{animation:q{i} {seconds}s steps(1) infinite}}"
        uses += f'<g clip-path="url(#q{i})"><g class="q{i}"><use href="#q"/></g></g>'
    return clips, css, uses


def activity_svg(calendar, theme):
    bg, fg = THEMES[theme]
    weeks = [w["contributionDays"] for w in calendar["weeks"]]
    counts = [d["contributionCount"] for w in weeks for d in w]
    totals = [sum(d["contributionCount"] for d in w) for w in weeks]
    current, longest = streaks(counts)
    rng = random.Random(1)
    width, height, rows = 846, 270, 12
    left, base, dx, dy = 230, 222, 11, 13
    peak = max(totals + [1])

    stats = ""
    for i, (value, label) in enumerate((
        (calendar["totalContributions"], "contributions, 1 yr"),
        (current, "day current streak"),
        (longest, "day longest streak"),
    )):
        y = 76 + i * 62
        stats += (f'<text x="24" y="{y}" font-size="34">{value}</text>'
                  f'<text x="24" y="{y + 19}" font-size="15" opacity=".65">{label}</text>')

    bars, months, last_month, last_x = "", "", None, -99
    for x, (week, total) in enumerate(zip(weeks, totals)):
        px = left + x * dx
        filled = max(1, round((total / peak) ** 0.6 * rows)) if total else 0
        column = "".join(
            f'<tspan x="{px}" y="{base - r * dy}">{rng.choice("#%@8$") if r < filled - 1 else "+"}</tspan>'
            for r in range(filled)) or f'<tspan x="{px}" y="{base}" opacity=".35">.</tspan>'
        bars += f'<text class="c" font-size="15" style="animation-delay:{x * .03:.2f}s">{column}</text>'
        month = date.fromisoformat(week[0]["date"]).strftime("%b").lower()
        if month != last_month and x - last_x > 3 and x < len(weeks) - 2:
            months += f'<text x="{px}" y="{base + 24}" font-size="14" opacity=".65">{month}</text>'
            last_x = x
        last_month = month

    clips, css, uses = diagonal_slices(width, height)
    label = (f"{calendar['totalContributions']} contributions in the last year, current streak "
             f"{current} days, longest streak {longest} days")
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img" aria-label="{label}">
<title>{label}</title>
<style>{FONT}
text{{font-family:U,'Ubuntu Mono',Menlo,Consolas,monospace;font-weight:700;fill:{fg}}}
.c{{animation:c .4s steps(3) both}}@keyframes c{{from{{opacity:0;transform:translate(-14px,14px)}}}}
{css}
@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}
</style>
<defs>{clips}<g id="q">{stats}{bars}{months}</g></defs>
<rect x=".5" y=".5" width="{width - 1}" height="{height - 1}" rx="6" fill="{bg}" stroke="{fg}" stroke-opacity=".35"/>
<text x="24" y="28" font-size="15" opacity=".65">$ git log --since="1 year ago" | ./plot --weekly</text>
<path d="M205 52V246" stroke="{fg}" stroke-opacity=".35"/>
{uses}
</svg>
'''


def glitch_snake(path, theme):
    """Wrap the generated snake in a panel and slice it with the same diagonal glitch."""
    svg = path.read_text()
    if 'id="q"' in svg:
        return
    bg, fg = THEMES[theme]
    x, y, width, height = (float(n) for n in re.search(r'viewBox="([^"]+)"', svg).group(1).split())
    clips, css, uses = diagonal_slices(width, height, x, y, amp=8, seconds=9, seed=5, fade=True)
    head, rest = svg.split("</style>", 1)
    body = rest.rsplit("</svg>", 1)[0]
    path.write_text(
        f'{head}{css}@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style>'
        f'<defs>{clips}<g id="q">{body}</g></defs>'
        f'<rect x="{x + .5}" y="{y + .5}" width="{width - 1}" height="{height - 1}" rx="6" fill="{bg}" stroke="{fg}" stroke-opacity=".35"/>'
        f'{uses}</svg>\n')


def main():
    calendar = fetch_calendar(os.environ["GITHUB_USER"], os.environ["GITHUB_TOKEN"])
    OUT.mkdir(parents=True, exist_ok=True)
    for theme in THEMES:
        (OUT / f"activity-{theme}.svg").write_text(activity_svg(calendar, theme))
        glitch_snake(OUT / f"snake-{theme}.svg", theme)


if __name__ == "__main__":
    main()
