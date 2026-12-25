#!/usr/bin/env python3
"""Generate assets/telemetry-card.svg from live GitHub API data (stdlib only)."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
import urllib.request

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT_PATH = os.path.join(ROOT, "assets", "telemetry-card.svg")

LANG_COLORS = {
    "Python": "#FF6EC7",
    "TypeScript": "#38BDF8",
    "JavaScript": "#E879F9",
    "CSS": "#C084FC",
    "HTML": "#FB7185",
    "Java": "#FDE68A",
    "C++": "#F472B6",
    "C": "#A78BFA",
    "SQL": "#67E8F9",
}


def api_get(url: str, token: str | None = None):
    headers = {"User-Agent": "afrah-s-profile-telemetry", "Accept": "application/vnd.github+json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_stats(username: str, token: str | None = None) -> dict:
    user = api_get(f"https://api.github.com/users/{username}", token)
    repos = api_get(f"https://api.github.com/users/{username}/repos?per_page=100", token)
    lang_bytes: dict[str, int] = {}
    live_apps = 0
    stars = 0
    project_repos = 0
    for r in repos:
        if r.get("fork"):
            continue
        stars += int(r.get("stargazers_count") or 0)
        if r.get("name", "").lower() == username.lower():
            continue
        project_repos += 1
        hp = (r.get("homepage") or "").strip()
        if hp.startswith("http"):
            live_apps += 1
        langs = api_get(r["languages_url"], token)
        for k, v in langs.items():
            lang_bytes[k] = lang_bytes.get(k, 0) + int(v)

    return {
        "username": username,
        "public_repos": int(user.get("public_repos") or project_repos + 1),
        "project_repos": project_repos,
        "live_apps": live_apps,
        "stars": stars,
        "followers": int(user.get("followers") or 0),
        "languages": lang_bytes,
        "updated": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d"),
    }


def fmt_size(num_bytes: int) -> str:
    if num_bytes >= 1_000_000:
        return f"{num_bytes / 1_000_000:.2f} MB"
    return f"{num_bytes / 1_000:.1f} KB"


def render_svg(stats: dict) -> str:
    W, H = 960, 290
    langs = stats["languages"]
    total = max(1, sum(langs.values()))
    ordered = sorted(langs.items(), key=lambda kv: kv[1], reverse=True)[:6]

    # Stacked overview bar
    bar_x, bar_y, bar_w, bar_h = 448, 86, 468, 13
    cur_x = bar_x
    stacked = []
    for i, (name, b) in enumerate(ordered):
        seg_w = max(3.0, (b / total) * bar_w)
        if i == len(ordered) - 1:
            seg_w = max(0.0, bar_x + bar_w - cur_x)
        col = LANG_COLORS.get(name, "#F472B6")
        stacked.append(f'<rect x="{cur_x:.1f}" y="{bar_y}" width="{seg_w:.1f}" height="{bar_h}" fill="{col}"/>')
        cur_x += seg_w

    # Detailed horizontal bars
    lang_rows = []
    ry = 124
    track_w = 278
    for name, b in ordered:
        pct = (b / total) * 100
        fill_w = max(3.0, (b / total) * track_w)
        col = LANG_COLORS.get(name, "#F472B6")
        lang_rows.append(
            f'<text x="448" y="{ry}" font-family="\'Cascadia Code\', Consolas, \'DejaVu Sans Mono\', monospace" font-size="11.5" font-weight="700" fill="#FFE6F6">{name}</text>'
            f'<rect x="556" y="{ry - 9}" width="{track_w}" height="9" rx="2" fill="#1c0922"/>'
            f'<rect x="556" y="{ry - 9}" width="{fill_w:.1f}" height="9" rx="2" fill="{col}"/>'
            f'<text x="916" y="{ry}" text-anchor="end" font-family="\'Cascadia Code\', Consolas, \'DejaVu Sans Mono\', monospace" font-size="11" fill="#F5B8E4">{pct:5.1f}%</text>'
        )
        ry += 24

    # Metric tiles on the left (3 rows x 2 cols, stacked layout = zero overlap)
    metrics = [
        ("PUBLIC REPOS", str(stats["public_repos"]), f"{stats['project_repos']} project repos"),
        ("LIVE APPS", str(stats["live_apps"]), "Cloudflare + Render"),
        ("CODEBASE", fmt_size(sum(langs.values())), "excl. profile repo"),
        ("HACKERRANK", "TOP 12%", "#526 of 4,448"),
        ("BASED IN", "BLR, IN", "Bengaluru, India"),
        ("AGENTPROOF", "0.93 κ", "5/5 bugs • 105 tests"),
    ]
    tiles = []
    for idx, (label, value, sub) in enumerate(metrics):
        col_i = idx % 2
        row_i = idx // 2
        tx = 44 + col_i * 186
        ty = 66 + row_i * 64
        tiles.append(
            f'<rect x="{tx}" y="{ty}" width="174" height="56" rx="3" fill="#0d0411" stroke="#47134e" stroke-width="1"/>'
            f'<text x="{tx + 12}" y="{ty + 15}" font-family="\'Cascadia Code\', Consolas, \'DejaVu Sans Mono\', monospace" font-size="8.8" font-weight="700" letter-spacing="1.0" fill="#C988BF">{label}</text>'
            f'<text x="{tx + 12}" y="{ty + 34}" font-family="\'Cascadia Code\', Consolas, \'DejaVu Sans Mono\', monospace" font-size="16" font-weight="700" fill="#FFFFFF">{value}</text>'
            f'<text x="{tx + 12}" y="{ty + 48}" font-family="\'Cascadia Code\', Consolas, \'DejaVu Sans Mono\', monospace" font-size="9" fill="#FF79D1">{sub}</text>'
        )

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="100%" height="{H}">
  <defs>
    <clipPath id="barClip">
      <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="3"/>
    </clipPath>
    <linearGradient id="titleGrad" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#29082e"/>
      <stop offset="50%" stop-color="#140418"/>
      <stop offset="100%" stop-color="#29082e"/>
    </linearGradient>
  </defs>

  <rect width="{W}" height="{H}" fill="#000000"/>
  <!-- Retro OS Window Frame -->
  <rect x="24" y="10" width="{W - 48}" height="{H - 20}" rx="4" fill="#060208" stroke="#FF6EC7" stroke-opacity="0.75" stroke-width="1.3"/>
  <rect x="24" y="10" width="{W - 48}" height="28" rx="4" fill="url(#titleGrad)"/>
  <rect x="24" y="34" width="{W - 48}" height="4" fill="#18051c"/>
  <line x1="24" y1="38" x2="{W - 24}" y2="38" stroke="#FF6EC7" stroke-opacity="0.5" stroke-width="1"/>
  <text x="44" y="29" font-family="'Cascadia Code', Consolas, 'DejaVu Sans Mono', monospace" font-size="11.5" font-weight="700" letter-spacing="1.4" fill="#FFE6F6">TELEMETRY.EXE — @{stats["username"]}</text>
  <text x="916" y="29" text-anchor="end" font-family="'Cascadia Code', Consolas, 'DejaVu Sans Mono', monospace" font-size="11.5" fill="#FF79D1">─   □   ×</text>

  <!-- Vertical divider -->
  <line x1="426" y1="54" x2="426" y2="254" stroke="#3b0e40" stroke-width="1"/>

  <!-- Left panel header -->
  <text x="44" y="57" font-family="'Cascadia Code', Consolas, 'DejaVu Sans Mono', monospace" font-size="10" font-weight="700" letter-spacing="1.4" fill="#FF6EC7">▸ SYSTEM_SNAPSHOT</text>
  {"".join(tiles)}

  <!-- Right panel header -->
  <text x="448" y="57" font-family="'Cascadia Code', Consolas, 'DejaVu Sans Mono', monospace" font-size="10" font-weight="700" letter-spacing="1.4" fill="#FF6EC7">▸ LANGUAGE_DISTRIBUTION</text>
  <text x="916" y="57" text-anchor="end" font-family="'Cascadia Code', Consolas, 'DejaVu Sans Mono', monospace" font-size="9.5" fill="#C988BF">by bytes across {stats["project_repos"]} repos</text>

  <g clip-path="url(#barClip)">
    {"".join(stacked)}
  </g>
  <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="3" fill="none" stroke="#47134e" stroke-width="0.8"/>

  {"".join(lang_rows)}

  <!-- Footer status -->
  <text x="44" y="270" font-family="'Cascadia Code', Consolas, 'DejaVu Sans Mono', monospace" font-size="9.2" fill="#A776AA">SELF-HOSTED SVG  •  ZERO EXTERNAL API FAILURES</text>
  <text x="916" y="270" text-anchor="end" font-family="'Cascadia Code', Consolas, 'DejaVu Sans Mono', monospace" font-size="9.2" fill="#A776AA">UPDATED {stats["updated"]}  •  AUTO-SYNC: DAILY</text>
</svg>
'''
    return svg


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--user", default="afrah-s")
    parser.add_argument("--seed-json", default=None, help="Optional local JSON snapshot for offline generation")
    args = parser.parse_args()

    if args.seed_json:
        with open(args.seed_json, "r", encoding="utf-8") as f:
            stats = json.load(f)
    else:
        token = os.environ.get("GITHUB_TOKEN")
        stats = fetch_stats(args.user, token)

    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        f.write(render_svg(stats))
    print(f"Wrote {OUT_PATH} (updated {stats['updated']})")


if __name__ == "__main__":
    sys.exit(main())
