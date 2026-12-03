#!/usr/bin/env python3
"""Generates the animated boot log for the profile README, in two versions:

    assets/boot.svg        dark, finn-term colors (same as refind-finn-term src/gen.py)
    assets/boot-light.svg  light, purrr-boot cream, for people who use GitHub in light mode

Lines show up one after another via CSS animation delays, GitHub renders that fine
inside an <img>. Edit ROWS and run it again:

    python3 scripts/boot_svg.py                                # uses assets/latest.json
    GITHUB_TOKEN=$(gh auth token) python3 scripts/boot_svg.py  # also refreshes the "latest" line

The "latest" line is your newest commit in a public repo. The nightly action
(.github/workflows/stats.yml) refreshes it; without a token the script reuses
what is saved in assets/latest.json, so it always works offline.
"""
import json
import os
import urllib.request
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOGIN = os.environ.get("STATS_LOGIN", "FaeArtz")

THEMES = {
    # finn-term: tiefschwarz, lila, pink
    "dark": dict(bg="#07040f", text="#a78bfa", line="#6d52be", dim="#4a3c78",
                 accent="#f472b6", glow="#3c246e", scan=0.28, vignette=0.6),
    # purrr-boot cream: warm paper, dark ink, the pink and purple a bit darker for contrast
    "light": dict(bg="#f3ebdf", text="#5b44a8", line="#c9b8a8", dim="#9a8a86",
                  accent="#c2417f", glow="#e8d9f5", scan=0.05, vignette=0.12),
}

# (label, value, status); status in the accent color when it is one of the "fun" ones
ROWS = [
    ("artist ", "CHARACTERS / COMMISSIONS", "[ OPEN ]"),
    ("os     ", "ARCH LINUX + KDE PLASMA 6", "[ <3 ]"),
    ("themes ", "REFIND: FINN-TERM, PURRR-BOOT", "[ LOADED ]"),
    ("dice   ", "PEN & PAPER, D20", "[ ROLLING ]"),
    ("cats   ", "LILLITH, LUCIFER, MIA", "[ PURRING ] :3"),
    ("windows", "TINY11 (LOL ONLY)", "[ TOLERATED ] :/"),
]
ACCENT_STATUS = ("OPEN", "<3", "PURRING", "TOLERATED", "PUSHED")

W = 880
X0, LH, FS = 40, 30, 17          # left margin, line height, font size
CH = FS * 0.6                    # monospace char width
STEP = 0.45                      # seconds between lines
VALUE_MAX = 33                   # chars that fit between label and status column

LATEST_QUERY = """
query($login: String!) {
  user(login: $login) {
    repositories(first: 6, ownerAffiliations: OWNER, privacy: PUBLIC,
                 orderBy: {field: PUSHED_AT, direction: DESC}) {
      nodes { name isFork defaultBranchRef { target { ... on Commit {
        history(first: 10) { nodes { messageHeadline author { user { login } } } }
      } } } }
    }
  }
}
"""


def fetch_latest():
    """Newest commit by LOGIN in a public repo, skipping this profile repo (the
    nightly bot commits there) and forks. Returns {"repo": ..., "msg": ...} or None."""
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        return None
    body = json.dumps({"query": LATEST_QUERY, "variables": {"login": LOGIN}}).encode()
    req = urllib.request.Request(
        "https://api.github.com/graphql", data=body,
        headers={"Authorization": f"bearer {token}", "User-Agent": "faeartz-boot"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    for repo in data["data"]["user"]["repositories"]["nodes"]:
        if repo["isFork"] or repo["name"].lower() == LOGIN.lower() or not repo["defaultBranchRef"]:
            continue
        for c in repo["defaultBranchRef"]["target"]["history"]["nodes"]:
            user = (c["author"] or {}).get("user") or {}
            if user.get("login", "").lower() == LOGIN.lower():
                return {"repo": repo["name"], "msg": c["messageHeadline"]}
    return None


def latest_row():
    cache = ROOT / "assets" / "latest.json"
    try:
        latest = fetch_latest()
    except Exception as e:  # API hiccup at night: keep yesterday's line instead of failing the action
        print(f"latest commit not fetched ({e}), using {cache.name}")
        latest = None
    if latest:
        cache.write_text(json.dumps(latest, indent=2) + "\n", encoding="utf-8")
    elif cache.exists():
        latest = json.loads(cache.read_text(encoding="utf-8"))
    if not latest:
        return None
    value = f"{latest['repo']}: {latest['msg']}".upper()
    if len(value) > VALUE_MAX:
        value = value[:VALUE_MAX - 3].rstrip() + "..."
    return ("latest ", value, "[ PUSHED ]")


def text(x, y, s, color, delay, bold=False):
    weight = ' font-weight="700"' if bold else ""
    return (f'<text x="{x:.0f}" y="{y}" fill="{color}"{weight} class="l" '
            f'style="animation-delay:{delay:.2f}s">{escape(s)}</text>')


def build(th, rows):
    H = 200 + LH * len(rows)
    out = []
    y = 62
    t = 0.3
    out.append(text(X0, y, "faeartz@faearch ~ $ ", th["accent"], t, True))
    out.append(text(X0 + 20 * CH, y, "whoami", th["text"], t + 0.25))
    y += LH; t += STEP + 0.25
    out.append(text(X0, y, "finn · she/her · nerd", th["text"], t))
    y += LH + 14; t += STEP

    status_col = X0 + 44 * CH
    for label, value, status in rows:
        out.append(text(X0, y, label, th["dim"], t))
        out.append(text(X0 + 9 * CH, y, value, th["text"], t))
        col = th["accent"] if any(k in status for k in ACCENT_STATUS) else th["text"]
        out.append(text(status_col, y, status, col, t + 0.15, True))
        y += LH; t += STEP

    y += 14
    out.append(text(X0, y, "faeartz@faearch ~ $ ", th["accent"], t, True))
    cursor = (f'<rect x="{X0 + 20 * CH:.0f}" y="{y - FS + 2}" width="{CH:.0f}" '
              f'height="{FS + 2}" fill="{th["accent"]}" class="c" style="animation-delay:{t:.2f}s"/>')

    # corner brackets like the finn-term selector
    c, ln = 14, 26
    corners = "".join(
        f'<path d="M{x} {yy + dy * ln} V{yy} H{x + dx * ln}" />'
        for x, yy, dx, dy in [(c, c, 1, 1), (W - c, c, -1, 1),
                              (c, H - c, 1, -1), (W - c, H - c, -1, -1)])

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="finn-term style boot log: finn, she/her, nerd. commissions open, arch linux, boot themes, pen and paper, cats">
<defs>
  <pattern id="scan" width="4" height="4" patternUnits="userSpaceOnUse">
    <rect width="4" height="2" fill="#000" opacity="{th["scan"]}"/>
  </pattern>
  <radialGradient id="glow" cx="50%" cy="45%" r="70%">
    <stop offset="0" stop-color="{th["glow"]}" stop-opacity="0.35"/>
    <stop offset="1" stop-color="{th["bg"]}" stop-opacity="0"/>
  </radialGradient>
  <radialGradient id="vig" cx="50%" cy="50%" r="75%">
    <stop offset="0.6" stop-color="#000" stop-opacity="0"/>
    <stop offset="1" stop-color="#000" stop-opacity="{th["vignette"]}"/>
  </radialGradient>
</defs>
<style>
  text {{ font-family: "JetBrains Mono", "JetBrainsMono Nerd Font", ui-monospace, "SFMono-Regular", Menlo, Consolas, monospace; font-size: {FS}px; white-space: pre; }}
  .l {{ opacity: 0; animation: in 0.05s steps(1) forwards; }}
  .c {{ opacity: 0; animation: blink 1.1s steps(1) infinite; }}
  @keyframes in {{ to {{ opacity: 1; }} }}
  @keyframes blink {{ 0% {{ opacity: 1; }} 50% {{ opacity: 0; }} }}
  @media (prefers-reduced-motion: reduce) {{ .l {{ animation: none; opacity: 1; }} .c {{ animation: none; opacity: 1; }} }}
</style>
<rect width="{W}" height="{H}" rx="14" fill="{th["bg"]}"/>
<rect width="{W}" height="{H}" rx="14" fill="url(#glow)"/>
<g fill="none" stroke="{th["line"]}" stroke-width="2" stroke-linecap="square">{corners}</g>
{chr(10).join(out)}
{cursor}
<rect width="{W}" height="{H}" rx="14" fill="url(#scan)"/>
<rect width="{W}" height="{H}" rx="14" fill="url(#vig)"/>
</svg>
'''


if __name__ == "__main__":
    rows = list(ROWS)
    latest = latest_row()
    if latest:
        rows.append(latest)
    for name, suffix in (("dark", ""), ("light", "-light")):
        dst = ROOT / "assets" / f"boot{suffix}.svg"
        dst.write_text(build(THEMES[name], rows), encoding="utf-8")
        print(f"wrote {dst}")
