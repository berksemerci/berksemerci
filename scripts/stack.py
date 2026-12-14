"""Build the Tech stack icon rows as SVGs that all share the skillicons.dev tile style.

Usage: python scripts/stack.py [out_dir]
Each item is either a skillicons id ("skill"), a Simple Icons slug drawn in its brand
colour on the same dark tile ("si"), or a lettered tile for tools that have no logo ("text").
"""
import os
import re
import sys
import urllib.request
from xml.sax.saxutils import escape

OUT = sys.argv[1] if len(sys.argv) > 1 else "assets/stack"
TILE, STEP, BG, RX = 256, 300, "#242938", 60
FALLBACK_COLORS = {"openai": "#FFFFFF", "microsoftexcel": "#21A366"}

ROWS = {
    "languages": [("skill", i) for i in ["rust", "ts", "js", "py", "go", "cs", "java", "html", "css"]],
    "desktop": [
        ("skill", "tauri"), ("si", "slint"), ("text", "Dioxus", "#E96020"), ("text", "Fyne", "#2B8FDE"),
        ("text", "py|webview", "#FFD43B"), ("text", "Py|Installer", "#7FB2E5"), ("text", "Win|Forms", "#8A6BFF"),
    ],
    "web": [("skill", i) for i in ["astro", "react", "nextjs", "vite", "tailwind", "threejs"]] + [
        ("text", "React|Native", "#61DAFB"), ("si", "expo"), ("si", "framer"), ("si", "i18next"), ("text", "Canvas|API", "#E34F26"),
    ],
    "backend": [("skill", i) for i in ["nodejs", "express", "fastapi", "sqlite", "docker", "cloudflare", "vercel"]],
    "ai": [
        ("si", "huggingface"), ("text", "Candle", "#FFB000"), ("text", "llama|.cpp", "#F5F5F5"), ("si", "onnx"),
        ("text", "MLX", "#F5F5F5"), ("si", "googlegemini"), ("si", "claude"), ("si", "openai", "Codex"),
    ],
    "tools": [("skill", i) for i in ["git", "github", "githubactions", "vscode", "linux", "windows", "apple"]] + [
        ("si", "vitest"), ("si", "eslint"), ("si", "ruff"), ("si", "pytest"),
    ],
    "methods": [
        ("si", "arcgis", "Esri ArcGIS"), ("si", "googlemaps", "GMap.NET"), ("text", "ISO|27001", "#3DD68C"),
        ("text", "PMBOK", "#F2A900"), ("text", "Agile|Scrum", "#2BB0ED"), ("si", "microsoftexcel", "Excel"),
    ],
}


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "profile-stack"})
    with urllib.request.urlopen(req) as r:
        return r.read().decode("utf-8")


def luminance(hex_color):
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def skill_tile(icon):
    svg = fetch(f"https://skillicons.dev/icons?i={icon}&theme=dark")
    inner = re.search(r"<g transform=\"translate\(0, 0\)\">\s*(.*)\s*</g>\s*</svg>\s*$", svg, re.S)
    return inner.group(1).strip(), icon


def si_tile(slug, label=None):
    try:
        svg = fetch(f"https://cdn.simpleicons.org/{slug}")
        color = re.search(r'fill="(#[0-9A-Fa-f]{6})"', svg).group(1)
    except Exception:
        # A few logos left the Simple Icons CDN; take them from the v12 package instead.
        svg = fetch(f"https://cdn.jsdelivr.net/npm/simple-icons@12/icons/{slug}.svg")
        color = FALLBACK_COLORS[slug]
    title = label or re.search(r"<title>(.*?)</title>", svg).group(1)
    paths = "".join(re.findall(r"<path[^>]*/>", svg))
    paths = re.sub(r'\sfill="[^"]*"', "", paths)
    fill = "#FFFFFF" if luminance(color) < 0.18 else color
    # 24-unit logo scaled to 136px and centred on the 256px tile, like skillicons' padding.
    body = (f'<svg xmlns="http://www.w3.org/2000/svg" width="256" height="256" fill="none" viewBox="0 0 256 256">'
            f'<rect width="256" height="256" fill="{BG}" rx="{RX}"/>'
            f'<g transform="translate(60 60) scale(5.6667)" fill="{fill}">{paths}</g></svg>')
    return body, title


def text_tile(text, color):
    lines = text.split("|")
    longest = max(len(l) for l in lines)
    size = 92 if longest <= 3 and len(lines) == 1 else 64 if longest <= 5 else 54 if longest <= 7 else 46
    gap = size * 1.08
    start = 128 - (len(lines) - 1) * gap / 2 + size * 0.36
    tspans = "".join(f'<tspan x="128" y="{start + i * gap:.1f}">{escape(l)}</tspan>' for i, l in enumerate(lines))
    body = (f'<svg xmlns="http://www.w3.org/2000/svg" width="256" height="256" fill="none" viewBox="0 0 256 256">'
            f'<rect width="256" height="256" fill="{BG}" rx="{RX}"/>'
            f'<text fill="{color}" font-family="Segoe UI, Helvetica, Arial, sans-serif" font-weight="700" '
            f'font-size="{size}" text-anchor="middle" letter-spacing="-1">{tspans}</text></svg>')
    return body, text.replace("|", " ").replace(" .", ".")


def build_row(items):
    tiles, names = [], []
    for item in items:
        kind = item[0]
        if kind == "skill":
            body, name = skill_tile(item[1])
        elif kind == "si":
            body, name = si_tile(item[1], item[2] if len(item) > 2 else None)
        else:
            body, name = text_tile(item[1], item[2])
        tiles.append(body)
        names.append(name)
    width = len(tiles) * STEP - (STEP - TILE)
    groups = "".join(f'<g transform="translate({i * STEP}, 0)">{t}</g>' for i, t in enumerate(tiles))
    svg = (f'<svg width="{width * 48 / TILE:g}" height="48" viewBox="0 0 {width} {TILE}" fill="none" '
           f'xmlns="http://www.w3.org/2000/svg" role="img" aria-label="{escape(", ".join(names))}">'
           f'<title>{escape(", ".join(names))}</title>{groups}</svg>\n')
    return svg, names


def main():
    os.makedirs(OUT, exist_ok=True)
    for row, items in ROWS.items():
        svg, names = build_row(items)
        with open(os.path.join(OUT, f"{row}.svg"), "w", encoding="utf-8") as f:
            f.write(svg)
        print(f"{row}: {', '.join(names)}")


if __name__ == "__main__":
    main()
