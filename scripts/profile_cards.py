"""Draws the live cards for the profile README, each in a light and a dark version:

  activity-*.svg   contribution graph for the last 12 months
  languages-*.svg  languages across my public repositories, by code size

Run by .github/workflows/profile.yml with the workflow's built-in GITHUB_TOKEN, so nothing
depends on third-party card services. It reuses the drawing helpers and embedded fonts of
scripts/build_readme_art.py, so the cards match the rest of the art.

Usage: python3 scripts/profile_cards.py <output-folder>
Set MOCK_DATA=<file.json> to draw from saved data instead of calling GitHub.
"""
import datetime as dt
import json
import os
import sys
import urllib.request

from build_readme_art import THEMES, W, Svg, measure

USER = os.environ.get("GH_USER", "ShubhamY2712")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
SKIP_LANGUAGES = {"Jupyter Notebook"}  # notebooks are mostly output cells, so they would swamp the real code

QUERY = """
query($login: String!) {
  user(login: $login) {
    repositories(ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC, first: 100) {
      totalCount
      nodes { name languages(first: 10, orderBy: {field: SIZE, direction: DESC}) { edges { size node { name } } } }
    }
    contributionsCollection {
      contributionCalendar { totalContributions weeks { contributionDays { contributionCount date weekday } } }
    }
  }
}
"""

# Contribution ramp, from no activity to the busiest days. Rust, like the rest of the art.
RAMP = {
    "light": ["#F0ECE5", "#EBC6B2", "#D98E6E", "#B64927", "#7E2E16"],
    "dark": ["#1E242C", "#5A3A3E", "#94523F", "#E07A55", "#F4B79A"],
}
# Language colours: the portfolio palette first, then a quiet grey for everything else.
LANG = {
    "light": ["#B64927", "#0D1735", "#2F6B4F", "#D7BE93", "#7A8190", "#C9C2B6"],
    "dark": ["#E8845F", "#F2EEE6", "#6FB59E", "#C9A96E", "#9AA1AC", "#5B636E"],
}


def fetch() -> dict:
    """Ask the GitHub GraphQL API for everything the cards show."""
    if os.environ.get("MOCK_DATA"):
        return json.load(open(os.environ["MOCK_DATA"]))
    body = json.dumps({"query": QUERY, "variables": {"login": USER}}).encode()
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=body,
        headers={"Authorization": f"bearer {TOKEN}", "Content-Type": "application/json", "User-Agent": USER},
    )
    with urllib.request.urlopen(req, timeout=30) as res:
        payload = json.load(res)
    if payload.get("errors") or not payload.get("data", {}).get("user"):
        raise SystemExit(f"GitHub API error: {payload.get('errors')}")
    return payload["data"]["user"]


# ---------- contribution graph ----------

def streaks(days: list) -> tuple:
    """Longest run of active days, and the run that ends today (or yesterday, if today is still empty)."""
    longest = run = 0
    for d in days:
        run = run + 1 if d["contributionCount"] else 0
        longest = max(longest, run)
    current = 0
    tail = days[:-1] if days and not days[-1]["contributionCount"] else days
    for d in reversed(tail):
        if not d["contributionCount"]:
            break
        current += 1
    return longest, current


def levels(days: list) -> dict:
    """Five shades, split at the quartiles of the active days, the way GitHub's own graph does."""
    counts = sorted(d["contributionCount"] for d in days if d["contributionCount"])
    if not counts:
        return {}
    q = [counts[min(len(counts) - 1, int(len(counts) * p))] for p in (0.25, 0.5, 0.75)]
    return {d["date"]: (0 if not d["contributionCount"] else 1 + sum(d["contributionCount"] > x for x in q)) for d in days}


def activity_card(user: dict, t: dict, theme: str) -> Svg:
    cal = user["contributionsCollection"]["contributionCalendar"]
    weeks = cal["weeks"][-53:]
    days = [d for w in weeks for d in w["contributionDays"]]
    shade = levels(days)
    longest, current = streaks(days)
    total = cal["totalContributions"]
    ramp = RAMP[theme]

    cell, gap = 13, 3
    step = cell + gap
    x0 = W - len(weeks) * step + gap  # right-aligned, so the newest week sits at the edge
    y0 = 30
    label = (f"Contribution graph: {total:,} contributions in the last 12 months. "
             f"Longest streak {longest} days, current streak {current} days.")
    s = Svg(W, y0 + 7 * step + 48, label, t)
    for i, w in enumerate(weeks):  # month names, over the first week of each month
        first = dt.date.fromisoformat(w["contributionDays"][0]["date"])
        if first.day <= 7 and i < len(weeks) - 2:
            s.text(x0 + i * step, y0 - 10, first.strftime("%b"), "I", 15, 400, "soft")
    for row, name in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        s.text(x0 - 8, y0 + row * step + 10, name, "I", 14, 400, "soft", anchor="end")
    for i, w in enumerate(weeks):
        for d in w["contributionDays"]:
            s.add(f'<rect x="{x0 + i * step}" y="{y0 + d["weekday"] * step}" width="{cell}" height="{cell}" rx="3" fill="{ramp[shade.get(d["date"], 0)]}">'
                  f'<title>{d["contributionCount"]} on {d["date"]}</title></rect>')
    s.text(0, y0 + 7 * step + 36, f"{total:,} contributions in the last year  ·  longest streak {longest} days", "I", 19, 400, "soft")
    return s


# ---------- languages ----------

def language_totals(user: dict) -> tuple:
    totals: dict = {}
    repos = 0
    for repo in user["repositories"]["nodes"]:
        if repo["name"].lower() == USER.lower():
            continue  # the profile repo itself is only art and scripts
        edges = [e for e in repo["languages"]["edges"] if e["node"]["name"] not in SKIP_LANGUAGES]
        repos += bool(edges)
        for e in edges:
            totals[e["node"]["name"]] = totals.get(e["node"]["name"], 0) + e["size"]
    ranked = sorted(totals.items(), key=lambda kv: -kv[1])
    top, rest = ranked[:5], sum(v for _, v in ranked[5:])
    if rest:
        top.append(("Other", rest))
    return top, sum(totals.values()), repos


def languages_card(user: dict, t: dict, theme: str) -> Svg:
    langs, total, repos = language_totals(user)
    total = total or 1
    shares = [(name, size / total * 100) for name, size in langs]
    label = f"Languages across {repos} public repositories, by code size: " + ", ".join(f"{n} {p:.1f}%" for n, p in shares) + "."
    fs = 20  # large, because GitHub shrinks the card to about half on a phone
    entries = []
    for k, (name, pct) in enumerate(shares):
        nw, share = measure(name, "I", fs, 500), f"{pct:.1f}%"
        entries.append((k, name, share, nw, 20 + nw + 8 + measure(share, "I", fs, 400)))
    rows, row, used = [], [], 0  # wrap the legend onto a second row when it does not fit
    for e in entries:
        if row and used + e[4] > W:
            rows.append(row); row, used = [], 0
        row.append(e); used += e[4] + 34
    rows.append(row)
    s = Svg(W, 40 + 36 * len(rows), label, t)
    bh = 10  # one stacked bar, with a hairline gap between languages
    s.add(f'<clipPath id="bar"><rect width="{W}" height="{bh}" rx="5"/></clipPath><g clip-path="url(#bar)">')
    x = 0
    for k, (name, pct) in enumerate(shares):
        w = W * pct / 100
        s.add(f'<rect x="{x:.2f}" width="{max(w - 2, 1):.2f}" height="{bh}" fill="{LANG[theme][k]}"/>')
        x += w
    s.add("</g>")
    for r, row in enumerate(rows):
        cx, cy = 0, 50 + 36 * r
        for k, name, share, nw, ew in row:
            s.add(f'<circle cx="{cx + 6}" cy="{cy}" r="6" fill="{LANG[theme][k]}"/>')
            s.text(cx + 20, cy + 7, name, "I", fs, 500)
            s.text(cx + 20 + nw + 8, cy + 7, share, "I", fs, 400, "soft")
            cx += ew + 34
    return s


def main() -> None:
    out_dir = sys.argv[1] if len(sys.argv) > 1 else "dist"
    os.makedirs(out_dir, exist_ok=True)
    user = fetch()
    for theme, t in THEMES.items():
        cards = {"activity": activity_card(user, t, theme), "languages": languages_card(user, t, theme)}
        for name, svg in cards.items():
            with open(os.path.join(out_dir, f"{name}-{theme}.svg"), "w", encoding="utf-8") as f:
                f.write(svg.render())
    print("Wrote activity and languages cards to", out_dir)


if __name__ == "__main__":
    main()
