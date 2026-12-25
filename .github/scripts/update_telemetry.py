#!/usr/bin/env python3
"""Generate a compact, minimal assets/telemetry-card.svg from live GitHub API data."""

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
    project_repos = 0
    for r in repos:
        if r.get("fork") or r.get("name", "").lower() == username.lower():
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
        "languages": lang_bytes,
        "updated": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d"),
    }


def fmt_size(num_bytes: int) -> str:
    if num_bytes >= 1_000_000:
        return f"{num_bytes / 1_000_000:.1f} MB"
    return f"{num_bytes / 1_000:.0f} KB"


def render_svg(stats: dict) -> str:
    W, H = 880, 114
    langs = stats["languages"]
    total = max(1, sum(langs.values()))
    ordered = sorted(langs.items(), key=lambda kv: kv[1], reverse=True)

    # Top 4 + Other bucket for a clean single-row legend
    top = ordered[:4]
    other_bytes = sum(v for _, v in ordered[4:])
    segments = list(top)
    if other_bytes > 0:
        segments.append(("Other", other_bytes))

    bar_x, bar_y, bar_w, bar_h = 336, 46, 502, 12
    cur_x = bar_x
    stacked = []
    legend = []
    lx = bar_x
    for i, (name, b) in enumerate(segments):
        seg_w = max(4.0, (b / total) * bar_w)
        if i == len(segments) - 1:
            seg_w = max(0.0, bar_x + bar_w - cur_x)
        col = LANG_COLORS.get(name, "#A78BFA")
        stacked.append(f'<rect x="{cur_x:.1f}" y="{bar_y}" width="{seg_w:.1f}" height="{bar_h}" fill="{col}"/>')
        cur_x += seg_w

        pct = (b / total) * 100
        short = "TS" if name == "TypeScript" else "JS" if name == "JavaScript" else name
        legend.append(
            f'<circle cx="{lx + 4}" cy="80" r="3.5" fill="{col}"/>'
            f'<text x="{lx + 12}" y="83.5" font-family="\'Cascadia Code\', Consolas, \'DejaVu Sans Mono\', monospace" font-size="10.2" fill="#F5D0EC">{short} <tspan fill="#C988BF">{pct:.0f}%</tspan></text>'
        )
        lx += 100 if len(short) > 4 else 86

    # Compact 3-stat strip on the left
    metrics = [
        ("REPOS", str(stats["public_repos"]), 52),
        ("LIVE", str(stats["live_apps"]), 136),
        ("CODE", fmt_size(sum(langs.values())), 216),
    ]
    stat_nodes = "".join(
        f'<text x="{mx}" y="44" font-family="\'Cascadia Code\', Consolas, \'DejaVu Sans Mono\', monospace" font-size="9" font-weight="700" letter-spacing="1.2" fill="#C988BF">{label}</text>'
        f'<text x="{mx}" y="72" font-family="\'Cascadia Code\', Consolas, \'DejaVu Sans Mono\', monospace" font-size="22" font-weight="700" fill="#FFFFFF">{val}</text>'
        for label, val, mx in metrics
    )

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="100%" height="{H}">
  <defs>
    <clipPath id="langClip">
      <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="4"/>
    </clipPath>
  </defs>

  <rect width="{W}" height="{H}" fill="#0d1117"/>
  <rect x="24" y="10" width="{W - 48}" height="{H - 20}" rx="6" fill="#0b0610" stroke="#FF6EC7" stroke-opacity="0.55" stroke-width="1.2"/>

  {stat_nodes}
  <line x1="308" y1="28" x2="308" y2="86" stroke="#3b0e40" stroke-width="1"/>

  <text x="{bar_x}" y="36" font-family="'Cascadia Code', Consolas, 'DejaVu Sans Mono', monospace" font-size="9" font-weight="700" letter-spacing="1.2" fill="#FF6EC7">TOP LANGUAGES</text>
  <text x="838" y="36" text-anchor="end" font-family="'Cascadia Code', Consolas, 'DejaVu Sans Mono', monospace" font-size="8.8" fill="#A776AA">updated {stats["updated"]}</text>

  <g clip-path="url(#langClip)">
    {"".join(stacked)}
  </g>
  <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="4" fill="none" stroke="#47134e" stroke-width="0.8"/>

  {"".join(legend)}
</svg>
'''
    return svg


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--user", default="afrah-s")
    parser.add_argument("--seed-json", default=None)
    args = parser.parse_args()

    if args.seed_json:
        with open(args.seed_json, "r", encoding="utf-8") as f:
            stats = json.load(f)
    else:
        stats = fetch_stats(args.user, os.environ.get("GITHUB_TOKEN"))

    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        f.write(render_svg(stats))
    print(f"Wrote {OUT_PATH} (updated {stats['updated']})")


if __name__ == "__main__":
    sys.exit(main())
