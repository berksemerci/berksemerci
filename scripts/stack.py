"""Build the Tech stack panel (light + dark SVG): full rows of chips, each a skillicons.dev style icon and a name.

Usage: python scripts/stack.py [assets_dir]
Each item is either a skillicons id ("skill"), a Simple Icons slug drawn in its brand
colour on the same dark tile ("si"), or a short mark for tools that have no logo ("text").
"""
import os
import re
import sys
import urllib.request
from pathlib import Path
from xml.sax.saxutils import escape

sys.path.insert(0, str(Path(__file__).resolve().parent))
from profile import text_width  # noqa: E402  (scripts/profile.py)

OUT = sys.argv[1] if len(sys.argv) > 1 else "assets"
TILE, STEP, BG, RX = 256, 300, "#242938", 60
FALLBACK_COLORS = {"openai": "#FFFFFF", "microsoftexcel": "#21A366"}
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif"
THEMES = {
    "dark": dict(card="#0e1420", border="#263042", text="#e6edf3", muted="#8b98a9"),
    "light": dict(card="#f6f8fb", border="#d5dce6", text="#1b2330", muted="#556274"),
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
    "frameworks": [("skill", "tauri"), ("text", "Dx", "#E96020", "Dioxus"), ("text", "Fy", "#2B8FDE", "Fyne")]
    + [("skill", i) for i in ["astro", "react", "nextjs", "vite", "tailwind", "threejs"]],
    "backend": [("skill", i) for i in ["nodejs", "fastapi", "sqlite", "docker", "cloudflare", "vercel", "git", "github", "githubactions"]],
    "ai": [
        ("si", "huggingface"), ("text", "🦙", "#F5F5F5", "llama.cpp"), ("si", "onnx"), ("si", "claude"), ("si", "openai", "Codex"),
    ],
    "methods": [
        ("si", "arcgis", "Esri ArcGIS"), ("text", "ISO", "#3DD68C", "ISO 27001"), ("text", "PM", "#F2A900", "PMBOK"), ("text", "A", "#2BB0ED", "Agile Scrum"),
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


def text_tile(mark, color, name):
    size = 112 if len(mark) == 3 else 140
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="256" height="256" fill="none" viewBox="0 0 256 256">'
            f'<rect width="256" height="256" fill="{BG}" rx="{RX}"/>'
            f'<text x="128" y="{128 + size * 0.36:.0f}" fill="{color}" font-family="Segoe UI, Helvetica, Arial, sans-serif" '
            f'font-weight="700" font-size="{size}" text-anchor="middle" letter-spacing="-2">{escape(mark)}</text></svg>'), name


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
                body, name = text_tile(*item[1:])
            tiles.append((unique_ids(body, f"{key}{n}-"), name))
        rows.append((TITLES[key], tiles))
    return rows


def split_rows(widths, count):
    """Cut the list into `count` consecutive rows whose total widths are as even as possible."""
    n, total = len(widths), [0]
    for w in widths:
        total.append(total[-1] + w)
    best = {(0, 0): (0, [])}
    for r in range(1, count + 1):
        for end in range(r, n + 1):
            best[r, end] = min((max(best[r - 1, k][0], total[end] - total[k]), best[r - 1, k][1] + [end])
                               for k in range(r - 1, end) if (r - 1, k) in best)
    return best[count, n][1]


def build_panel(rows, theme):
    """Chips with the icon next to the name, category after category; every row is stretched to the full width."""
    t = THEMES[theme]
    tiles = [tile for _, group in rows for tile in group]
    width, h, gap, size, lines = 846, 34, 6, 22, 4
    natural = [text_width(name, 12.5, True) + size + 7 for _, name in tiles]
    out, start = [], 0
    for r, end in enumerate(split_rows([w + 18 for w in natural], lines)):
        pad = (width - gap * (end - start - 1) - sum(natural[start:end])) / (end - start) / 2
        x, y = 0, r * (h + gap)
        for (body, name), w in zip(tiles[start:end], natural[start:end]):
            full = w + 2 * pad
            out.append(f'<rect x="{x + 0.5:.2f}" y="{y + 0.5}" width="{full - 1:.2f}" height="{h - 1}" rx="9" '
                       f'fill="{t["card"]}" stroke="{t["border"]}"/>'
                       f'<g transform="translate({x + pad:.2f} {y + (h - size) / 2:g}) scale({size / TILE:.5f})">{body}</g>'
                       f'<text x="{x + pad + size + 7:.2f}" y="{y + 21.5}" font-family="{FONT}" font-size="12.5" '
                       f'font-weight="600" fill="{t["text"]}">{escape(name)}</text>')
            x += full + gap
        start = end
    height = lines * (h + gap) - gap
    label = ". ".join(f"{title}: {', '.join(n for _, n in group)}" for title, group in rows)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" '
            f'role="img" aria-label="{escape(label)}">\n<title>{escape(label)}</title>\n' + "\n".join(out) + "\n</svg>\n")


def main():
    os.makedirs(OUT, exist_ok=True)
    rows = load_rows()
    for theme in THEMES:
        with open(os.path.join(OUT, f"stack-{theme}.svg"), "w", encoding="utf-8", newline="\n") as f:
            f.write(build_panel(rows, theme))
    for title, tiles in rows:
        print(f"{title}: {', '.join(n for _, n in tiles)}")


if __name__ == "__main__":
    main()
