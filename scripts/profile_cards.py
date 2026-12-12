"""Draws the live cards for the profile README, each in a light and a dark version:

  stats-*.svg      build activity: commits, pull requests, issues, repos, contributions
  activity-*.svg   contribution graph for the last 12 months, with streaks
  languages-*.svg  languages across my public repositories, by code size

Run by .github/workflows/profile.yml with the workflow's built-in GITHUB_TOKEN, so nothing
depends on third-party card services. It reuses the drawing helpers and embedded fonts of
scripts/build_readme_art.py, so the cards match the rest of the Paper & Ink art.

Usage: python3 scripts/profile_cards.py <output-folder>
Set MOCK_DATA=<file.json> to draw from saved data instead of calling GitHub.
"""
import datetime as dt
import json
import os
import sys
import urllib.request

from build_readme_art import M, THEMES, W, Svg, measure

USER = os.environ.get("GH_USER", "ShubhamY2712")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
SKIP_LANGUAGES = {"Jupyter Notebook"}  # notebooks are mostly output cells, so they would swamp the real code

QUERY = """
query($login: String!) {
  user(login: $login) {
    pullRequests { totalCount }
    issues { totalCount }
    repositories(ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC, first: 100) {
      totalCount
      nodes { name languages(first: 10, orderBy: {field: SIZE, direction: DESC}) { edges { size node { name } } } }
    }
    contributionsCollection {
      totalCommitContributions
      restrictedContributionsCount
      contributionCalendar { totalContributions weeks { contributionDays { contributionCount date weekday } } }
    }
  }
}
"""

# Contribution ramp, from no activity to the busiest days. Rust, like the rest of the art.
RAMP = {
    "light": ["#EDE4D3", "#E9C3AE", "#D98E6E", "#B64927", "#7E2E16"],
    "dark": ["#1C2853", "#5A3A3E", "#94523F", "#E07A55", "#F4B79A"],
}
# Language colours: the portfolio palette first, then a quiet grey for everything else.
LANG = {
    "light": ["#B64927", "#0D1735", "#214F43", "#D7BE93", "#5A6178", "#B5AA97"],
    "dark": ["#E07A55", "#F7F1E7", "#6FB59E", "#C9A96E", "#B9BCCB", "#7D86A8"],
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


def fmt(n: int) -> str:
    return f"{n / 1000:.1f}k" if n >= 10000 else f"{n:,}"


def eyebrow(s: Svg, text: str, y: int = 54) -> None:
    s.text(M, y, text, "I", 13, 600, "rust", ls=1.3)


# ---------- build activity ----------

def stats_card(user: dict, t: dict) -> Svg:
    cc = user["contributionsCollection"]
    total = cc["contributionCalendar"]["totalContributions"]
    rows = [
        ("Commits, last 12 months", cc["totalCommitContributions"] + cc["restrictedContributionsCount"]),
        ("Pull requests", user["pullRequests"]["totalCount"]),
        ("Issues opened", user["issues"]["totalCount"]),
        ("Public repositories", user["repositories"]["totalCount"]),
    ]
    label = f"Build activity: {total:,} contributions in the last 12 months. " + ". ".join(f"{k}: {v:,}" for k, v in rows) + "."
    s = Svg(W, 250, label, t)
    s.card(18)
    s.rise()
    eyebrow(s, "FROM MY PUBLIC GITHUB")
    for i, (name, value) in enumerate(rows):
        y = 106 + i * 32
        s.add(f'<g class="rise" style="animation-delay:{0.1 + i * 0.1:.2f}s">')
        s.text(M, y, name, "I", 15, 400, "soft")
        s.add(f'<line x1="290" x2="520" y1="{y - 4}" y2="{y - 4}" stroke="{t["line"]}" stroke-dasharray="1 5" stroke-linecap="round"/>')
        s.text(560, y, fmt(value), "F", 21, 600, anchor="end")
        s.add("</g>")
    s.add(f'<line x1="620" x2="620" y1="44" y2="206" stroke="{t["line"]}"/>')
    s.add('<g class="rise" style="animation-delay:.5s">')
    s.text(660, 132, fmt(total), "F", 64, 600, "rust")
    s.text(662, 162, "contributions in the", "I", 14, 400, "soft")
    s.text(662, 182, "last 12 months", "I", 14, 400, "soft")
    s.add("</g>")
    return s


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
    active = sum(1 for d in days if d["contributionCount"])
    ramp = RAMP[theme]

    cell, gap = 11, 3
    step = cell + gap
    x0 = W - M - len(weeks) * step + gap  # right-aligned, so the newest week sits at the edge
    y0 = 104
    label = (f"Contribution graph: {cal['totalContributions']:,} contributions in the last 12 months, "
             f"active on {active} days. Longest streak {longest} days, current streak {current} days.")
    s = Svg(W, 262, label, t)
    s.card(18)
    s.rise()
    eyebrow(s, "CONTRIBUTIONS, LAST 12 MONTHS")

    # month labels, over the first week of each month
    for i, w in enumerate(weeks):
        first = dt.date.fromisoformat(w["contributionDays"][0]["date"])
        if first.day <= 7 and i < len(weeks) - 2:
            s.text(x0 + i * step, y0 - 12, first.strftime("%b"), "I", 12, 400, "soft")
    for row, name in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        s.text(x0 - 10, y0 + row * step + 9, name, "I", 11, 400, "soft", anchor="end")

    for i, w in enumerate(weeks):
        s.add(f'<g class="rise" style="animation-delay:{0.05 + i * 0.012:.3f}s">')
        for d in w["contributionDays"]:
            y = y0 + d["weekday"] * step
            s.add(f'<rect x="{x0 + i * step}" y="{y}" width="{cell}" height="{cell}" rx="2.5" fill="{ramp[shade.get(d["date"], 0)]}">'
                  f'<title>{d["contributionCount"]} on {d["date"]}</title></rect>')
        s.add("</g>")

    base = y0 + 7 * step + 40
    s.text(M, base, f"Longest streak {longest} days  ·  Current streak {current} days  ·  Active on {active} days", "I", 13, 500, "soft")
    more_x = W - M - measure("More", "I", 12, 400)
    lx = more_x - 8 - 5 * 15 + 4
    s.text(lx - 8, base, "Less", "I", 12, 400, "soft", anchor="end")
    for k, c in enumerate(ramp):
        s.add(f'<rect x="{lx + k * 15:.1f}" y="{base - 10}" width="{cell}" height="{cell}" rx="2.5" fill="{c}"/>')
    s.text(more_x, base, "More", "I", 12, 400, "soft")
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
    s = Svg(W, 236, label, t)
    s.card(18)
    s.rise()
    eyebrow(s, "LANGUAGES ACROSS MY PUBLIC REPOS")
    s.text(W - M, 56, f"{repos} repositories", "F", 22, 600, anchor="end")

    # one stacked bar, with a hairline gap between languages
    bw, by, bh = W - 2 * M, 84, 14
    s.add(f'<clipPath id="bar"><rect x="{M}" y="{by}" width="{bw}" height="{bh}" rx="7"/></clipPath><g clip-path="url(#bar)" class="rise">')
    x = M
    for k, (name, pct) in enumerate(shares):
        w = bw * pct / 100
        s.add(f'<rect x="{x:.2f}" y="{by}" width="{max(w - 2, 1):.2f}" height="{bh}" fill="{LANG[theme][k]}"/>')
        x += w
    s.add("</g>")

    col = (W - 2 * M) / 3
    for k, (name, pct) in enumerate(shares):
        cx, cy = M + (k % 3) * col, 142 + (k // 3) * 44
        s.add(f'<g class="rise" style="animation-delay:{0.15 + k * 0.08:.2f}s">')
        s.add(f'<circle cx="{cx + 6}" cy="{cy - 5}" r="6" fill="{LANG[theme][k]}"/>')
        s.text(cx + 22, cy, name, "I", 15, 500)
        s.text(cx + col - 24, cy, f"{pct:.1f}%", "F", 18, 600, "soft", anchor="end")
        s.add("</g>")
    s.text(M, 216, "By code size. Jupyter notebooks are left out, since their output cells would swamp the real code.", "I", 12, 400, "soft")
    return s


def main() -> None:
    out_dir = sys.argv[1] if len(sys.argv) > 1 else "dist"
    os.makedirs(out_dir, exist_ok=True)
    user = fetch()
    for theme, t in THEMES.items():
        cards = {"stats": stats_card(user, t), "activity": activity_card(user, t, theme), "languages": languages_card(user, t, theme)}
        for name, svg in cards.items():
            with open(os.path.join(out_dir, f"{name}-{theme}.svg"), "w", encoding="utf-8") as f:
                f.write(svg.render())
    print("Wrote stats, activity and languages cards to", out_dir)


if __name__ == "__main__":
    main()
