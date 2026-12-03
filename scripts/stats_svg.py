#!/usr/bin/env python3
"""Draws assets/stats.svg (dark, finn-term) and assets/stats-light.svg (purrr-boot cream):
stars, forks, top repo and languages.

Runs daily in .github/workflows/stats.yml, but works locally too:

    GITHUB_TOKEN=$(gh auth token) python3 scripts/stats_svg.py

Only the standard library, so the workflow needs no pip install.
How it works, in short:
  1. one GraphQL request to the GitHub API (query below) fetches everything at once
  2. we add up language bytes over the public repos that are not forks
  3. no contribution calendar: GitHub already shows one right under the README
"""
import json
import os
import urllib.request
from datetime import datetime, timezone
from html import escape
from pathlib import Path

LOGIN = os.environ.get("STATS_LOGIN", "FaeArtz")

# same two looks as scripts/boot_svg.py: finn-term dark and purrr-boot cream.
# "langs" are the language bar colors in order of size (our palette instead of GitHub's)
THEMES = {
    "dark": dict(bg="#07040f", text="#a78bfa", dim="#4a3c78", accent="#f472b6", scan=0.22,
                 langs=["#f472b6", "#a78bfa", "#ff9ed2", "#6d52be", "#4a3c78"]),
    "light": dict(bg="#f3ebdf", text="#5b44a8", dim="#9a8a86", accent="#c2417f", scan=0.04,
                  langs=["#c2417f", "#5b44a8", "#e58fb6", "#9d86d9", "#c9b8a8"]),
}

QUERY = """
query($login: String!) {
  user(login: $login) {
    repositories(first: 100, ownerAffiliations: OWNER, privacy: PUBLIC, isFork: false) {
      nodes {
        name
        stargazerCount
        forkCount
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name } }
        }
      }
    }
  }
}
"""


def fetch():
    token = os.environ["GITHUB_TOKEN"]
    body = json.dumps({"query": QUERY, "variables": {"login": LOGIN}}).encode()
    req = urllib.request.Request(
        "https://api.github.com/graphql", data=body,
        headers={"Authorization": f"bearer {token}", "User-Agent": "faeartz-stats"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    if "errors" in data:
        raise SystemExit(f"GraphQL error: {data['errors']}")
    return data["data"]["user"]


def build(user, th):
    BG, PURPLE, DIM, PINK, LANG_COLORS = th["bg"], th["text"], th["dim"], th["accent"], th["langs"]
    # the profile repo itself (README + these scripts) is not a project, leave it out
    repos = [r for r in user["repositories"]["nodes"] if r["name"].lower() != LOGIN.lower()]
    stars = sum(r["stargazerCount"] for r in repos)
    forks = sum(r["forkCount"] for r in repos)
    top = max(repos, key=lambda r: r["stargazerCount"])
    langs = {}
    for r in repos:
        for e in r["languages"]["edges"]:
            langs[e["node"]["name"]] = langs.get(e["node"]["name"], 0) + e["size"]
    total = sum(langs.values()) or 1
    ranked = sorted(langs.items(), key=lambda kv: -kv[1])[:5]

    W, H = 880, 270
    parts = []
    t = lambda x, y, s, col, size=16, bold=False: (
        f'<text x="{x}" y="{y}" fill="{col}" font-size="{size}"'
        f'{" font-weight=\"700\"" if bold else ""}>{escape(s)}</text>')

    # GitHub already shows the contribution calendar under the README,
    # so this card only shows what the profile page does not: totals and languages.
    parts.append(t(40, 56, "faeartz@faearch ~ $ ", PINK, bold=True))
    parts.append(t(232, 56, "./stats", PURPLE))
    rows = [
        ("stars", f"{stars}", " across all public repos"),
        ("top", top["name"], f"  {top['stargazerCount']} *"),
        ("forks", f"{forks}", " people built on my stuff"),
        ("repos", f"{len(repos)}", " public, not counting forks"),
    ]
    y = 96
    for label, value, rest in rows:
        parts.append(t(40, y, label, DIM))
        # value + rest in one <text>, the gap comes from dx (leading spaces get eaten)
        parts.append(f'<text x="130" y="{y}" font-size="16"><tspan fill="{PINK}" font-weight="700">'
                     f'{escape(value)}</tspan><tspan dx="10" fill="{PURPLE}">{escape(rest.strip())}</tspan></text>')
        y += 28

    # language bar
    by = 228
    x = 40
    legend_x = 130
    parts.append(t(40, by - 10, "langs", DIM))
    for i, (name, size) in enumerate(ranked):
        col = LANG_COLORS[i % len(LANG_COLORS)]
        label = f"{name} {100 * size / total:.0f}%"
        parts.append(f'<rect x="{legend_x}" y="{by - 20}" width="9" height="9" rx="2" fill="{col}"/>')
        parts.append(t(legend_x + 14, by - 11, label, PURPLE, 13))
        legend_x += 14 + len(label) * 8 + 22
    for i, (name, size) in enumerate(ranked):
        w = 800 * size / total
        parts.append(f'<rect x="{x:.1f}" y="{by}" width="{max(w, 2):.1f}" height="8" '
                     f'fill="{LANG_COLORS[i % len(LANG_COLORS)]}"/>')
        x += w

    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    parts.append(t(840, 258, f"updated {stamp}", DIM, 12).replace("<text ", '<text text-anchor="end" '))

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{LOGIN}: {stars} stars, {forks} forks, top repo {top['name']}">
<defs>
  <pattern id="scan" width="4" height="4" patternUnits="userSpaceOnUse">
    <rect width="4" height="2" fill="#000" opacity="{th['scan']}"/>
  </pattern>
</defs>
<style>text {{ font-family: "JetBrains Mono", ui-monospace, "SFMono-Regular", Menlo, Consolas, monospace; white-space: pre; }}</style>
<rect width="{W}" height="{H}" rx="14" fill="{BG}"/>
{chr(10).join(parts)}
<rect width="{W}" height="{H}" rx="14" fill="url(#scan)"/>
</svg>
'''


if __name__ == "__main__":
    user = fetch()
    for name, suffix in (("dark", ""), ("light", "-light")):
        dst = Path(__file__).resolve().parent.parent / "assets" / f"stats{suffix}.svg"
        dst.write_text(build(user, THEMES[name]), encoding="utf-8")
        print(f"wrote {dst}")
