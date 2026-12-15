"""Generate self-hosted GitHub stats and language SVG cards for the profile README."""

import json
import os
import urllib.request
from pathlib import Path
from xml.sax.saxutils import escape

LOGIN = os.environ.get("GH_LOGIN", "miltonbabu")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"

QUERY = """
query($login: String!) {
  user(login: $login) {
    createdAt
    followers { totalCount }
    repositories(first: 100, ownerAffiliations: OWNER, privacy: PUBLIC, isFork: false) {
      totalCount
      nodes {
        name
        stargazerCount
        defaultBranchRef {
          target {
            ... on Commit { history { totalCount } }
          }
        }
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name color } }
        }
      }
    }
  }
}
"""

LANG_COLORS = {
    "Python": "#3572A5",
    "TypeScript": "#3178C6",
    "JavaScript": "#F1E05A",
    "HTML": "#E34C26",
    "CSS": "#563D7C",
    "Dockerfile": "#384D54",
    "Jupyter Notebook": "#DA5B0B",
    "Shell": "#89E051",
    "Java": "#B07219",
    "PLpgSQL": "#336790",
}


def fetch() -> dict:
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": LOGIN}}).encode(),
        headers={
            "Authorization": f"Bearer {TOKEN}",
            "Content-Type": "application/json",
            "User-Agent": f"{LOGIN}-profile-stats",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        payload = json.loads(resp.read().decode())
    if "errors" in payload:
        raise SystemExit(f"GraphQL errors: {payload['errors']}")
    return payload["data"]["user"]


def calculate(user: dict) -> dict:
    repos = user["repositories"]

    lang_size: dict[str, int] = {}
    lang_color: dict[str, str] = {}
    stars = 0
    commits = 0
    for repo in repos["nodes"]:
        stars += repo["stargazerCount"]
        branch = repo.get("defaultBranchRef") or {}
        target = branch.get("target") or {}
        commits += (target.get("history") or {}).get("totalCount", 0)
        for edge in repo["languages"]["edges"]:
            name = edge["node"]["name"]
            lang_size[name] = lang_size.get(name, 0) + edge["size"]
            lang_color[name] = edge["node"]["color"] or LANG_COLORS.get(name, "#8b5cf6")

    total_size = sum(lang_size.values()) or 1
    langs = [
        {
            "name": name,
            "pct": size / total_size * 100,
            "color": lang_color.get(name, LANG_COLORS.get(name, "#8b5cf6")),
        }
        for name, size in sorted(lang_size.items(), key=lambda kv: kv[1], reverse=True)
    ]

    return {
        "commits": commits,
        "repos": repos["totalCount"],
        "stars": stars,
        "followers": user["followers"]["totalCount"],
        "languages": len(lang_size),
        "since": user["createdAt"][:4],
        "langs": langs,
    }


def fmt(n: int) -> str:
    return f"{n:,}"


def stats_svg(s: dict) -> str:
    tiles = [
        ("TOTAL COMMITS", fmt(s["commits"]), "#67e8f9"),
        ("PUBLIC REPOS", fmt(s["repos"]), "#a78bfa"),
        ("STARS EARNED", fmt(s["stars"]), "#fbbf24"),
        ("FOLLOWERS", fmt(s["followers"]), "#34d399"),
        ("LANGUAGES USED", fmt(s["languages"]), "#67e8f9"),
        ("BUILDING SINCE", s["since"], "#a78bfa"),
    ]
    pad, gap, tw, th, top = 28, 16, 270, 104, 92
    width = pad * 2 + tw * 3 + gap * 2
    height = top + th * 2 + gap + pad
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" fill="none" role="img" aria-label="GitHub Stats for {escape(LOGIN)}">',
        "<defs>",
        f'<linearGradient id="bg" x1="0" y1="0" x2="{width}" y2="{height}" gradientUnits="userSpaceOnUse">'
        '<stop offset="0" stop-color="#050812"/><stop offset="0.55" stop-color="#0a0f26"/><stop offset="1" stop-color="#060a18"/>'
        "</linearGradient>",
        '<radialGradient id="glow" cx="0.5" cy="0.5" r="0.5"><stop offset="0" stop-color="#7c3aed" stop-opacity="0.35"/><stop offset="1" stop-color="#7c3aed" stop-opacity="0"/></radialGradient>',
        "</defs>",
        f'<rect x="0.75" y="0.75" width="{width - 1.5}" height="{height - 1.5}" rx="18" fill="url(#bg)" stroke="#1e293b" stroke-width="1.5"/>',
        '<circle cx="120" cy="20" r="200" fill="url(#glow)"/>',
        f'<text x="{pad}" y="48" font-family="Georgia, \'Times New Roman\', serif" font-size="25" font-weight="700" font-style="italic" fill="#e2e8f0">GitHub Stats</text>',
        f'<text x="{pad}" y="66" font-family="Consolas, monospace" font-size="12.5" fill="#64748b">@{escape(LOGIN)} · across public repositories</text>',
        f'<rect x="{width - pad - 130}" y="34" width="130" height="24" rx="12" fill="#0f172a" stroke="#22d3ee" stroke-opacity="0.35"/>',
        f'<circle cx="{width - pad - 114}" cy="46" r="3.5" fill="#34d399"/>',
        f'<text x="{width - pad - 104}" y="50" font-family="Consolas, monospace" font-size="11" fill="#a5f3fc">auto-updated</text>',
        f'<line x1="{pad}" y1="78" x2="{width - pad}" y2="78" stroke="#1e293b"/>',
    ]
    for i, (label, value, color) in enumerate(tiles):
        col, row = i % 3, i // 3
        x = pad + col * (tw + gap)
        y = top + row * (th + gap)
        parts.extend(
            [
                f'<g transform="translate({x} {y})">',
                f'<rect width="{tw}" height="{th}" rx="12" fill="#0f172a" fill-opacity="0.72" stroke="#1e293b"/>',
                f'<rect x="0" y="18" width="3" height="{th - 36}" rx="1.5" fill="{color}"/>',
                f'<text x="20" y="34" font-family="Consolas, monospace" font-size="10.5" fill="#7c8aa0" letter-spacing="0.8">{escape(label)}</text>',
                f'<text x="20" y="74" font-family="\'Trebuchet MS\', \'Gill Sans\', Verdana, sans-serif" font-size="31" font-weight="700" fill="{color}">{escape(value)}</text>',
                "</g>",
            ]
        )
    parts.append("</svg>")
    return "\n".join(parts)


def langs_svg(langs: list[dict]) -> str:
    shown = langs[:6]
    pad, width = 28, 900
    row_h = 30
    bar_y = 92
    height = bar_y + 46 + len(shown) * row_h + 18
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" fill="none" role="img" aria-label="Most used languages">',
        "<defs>",
        f'<linearGradient id="bg" x1="0" y1="0" x2="{width}" y2="{height}" gradientUnits="userSpaceOnUse"><stop offset="0" stop-color="#050812"/><stop offset="0.55" stop-color="#0a0f26"/><stop offset="1" stop-color="#060a18"/></linearGradient>',
        f'<clipPath id="bar"><rect x="{pad}" y="{bar_y}" width="{width - pad * 2}" height="14" rx="7"/></clipPath>',
        "</defs>",
        f'<rect x="0.75" y="0.75" width="{width - 1.5}" height="{height - 1.5}" rx="18" fill="url(#bg)" stroke="#1e293b" stroke-width="1.5"/>',
        f'<text x="{pad}" y="48" font-family="Georgia, \'Times New Roman\', serif" font-size="25" font-weight="700" font-style="italic" fill="#e2e8f0">Most Used Languages</text>',
        f'<text x="{pad}" y="66" font-family="Consolas, monospace" font-size="12.5" fill="#64748b">by code size across public repositories</text>',
        f'<line x1="{pad}" y1="78" x2="{width - pad}" y2="78" stroke="#1e293b"/>',
        f'<rect x="{pad}" y="{bar_y}" width="{width - pad * 2}" height="14" rx="7" fill="#0f172a"/>',
        '<g clip-path="url(#bar)">',
    ]
    x = float(pad)
    bar_w = width - pad * 2
    for lang in shown:
        seg = bar_w * (lang["pct"] / 100)
        parts.append(
            f'<rect x="{x:.2f}" y="{bar_y}" width="{max(seg, 2):.2f}" height="14" fill="{lang["color"]}"/>'
        )
        x += seg
    parts.append("</g>")

    y = bar_y + 46
    for i, lang in enumerate(shown):
        parts.extend(
            [
                f'<circle cx="{pad + 6}" cy="{y - 4}" r="5" fill="{lang["color"]}"/>',
                f'<text x="{pad + 22}" y="{y}" font-family="Consolas, monospace" font-size="13.5" fill="#c9d1d9">{escape(lang["name"])}</text>',
                f'<text x="{width - pad}" y="{y}" text-anchor="end" font-family="Consolas, monospace" font-size="13.5" fill="#67e8f9">{lang["pct"]:.1f}%</text>',
            ]
        )
        if i < len(shown) - 1:
            parts.append(
                f'<line x1="{pad}" y1="{y + 10}" x2="{width - pad}" y2="{y + 10}" stroke="#1e293b" stroke-opacity="0.55"/>'
            )
        y += row_h
    parts.append("</svg>")
    return "\n".join(parts)


def main() -> None:
    user = fetch()
    data = calculate(user)
    ASSETS.mkdir(exist_ok=True)
    (ASSETS / "stats.svg").write_text(stats_svg(data), encoding="utf-8")
    (ASSETS / "langs.svg").write_text(langs_svg(data["langs"]), encoding="utf-8")
    print(
        "Generated stats.svg and langs.svg:",
        {k: v for k, v in data.items() if k != "langs"},
        "langs:", [(l["name"], round(l["pct"], 1)) for l in data["langs"][:6]],
    )


if __name__ == "__main__":
    main()
