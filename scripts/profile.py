#!/usr/bin/env python3
"""Generate the profile stats, link buttons, project cards and game tiles as light/dark SVGs.

Usage: python scripts/profile.py [assets_dir]

Only the standard library is used. Live numbers (release versions, repository,
release and contribution counts) come from the GitHub API; when a request fails
the last known value in assets/profile-data.json is used, so a bad run never
produces an empty card.

Tokens (both optional, read from the environment):
  GITHUB_TOKEN   any token that can read public repositories
  PROFILE_TOKEN  the user's own token; makes the contribution count include private work
"""
import base64
import json
import os
import re
import sys
import urllib.request
from html import escape
from pathlib import Path

USER = "berksemerci"
ORG = "NidusByte-Tech"
ROOT = Path(__file__).resolve().parent.parent
ICONS = ROOT / "assets" / "icons"
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif"
MONO = "ui-monospace,SFMono-Regular,'SF Mono',Menlo,Consolas,monospace"

THEMES = {
    "dark": dict(bg="#0d1117", card="#111823", card2="#0e1420", border="#263042", text="#e6edf3",
                 muted="#8b98a9", faint="#5d6b7e", chip="#1a2433", dot="#2b3a52", teal="#30d5c8", blue="#6ea0ff"),
    "light": dict(bg="#ffffff", card="#ffffff", card2="#f6f8fb", border="#d5dce6", text="#1b2330",
                  muted="#556274", faint="#8492a6", chip="#eef2f7", dot="#c9d3e0", teal="#0b9c90", blue="#2f62d8"),
}
LANG = {"Rust": "#dea584", "TypeScript": "#3178c6", "JavaScript": "#f1e05a", "Python": "#3572A5",
        "Go": "#00ADD8", "C#": "#178600"}

# The wide card comes first, the others follow NIDUS_COLS per row. Like COLS below, the number is part
# of the file path (cards/3col/), so update README.md with it.
NIDUS_COLS = 3
# kind: what the project is. The version pill is the latest release of repo.
NIDUS = [
    dict(slug="tarkon", name="Tarkon", repo=f"{ORG}/tarkon", icon="tarkon.svg", bleed=True, accent="#30d5c8",
         kind="Local AI model manager", lang="Rust", stack="Tauri · React", wide=True,
         desc="Discover, verify, install, benchmark and run local AI models from Hugging Face on your own "
              "hardware. Zero telemetry, no account, instant offline mode. Ships as a desktop app and a headless CLI."),
    dict(slug="netalp", name="Netalp", repo=f"{ORG}/netalp", icon="netalp.svg", accent="#5b8cff",
         kind="Network repair toolkit", lang="Rust", stack="egui · CLI",
         desc="Flush DNS, renew IP, manage the proxy and find the clearest Wi-Fi channel."),
    dict(slug="papirus", name="Papirus", repo=f"{ORG}/papirus", icon="papirus.svg", bleed=True, accent="#23a692",
         kind="Offline document toolkit", lang="Python", stack="FastAPI · pywebview",
         desc="Merge, split, compress, convert, OCR, sign and redact PDFs. No cloud."),
    dict(slug="imperk", name="Imperk", repo=f"{ORG}/imperk", icon="imperk.svg", accent="#7de8c9",
         kind="Shutdown and sleep timer", lang="Go", stack="Fyne",
         desc="Schedule a shutdown, restart or sleep after a delay or at a set time."),
    dict(slug="yontu", name="Yontu", repo=f"{ORG}/yontu", icon="yontu.svg", accent="#bb6b45",
         kind="Offline video converter", lang="Rust", stack="egui · FFmpeg",
         desc="Convert between MP4, MKV, WebM and more, or re-encode to shrink files."),
    dict(slug="kargun", name="Kargun", repo=f"{ORG}/kargun", icon="kargun.svg", bleed=True, accent="#ff5500",
         kind="File recovery and erasure", lang="Rust", stack="Slint",
         desc="Recover deleted files, or securely erase the ones you never want back."),
    dict(slug="kor-guard", name="Kor Guard", repo=f"{ORG}/kor-guard", icon="kor-guard.svg", accent="#e84432",
         kind="Digital footprint manager", lang="Rust", stack="egui · CLI",
         desc="Find, inventory and clean up your online accounts. On-device and encrypted."),
]
SIDE = [  # slug, name, emoji or icon file, color; all in one row
    ("five-million", "Türkiye in 5M Years", "🌍", "#f5b400"),
    ("notch-score", "NotchScore", "notch-score.png", "#8fd3fe"),
    ("pitch-plan", "Pitch Plan", "⚽", "#3ecf6e"),
    ("how-many-almonds", "How Many Almonds?", "🌰", "#c98b4e"),
    ("unit-converter", "Unit Converter", "📐", "#7c8cff"),
    ("colorex", "Colorex", "🎨", "#ff6fb1"),
]

# Cards per row. It is part of the file path (games/4col/), so a new layout gets new URLs and
# GitHub's image cache cannot mix old and new card sizes. Update the paths in README.md with it.
COLS = 4
FEATURED = [  # slug, name, genre, color; the picture is assets/covers/<slug>.jpg (the game's main menu)
    ("cancan-race", "Cancan Race", "3D toy car racing", "#ffae12"),
    ("moussy", "Moussy", "Cat and mouse chase", "#e0533d"),
    ("okey-native", "Okey Native", "3D Okey and 101 Okey", "#2f9e5b"),
    ("tavla-native", "Tavla Native", "Tavla and Gülbahar", "#c9803f"),
    ("boat-game", "Boat Game", "Realistic sea voyages", "#2f80ed"),
    ("tipi", "Tipi", "Yeti ski survival", "#e5392f"),
    ("atv-rally", "ATV Rally", "Off-road racing", "#c5d92d"),
    ("son-tas", "Son Taş", "3D curling", "#3b82f6"),
]

GAMES = [  # slug, name, color
    ("all-pix", "All-Pix", "#ff6b6b"),
    ("color-blast", "Color Blast", "#ffb347"),
    ("cuberis", "Cuberis", "#6ee7b7"),
    ("digi-snake", "Digi Snake", "#5eead4"),
    ("neon-dobisko", "Neon Dobişko", "#c084fc"),
    ("mathpoly", "MathPoly", "#facc15"),
    ("neon-hockey", "Neon Hockey", "#38bdf8"),
    ("open-sudoku", "Open Sudoku", "#a3e635"),
    ("balloon-pat", "PAT!", "#f87171"),
    ("x-o-x", "X-O-X", "#fb7185"),
]

LINKS = [  # slug, label, icon, accent per theme (support buttons only)
    ("website", "Website", "globe", None),
    ("email", "Email", "mail", None),
    ("x", "X", "si:x", None),
    ("bluesky", "Bluesky", "si:bluesky", None),
    ("mastodon", "Mastodon", "si:mastodon", None),
    ("daily", "daily.dev", "si:dailydotdev", None),
    ("coffee", "Buy Me a Coffee", "si:buymeacoffee", {"dark": "#ffdd00", "light": "#b58500"}),
    ("sponsors", "Sponsor", "si:githubsponsors", {"dark": "#f778ba", "light": "#bf3989"}),
]
# 24x24 line icons
LINE = {
    "globe": "M12 3a9 9 0 100 18 9 9 0 000-18zM3 12h18M12 3c2.6 2.5 3.9 5.5 3.9 9s-1.3 6.5-3.9 9c-2.6-2.5-3.9-5.5-3.9-9S9.400 5.500 12 3z",
    "mail": "M4 6h16a1 1 0 011 1v10a1 1 0 01-1 1H4a1 1 0 01-1-1V7a1 1 0 011-1zM3.500 7.500l8.500 6 8.500-6",
}
FULL = 846  # README column width on a desktop profile page


def slot(i, n, gap=12):
    """Image width, card width and card offset for card i of n in a row. The gutter is drawn inside the images."""
    img, w = FULL / n, (FULL - gap * (n - 1)) / n
    return img, w, i * (img - w) / (n - 1)

WIDTHS = {c: 0.28 for c in "iljI.,:;'|!"}
WIDTHS.update({c: 0.36 for c in "ftr()-·"})
WIDTHS.update({c: 0.86 for c in "mwMW"})
WIDTHS.update({" ": 0.27})


def text_width(s, size, bold=False):
    total = 0.0
    for ch in s:
        if ch in WIDTHS:
            total += WIDTHS[ch]
        elif ch.isupper() or ch.isdigit():
            total += 0.64 if ch.isupper() else 0.56
        else:
            total += 0.53
    return total * size * (1.06 if bold else 1.0)


def wrap(s, size, width, max_lines):
    lines, cur = [], ""
    for word in s.split():
        trial = f"{cur} {word}".strip()
        if text_width(trial, size) <= width or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    lines.append(cur)
    if len(lines) > max_lines:
        last = lines[max_lines - 1]
        while text_width(last + "…", size) > width:
            last = last.rsplit(" ", 1)[0]
        lines = lines[:max_lines - 1] + [last.rstrip(".,:") + "…"]
    return lines


# ---------- data ----------

def api(url, token, body=None):
    headers = {"User-Agent": "profile-cards", "Accept": "application/vnd.github+json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = json.dumps(body).encode() if body else None
    with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=headers), timeout=30) as r:
        return json.load(r)


def semver(tag):
    return tuple(int(n) for n in re.findall(r"\d+", tag)[:3])


def collect(cache):
    """Refresh every number we can reach; keep the cached one otherwise."""
    public = os.environ.get("GITHUB_TOKEN") or None
    own = os.environ.get("PROFILE_TOKEN") or public
    data = dict(cache)

    def attempt(key, fn):
        try:
            data[key] = fn()
        except Exception as exc:  # keep the previous value
            print(f"  ! {key}: {exc}", file=sys.stderr)

    def repos():
        mine = [r for r in api(f"https://api.github.com/users/{USER}/repos?per_page=100", public)
                if not r["fork"] and not r["archived"] and r["name"].lower() != USER]
        org = [r for r in api(f"https://api.github.com/orgs/{ORG}/repos?type=public&per_page=100", public)
               if not r["fork"] and not r["archived"] and r["name"] != ".github"]
        return [r["full_name"] for r in mine + org]

    attempt("repo_names", repos)

    def releases():
        versions, total = {}, 0
        for full in data.get("repo_names", []):
            rel = [r for r in api(f"https://api.github.com/repos/{full}/releases?per_page=100", public)
                   if not r["draft"]]
            total += len(rel)
            stable = [r["tag_name"] for r in rel if not r["prerelease"] and re.match(r"v\d", r["tag_name"])]
            if stable:
                versions[full.lower()] = max(stable, key=semver)
        return {"versions": versions, "total": total}

    attempt("releases", releases)

    def contributions():
        q = "{user(login:\"%s\"){contributionsCollection{contributionCalendar{totalContributions}}}}" % USER
        res = api("https://api.github.com/graphql", own, {"query": q})
        return res["data"]["user"]["contributionsCollection"]["contributionCalendar"]["totalContributions"]

    if own:
        attempt("contributions", contributions)
    return data


# ---------- drawing ----------

def svg(w, h, body, label):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
            f'role="img" aria-label="{escape(label)}">\n<title>{escape(label)}</title>\n{body}\n</svg>\n')


def data_uri(path):
    mime = {".svg": "image/svg+xml", ".png": "image/png", ".jpg": "image/jpeg"}[path.suffix]
    return f"data:{mime};base64,{base64.b64encode(path.read_bytes()).decode()}"


def pill(x_right, y, label, color, t):
    w = round(text_width(label, 11) + 18)
    x = x_right - w
    return (f'<rect x="{x}" y="{y}" width="{w}" height="22" rx="11" fill="{color}" fill-opacity="0.12" '
            f'stroke="{color}" stroke-opacity="0.55"/>'
            f'<text x="{x + w / 2}" y="{y + 15}" text-anchor="middle" font-family="{MONO}" font-size="11" '
            f'font-weight="600" fill="{t["text"]}">{escape(label)}</text>')


def card(p, theme, versions, i=0):
    """A project card; i is its position among the cards that are not wide."""
    t = THEMES[theme]
    wide = p.get("wide")
    img, w, dx = (FULL, FULL, 0) if wide else slot(i % NIDUS_COLS, NIDUS_COLS)
    w, size, step = round(w, 1), 13 if wide else 12.5, 19 if wide else 18
    lines = wrap(p["desc"], size, w - 42, 2)
    h = 150
    acc = p["accent"]
    uid = p["slug"].replace("-", "")
    out = [
        f'<defs><radialGradient id="g{uid}" cx="0" cy="0" r="1" gradientUnits="userSpaceOnUse" '
        f'gradientTransform="translate(40 30) scale({w * 0.55} 150)"><stop offset="0" stop-color="{acc}" '
        f'stop-opacity="{0.20 if theme == "dark" else 0.16}"/><stop offset="1" stop-color="{acc}" stop-opacity="0"/>'
        f'</radialGradient><clipPath id="c{uid}"><rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="14"/>'
        f'</clipPath><clipPath id="i{uid}"><rect x="20" y="20" width="44" height="44" rx="11"/></clipPath></defs>',
        f'<rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="14" fill="{t["card"]}"/>',
        f'<g clip-path="url(#c{uid})"><rect width="{w}" height="{h}" fill="url(#g{uid})"/>'
        f'<rect x="0" y="0" width="{w}" height="2" fill="{acc}" fill-opacity="0.85"/></g>',
        f'<rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="14" fill="none" stroke="{t["border"]}"/>',
    ]
    pad = 0 if p.get("bleed") else 8
    out.append(f'<rect x="20" y="20" width="44" height="44" rx="11" fill="#f4f6f9" stroke="{t["border"]}"/>'
               f'<image href="{data_uri(ICONS / p["icon"])}" x="{20 + pad}" y="{20 + pad}" width="{44 - 2 * pad}" '
               f'height="{44 - 2 * pad}" clip-path="url(#i{uid})" preserveAspectRatio="xMidYMid meet"/>')
    out.append(f'<text x="78" y="39" font-family="{FONT}" font-size="17" font-weight="650" fill="{t["text"]}">'
               f'{escape(p["name"])}</text>'
               f'<text x="78" y="58" font-family="{FONT}" font-size="{size - 0.5:g}" fill="{t["muted"]}">{escape(p["kind"])}</text>')
    out.append(pill(w - (20 if wide else 16), 20, versions.get(p["repo"].lower(), "Source"), acc, t))
    for n, line in enumerate(lines):
        out.append(f'<text x="20" y="{88 + n * step}" font-family="{FONT}" font-size="{size:g}" fill="{t["text"]}" '
                   f'fill-opacity="0.86">{escape(line)}</text>')
    out.append(f'<circle cx="26" cy="{h - 19}" r="5" fill="{LANG[p["lang"]]}"/>'
               f'<text x="38" y="{h - 15}" font-family="{FONT}" font-size="12" fill="{t["muted"]}">{escape(p["lang"])}'
               f'<tspan fill="{t["faint"]}">  ·  {escape(p["stack"])}</tspan></text>')
    label = f'{p["name"]}: {p["kind"]}. {p["desc"]}'
    return placed("\n".join(out), img, h, dx, label, 5)


def glyph(icon, x, y, size, color):
    """A line icon or a Simple Icons brand mark, drawn in a size x size box."""
    k = size / 24
    if icon.startswith("si:"):
        d = re.search(r' d="([^"]+)"', (ICONS / "si" / f"{icon[3:]}.svg").read_text(encoding="utf-8")).group(1)
        return f'<path transform="translate({x} {y}) scale({k:.4f})" d="{d}" fill="{color}"/>'
    return (f'<path transform="translate({x} {y}) scale({k:.4f})" d="{LINE[icon]}" fill="none" stroke="{color}" '
            f'stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/>')


def fit_row(natural, gap):
    """Stretch cards of the given content widths over the README column: (card width, offset, image width) for each.
    The gutters are drawn inside the images, so together they are exactly FULL wide."""
    last = len(natural) - 1
    pad = (FULL - gap * last - sum(natural)) / len(natural)
    return [(n + pad, 0 if i == 0 else gap / 2, n + pad + gap / (2 if i in (0, last) else 1))
            for i, n in enumerate(natural)]


def link_row():
    return fit_row([text_width(label, 13.5, True) + 24 for _, label, _, _ in LINKS], 8)


def side_row():
    return fit_row([text_width(name, 12.8, True) + 33 for _, name, _, _ in SIDE], 7)


def link_button(i, theme):
    slug, label, icon, accent = LINKS[i]
    t = THEMES[theme]
    w, dx, img = link_row()[i]
    h, color = 42, accent[theme] if accent else t["teal"]
    fill, stroke = (f'fill="{color}" fill-opacity="0.10"', f'stroke="{color}" stroke-opacity="0.55"') if accent else (
        f'fill="{t["card2"]}"', f'stroke="{t["border"]}"')
    x = (w - text_width(label, 13.5, True) - 24) / 2
    body = (f'<rect x="0.5" y="0.5" width="{w - 1:.2f}" height="{h - 1}" rx="10" {fill} {stroke}/>'
            + glyph(icon, round(x, 2), 13, 16, color)
            + f'<text x="{x + 24:.2f}" y="26" font-family="{FONT}" font-size="13.5" font-weight="600" '
              f'fill="{t["text"]}">{escape(label)}</text>')
    return placed(body, round(img, 2), h, round(dx, 2), label)


def panel(uid, w, h, color, t, theme, glow=0.55):
    """Rounded card background with a soft glow of the project colour in the top left corner."""
    return (f'<defs><radialGradient id="g{uid}" cx="0" cy="0" r="1" gradientUnits="userSpaceOnUse" '
            f'gradientTransform="translate(30 20) scale({w * glow:.1f} {h * 1.3:.1f})"><stop offset="0" stop-color="{color}" '
            f'stop-opacity="{0.20 if theme == "dark" else 0.15}"/><stop offset="1" stop-color="{color}" stop-opacity="0"/>'
            f'</radialGradient></defs>'
            f'<rect x="0.5" y="0.5" width="{w - 1:.1f}" height="{h - 1}" rx="12" fill="{t["card"]}"/>'
            f'<rect x="0.5" y="0.5" width="{w - 1:.1f}" height="{h - 1}" rx="12" fill="url(#g{uid})" stroke="{t["border"]}"/>')


def placed(body, img, h, dx, label, below=0):
    """Shift the card to its place in the row; `below` adds room under it when rows share a paragraph."""
    return svg(f"{img:g}", h + below, f'<g transform="translate({dx:g} 0)">{body}</g>', label)


def side_card(i, theme):
    slug, name, icon, color = SIDE[i]
    t = THEMES[theme]
    w, dx, img = side_row()[i]
    h, uid = 46, slug.replace("-", "")
    x = (w - text_width(name, 12.8, True) - 33) / 2
    body = panel(uid, w, h, color, t, theme, 0.9)
    if "." in icon:
        body += (f'<clipPath id="i{uid}"><rect x="{x:.2f}" y="10" width="26" height="26" rx="7"/></clipPath>'
                 f'<image href="{data_uri(ICONS / icon)}" x="{x:.2f}" y="10" width="26" height="26" '
                 f'clip-path="url(#i{uid})" preserveAspectRatio="xMidYMid meet"/>')
    else:
        body += (f'<rect x="{x + 0.5:.2f}" y="10.5" width="25" height="25" rx="7" fill="{color}" fill-opacity="0.16" '
                 f'stroke="{color}" stroke-opacity="0.35"/><text x="{x + 13:.2f}" y="28" text-anchor="middle" '
                 f'font-size="14">{icon}</text>')
    body += (f'<text x="{x + 33:.2f}" y="27.5" font-family="{FONT}" font-size="12.5" font-weight="650" '
             f'fill="{t["text"]}">{escape(name)}</text>')
    return placed(body, round(img, 2), h, round(dx, 2), name)


def featured_card(i, theme):
    slug, name, genre, color = FEATURED[i]
    t = THEMES[theme]
    img, w, dx = slot(i % COLS, COLS)
    h, ch, uid = 170, 114, slug.replace("-", "")  # 114 keeps the 16:9 screenshot whole
    body = (f'<defs><clipPath id="c{uid}"><rect x="0.5" y="0.5" width="{w - 1:.1f}" height="{h - 1}" rx="13"/></clipPath>'
            f'<radialGradient id="g{uid}" cx="0" cy="0" r="1" gradientUnits="userSpaceOnUse" '
            f'gradientTransform="translate(20 {h}) scale({w:.1f} 60)"><stop offset="0" stop-color="{color}" '
            f'stop-opacity="{0.26 if theme == "dark" else 0.18}"/><stop offset="1" stop-color="{color}" stop-opacity="0"/>'
            f'</radialGradient></defs><g clip-path="url(#c{uid})"><rect width="{w:.1f}" height="{h}" fill="{t["card"]}"/>'
            f'<rect y="{ch}" width="{w:.1f}" height="{h - ch}" fill="url(#g{uid})"/>'
            f'<image href="{data_uri(ROOT / "assets" / "covers" / f"{slug}.jpg")}" width="{w:.1f}" height="{ch}" '
            f'preserveAspectRatio="xMidYMid slice"/><rect y="{ch}" width="{w:.1f}" height="2" fill="{color}"/></g>'
            f'<rect x="0.5" y="0.5" width="{w - 1:.1f}" height="{h - 1}" rx="13" fill="none" stroke="{t["border"]}"/>'
            f'<text x="14" y="{ch + 27}" font-family="{FONT}" font-size="15.5" font-weight="650" fill="{t["text"]}">'
            f'{escape(name)}</text><text x="14" y="{ch + 45}" font-family="{FONT}" font-size="12" fill="{t["muted"]}">'
            f'{escape(genre)}</text>'
            f'<circle cx="{w - 27:.1f}" cy="{ch + 29}" r="14" fill="{color}" fill-opacity="0.16" stroke="{color}" '
            f'stroke-opacity="0.6"/><path d="M{w - 31:.1f} {ch + 22.5} l11 6.5 l-11 6.5 z" fill="{color}"/>')
    return placed(body, img, h, dx, f"Play {name}: {genre}", 5)


def game_tile(k, theme):
    """Mini game chip. A 5x5 symmetric pixel emblem is derived from the slug, so every game gets its own."""
    slug, name, color = GAMES[k]
    t = THEMES[theme]
    img, w, dx = slot(k % 5, 5, 10)
    seed = sum((i + 1) * ord(c) for i, c in enumerate(slug))
    cells = []
    for r in range(5):
        for c in range(3):
            seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
            if (seed >> 16) % 5 < 3:
                cells += [(c, r)] + ([(4 - c, r)] if c < 2 else [])
    px = "".join(f'<rect x="{14 + c * 5}" y="{12 + r * 5}" width="4.3" height="4.3" rx="1" fill="{color}" '
                 f'fill-opacity="{0.95 if theme == "dark" else 0.85}"/>' for c, r in cells)
    body = (panel(slug.replace("-", ""), w, 48, color, t, theme, 0.8) + px
            + f'<text x="50" y="29" font-family="{FONT}" font-size="13.5" font-weight="600" fill="{t["text"]}">'
              f'{escape(name)}</text>')
    return placed(body, img, 48, dx, f"Play {name}", 4)


def stats(theme, data):
    t = THEMES[theme]
    w, h = 846, 96
    items = [
        ("10+", "years in IT and software"),
        (str(len(data.get("repo_names", [])) or "–"), "open-source repositories"),
        (str(data.get("releases", {}).get("total", "–")), "releases shipped"),
        (f'{data["contributions"]:,}' if data.get("contributions") else "–", "contributions in the last year"),
    ]
    out = [f'<defs><linearGradient id="v" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{t["teal"]}"/>'
           f'<stop offset="1" stop-color="{t["blue"]}"/></linearGradient></defs>'
           f'<rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="14" fill="{t["card2"]}" stroke="{t["border"]}"/>']
    cell = w / len(items)
    for i, (value, label) in enumerate(items):
        cx = cell * i + cell / 2
        if i:
            out.append(f'<line x1="{cell * i}" y1="22" x2="{cell * i}" y2="{h - 22}" stroke="{t["border"]}"/>')
        out.append(f'<text x="{cx}" y="46" text-anchor="middle" font-family="{FONT}" font-size="28" font-weight="750" '
                   f'letter-spacing="-0.5" fill="url(#v)">{escape(value)}</text>'
                   f'<text x="{cx}" y="70" text-anchor="middle" font-family="{FONT}" font-size="12.5" '
                   f'fill="{t["muted"]}">{escape(label)}</text>')
    return svg(w, h, "\n".join(out), ", ".join(f"{v} {l}" for v, l in items))


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "assets"
    cache_file = out / "profile-data.json"
    cache = json.loads(cache_file.read_text(encoding="utf-8")) if cache_file.exists() else {}
    data = collect(cache)
    versions = data.get("releases", {}).get("versions", {})

    def write(path, text):
        path = out / path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")

    write("profile-data.json", json.dumps(data, indent=2, sort_keys=True) + "\n")
    for theme in THEMES:
        write(f"stats-{theme}.svg", stats(theme, data))
        for i, item in enumerate(LINKS):
            write(f"links/{item[0]}-{theme}.svg", link_button(i, theme))
        for p in NIDUS:
            i = [q["slug"] for q in NIDUS if not q.get("wide")].index(p["slug"]) if not p.get("wide") else 0
            write(f'cards/{NIDUS_COLS}col/{p["slug"]}-{theme}.svg', card(p, theme, versions, i))
        for i, item in enumerate(SIDE):
            write(f"cards/{item[0]}-{theme}.svg", side_card(i, theme))
        for i, item in enumerate(FEATURED):
            write(f"games/{COLS}col/{item[0]}-{theme}.svg", featured_card(i, theme))
        for k, item in enumerate(GAMES):
            write(f"games/{item[0]}-{theme}.svg", game_tile(k, theme))
    print(f'{len(data.get("repo_names", []))} repos, {data.get("releases", {}).get("total")} releases, '
          f'{data.get("contributions")} contributions')
    for p in NIDUS:
        print(f'  {p["name"]}: {versions.get(p["repo"].lower(), "no release")}')


if __name__ == "__main__":
    main()
