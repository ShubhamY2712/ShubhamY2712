"""Keeps the "Recently shipped" list in README.md up to date.

Writes my five most recent merged pull requests and releases on my own public repos
between the <!-- shipped:start --> and <!-- shipped:end --> markers. Skips forks, this
profile repo and anything in HIDDEN. Run by .github/workflows/profile.yml with the
workflow's built-in GITHUB_TOKEN; Python standard library only.

Usage: python3 scripts/shipped_log.py README.md
"""
import datetime as dt
import json
import os
import re
import sys
import urllib.parse
import urllib.request

USER = os.environ.get("GH_USER", "ShubhamY2712")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
HIDDEN = {USER.lower()}  # add repo names here (lower case) to keep them off the list
COUNT = 5
START, END = "<!-- shipped:start -->", "<!-- shipped:end -->"


def get(path: str):
    req = urllib.request.Request("https://api.github.com" + path, headers={
        "Accept": "application/vnd.github+json", "User-Agent": USER,
        **({"Authorization": f"Bearer {TOKEN}"} if TOKEN else {})})
    with urllib.request.urlopen(req, timeout=30) as res:
        return json.load(res)


def shipped() -> list:
    """(date, repo, title, url) for recent merged PRs and releases, newest first."""
    repos = {r["name"]: r for r in get(f"/users/{USER}/repos?type=owner&sort=pushed&per_page=100")
             if not r["fork"] and not r["private"] and r["name"].lower() not in HIDDEN}
    q = urllib.parse.quote(f"author:{USER} user:{USER} is:pr is:merged is:public")
    items = []
    for pr in get(f"/search/issues?q={q}&sort=updated&order=desc&per_page=50")["items"]:
        repo = pr["repository_url"].rsplit("/", 1)[1]
        merged = (pr.get("pull_request") or {}).get("merged_at") or pr["closed_at"]
        if repo in repos:
            items.append((merged, repo, pr["title"], pr["html_url"]))
    recent = sorted(repos.values(), key=lambda r: r["pushed_at"], reverse=True)[:10]
    for r in recent:
        for rel in get(f"/repos/{USER}/{r['name']}/releases?per_page=3"):
            if not rel["draft"] and not rel["prerelease"] and rel["published_at"]:
                items.append((rel["published_at"], r["name"], f"Released {rel['name'] or rel['tag_name']}", rel["html_url"]))
    return sorted(items, reverse=True)[:COUNT]


def clean(s: str) -> str:
    """Keep a PR title from breaking the Markdown around it."""
    return re.sub(r"([\\`*_\[\]<>|])", r"\\\1", s.strip())


def render(items: list) -> str:
    rows = []
    for when, repo, title, url in items:
        day = dt.datetime.fromisoformat(when.replace("Z", "+00:00")).strftime("%d %b %Y")
        rows.append(f"| {day} | **{repo}** | [{clean(title)}]({url}) |")
    return "\n".join(["| Date | Repo | What shipped |", "| :-- | :-- | :-- |", *rows])


def main() -> None:
    path = sys.argv[1] if len(sys.argv) > 1 else "README.md"
    text = open(path, encoding="utf-8").read()
    items = shipped()
    if not items:
        print("Nothing to list; README left as it is.")
        return
    new = re.sub(re.escape(START) + r".*?" + re.escape(END), lambda _: f"{START}\n{render(items)}\n{END}", text, flags=re.S)
    if new != text:
        open(path, "w", encoding="utf-8").write(new)
    print("Recently shipped:", *(f"{i[0][:10]} {i[1]}: {i[2]}" for i in items), sep="\n  ")


if __name__ == "__main__":
    main()
