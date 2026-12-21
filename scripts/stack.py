"""Build the Tech stack panel (light + dark SVG): labelled icon tiles in the skillicons.dev style.

Usage: python scripts/stack.py [assets_dir]
Each item is either a skillicons id ("skill"), a Simple Icons slug drawn in its brand
colour on the same dark tile ("si"), or a lettered tile for tools that have no logo ("text").
"""
import os
import re
import sys
import urllib.request
from xml.sax.saxutils import escape

OUT = sys.argv[1] if len(sys.argv) > 1 else "assets"
TILE, STEP, BG, RX = 256, 300, "#242938", 60
FALLBACK_COLORS = {"openai": "#FFFFFF", "microsoftexcel": "#21A366"}
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif"
THEMES = {
    "dark": dict(card="#0e1420", border="#263042", text="#e6edf3", muted="#8b98a9", teal="#30d5c8"),
    "light": dict(card="#f6f8fb", border="#d5dce6", text="#1b2330", muted="#556274", teal="#0b9c90"),
}
TITLES = {"languages": "Languages", "frameworks": "Frameworks", "backend": "Backend & Tools",
          "ai": "AI & Local Models", "methods": "GIS, Standards & Methods"}
NAMES = {"rust": "Rust", "ts": "TypeScript", "js": "JavaScript", "py": "Python", "go": "Go", "cs": "C#",
         "tauri": "Tauri", "astro": "Astro", "react": "React", "nextjs": "Next.js", "vite": "Vite",
         "tailwind": "Tailwind", "threejs": "Three.js", "nodejs": "Node.js", "fastapi": "FastAPI",
         "sqlite": "SQLite", "docker": "Docker", "cloudflare": "Cloudflare", "vercel": "Vercel", "git": "Git",
         "github": "GitHub", "githubactions": "Actions"}

ROWS = {
    "languages": [("skill", i) for i in ["rust", "ts", "js", "py", "go", "cs"]],
    "frameworks": [("skill", "tauri"), ("text", "Dioxus", "#E96020"), ("text", "Fyne", "#2B8FDE")]
    + [("skill", i) for i in ["astro", "react", "nextjs", "vite", "tailwind", "threejs"]],
    "backend": [("skill", i) for i in ["nodejs", "fastapi", "sqlite", "docker", "cloudflare", "vercel", "git", "github", "githubactions"]],
    "ai": [
        ("si", "huggingface"), ("text", "llama|.cpp", "#F5F5F5"), ("si", "onnx"), ("si", "claude"), ("si", "openai", "Codex"),
    ],
    "methods": [
        ("si", "arcgis", "Esri ArcGIS"), ("text", "ISO|27001", "#3DD68C"), ("text", "PMBOK", "#F2A900"), ("text", "Agile|Scrum", "#2BB0ED"),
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


def unique_ids(body, prefix):
    """Tiles are inlined into one SVG, so their internal ids must not collide."""
    ids = set(re.findall(r'\bid="([^"]+)"', body))
    for i in ids:
        body = re.sub(rf'\bid="{re.escape(i)}"', f'id="{prefix}{i}"', body)
        body = body.replace(f"url(#{i})", f"url(#{prefix}{i})").replace(f'href="#{i}"', f'href="#{prefix}{i}"')
    return body


def load_rows():
    rows = []
    for key, items in ROWS.items():
        tiles = []
        for n, item in enumerate(items):
            if item[0] == "skill":
                body, name = skill_tile(item[1])
                name = NAMES.get(name, name)
            elif item[0] == "si":
                body, name = si_tile(item[1], item[2] if len(item) > 2 else None)
            else:
                body, name = text_tile(item[1], item[2])
            tiles.append((unique_ids(body, f"{key}{n}-"), name))
        rows.append((TITLES[key], tiles))
    return rows


def build_panel(rows, theme):
    t = THEMES[theme]
    width, row_h, size, step, left = 846, 88, 44, 66, 236
    height = row_h * len(rows)
    out = [f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="14" fill="{t["card"]}" '
           f'stroke="{t["border"]}"/>']
    for r, (title, tiles) in enumerate(rows):
        y = r * row_h
        if r:
            out.append(f'<line x1="22" y1="{y}" x2="{width - 22}" y2="{y}" stroke="{t["border"]}"/>')
        out.append(f'<rect x="22" y="{y + 32}" width="3" height="24" rx="1.5" fill="{t["teal"]}"/>'
                   f'<text x="36" y="{y + 49}" font-family="{FONT}" font-size="14" font-weight="650" '
                   f'fill="{t["text"]}">{escape(title)}</text>')
        for i, (body, name) in enumerate(tiles):
            x = left + i * step
            out.append(f'<g transform="translate({x} {y + 13}) scale({size / TILE:.5f})">{body}</g>'
                       f'<text x="{x + size / 2}" y="{y + 73}" text-anchor="middle" font-family="{FONT}" '
                       f'font-size="10.5" fill="{t["muted"]}">{escape(name)}</text>')
    label = ". ".join(f"{title}: {', '.join(n for _, n in tiles)}" for title, tiles in rows)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" '
            f'role="img" aria-label="{escape(label)}">\n<title>{escape(label)}</title>\n' + "\n".join(out) + "\n</svg>\n")


def main():
    os.makedirs(OUT, exist_ok=True)
    rows = load_rows()
    for theme in THEMES:
        with open(os.path.join(OUT, f"stack-{theme}.svg"), "w", encoding="utf-8") as f:
            f.write(build_panel(rows, theme))
    for title, tiles in rows:
        print(f"{title}: {', '.join(n for _, n in tiles)}")


if __name__ == "__main__":
    main()
