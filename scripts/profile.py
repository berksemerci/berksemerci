#!/usr/bin/env python3
"""Generate the profile hero, stats strip and project cards as light/dark SVGs.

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
    dict(slug="stand-view", name="Stand View", emoji="🏟️", accent="#f5b400", kind="3D stadium seat view",
         lang="JavaScript", stack="Three.js", pill="Live",
         desc="Interactive 3D Galatasaray fan project: see the view from any seat, with day, night and ambience modes."),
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
    ("all-pix", "All-Pix", "#ff6b6b"),
    ("color-blast", "Color Blast", "#ffb347"),
    ("cuberis", "Cuberis", "#6ee7b7"),
    ("digi-snake", "Digi Snake", "#5eead4"),
    ("neon-dobisko", "Neon Dobişko", "#c084fc"),
    ("mathpoly", "MathPoly", "#facc15"),
    ("neon-hockey", "Neon Hockey", "#38bdf8"),
    ("open-sudoku", "Open Sudoku", "#a3e635"),
    ("super-lig-2026-27", "Süper Lig 2026/27", "#f87171"),
    ("x-o-x", "X-O-X", "#fb7185"),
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


def chip(name, color, theme):
    t = THEMES[theme]
    w = round(text_width(name, 13, True) + 44)
    body = (f'<rect x="0.5" y="0.5" width="{w - 1}" height="31" rx="16" fill="{t["card2"]}" stroke="{t["border"]}"/>'
            f'<path d="M14 10.5 L22 16 L14 21.5 Z" fill="{color}"/>'
            f'<text x="30" y="20.5" font-family="{FONT}" font-size="13" font-weight="600" fill="{t["text"]}">'
            f'{escape(name)}</text>')
    return svg(w, 32, body, f"Play {name}")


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
        for slug, name, color in GAMES:
            (out / "games" / f"{slug}-{theme}.svg").write_text(chip(name, color, theme), encoding="utf-8")
    print(f'{len(data.get("repo_names", []))} repos, {data.get("releases", {}).get("total")} releases, '
          f'{data.get("contributions")} contributions')
    for p in NIDUS + HIGHLIGHTS:
        if p["pill"] == "release":
            print(f'  {p["name"]}: {versions.get(p["repo"].lower(), "no release")}')


if __name__ == "__main__":
    main()
