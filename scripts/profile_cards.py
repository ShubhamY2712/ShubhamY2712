"""Generates the GitHub stats card and contribution calendar for the profile README,
in a day and a night version that match the portfolio (paper and ink by day, navy at night).

Run by .github/workflows/snake.yml. Uses only the Python standard library and the
workflow's built-in GITHUB_TOKEN, so nothing depends on third-party card services.
Fonts come from scripts/card_fonts.css (Fraunces and Inter, subset to ASCII) and the
mascot from assets/mascot-<theme>.webp, both embedded so GitHub can show them.

Usage: python3 scripts/profile_cards.py <output-folder>
"""
import base64
import datetime as dt
import json
import os
import sys
import urllib.request
from html import escape

USER = os.environ.get("GH_USER", "ShubhamY2712")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

THEMES = {
    "day": dict(panel="#FBF7EF", panel2="#EFE7D8", line="#D8CDB8", ink="#0D1735", soft="#5A6178", rust="#B64927", shadow="13,23,53"),
    "night": dict(panel="#172646", panel2="#101C38", line="#2A3A5E", ink="#F4EEDF", soft="#A3ADBF", rust="#DC7650", shadow="0,0,0"),
}
SERIF = "'CardSerif',Georgia,serif"
SANS = "'CardSans','Segoe UI',Arial,sans-serif"

QUERY = """
query($login: String!) {
  user(login: $login) {
    repositories(ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC, first: 100) {
      totalCount
      nodes { stargazerCount }
    }
    pullRequests { totalCount }
    issues { totalCount }
    contributionsCollection {
      totalCommitContributions
      restrictedContributionsCount
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount } }
      }
    }
  }
}
"""


def fetch() -> dict:
    """Ask the GitHub GraphQL API for the numbers shown on the cards."""
    if os.environ.get("MOCK_DATA"):
        return json.load(open(os.environ["MOCK_DATA"]))
    body: bytes = json.dumps({"query": QUERY, "variables": {"login": USER}}).encode()
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=body,
        headers={"Authorization": f"bearer {TOKEN}", "Content-Type": "application/json", "User-Agent": USER},
    )
    with urllib.request.urlopen(req, timeout=30) as res:
        payload: dict = json.load(res)
    if payload.get("errors") or not payload.get("data", {}).get("user"):
        raise SystemExit(f"GitHub API error: {payload.get('errors')}")
    return payload["data"]["user"]


def fmt(n: int) -> str:
    return f"{n / 1000:.1f}k" if n >= 10000 else f"{n:,}"


def fonts() -> str:
    with open(os.path.join(HERE, "card_fonts.css"), encoding="utf-8") as f:
        return f.read()


def mascot(theme: str) -> str:
    with open(os.path.join(ROOT, "assets", f"mascot-{theme}.webp"), "rb") as f:
        return "data:image/webp;base64," + base64.b64encode(f.read()).decode()


def frame(t: dict, w: int, h: int) -> str:
    """The paper panel every card sits on."""
    return (f'<rect x="3" y="6" width="{w - 6}" height="{h - 9}" rx="20" fill="rgba({t["shadow"]},.10)"/>'
            f'<rect x="1.5" y="1.5" width="{w - 6}" height="{h - 9}" rx="20" fill="{t["panel"]}" stroke="{t["line"]}" stroke-width="1.5"/>')


def stats_card(user: dict, theme: str) -> str:
    t = THEMES[theme]
    cc: dict = user["contributionsCollection"]
    days = [d["contributionCount"] for w in cc["contributionCalendar"]["weeks"] for d in w["contributionDays"]]
    longest, run = 0, 0
    for c in days:  # longest run of consecutive days with at least one contribution, in the last year
        run = run + 1 if c else 0
        longest = max(longest, run)
    rows = [
        ("Contributions (last 12 months)", cc["contributionCalendar"]["totalContributions"]),
        ("Commits (last 12 months)", cc["totalCommitContributions"] + cc["restrictedContributionsCount"]),
        ("Pull requests", user["pullRequests"]["totalCount"]),
        ("Issues opened", user["issues"]["totalCount"]),
        ("Public repositories", user["repositories"]["totalCount"]),
        ("Longest streak", f"{longest} day{'s' if longest != 1 else ''}"),
    ]
    W, H = 1200, 330
    out = []
    for i, (label, value) in enumerate(rows):
        col, row = i % 2, i // 2
        x, y = 44 + col * 380, 110 + row * 72
        out.append(
            f'<rect x="{x}" y="{y}" width="360" height="58" rx="12" fill="{t["panel2"]}" stroke="{t["line"]}"/>'
            f'<text x="{x + 20}" y="{y + 37}" class="lbl">{escape(label)}</text>'
            f'<text x="{x + 340}" y="{y + 39}" class="val" text-anchor="end">{value if isinstance(value, str) else fmt(value)}</text>'
        )
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="GitHub stats for {USER}">
  <title>GitHub stats</title>
  <style>{fonts()}
    .title {{ font: 600 34px {SERIF}; fill: {t["ink"]}; }}
    .lbl {{ font: 400 18px {SANS}; fill: {t["soft"]}; }}
    .val {{ font: 600 26px {SERIF}; fill: {t["rust"]}; }}
  </style>
  {frame(t, W, H)}
  <text x="44" y="70" class="title">GitHub stats</text>
  {''.join(out)}
  <image href="{mascot(theme)}" x="905" y="40" width="200" height="265"/>
</svg>
"""


HEAT = {  # five steps from empty to busiest, in the portfolio palette
    "day": ["#EFE7D8", "#F1C9B5", "#E39A78", "#C9643F", "#92381F"],
    "night": ["#101C38", "#4A2E35", "#7E4638", "#B85E40", "#E8946F"],
}


def activity_graph(user: dict, theme: str) -> str:
    """The past year of contributions as a calendar heatmap, one square per day."""
    t = THEMES[theme]
    weeks = user["contributionsCollection"]["contributionCalendar"]["weeks"][-53:]
    total = user["contributionsCollection"]["contributionCalendar"]["totalContributions"]
    counts = [d["contributionCount"] for w in weeks for d in w["contributionDays"]]
    busiest = max(counts) if counts else 0
    cell, gap = 15, 4
    W = 1200
    x0, y0 = W - 44 - len(weeks) * (cell + gap) + gap, 112
    H = y0 + 7 * (cell + gap) + 84

    def level(c: int) -> int:
        if c == 0 or busiest == 0:
            return 0
        return min(4, 1 + int(3 * c / busiest))

    cells, months, last_month = [], [], None
    for wi, w in enumerate(weeks):
        for d in w["contributionDays"]:
            day = dt.date.fromisoformat(d["date"])
            x = x0 + wi * (cell + gap)
            y = y0 + ((day.weekday() + 1) % 7) * (cell + gap)
            cells.append(f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="4" fill="{HEAT[theme][level(d["contributionCount"])]}"/>')
        first = dt.date.fromisoformat(w["contributionDays"][0]["date"])
        if first.month != last_month and wi < len(weeks) - 2:
            months.append(f'<text x="{x0 + wi * (cell + gap)}" y="{y0 - 14}" class="ax">{first.strftime("%b")}</text>')
            last_month = first.month
    days = "".join(f'<text x="{x0 - 12}" y="{y0 + r * (cell + gap) + 12}" class="ax" text-anchor="end">{n}</text>'
                   for r, n in ((1, "Mon"), (3, "Wed"), (5, "Fri")))
    ly = y0 + 7 * (cell + gap) + 34
    legend = "".join(f'<rect x="{W - 96 - (5 - i) * (cell + gap) + gap}" y="{ly - 13}" width="{cell}" height="{cell}" rx="4" fill="{c}"/>'
                     for i, c in enumerate(HEAT[theme]))
    lx = W - 96 - 5 * (cell + gap)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{total} contributions in the last year">
  <title>Contribution calendar, last 12 months</title>
  <style>{fonts()}
    .title {{ font: 600 34px {SERIF}; fill: {t["ink"]}; }}
    .sub {{ font: 400 19px {SANS}; fill: {t["soft"]}; }}
    .ax {{ font: 400 16px {SANS}; fill: {t["soft"]}; }}
  </style>
  {frame(t, W, H)}
  <text x="44" y="64" class="title">Contribution calendar</text>
  <text x="{W - 44}" y="62" class="sub" text-anchor="end">{total} contributions in the last year</text>
  {''.join(months)}{days}{''.join(cells)}
  <text x="{lx - 10}" y="{ly}" class="ax" text-anchor="end">Less</text>{legend}<text x="{W - 88}" y="{ly}" class="ax">More</text>
</svg>
"""


def main() -> None:
    out_dir: str = sys.argv[1] if len(sys.argv) > 1 else "dist"
    os.makedirs(out_dir, exist_ok=True)
    user: dict = fetch()
    for theme in THEMES:
        with open(os.path.join(out_dir, f"stats-{theme}.svg"), "w", encoding="utf-8") as f:
            f.write(stats_card(user, theme))
        with open(os.path.join(out_dir, f"activity-{theme}.svg"), "w", encoding="utf-8") as f:
            f.write(activity_graph(user, theme))
    print("Wrote stats and activity cards (day and night) to", out_dir)


if __name__ == "__main__":
    main()
