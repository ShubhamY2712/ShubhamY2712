"""Draws the art for the profile README (assets/v3/*-light.svg and *-dark.svg).

Every image is drawn twice, once for GitHub's light theme and once for its dark theme,
and the README picks the right one with a <picture> element. Backgrounds are transparent,
so the art sits on GitHub's own page. Fraunces and Inter are embedded as small subsets,
so the type looks the same on every device.

Run it again after changing any copy below. It needs fonttools and brotli
(pip install fonttools brotli). The GitHub Action reuses its drawing helpers for the
live cards (scripts/profile_cards.py) but never redraws these files.

Usage: python3 scripts/build_readme_art.py
"""
import base64
import io
import os
import urllib.request
from html import escape

from fontTools.subset import Options, Subsetter
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "assets", "v3")
FONT_DIR = os.environ.get("FONT_DIR", os.path.expanduser("~/.cache/readme-fonts"))
GF = "https://raw.githubusercontent.com/google/fonts/main/ofl/"

# family key -> (file, Google Fonts path, pinned axes). Weight stays variable (400 to 700).
FONTS = {
    "F": ("Fraunces.ttf", "fraunces/Fraunces%5BSOFT,WONK,opsz,wght%5D.ttf", {"opsz": 96, "SOFT": 30, "WONK": 0}),
    "FI": ("FrauncesItalic.ttf", "fraunces/Fraunces-Italic%5BSOFT,WONK,opsz,wght%5D.ttf", {"opsz": 96, "SOFT": 30, "WONK": 0}),
    "I": ("Inter.ttf", "inter/Inter%5Bopsz,wght%5D.ttf", {"opsz": 14}),
}
STACK = {
    "F": "F,Georgia,'Times New Roman',serif",
    "FI": "FI,Georgia,'Times New Roman',serif",
    "I": "I,-apple-system,'Segoe UI',Helvetica,Arial,sans-serif",
}

# Ink and rust from the portfolio, set for GitHub's white and near-black pages.
# Every text colour passes 4.5:1 on its page.
THEMES = {
    "light": dict(ink="#0D1735", soft="#59606E", rust="#B64927", line="#E2DED6", live="#2F6B4F"),
    "dark": dict(ink="#F2EEE6", soft="#9AA1AC", rust="#E8845F", line="#30363D", live="#6FB59E"),
}
W = 900  # every wide image is drawn 900px wide and shown at the column's width

MOTION_OFF = "@media (prefers-reduced-motion: reduce){.draw{animation:none!important;stroke-dashoffset:0!important}}"

# ---------- fonts ----------

_raw: dict = {}
_static: dict = {}


def raw_font(key: str) -> TTFont:
    """The variable font, with every axis except weight pinned to the site's settings."""
    if key not in _raw:
        name, path, pins = FONTS[key]
        local = os.path.join(FONT_DIR, name)
        if not os.path.exists(local):
            os.makedirs(FONT_DIR, exist_ok=True)
            urllib.request.urlretrieve(GF + path, local)
        _raw[key] = instancer.instantiateVariableFont(TTFont(local), {**pins, "wght": (400, 700)})
    return _raw[key]


def static_font(key: str, weight: int) -> TTFont:
    if (key, weight) not in _static:
        _static[key, weight] = instancer.instantiateVariableFont(TTFont(os.path.join(FONT_DIR, FONTS[key][0])), {**FONTS[key][2], "wght": weight})
    return _static[key, weight]


def measure(s: str, key: str, size: float, weight: int, ls: float = 0) -> float:
    """Width of a line of text in px (no kerning, which is close enough for layout)."""
    raw_font(key)
    f = static_font(key, weight)
    cmap, hmtx, upm = f.getBestCmap(), f["hmtx"], f["head"].unitsPerEm
    return sum(hmtx[cmap.get(ord(c), cmap[ord("?")])][0] for c in s) * size / upm + ls * len(s)


def font_face(key: str, chars: set) -> str:
    font = TTFont(io.BytesIO(_to_bytes(raw_font(key))))
    opts = Options()
    opts.flavor = "woff2"
    opts.layout_features = ["kern", "liga", "lnum", "pnum"]
    opts.hinting = False
    opts.name_IDs = []
    sub = Subsetter(opts)
    sub.populate(text="".join(sorted(chars)) + " ")
    sub.subset(font)
    data = _to_bytes(font, flavor="woff2")
    return "@font-face{font-family:%s;font-weight:400 700;src:url(data:font/woff2;base64,%s)}" % (key, base64.b64encode(data).decode())


def _to_bytes(font: TTFont, flavor=None) -> bytes:
    buf = io.BytesIO()
    font.flavor = flavor
    font.save(buf)
    return buf.getvalue()



# ---------- drawing ----------

class Svg:
    def __init__(self, w: float, h: float, label: str, t: dict):
        self.w, self.h, self.label, self.t = w, h, label, t
        self.parts: list = []
        self.css: list = []
        self.used = {k: set() for k in FONTS}

    def add(self, s: str) -> None:
        self.parts.append(s)

    def text(self, x, y, s, key="I", size=16, weight=400, fill="ink", anchor="start", ls=0):
        self.used[key].update(s)
        a = f' text-anchor="{anchor}"' if anchor != "start" else ""
        l = f' letter-spacing="{ls}"' if ls else ""
        self.add(f'<text x="{x:.1f}" y="{y:.1f}" font-family="{STACK[key]}" font-size="{size}" font-weight="{weight}" fill="{self.t.get(fill, fill)}"{a}{l}>{escape(s)}</text>')

    def render(self) -> str:
        faces = "".join(font_face(k, chars) for k, chars in self.used.items() if chars)
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w:.0f}" height="{self.h:.0f}" viewBox="0 0 {self.w:.0f} {self.h:.0f}" role="img" aria-label="{escape(self.label)}">'
                f'<title>{escape(self.label)}</title><style>{faces}{"".join(self.css)}{MOTION_OFF}</style>{"".join(self.parts)}</svg>\n')


# ---------- the pieces ----------

def hero(t) -> Svg:
    s = Svg(W, 196, "Shubham Yawalkar, AI Product Manager. I shape and build AI products people can trust.", t)
    s.text(2, 26, "AI PRODUCT MANAGER", "I", 14, 600, "rust", ls=2.4)
    s.text(-2, 106, "Shubham Yawalkar", "F", 70, 600, ls=-1)
    lead, promise = "I shape and build AI products ", "people can trust."
    lw, pw = measure(lead, "F", 31, 400), measure(promise, "F", 31, 400)
    s.used["F"].update(lead + promise)
    s.add(f'<text x="0" y="160" font-family="{STACK["F"]}" font-size="31" font-weight="400" fill="{t["soft"]}">'
          f'{escape(lead)}<tspan fill="{t["ink"]}">{escape(promise)}</tspan></text>')
    # the portfolio's hand-drawn rust underline, drawn in once
    x1, x2, y = lw + 2, lw + pw - 4, 172
    s.add(f'<path class="draw" pathLength="1" d="M{x1:.1f} {y + 1.5:.1f} Q{(x1 + x2) / 2:.1f} {y - 2.5:.1f} {x2:.1f} {y:.1f}" '
          f'fill="none" stroke="{t["rust"]}" stroke-width="2.4" stroke-linecap="round"/>')
    s.css.append(".draw{stroke-dasharray:1;stroke-dashoffset:1;animation:draw .9s cubic-bezier(.65,0,.35,1) .3s forwards}@keyframes draw{to{stroke-dashoffset:0}}")
    return s


def title(t, words) -> Svg:
    tw = measure(words, "F", 28, 600)
    s = Svg(tw + 4, 40, words, t)
    s.text(0, 30, words, "F", 28, 600)
    return s


def project(t, name, tagline, kind, status, metric, caption) -> Svg:
    # Supporting text is set large because GitHub shrinks the whole image to about half on a phone.
    s = Svg(W, 188, f"{name}: {tagline} {status}. {metric} {' '.join(caption)}.", t)
    s.add(f'<line x1="0" x2="{W}" y1=".5" y2=".5" stroke="{t["line"]}"/>')
    sw = measure(status.upper(), "I", 15, 600, 1.8)
    s.text(0, 44, status.upper(), "I", 15, 600, "live" if status == "Live" else "rust", ls=1.8)
    s.text(sw + 4, 44, "· " + kind.upper(), "I", 15, 600, "soft", ls=1.8)
    s.text(-1, 104, name, "F", 50, 600)
    s.text(0, 148, tagline, "FI", 28, 400, "soft")
    s.text(W - 2, 104, metric, "F", 58, 600, "rust", anchor="end")
    for i, line in enumerate(caption):
        s.text(W - 2, 138 + i * 26, line, "I", 19, 400, "soft", anchor="end")
    return s


def about(theme) -> str:
    """The portfolio's desk scene, cropped wide, with rounded corners. Not themed text, so no palette."""
    with open(os.path.join(OUT, "art", f"about-{theme}.webp"), "rb") as f:
        data = base64.b64encode(f.read()).decode()
    h = 360
    label = "Illustration from my portfolio: me at my desk, sketching product wireframes."
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{h}" viewBox="0 0 {W} {h}" role="img" aria-label="{label}">'
            f'<title>{label}</title><clipPath id="r"><rect width="{W}" height="{h}" rx="14"/></clipPath>'
            f'<image width="{W}" height="{h}" clip-path="url(#r)" preserveAspectRatio="xMidYMid slice" href="data:image/webp;base64,{data}"/></svg>\n')


TITLES = {"about": "About me", "projects": "My projects", "building": "What I’m building",
          "skills": "My skills", "languages": "Languages I use", "activity": "GitHub activity"}

PROJECTS = [
    ("invai", "InvAI", "The stockroom that thinks one step ahead.", "SaaS · Supply chain", "In progress",
     "373", ["automated tests passing,", "0 oversells at 300 orders"]),
    ("creditsaathi", "CreditSaathi", "AI that reads trust where banks see blanks.", "FinTech · ML", "In progress",
     "2.4×", ["more repayers approved", "at the same default rate"]),
    ("groundtruth", "Groundtruth", "Your first India GCC, planned with receipts.", "Data · Strategy", "Live",
     "1,800+", ["GCCs mapped across", "11 Indian cities"]),
]


def main() -> None:
    os.makedirs(OUT, exist_ok=True)
    for theme, t in THEMES.items():
        art = {"hero": hero(t).render(), "about": about(theme)}
        for slug, *rest in PROJECTS:
            art[f"project-{slug}"] = project(t, *rest).render()
        for slug, words in TITLES.items():
            art[f"title-{slug}"] = title(t, words).render()
        for name, svg in art.items():
            with open(os.path.join(OUT, f"{name}-{theme}.svg"), "w", encoding="utf-8") as f:
                f.write(svg)
    print("Wrote", len(os.listdir(OUT)), "files to", OUT)


if __name__ == "__main__":
    main()
