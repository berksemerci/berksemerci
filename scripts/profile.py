#!/usr/bin/env python3
"""Generate the profile hero, link buttons, stats, focus tiles, project cards and game tiles as light/dark SVGs.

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

# kind: what the project is; pill: "release" pulls the latest version, anything else is shown as-is.
NIDUS = [
    dict(slug="tarkon", name="Tarkon", repo=f"{ORG}/tarkon", icon="tarkon.svg", bleed=True, accent="#30d5c8",
         kind="Local AI model manager", lang="Rust", stack="Tauri · React", pill="release", wide=True,
         desc="Discover, verify, install, benchmark and run local AI models from Hugging Face on your own "
              "hardware. Zero telemetry, no account, instant offline mode. Ships as a desktop app and a headless CLI."),
    dict(slug="netalp", name="Netalp", repo=f"{ORG}/netalp", icon="netalp.svg", accent="#5b8cff",
         kind="Network repair toolkit", lang="Rust", stack="egui · CLI", pill="release",
         desc="Flush DNS, renew IP, switch DNS providers, manage the system proxy and find the clearest Wi-Fi channel."),
    dict(slug="papirus", name="Papirus", repo=f"{ORG}/papirus", icon="papirus.svg", bleed=True, accent="#23a692",
         kind="Offline document toolkit", lang="Python", stack="FastAPI · pywebview", pill="release",
         desc="Merge, split, compress, convert, OCR, sign and redact PDFs. No sign-up, no cloud, no telemetry."),
    dict(slug="imperk", name="Imperk", repo=f"{ORG}/imperk", icon="imperk.svg", accent="#7de8c9",
         kind="Shutdown and sleep timer", lang="Go", stack="Fyne", pill="release",
         desc="Schedule a shutdown, restart or sleep after a delay or at a set time. Fully offline."),
    dict(slug="yontu", name="Yontu", repo=f"{ORG}/yontu", icon="yontu.svg", accent="#bb6b45",
         kind="Offline video converter", lang="Rust", stack="egui · FFmpeg", pill="release",
         desc="Convert between MP4, MKV, WebM, MOV and AVI, or re-encode to shrink files. Desktop app and CLI."),
]
HIGHLIGHTS = [
    dict(slug="we-hate-pdf", name="We Hate PDF", repo=f"{USER}/we-hate-pdf", icon="we-hate-pdf.svg", bleed=True,
         accent="#ff513e", kind="Offline PDF toolbox", lang="Python", stack="FastAPI · pywebview", pill="release",
         wide=True,
         desc="Merge, split, organize, compress and OCR PDFs, or convert them to Word, Excel and images. Everything "
              "runs on your own computer: no cloud, no sign-up. Windows, macOS and Linux."),
    dict(slug="five-million", name="Türkiye in 5M Years", emoji="🌍", accent="#f5b400", kind="Interactive 3D tectonic map",
         lang="JavaScript", stack="Three.js · Vite", pill="Live",
         desc="Illustrative tectonic scenario: move through time, pin a place and see where it drifts in 5 million years."),
    dict(slug="notch-score", name="NotchScore", repo=f"{USER}/notch-score", icon="notch-score.png", bleed=True,
         accent="#8fd3fe", kind="Live scores in a notch", lang="TypeScript", stack="Tauri · React", pill="release",
         desc="Football, NBA, EuroLeague, F1 and tennis scores in a frosted-glass notch. No accounts, no tracking."),
    dict(slug="pitch-plan", name="Pitch Plan", emoji="⚽", accent="#3ecf6e", kind="Football tactics board",
         lang="JavaScript", stack="Canvas", pill="Live",
         desc="Browser tactics board for amateur teams: formations, marking and runs, from 7v7 to 11v11."),
    dict(slug="how-many-almonds", name="How Many Almonds?", emoji="🌰", accent="#c98b4e", kind="AI water calculator",
         lang="JavaScript", stack="Static site", pill="Live",
         desc="Paste a prompt, estimate its tokens and water footprint, and see how many almonds it is worth."),
    dict(slug="unit-converter", name="Unit Converter", emoji="📐", accent="#7c8cff", kind="Units and calculators",
         lang="JavaScript", stack="PWA", pill="Live",
         desc="19 unit categories, 38 calculators and historical exchange rates, with batch runs and CSV export."),
    dict(slug="colorex", name="Colorex", emoji="🎨", accent="#ff6fb1", kind="Color studio",
         lang="JavaScript", stack="Vanilla JS", pill="Live",
         desc="Convert between HEX, RGB and HSL, explore shades and build harmonious palettes."),
]

GAMES = [
    ("all-pix", "All-Pix", "Pixel art", "#ff6b6b"),
    ("color-blast", "Color Blast", "Puzzle", "#ffb347"),
    ("cuberis", "Cuberis", "Falling blocks", "#6ee7b7"),
    ("digi-snake", "Digi Snake", "Snake", "#5eead4"),
    ("neon-dobisko", "Neon Dobişko", "Arcade maze", "#c084fc"),
    ("mathpoly", "MathPoly", "Math board game", "#facc15"),
    ("neon-hockey", "Neon Hockey", "Air hockey", "#38bdf8"),
    ("open-sudoku", "Open Sudoku", "Sudoku", "#a3e635"),
    ("balloon-pat", "PAT!", "Balloon popping", "#f87171"),
    ("x-o-x", "X-O-X", "Tic-tac-toe", "#fb7185"),
]

LINKS = [  # slug, label, icon, primary
    ("website", "berksemerci.com", "globe", False),
    ("email", "Email", "mail", False),
    ("x", "@Berk_Semerci", "si:x", False),
    ("bluesky", "Bluesky", "si:bluesky", False),
    ("coffee", "Buy me a coffee", "si:buymeacoffee", True),
]
# 24x24 line icons
LINE = {
    "globe": "M12 3a9 9 0 100 18 9 9 0 000-18zM3 12h18M12 3c2.6 2.5 3.9 5.5 3.9 9s-1.3 6.5-3.9 9c-2.6-2.5-3.9-5.5-3.9-9S9.400 5.500 12 3z",
    "mail": "M4 6h16a1 1 0 011 1v10a1 1 0 01-1 1H4a1 1 0 01-1-1V7a1 1 0 011-1zM3.500 7.500l8.500 6 8.500-6",
    "code": "M8 7l-5 5 5 5M16 7l5 5-5 5M13.500 5l-3 14",
    "board": "M4 5h16v14H4zM9.300 5v14M14.700 5v9",
    "server": "M4 5h16v6H4zM4 13h16v6H4zM7.500 8h.01M7.500 16h.01",
    "spark": "M11 4l1.900 5.100L18 11l-5.100 1.900L11 18l-1.900-5.100L4 11l5.100-1.900zM18.500 15l.800 2.200 2.200.800-2.200.800-.800 2.200-.800-2.200-2.200-.800 2.200-.800z",
    "pin": "M12 21s-6.500-5.600-6.500-10.500a6.500 6.500 0 0113 0C18.500 15.400 12 21 12 21zM12 8.200a2.300 2.300 0 100 4.600 2.300 2.300 0 000-4.600z",
    "box": "M12 3l8 4.500v9L12 21l-8-4.500v-9zM4 7.500l8 4.500 8-4.500M12 12v9",
}
FOCUS = [
    ("code", "Software Development", "Desktop, web and CLI products in Rust, TypeScript, Python, Go and C#, from architecture to release."),
    ("board", "Project Management", "Agile and Scrum delivery: roadmaps, sprints and releases that land on time."),
    ("server", "IT Infrastructure", "Secure, reliable systems and digital transformation aligned with business goals."),
    ("spark", "AI and Machine Learning", "Local model tooling, ML models with TensorFlow, PyTorch and scikit-learn, and AI-assisted workflows."),
    ("pin", "GIS", "Road networks, asset inventories and field tracking on the map."),
    ("box", "Open Source", "Local-first, privacy-focused desktop apps published under NidusByte."),
]
FIELD = [  # title, role, description, stack
    ("Road Identity Information System", "Project Manager",
     "GIS-based web platform for managing road network data, asset inventory and infrastructure attributes across large areas.",
     "ESRI · ASP.NET · PostgreSQL"),
    ("Daily Manufacturing & Inspection", "Project Manager",
     "Web application for monitoring daily construction progress and running digital road inspections and audits.",
     "ASP.NET · MySQL"),
    ("Guardrail Tender & Progress System", "Developer",
     "Desktop application that calculates progress payments for guardrail installations, with map views and automated reports.",
     "C# · GMap.NET · MySQL"),
    ("Activity Tracking Program", "Developer",
     "Tracks operational activities and field work, combining geospatial data with location analytics and activity logs.",
     "C# · GMap.NET · MySQL"),
    ("Warehouse & Consumables Tracking", "Developer",
     "Inventory management for stock levels, material usage and procurement.",
     "C# · MySQL"),
]

GAP = 6  # inner margin of a half-width card; two of them make the gutter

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


def icon_uri(name):
    raw = (ICONS / name).read_bytes()
    mime = "image/svg+xml" if name.endswith(".svg") else "image/png"
    return f"data:{mime};base64,{base64.b64encode(raw).decode()}"


def pill(x_right, y, label, color, t):
    w = round(text_width(label, 11) + 18)
    x = x_right - w
    return (f'<rect x="{x}" y="{y}" width="{w}" height="22" rx="11" fill="{color}" fill-opacity="0.12" '
            f'stroke="{color}" stroke-opacity="0.55"/>'
            f'<text x="{x + w / 2}" y="{y + 15}" text-anchor="middle" font-family="{MONO}" font-size="11" '
            f'font-weight="600" fill="{t["text"]}">{escape(label)}</text>')


def card(p, theme, versions, side=None):
    t = THEMES[theme]
    w, h = (846, 150) if p.get("wide") else (417, 150)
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
    # icon tile
    if p.get("icon"):
        pad = 0 if p.get("bleed") else 8
        out.append(f'<rect x="20" y="20" width="44" height="44" rx="11" fill="#f4f6f9" stroke="{t["border"]}"/>'
                   f'<image href="{icon_uri(p["icon"])}" x="{20 + pad}" y="{20 + pad}" width="{44 - 2 * pad}" '
                   f'height="{44 - 2 * pad}" clip-path="url(#i{uid})" preserveAspectRatio="xMidYMid meet"/>')
    else:
        out.append(f'<rect x="20" y="20" width="44" height="44" rx="11" fill="{acc}" fill-opacity="0.16" '
                   f'stroke="{acc}" stroke-opacity="0.35"/>'
                   f'<text x="42" y="50" text-anchor="middle" font-size="22">{p["emoji"]}</text>')
    out.append(f'<text x="78" y="39" font-family="{FONT}" font-size="17" font-weight="650" fill="{t["text"]}">'
               f'{escape(p["name"])}</text>'
               f'<text x="78" y="58" font-family="{FONT}" font-size="12.5" fill="{t["muted"]}">{escape(p["kind"])}</text>')
    label = p["pill"]
    if label == "release":
        label = versions.get(p["repo"].lower(), "Source")
    elif label == "Live":
        label = "Live ↗"
    out.append(pill(w - 20, 22, label, acc, t))
    lines = wrap(p["desc"], 13, w - 44, 2)
    for i, line in enumerate(lines):
        out.append(f'<text x="20" y="{90 + i * 19}" font-family="{FONT}" font-size="13" fill="{t["text"]}" '
                   f'fill-opacity="0.86">{escape(line)}</text>')
    out.append(f'<circle cx="26" cy="131" r="5" fill="{LANG[p["lang"]]}"/>'
               f'<text x="38" y="135" font-family="{FONT}" font-size="12" fill="{t["muted"]}">{escape(p["lang"])}'
               f'<tspan fill="{t["faint"]}">  ·  {escape(p["stack"])}</tspan></text>')
    label = f'{p["name"]}: {p["kind"]}. {p["desc"]}'
    if side is None:
        return svg(w, h, "\n".join(out), label)
    shift = GAP if side == "r" else 0
    return svg(w + GAP, h, f'<g transform="translate({shift} 0)">' + "\n".join(out) + "</g>", label)


def glyph(icon, x, y, size, color):
    """A line icon or a Simple Icons brand mark, drawn in a size x size box."""
    k = size / 24
    if icon.startswith("si:"):
        d = re.search(r' d="([^"]+)"', (ICONS / "si" / f"{icon[3:]}.svg").read_text(encoding="utf-8")).group(1)
        return f'<path transform="translate({x} {y}) scale({k:.4f})" d="{d}" fill="{color}"/>'
    return (f'<path transform="translate({x} {y}) scale({k:.4f})" d="{LINE[icon]}" fill="none" stroke="{color}" '
            f'stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/>')


def link_button(label, icon, primary, theme):
    t = THEMES[theme]
    pad = 4  # outer margin, so buttons can sit side by side without whitespace
    bw = round(text_width(label, 13.5, True) + 54)
    fill, stroke, ink = (("#ffdd00", "#e6c700", "#141414") if primary else (t["card2"], t["border"], t["text"]))
    body = (f'<rect x="{pad + 0.5}" y="0.5" width="{bw - 1}" height="39" rx="10" fill="{fill}" stroke="{stroke}"/>'
            + glyph(icon, pad + 14, 12, 16, ink if primary else t["teal"])
            + f'<text x="{pad + 38}" y="25" font-family="{FONT}" font-size="13.5" font-weight="600" fill="{ink}">'
              f'{escape(label)}</text>')
    return svg(bw + 2 * pad, 40, body, label)


def focus(theme):
    t = THEMES[theme]
    w, gap, th = 846, 10, 114
    tw = (w - 2 * gap) / 3
    out = []
    for i, (icon, title, desc) in enumerate(FOCUS):
        x, y = (i % 3) * (tw + gap), (i // 3) * (th + gap)
        out.append(f'<rect x="{x + 0.5:.1f}" y="{y + 0.5}" width="{tw - 1:.1f}" height="{th - 1}" rx="12" '
                   f'fill="{t["card2"]}" stroke="{t["border"]}"/>'
                   f'<rect x="{x + 16:.1f}" y="{y + 16}" width="34" height="34" rx="9" fill="{t["teal"]}" '
                   f'fill-opacity="0.13" stroke="{t["teal"]}" stroke-opacity="0.4"/>'
                   + glyph(icon, round(x + 24, 1), y + 24, 18, t["teal"])
                   + f'<text x="{x + 62:.1f}" y="{y + 38}" font-family="{FONT}" font-size="14.5" font-weight="650" '
                     f'fill="{t["text"]}">{escape(title)}</text>')
        for j, line in enumerate(wrap(desc, 12.5, tw - 34, 3)):
            out.append(f'<text x="{x + 16:.1f}" y="{y + 70 + j * 17}" font-family="{FONT}" font-size="12.5" '
                       f'fill="{t["muted"]}">{escape(line)}</text>')
    return svg(w, 2 * th + gap, "\n".join(out), "What I do: " + " ".join(f"{a}: {b}" for _, a, b in FOCUS))


def field(theme):
    t = THEMES[theme]
    w, rh, top = 846, 66, 10
    h = top * 2 + rh * len(FIELD)
    out = [f'<rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="14" fill="{t["card2"]}" stroke="{t["border"]}"/>']
    for i, (title, role, desc, stack) in enumerate(FIELD):
        y = top + i * rh
        if i:
            out.append(f'<line x1="20" y1="{y}" x2="{w - 20}" y2="{y}" stroke="{t["border"]}"/>')
        color = t["blue"] if role == "Project Manager" else t["teal"]
        tx = 20 + text_width(title, 14.5, True) + 12
        rw = round(text_width(role, 11) + 18)
        out.append(f'<text x="20" y="{y + 27}" font-family="{FONT}" font-size="14.5" font-weight="650" '
                   f'fill="{t["text"]}">{escape(title)}</text>'
                   f'<rect x="{tx:.0f}" y="{y + 12}" width="{rw}" height="21" rx="10.5" fill="{color}" '
                   f'fill-opacity="0.12" stroke="{color}" stroke-opacity="0.5"/>'
                   f'<text x="{tx + rw / 2:.0f}" y="{y + 26.5}" text-anchor="middle" font-family="{FONT}" '
                   f'font-size="11" font-weight="600" fill="{t["text"]}">{escape(role)}</text>'
                   f'<text x="{w - 20}" y="{y + 27}" text-anchor="end" font-family="{MONO}" font-size="11" '
                   f'fill="{t["faint"]}">{escape(stack)}</text>'
                   f'<text x="20" y="{y + 49}" font-family="{FONT}" font-size="12.5" fill="{t["muted"]}">'
                   f'{escape(wrap(desc, 12.5, w - 40, 1)[0])}</text>')
    return svg(w, h, "\n".join(out), "Field systems: " + " ".join(f"{a} ({b}): {c}" for a, b, c, _ in FIELD))


def game_tile(slug, name, genre, color, theme):
    """Mini game tile. A 5x5 symmetric pixel emblem is derived from the slug, so every game gets its own."""
    t = THEMES[theme]
    pad, w, h = 3, 163, 96
    seed = sum((i + 1) * ord(c) for i, c in enumerate(slug))
    cells = []
    for r in range(5):
        for c in range(3):
            seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
            if (seed >> 16) % 5 < 3:
                cells += [(c, r)] + ([(4 - c, r)] if c < 2 else [])
    px = "".join(f'<rect x="{pad + w - 48 + c * 7}" y="{14 + r * 7}" width="6" height="6" rx="1.5" fill="{color}" '
                 f'fill-opacity="{0.95 if theme == "dark" else 0.85}"/>' for c, r in cells)
    uid = slug.replace("-", "")
    body = (f'<defs><radialGradient id="g{uid}" cx="0" cy="0" r="1" gradientUnits="userSpaceOnUse" '
            f'gradientTransform="translate({pad + w - 30} 30) scale(120 90)"><stop offset="0" stop-color="{color}" '
            f'stop-opacity="0.22"/><stop offset="1" stop-color="{color}" stop-opacity="0"/></radialGradient></defs>'
            f'<rect x="{pad + 0.5}" y="0.5" width="{w - 1}" height="{h - 1}" rx="12" fill="{t["card2"]}"/>'
            f'<rect x="{pad + 0.5}" y="0.5" width="{w - 1}" height="{h - 1}" rx="12" fill="url(#g{uid})" '
            f'stroke="{t["border"]}"/>' + px +
            f'<circle cx="{pad + 27}" cy="29" r="13" fill="{color}" fill-opacity="0.16" stroke="{color}" '
            f'stroke-opacity="0.55"/><path d="M{pad + 23.5} 23 L{pad + 33} 29 L{pad + 23.5} 35 Z" fill="{color}"/>'
            f'<text x="{pad + 14}" y="66" font-family="{FONT}" font-size="13.5" font-weight="650" fill="{t["text"]}">'
            f'{escape(name)}</text><text x="{pad + 14}" y="83" font-family="{FONT}" font-size="11.5" '
            f'fill="{t["muted"]}">{escape(genre)}</text>')
    return svg(w + 2 * pad, h, body, f"Play {name}: {genre}")


def hero(theme):
    t = THEMES[theme]
    w, h = 846, 250
    dark = theme == "dark"
    bg0, bg1 = ("#0b111b", "#101a2c") if dark else ("#f7f9fc", "#edf2fb")
    chips = [("Rust", 566, 58, 0), ("TypeScript", 690, 96, 1.2), ("Python", 600, 150, 2.1),
             ("Go", 742, 168, 0.6), ("C#", 530, 196, 1.7)]
    paths = [
        "M430 210 C 520 230, 560 80, 660 110 S 780 60, 850 90",
        "M400 150 C 500 60, 590 220, 700 160 S 800 190, 850 150",
        "M450 250 C 540 150, 640 240, 720 190 S 810 240, 850 210",
    ]
    out = [f'''<defs>
<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{bg0}"/><stop offset="1" stop-color="{bg1}"/></linearGradient>
<linearGradient id="line" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="{t["teal"]}" stop-opacity="0"/><stop offset="0.35" stop-color="{t["teal"]}"/><stop offset="1" stop-color="{t["blue"]}"/></linearGradient>
<linearGradient id="name" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="{t["text"]}"/><stop offset="1" stop-color="{t["text"]}" stop-opacity="0.82"/></linearGradient>
<radialGradient id="glowA" cx="0.5" cy="0.5" r="0.5"><stop offset="0" stop-color="{t["teal"]}" stop-opacity="{0.30 if dark else 0.22}"/><stop offset="1" stop-color="{t["teal"]}" stop-opacity="0"/></radialGradient>
<radialGradient id="glowB" cx="0.5" cy="0.5" r="0.5"><stop offset="0" stop-color="{t["blue"]}" stop-opacity="{0.30 if dark else 0.20}"/><stop offset="1" stop-color="{t["blue"]}" stop-opacity="0"/></radialGradient>
<radialGradient id="fade" cx="0.72" cy="0.5" r="0.55"><stop offset="0" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient>
<pattern id="dots" width="22" height="22" patternUnits="userSpaceOnUse"><circle cx="2" cy="2" r="1.3" fill="{t["dot"]}"/></pattern>
<mask id="m"><rect width="{w}" height="{h}" fill="url(#fade)"/></mask>
<clipPath id="clip"><rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="18"/></clipPath>
</defs>
<style>
.flow{{stroke-dasharray:140 520;animation:flow 9s linear infinite}}
.f2{{animation-duration:12s;animation-delay:-4s}}.f3{{animation-duration:15s;animation-delay:-8s}}
.chip{{animation:float 6s ease-in-out infinite}}
.pulse{{animation:pulse 7s ease-in-out infinite}}
@keyframes flow{{from{{stroke-dashoffset:660}}to{{stroke-dashoffset:0}}}}
@keyframes float{{0%,100%{{transform:translateY(0)}}50%{{transform:translateY(-5px)}}}}
@keyframes pulse{{0%,100%{{opacity:.75}}50%{{opacity:1}}}}
@media (prefers-reduced-motion:reduce){{.flow,.chip,.pulse{{animation:none}}}}
</style>
<g clip-path="url(#clip)">
<rect width="{w}" height="{h}" fill="url(#bg)"/>
<rect width="{w}" height="{h}" fill="url(#dots)" mask="url(#m)"/>
<circle class="pulse" cx="640" cy="60" r="190" fill="url(#glowA)"/>
<circle class="pulse" cx="760" cy="220" r="170" fill="url(#glowB)" style="animation-delay:-3s"/>''']
    for i, d in enumerate(paths):
        out.append(f'<path d="{d}" fill="none" stroke="url(#line)" stroke-opacity="0.22" stroke-width="1.2"/>'
                   f'<path class="flow f{i + 1}" d="{d}" fill="none" stroke="url(#line)" stroke-width="2" '
                   f'stroke-linecap="round"/>')
    for name, x, y, delay in chips:
        cw = round(text_width(name, 12.5, True) + 36)
        out.append(f'<g class="chip" style="animation-delay:-{delay}s"><rect x="{x}" y="{y}" width="{cw}" height="28" '
                   f'rx="14" fill="{t["card"]}" fill-opacity="0.92" stroke="{t["border"]}"/>'
                   f'<circle cx="{x + 15}" cy="{y + 14}" r="4.5" fill="{LANG[name]}"/>'
                   f'<text x="{x + 26}" y="{y + 18.5}" font-family="{FONT}" font-size="12.5" font-weight="600" '
                   f'fill="{t["text"]}">{escape(name)}</text></g>')
    out.append("</g>")
    out.append(f'<rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="18" fill="none" stroke="{t["border"]}"/>')
    out.append(f'<text x="44" y="70" font-family="{MONO}" font-size="12" font-weight="600" letter-spacing="2.4" '
               f'fill="{t["teal"]}">IT SPECIALIST  ·  ISTANBUL</text>'
               f'<text x="42" y="124" font-family="{FONT}" font-size="50" font-weight="750" letter-spacing="-1.2" '
               f'fill="url(#name)">Berk Semerci</text>'
               f'<text x="44" y="160" font-family="{FONT}" font-size="16.5" fill="{t["muted"]}">'
               f'I turn technical complexity into</text>'
               f'<text x="44" y="183" font-family="{FONT}" font-size="16.5" fill="{t["muted"]}">'
               f'reliable, working systems.</text>')
    x = 44
    for label in ("Code", "Lead", "AI"):
        cw = round(text_width(label, 12, True) + 26)
        out.append(f'<rect x="{x}" y="204" width="{cw}" height="24" rx="12" fill="{t["teal"]}" fill-opacity="0.12" '
                   f'stroke="{t["teal"]}" stroke-opacity="0.45"/><text x="{x + cw / 2}" y="220" text-anchor="middle" '
                   f'font-family="{FONT}" font-size="12" font-weight="600" fill="{t["text"]}">{label}</text>')
        x += cw + 8
    return svg(w, h, "\n".join(out),
               "Berk Semerci, IT specialist in Istanbul. I turn technical complexity into reliable, working systems.")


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
    cache_file.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    versions = data.get("releases", {}).get("versions", {})
    (out / "cards").mkdir(parents=True, exist_ok=True)
    (out / "games").mkdir(parents=True, exist_ok=True)
    (out / "links").mkdir(parents=True, exist_ok=True)
    for theme in THEMES:
        (out / f"hero-{theme}.svg").write_text(hero(theme), encoding="utf-8")
        (out / f"stats-{theme}.svg").write_text(stats(theme, data), encoding="utf-8")
        for group in (NIDUS, HIGHLIGHTS):
            halves = 0
            for p in group:
                side = None
                if not p.get("wide"):
                    side = "lr"[halves % 2]
                    halves += 1
                (out / "cards" / f'{p["slug"]}-{theme}.svg').write_text(card(p, theme, versions, side), encoding="utf-8")
        for slug, name, genre, color in GAMES:
            (out / "games" / f"{slug}-{theme}.svg").write_text(game_tile(slug, name, genre, color, theme), encoding="utf-8")
        for slug, label, icon, primary in LINKS:
            (out / "links" / f"{slug}-{theme}.svg").write_text(link_button(label, icon, primary, theme), encoding="utf-8")
        (out / f"focus-{theme}.svg").write_text(focus(theme), encoding="utf-8")
        (out / f"field-{theme}.svg").write_text(field(theme), encoding="utf-8")
    print(f'{len(data.get("repo_names", []))} repos, {data.get("releases", {}).get("total")} releases, '
          f'{data.get("contributions")} contributions')
    for p in NIDUS + HIGHLIGHTS:
        if p["pill"] == "release":
            print(f'  {p["name"]}: {versions.get(p["repo"].lower(), "no release")}')


if __name__ == "__main__":
    main()
