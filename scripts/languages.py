"""Build a horizontal language bar (light + dark SVG) from a GitHub user's repositories.

Usage: GITHUB_TOKEN=... python scripts/languages.py <username> <out_dir>
Only language byte totals are written; repository names never appear in the output.
"""
import json
import os
import sys
import urllib.request
from xml.sax.saxutils import escape

USER = sys.argv[1] if len(sys.argv) > 1 else "berksemerci"
OUT = sys.argv[2] if len(sys.argv) > 2 else "assets"
TOP = 9
# Always shown in the legend, even when their share is below the top languages.
ALWAYS_SHOW = {"Astro"}
# The profile repository itself (only this script) is not counted.
EXCLUDE_REPOS = {USER.lower()}
# Organizations whose repositories count as my own work.
ORGS = ["NidusByte-Tech"]
# Real code size counts, but one repository adds at most this many bytes,
# so a single very large project cannot take over the whole bar.
REPO_CAP = 2_000_000
IGNORE = {"Dockerfile", "Shell", "Hack", "Inno Setup", "PowerShell", "Batchfile", "Makefile", "CMake", "jq", "Procfile", "Ruby"}

# GitHub Linguist colors
COLORS = {
    "TypeScript": "#3178c6", "JavaScript": "#f1e05a", "CSS": "#663399", "HTML": "#e34c26",
    "Python": "#3572A5", "Rust": "#dea584", "C#": "#178600", "PHP": "#4F5D95", "QML": "#44a51c",
    "Java": "#b07219", "C++": "#f34b7d", "C": "#555555", "Vue": "#41b883", "Julia": "#a270ba",
    "Go": "#00ADD8", "Kotlin": "#A97BFF", "Swift": "#F05138", "SCSS": "#c6538c", "Slint": "#2379F4", "ArkTS": "#0080ff", "Objective-C": "#438eff", "Astro": "#ff5a03",
}
OTHER_COLOR = "#8b949e"

THEMES = {
    "light": {"text": "#1b2330", "muted": "#556274", "faint": "#8492a6", "card": "#f6f8fb", "border": "#d5dce6"},
    "dark": {"text": "#e6edf3", "muted": "#8b98a9", "faint": "#5d6b7e", "card": "#0e1420", "border": "#263042"},
}


def api(url, auth=True):
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": "profile-languages"})
    # auth=False is for organization repos: the profile token cannot read them, so the
    # workflow's own token (PUBLIC_TOKEN) is used instead of an anonymous, rate-limited call.
    token = os.environ.get("GITHUB_TOKEN") if auth else os.environ.get("PUBLIC_TOKEN")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req) as r:
        return json.load(r)


def repos_of(base, auth=True):
    page = 1
    while True:
        batch = api(f"{base}&page={page}", auth)
        if not batch:
            return
        yield from batch
        page += 1


def collect():
    # /user/repos includes private repos when the token belongs to the user; fall back to public ones.
    try:
        me = api("https://api.github.com/user")["login"] if os.environ.get("GITHUB_TOKEN") else None
    except Exception:
        me = None
    sources = [("https://api.github.com/user/repos?affiliation=owner&per_page=100"
                if me == USER else f"https://api.github.com/users/{USER}/repos?per_page=100", True)]
    # The profile token is scoped to the user's own repos; organization repos are read
    # with the public token, so only their public repositories are counted.
    sources += [(f"https://api.github.com/orgs/{org}/repos?type=public&per_page=100", False) for org in ORGS]
    totals, seen = {}, set()
    for base, auth in sources:
        for repo in repos_of(base, auth):
            if repo.get("fork") or repo.get("archived") or repo["full_name"] in seen:
                continue
            if repo["name"].lower() in EXCLUDE_REPOS or repo["name"] == ".github":
                continue
            seen.add(repo["full_name"])
            langs = {k: v for k, v in api(repo["languages_url"], auth).items() if k not in IGNORE}
            repo_total = sum(langs.values())
            if not repo_total:
                continue
            weight = min(repo_total, REPO_CAP) / repo_total
            for lang, size in langs.items():
                totals[lang] = totals.get(lang, 0) + size * weight
    return totals


def build(totals, theme):
    t = THEMES[theme]
    total = sum(totals.values()) or 1
    items = sorted(totals.items(), key=lambda kv: -kv[1])
    top = items[:TOP]
    pinned = [kv for kv in items[TOP:] if kv[0] in ALWAYS_SHOW]
    if pinned:
        top = items[:TOP - len(pinned)] + pinned
    top = sorted(top, key=lambda kv: -kv[1])
    rest = [kv for kv in items if kv not in top]
    rows = [(name, size / total * 100, COLORS.get(name, OTHER_COLOR)) for name, size in top]
    if rest:
        rows.append(("Other", sum(s for _, s in rest) / total * 100, OTHER_COLOR))

    width, pad, bar_y, bar_h, gap = 846, 24, 26, 14, 3
    usable = width - 2 * pad
    font = "font-family=\"-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif\""

    # Segments are separated by a small gap; slices too thin to show still get one pixel.
    free = usable - gap * (len(rows) - 1)
    segs, x = [], pad
    for i, (name, pct, color) in enumerate(rows):
        w = max(free * pct / 100, 1) if i < len(rows) - 1 else max(width - pad - x, 1)
        segs.append(f'<rect x="{x:.2f}" y="{bar_y}" width="{w:.2f}" height="{bar_h}" rx="3" fill="{color}"><title>{escape(name)} {pct:.1f}%</title></rect>')
        x += w + gap

    cols, legend_y, row_h = 5, bar_y + bar_h + 36, 28
    col_w = usable / cols
    legend = []
    for i, (name, pct, color) in enumerate(rows):
        cx = pad + (i % cols) * col_w + 6
        cy = legend_y + (i // cols) * row_h
        legend.append(
            f'<circle cx="{cx:.1f}" cy="{cy - 4.5}" r="5.5" fill="{color}"/>'
            f'<text x="{cx + 13:.1f}" y="{cy}" fill="{t["text"]}" font-size="13.5" font-weight="600" {font}>{escape(name)}'
            f'<tspan fill="{t["muted"]}" font-weight="400" dx="7">{pct:.1f}%</tspan></text>'
        )
    note_y = legend_y + ((len(rows) - 1) // cols) * row_h + 30
    height = note_y + 20

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="Languages used across repositories">\n'
        f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="14" fill="{t["card"]}" stroke="{t["border"]}"/>\n'
        f'<clipPath id="bar"><rect x="{pad}" y="{bar_y}" width="{usable}" height="{bar_h}" rx="7"/></clipPath>\n'
        f'<g clip-path="url(#bar)">{"".join(segs)}</g>\n'
        f'{"".join(legend)}\n'
        f'<text x="{pad}" y="{note_y}" fill="{t["faint"]}" font-size="11.5" {font}>'
        f'Weighted by code size across my own repositories, private ones included, and public NidusByte repositories.</text>\n</svg>\n'
    )


def main():
    totals = collect()
    os.makedirs(OUT, exist_ok=True)
    for theme in THEMES:
        with open(os.path.join(OUT, f"languages-{theme}.svg"), "w", encoding="utf-8") as f:
            f.write(build(totals, theme))
    print(", ".join(f"{k}={v}" for k, v in sorted(totals.items(), key=lambda kv: -kv[1])))


if __name__ == "__main__":
    main()
