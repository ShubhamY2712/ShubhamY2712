"""Generates the build-activity card for the profile README, in light and dark versions.

Run by .github/workflows/profile.yml. Uses only the Python standard library and the
workflow's built-in GITHUB_TOKEN, so nothing depends on third-party card services.
Colours match the Paper & Ink art in assets/v2.

Usage: python3 scripts/profile_cards.py <output-folder>
"""
import json
import os
import sys
import urllib.request
from html import escape

USER = os.environ.get("GH_USER", "ShubhamY2712")
TOKEN = os.environ.get("GITHUB_TOKEN", "")

THEMES = {
    "light": dict(paper="#F7F1E7", ivory="#FBF7EF", ink="#0D1735", soft="#5A6178", rust="#B64927", line="#D8CDB8"),
    "dark": dict(paper="#0D1735", ivory="#16224A", ink="#F7F1E7", soft="#B9BCCB", rust="#E07A55", line="#2A3766"),
}
SERIF = "Fraunces,Georgia,'Times New Roman',serif"
SANS = "Inter,-apple-system,'Segoe UI',Helvetica,Arial,sans-serif"

QUERY = """
query($login: String!) {
  user(login: $login) {
    repositories(ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC, first: 1) { totalCount }
    pullRequests { totalCount }
    issues { totalCount }
    contributionsCollection {
      totalCommitContributions
      restrictedContributionsCount
      contributionCalendar { totalContributions }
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


def stats_card(user: dict, t: dict) -> str:
    cc: dict = user["contributionsCollection"]
    rows = [
        ("Commits, last 12 months", cc["totalCommitContributions"] + cc["restrictedContributionsCount"]),
        ("Pull requests", user["pullRequests"]["totalCount"]),
        ("Issues opened", user["issues"]["totalCount"]),
        ("Public repositories", user["repositories"]["totalCount"]),
    ]
    W, H = 900, 250
    out = []
    for i, (label, value) in enumerate(rows):
        y = 116 + i * 30
        out.append(
            f'<g class="row" style="animation-delay:{0.1 + i * 0.1:.2f}s">'
            f'<text x="48" y="{y}" class="lbl">{escape(label)}</text>'
            f'<line x1="300" x2="520" y1="{y - 4}" y2="{y - 4}" stroke="{t["line"]}" stroke-dasharray="1 5" stroke-linecap="round"/>'
            f'<text x="560" y="{y}" class="val" text-anchor="end">{fmt(value)}</text></g>'
        )
    total = cc["contributionCalendar"]["totalContributions"]
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Build activity: {total} contributions in the last 12 months">
  <title>Build activity</title>
  <style>
    .title {{ font-family: {SERIF}; font-size: 30px; font-weight: 600; fill: {t["ink"]}; }}
    .eyebrow {{ font-family: {SANS}; font-size: 13px; font-weight: 600; letter-spacing: 1.3px; fill: {t["rust"]}; }}
    .lbl {{ font-family: {SANS}; font-size: 15px; fill: {t["soft"]}; }}
    .val {{ font-family: {SERIF}; font-size: 20px; font-weight: 600; fill: {t["ink"]}; }}
    .big {{ font-family: {SERIF}; font-size: 64px; font-weight: 600; fill: {t["rust"]}; }}
    .cap {{ font-family: {SANS}; font-size: 14px; fill: {t["soft"]}; }}
    .row {{ opacity: 0; animation: rise .45s cubic-bezier(.22,1,.36,1) forwards; }}
    @keyframes rise {{ from {{ opacity: 0; transform: translateY(6px); }} to {{ opacity: 1; transform: none; }} }}
    @media (prefers-reduced-motion: reduce) {{ * {{ animation: none !important; }} .row {{ opacity: 1; }} }}
  </style>
  <rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="18" fill="{t["paper"]}" stroke="{t["line"]}"/>
  <text x="48" y="58" class="eyebrow">FROM MY PUBLIC GITHUB</text>
  {''.join(out)}
  <line x1="620" x2="620" y1="44" y2="210" stroke="{t["line"]}"/>
  <text x="660" y="132" class="big">{fmt(total)}</text>
  <text x="662" y="162" class="cap">contributions in the</text>
  <text x="662" y="182" class="cap">last 12 months</text>
</svg>
"""


def main() -> None:
    out_dir: str = sys.argv[1] if len(sys.argv) > 1 else "dist"
    os.makedirs(out_dir, exist_ok=True)
    user: dict = fetch()
    for theme, t in THEMES.items():
        with open(os.path.join(out_dir, f"stats-{theme}.svg"), "w", encoding="utf-8") as f:
            f.write(stats_card(user, t))
    print("Wrote stats-light.svg and stats-dark.svg to", out_dir)


if __name__ == "__main__":
    main()
