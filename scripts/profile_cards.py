"""Generates the GitHub stats card and contribution graph for the profile README,
in a day and a night version that match the portfolio (paper and ink by day, navy at night).

Run by .github/workflows/snake.yml. Uses only the Python standard library and the
workflow's built-in GITHUB_TOKEN, so nothing depends on third-party card services.
Fonts come from scripts/card_fonts.css (Fraunces and Inter, subset to ASCII) and the
mascot from assets/mascot-icon-<theme>.webp, both embedded so GitHub can show them.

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
    with open(os.path.join(ROOT, "assets", f"mascot-icon-{theme}.webp"), "rb") as f:
        return "data:image/webp;base64," + base64.b64encode(f.read()).decode()


def frame(t: dict, w: int, h: int) -> str:
    """The paper panel every card sits on."""
    return (f'<rect x="3" y="6" width="{w - 6}" height="{h - 9}" rx="20" fill="rgba({t["shadow"]},.10)"/>'
            f'<rect x="1.5" y="1.5" width="{w - 6}" height="{h - 9}" rx="20" fill="{t["panel"]}" stroke="{t["line"]}" stroke-width="1.5"/>')


def stats_card(user: dict, theme: str) -> str:
    t = THEMES[theme]
    cc: dict = user["contributionsCollection"]
    stars: int = sum(r["stargazerCount"] for r in user["repositories"]["nodes"])
    rows = [
        ("Contributions (last 12 months)", cc["contributionCalendar"]["totalContributions"]),
        ("Commits (last 12 months)", cc["totalCommitContributions"] + cc["restrictedContributionsCount"]),
        ("Pull requests", user["pullRequests"]["totalCount"]),
        ("Issues opened", user["issues"]["totalCount"]),
        ("Public repositories", user["repositories"]["totalCount"]),
        ("Stars earned", stars),
    ]
    W, H = 1200, 330
    out = []
    for i, (label, value) in enumerate(rows):
        col, row = i % 2, i // 2
        x, y = 44 + col * 380, 110 + row * 72
        out.append(
            f'<rect x="{x}" y="{y}" width="360" height="58" rx="12" fill="{t["panel2"]}" stroke="{t["line"]}"/>'
            f'<text x="{x + 20}" y="{y + 37}" class="lbl">{escape(label)}</text>'
            f'<text x="{x + 340}" y="{y + 39}" class="val" text-anchor="end">{fmt(value)}</text>'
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
  <image href="{mascot(theme)}" x="880" y="64" width="240" height="240"/>
</svg>
"""


def activity_graph(user: dict, theme: str) -> str:
    t = THEMES[theme]
    days = [d for w in user["contributionsCollection"]["contributionCalendar"]["weeks"] for d in w["contributionDays"]]
    days = days[-31:]
    counts = [d["contributionCount"] for d in days]
    W, H = 1200, 360
    L, R, T, B = 80, 50, 100, 296
    top = max(4, max(counts))
    step = (W - L - R) / (len(days) - 1)
    pts = [(L + i * step, B - (c / top) * (B - T)) for i, c in enumerate(counts)]

    def smooth(points: list) -> str:
        d = f"M{points[0][0]:.1f},{points[0][1]:.1f}"
        for (x0, y0), (x1, y1) in zip(points, points[1:]):
            cx = (x0 + x1) / 2
            d += f" C{cx:.1f},{y0:.1f} {cx:.1f},{y1:.1f} {x1:.1f},{y1:.1f}"
        return d

    line = smooth(pts)
    area = line + f" L{pts[-1][0]:.1f},{B} L{pts[0][0]:.1f},{B} Z"
    grid = "".join(
        f'<line x1="{L}" x2="{W - R}" y1="{B - f * (B - T):.1f}" y2="{B - f * (B - T):.1f}" stroke="{t["line"]}" stroke-dasharray="3 7"/>'
        f'<text x="{L - 16}" y="{B - f * (B - T) + 6:.1f}" class="ax" text-anchor="end">{round(top * f)}</text>'
        for f in (0, 0.5, 1)
    )
    labels = "".join(
        f'<text x="{pts[i][0]:.1f}" y="{B + 34}" class="ax" text-anchor="middle">{dt.date.fromisoformat(days[i]["date"]).strftime("%d %b")}</text>'
        for i in range(0, len(days), 5)
    )
    dots = "".join(
        f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{5 if counts[i] else 3.5}" fill="{t["rust"] if counts[i] else t["line"]}"/>'
        for i, (x, y) in enumerate(pts)
    )
    total = sum(counts)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{total} contributions in the last 31 days">
  <title>Contribution activity, last 31 days</title>
  <defs>
    <linearGradient id="a" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="{t["rust"]}" stop-opacity=".32"/><stop offset="1" stop-color="{t["rust"]}" stop-opacity="0"/></linearGradient>
  </defs>
  <style>{fonts()}
    .title {{ font: 600 34px {SERIF}; fill: {t["ink"]}; }}
    .sub {{ font: 400 19px {SANS}; fill: {t["soft"]}; }}
    .ax {{ font: 400 17px {SANS}; fill: {t["soft"]}; }}
  </style>
  {frame(t, W, H)}
  <text x="44" y="64" class="title">Contribution activity</text>
  <text x="{W - R}" y="62" class="sub" text-anchor="end">{total} contributions in the last 31 days</text>
  {grid}{labels}
  <path d="{area}" fill="url(#a)"/>
  <path d="{line}" fill="none" stroke="{t["rust"]}" stroke-width="3.5" stroke-linecap="round"/>
  {dots}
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
