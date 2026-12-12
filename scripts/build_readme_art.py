"""Draws the Paper & Ink art for the profile README (assets/v2/*-light.svg and *-dark.svg).

Every image is drawn twice, once for GitHub's light theme and once for its dark theme,
and the README picks the right one with a <picture> element. Fraunces and Inter are
embedded as small subsets, so the art looks the same on every device.

Run it again after changing any copy below. It needs fonttools and brotli on your own
computer (pip install fonttools brotli). The GitHub Action reuses its drawing helpers
for the live cards (scripts/profile_cards.py) but never redraws these files.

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
OUT = os.path.join(ROOT, "assets", "v2")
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

# The portfolio's own palette. Dark values are tuned to pass 4.5:1 on navy.
THEMES = {
    "light": dict(paper="#F7F1E7", ivory="#FBF7EF", ink="#0D1735", soft="#5A6178", rust="#B64927",
                  line="#D8CDB8", forest="#214F43", kraft="#D7BE93", on_forest="#F7F1E7", on_kraft="#0D1735", grain=0.05),
    "dark": dict(paper="#0D1735", ivory="#16224A", ink="#F7F1E7", soft="#B9BCCB", rust="#E07A55",
                 line="#2A3766", forest="#6FB59E", kraft="#C9A96E", on_forest="#0D1735", on_kraft="#0D1735", grain=0.035),
}
W = 900  # every banner and card is drawn 900px wide
M = 48  # outer margin

# 24px line icons, drawn with stroke="currentColor"
ICONS = {
    "think": '<path d="M9 18h6M10 21h4M12 3a6 6 0 0 0-3.5 10.9c.6.5 1 1.2 1 2V17h5v-1.1c0-.8.4-1.5 1-2A6 6 0 0 0 12 3z"/>',
    "decide": '<circle cx="12" cy="12" r="9"/><path d="M15.5 8.5l-2.1 4.9-4.9 2.1 2.1-4.9z"/>',
    "build": '<path d="M8 7l-5 5 5 5M16 7l5 5-5 5M13.5 5l-3 14"/>',
    "ship": '<path d="M5 19L19 5M9 5h10v10"/>',
    "arrow": '<path d="M5 12h14M13 6l6 6-6 6"/>',
    "download": '<path d="M12 4v11M7 10l5 5 5-5M5 20h14"/>',
    "mail": '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3.5 6.5l8.5 6.5 8.5-6.5"/>',
    "linkedin": '<rect x="3" y="3" width="18" height="18" rx="4"/><path d="M8 10.5V17M8 7.4v.1M11.5 17v-6.5M11.5 13.2c0-1.6 1-2.7 2.4-2.7s2.1 1 2.1 2.6V17"/>',
}

MOTION_OFF = "@media (prefers-reduced-motion: reduce){*{animation:none!important}.rise{opacity:1!important}.draw{stroke-dashoffset:0!important}}"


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

    def text(self, x, y, s, key="I", size=16, weight=400, fill="ink", anchor="start", ls=0, cls="", extra=""):
        self.used[key].update(s)
        a = f' text-anchor="{anchor}"' if anchor != "start" else ""
        l = f' letter-spacing="{ls}"' if ls else ""
        c = f' class="{cls}"' if cls else ""
        self.add(f'<text x="{x:.1f}" y="{y:.1f}" font-family="{STACK[key]}" font-size="{size}" font-weight="{weight}" fill="{self.t.get(fill, fill)}"{a}{l}{c}{extra}>{escape(s)}</text>')

    def icon(self, name, x, y, size=24, color="ink", width=1.6):
        k = size / 24
        self.add(f'<g transform="translate({x:.1f} {y:.1f}) scale({k:.3f})" fill="none" stroke="{self.t.get(color, color)}" stroke-width="{width / k:.2f}" stroke-linecap="round" stroke-linejoin="round">{ICONS[name]}</g>')

    def card(self, rx=18, grain=False):
        t = self.t
        self.add(f'<rect x=".5" y=".5" width="{self.w - 1}" height="{self.h - 1}" rx="{rx}" fill="{t["paper"]}" stroke="{t["line"]}"/>')
        if grain:
            self.add('<filter id="g"><feTurbulence type="fractalNoise" baseFrequency=".85" numOctaves="2" stitchTiles="stitch"/>'
                     f'<feColorMatrix values="0 0 0 0 0.5  0 0 0 0 0.4  0 0 0 0 0.3  0 0 0 {t["grain"]} 0"/></filter>'
                     f'<rect x="1" y="1" width="{self.w - 2}" height="{self.h - 2}" rx="{rx}" filter="url(#g)"/>')

    def underline(self, x1, x2, y, delay=0.35):
        mid = (x1 + x2) / 2
        self.add(f'<path class="draw" pathLength="1" d="M{x1:.1f} {y + 1.5:.1f} Q{mid:.1f} {y - 2.5:.1f} {x2:.1f} {y:.1f}" fill="none" stroke="{self.t["rust"]}" stroke-width="2.6" stroke-linecap="round" style="animation-delay:{delay}s"/>')
        if ".draw{" not in "".join(self.css):
            self.css.append(".draw{stroke-dasharray:1;stroke-dashoffset:1;animation:draw .8s cubic-bezier(.65,0,.35,1) forwards}@keyframes draw{to{stroke-dashoffset:0}}")

    def rise(self):
        self.css.append(".rise{opacity:0;animation:rise .45s cubic-bezier(.22,1,.36,1) forwards}@keyframes rise{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}")

    def render(self) -> str:
        faces = "".join(font_face(k, chars) for k, chars in self.used.items() if chars)
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w:.0f}" height="{self.h:.0f}" viewBox="0 0 {self.w:.0f} {self.h:.0f}" role="img" aria-label="{escape(self.label)}">'
                f'<title>{escape(self.label)}</title><style>{faces}{"".join(self.css)}{MOTION_OFF}</style>{"".join(self.parts)}</svg>\n')


def monogram(s: Svg, x, y, size=44):
    t = s.t
    s.add(f'<rect x="{x}" y="{y}" width="{size}" height="{size}" rx="{size * .23:.1f}" fill="{t["ink"]}"/>')
    s.text(x + size / 2, y + size * .66, "SY", "F", round(size * .45), 600, "paper", "middle")


def badge(s: Svg, right, y, status):
    """A status pill whose right edge sits at `right`. Live gets a soft pulse."""
    t = s.t
    live = status == "Live"
    label = status
    w = 12 + 10 + 7 + measure(label, "I", 13, 600) + 13
    x = right - w
    fill, ink = (t["forest"], t["on_forest"]) if live else (t["kraft"], t["on_kraft"])
    s.add(f'<rect x="{x:.1f}" y="{y}" width="{w:.1f}" height="28" rx="14" fill="{fill}"/>')
    cx, cy = x + 17, y + 14
    if live:
        s.css.append(".pulse{animation:pulse 2.4s ease-in-out infinite;transform-box:fill-box;transform-origin:center}@keyframes pulse{0%,100%{opacity:.35;transform:scale(1)}50%{opacity:0;transform:scale(2.2)}}")
        s.add(f'<circle class="pulse" cx="{cx:.1f}" cy="{cy}" r="4" fill="{ink}"/><circle cx="{cx:.1f}" cy="{cy}" r="4" fill="{ink}"/>')
    else:
        s.add(f'<circle cx="{cx:.1f}" cy="{cy}" r="4.5" fill="none" stroke="{ink}" stroke-width="1.5"/><path d="M{cx:.1f} {cy - 4.5:.1f}a4.5 4.5 0 0 1 0 9z" fill="{ink}"/>')
    s.text(x + 29, y + 18.5, label, "I", 13, 600, ink)


# ---------- the pieces ----------

def hero(t) -> Svg:
    s = Svg(W, 304, "Shubham Yawalkar, AI Product Manager. I shape and build AI products people can trust.", t)
    s.card(20, grain=True)
    monogram(s, M, 44)
    s.text(M + 60, 71, "AI PRODUCT MANAGER  ·  FULL STACK DEVELOPER  ·  AI BUILDER", "I", 13, 600, "soft", ls=1.4)
    s.text(M - 3, 160, "Shubham Yawalkar", "F", 58, 600)
    # availability pill, on the name row
    pill = "Open to AI PM / APM roles"
    pw = 16 + 8 + 9 + measure(pill, "I", 13, 500) + 16
    px = W - M - pw
    s.add(f'<rect x="{px:.1f}" y="126" width="{pw:.1f}" height="30" rx="15" fill="{t["ivory"]}" stroke="{t["line"]}"/>')
    s.css.append(".pulse{animation:pulse 2.4s ease-in-out infinite;transform-box:fill-box;transform-origin:center}@keyframes pulse{0%,100%{opacity:.35;transform:scale(1)}50%{opacity:0;transform:scale(2.2)}}")
    s.add(f'<circle class="pulse" cx="{px + 20:.1f}" cy="141" r="4" fill="{t["forest"]}"/><circle cx="{px + 20:.1f}" cy="141" r="4" fill="{t["forest"]}"/>')
    s.text(px + 33, 145.5, pill, "I", 13, 500)
    # headline, with the site's rust underline under the promise
    lead, promise = "I shape and build AI products ", "people can trust."
    lw, prw = measure(lead, "F", 31, 500), measure(promise, "F", 31, 500)
    s.used["F"].update(lead + promise)
    s.add(f'<text x="{M}" y="216" font-family="{STACK["F"]}" font-size="31" font-weight="500" fill="{t["ink"]}">{escape(lead)}<tspan fill="{t["rust"]}">{escape(promise)}</tspan></text>')
    s.underline(M + lw + 2, M + lw + prw - 4, 226)
    s.text(M, 262, "Think like a user. Decide like a PM. Build like a developer.", "I", 16, 400, "soft")
    # Think, Decide, Build, Ship: four small line icons, joined by a dotted path
    gap, size = 40, 22
    x0 = W - M - (4 * size + 3 * gap)
    for i, name in enumerate(["think", "decide", "build", "ship"]):
        x = x0 + i * (size + gap)
        if i:
            s.add(f'<path d="M{x - gap + 8:.1f} 256H{x - 8:.1f}" stroke="{t["line"]}" stroke-width="1.5" stroke-dasharray="1 5" stroke-linecap="round"/>')
        s.icon(name, x, 245, size, "rust" if name == "ship" else "soft")
    return s


def button(t, label, icon, primary=False) -> Svg:
    tw = measure(label, "I", 15, 600)
    w = 22 + 18 + 10 + tw + 24
    s = Svg(w, 48, label, t)
    bg, fg, edge = (t["ink"], t["paper"], t["ink"]) if primary else (t["paper"], t["ink"], t["soft"])
    s.add(f'<rect x=".75" y=".75" width="{w - 1.5:.1f}" height="46.5" rx="23.25" fill="{bg}" stroke="{edge}" stroke-width="1.2"/>')
    s.icon(icon, 22, 15, 18, fg, 1.8)
    s.text(50, 29.5, label, "I", 15, 600, fg)
    return s


def proof(t) -> Svg:
    s = Svg(W, 214, "2.4 times more repayers approved, 373 tests passing, 1,800 plus GCCs mapped, 200 volunteers led.", t)
    s.card(18)
    s.rise()
    cols = [
        ("CREDITSAATHI", "2.4", "×", ["more repayers approved", "at the same default rate"]),
        ("INVAI", "373", "", ["automated tests passing,", "0 oversells in 300", "orders at once"]),
        ("GROUNDTRUTH", "1,800", "+", ["GCCs mapped across", "11 cities from 30", "public sources"]),
        ("LEADERSHIP", "200", "", ["volunteers led as NSS", "Outreach Coordinator"]),
    ]
    cw = (W - 2 * 36) / 4
    for i, (tag, num, suffix, lines) in enumerate(cols):
        x = 36 + i * cw + 22
        if i:
            s.add(f'<line x1="{36 + i * cw:.1f}" x2="{36 + i * cw:.1f}" y1="40" y2="174" stroke="{t["line"]}"/>')
        s.add(f'<g class="rise" style="animation-delay:{0.1 + i * 0.12:.2f}s">')
        s.text(x, 56, tag, "I", 13, 600, "rust", ls=1.3)
        nw = measure(num, "F", 48, 600)
        s.text(x - 2, 110, num, "F", 48, 600)
        if suffix:
            s.text(x - 2 + nw + 2, 110, suffix, "F", 40, 500, "rust")
        for j, line in enumerate(lines):
            s.text(x, 140 + j * 20, line, "I", 14, 400, "soft")
        s.add("</g>")
    return s


def product(t, n, name, tagline, tags, status, metrics) -> Svg:
    s = Svg(W, 262, f"{name}: {tagline[0].lower() + tagline[1:]} {status}.", t)
    s.card(18)
    s.text(M, 66, f"{n:02d}   /   {tags.upper()}", "I", 13, 600, "soft", ls=1.3)
    badge(s, W - M, 46, status)
    s.text(M - 2, 120, name, "F", 44, 600)
    s.text(M, 156, tagline, "FI", 21, 400, "soft")
    s.add(f'<line x1="{M}" x2="{W - M}" y1="182" y2="182" stroke="{t["line"]}"/>')
    for i, (num, lines) in enumerate(metrics):
        x = M + i * 420
        nw = measure(num, "F", 36, 600)
        s.text(x - 1, 232, num, "F", 36, 600, "rust")
        for j, line in enumerate(lines):
            s.text(x + nw + 16, 214 + j * 20, line, "I", 14, 400, "soft")
    return s


def how(t) -> Svg:
    s = Svg(W, 190, "How I work: Think, Decide, Build, Ship.", t)
    s.card(18)
    steps = [("think", "Think"), ("decide", "Decide"), ("build", "Build"), ("ship", "Ship")]
    cw = (W - 2 * M) / 4
    for i, (icon, word) in enumerate(steps):
        cx = M + cw * (i + .5)
        if i:
            px = M + cw * (i - .5)
            s.add(f'<path d="M{px + 40:.1f} 76H{cx - 40:.1f}" stroke="{t["line"]}" stroke-width="1.5" stroke-dasharray="1 6" stroke-linecap="round"/>'
                  f'<path d="M{cx - 46:.1f} 71l5 5-5 5" fill="none" stroke="{t["line"]}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>')
        s.add(f'<circle cx="{cx:.1f}" cy="76" r="31" fill="{t["ivory"]}" stroke="{t["line"]}"/>')
        s.icon(icon, cx - 12, 64, 24, "rust" if icon == "ship" else "ink")
        s.text(cx, 142, word, "F", 24, 600, anchor="middle")
        s.text(cx, 166, f"0{i + 1}", "I", 13, 600, "soft", "middle", ls=1.3)
    return s


def title(t, n, words) -> Svg:
    tw = measure(words, "F", 30, 600)
    s = Svg(tw + 8, 64, words, t)
    s.text(1, 17, f"{n:02d}", "I", 13, 600, "rust", ls=1.5)
    s.add(f'<line x1="26" x2="54" y1="12.5" y2="12.5" stroke="{t["rust"]}" stroke-width="1.5"/>')
    s.text(0, 54, words, "F", 30, 600)
    return s


def footer(t) -> Svg:
    s = Svg(W, 250, "Let's build what people trust. From a messy problem to a product people trust.", t)
    s.card(20, grain=True)
    monogram(s, W / 2 - 20, 40, 40)
    line = "Let’s build what people trust."
    lw = measure(line, "F", 40, 600)
    s.text(W / 2, 142, line, "F", 40, 600, anchor="middle")
    tw = measure("trust.", "F", 40, 600)
    s.underline(W / 2 + lw / 2 - tw - 2, W / 2 + lw / 2 - 6, 153)
    s.text(W / 2, 184, "From a messy problem to a product people trust.", "I", 16, 400, "soft", "middle")
    s.text(W / 2, 220, "Finding the problem behind the problem.", "FI", 15, 400, "soft", "middle")
    return s


def about(t, theme) -> Svg:
    """The portfolio's hero scene (me at my desk, sketching wireframes), framed like the cards."""
    with open(os.path.join(OUT, "art", f"about-{theme}.webp"), "rb") as f:
        data = base64.b64encode(f.read()).decode()
    h = round(W * 788 / 1400)
    s = Svg(W, h, "Illustration from my portfolio: me at my desk, sketching product wireframes.", t)
    s.add(f'<clipPath id="r"><rect width="{W}" height="{h}" rx="18"/></clipPath>'
          f'<image width="{W}" height="{h}" clip-path="url(#r)" preserveAspectRatio="xMidYMid slice" href="data:image/webp;base64,{data}"/>'
          f'<rect x=".5" y=".5" width="{W - 1}" height="{h - 1}" rx="18" fill="none" stroke="{t["line"]}"/>')
    return s


def skills(t) -> Svg:
    """Skill chips, one row of groups after another; rows wrap inside the card."""
    x0, x1, ch, gap, rgap = 210, W - M, 32, 8, 10
    layout, y = [], 44
    for label, chips in SKILLS:
        rows, x, cy = [], x0, y
        for chip in chips:
            w = 15 + measure(chip, "I", 14, 500) + 15
            if x + w > x1:
                x, cy = x0, cy + ch + rgap
            rows.append((chip, x, cy, w))
            x += w + gap
        layout.append((label, y, rows))
        y = cy + ch + 26
    alt = "My skills. " + " ".join(f"{label.title()}: {', '.join(chips)}." for label, chips in SKILLS)
    s = Svg(W, y - 26 + 44, alt, t)
    s.card(18)
    s.rise()
    for i, (label, gy, rows) in enumerate(layout):
        if i:
            s.add(f'<line x1="{M}" x2="{W - M}" y1="{gy - 13}" y2="{gy - 13}" stroke="{t["line"]}"/>')
        s.add(f'<g class="rise" style="animation-delay:{0.08 + i * 0.08:.2f}s">')
        s.text(M, gy + 21, label, "I", 13, 600, "rust", ls=1.3)
        for chip, x, cy, w in rows:
            s.add(f'<rect x="{x:.1f}" y="{cy}" width="{w:.1f}" height="{ch}" rx="{ch / 2}" fill="{t["ivory"]}" stroke="{t["line"]}"/>')
            s.text(x + w / 2, cy + 20.5, chip, "I", 14, 500, anchor="middle")
        s.add("</g>")
    return s


TITLES = ["About me", "Proof", "My projects", "What I’m building", "Decisions I’d make again", "How I work",
          "My skills", "Languages I use", "GitHub activity", "Recently shipped", "Research & recognition"]

# From the resume on the portfolio site, plus the build stack behind the three products.
SKILLS = [
    ("PRODUCT", ["Product management", "Product strategy", "Product discovery", "PRDs", "Roadmaps",
                 "Prioritisation", "Agile", "Metrics & A/B tests"]),
    ("AI & ML", ["Python", "Machine learning", "RAG", "AI agents", "Prompt engineering", "XGBoost",
                 "scikit-learn", "Optuna", "LangChain", "Fairness audits"]),
    ("BUILD", ["TypeScript", "Next.js", "React", "Tailwind CSS", "Node.js", "FastAPI", "APIs",
               "PostgreSQL", "Supabase", "Vercel", "AWS", "Vibe coding"]),
    ("DATA", ["SQL", "Data analytics", "Pandas", "Power BI"]),
    ("DESIGN", ["UI/UX design", "Design systems", "Figma", "Penpot"]),
    ("LEADERSHIP", ["Stakeholder management", "Team management"]),
]

PRODUCTS = [
    ("invai", "InvAI", "The stockroom that thinks one step ahead.", "AI · SaaS · Supply chain", "In progress",
     [("373", ["automated tests", "passing"]), ("0", ["oversells when 300", "orders hit at once"])]),
    ("creditsaathi", "CreditSaathi", "AI that reads trust where banks see blanks.", "AI · ML · FinTech", "In progress",
     [("2.4×", ["more repayers approved", "at the same default rate"]), ("16×", ["more no-score", "repayers approved"])]),
    ("groundtruth", "Groundtruth", "Your first India GCC, planned with receipts.", "AI · Data · Strategy", "Live",
     [("1,800+", ["GCCs mapped", "across 11 cities"]), ("30", ["public sources, every", "number traceable"])]),
]

BUTTONS = [("work", "View my work", "arrow", True), ("resume", "Download resume", "download", False),
           ("linkedin", "LinkedIn", "linkedin", False), ("email", "Email me", "mail", False),
           ("portfolio", "Portfolio", "ship", False)]


def main() -> None:
    os.makedirs(OUT, exist_ok=True)
    for theme, t in THEMES.items():
        art = {"hero": hero(t), "proof": proof(t), "how": how(t), "skills": skills(t), "about": about(t, theme), "footer": footer(t)}
        for n, (slug, *rest) in enumerate(PRODUCTS, 1):
            art[f"card-{slug}"] = product(t, n, *rest)
        for slug, label, icon, primary in BUTTONS:
            art[f"btn-{slug}"] = button(t, label, icon, primary)
        for n, words in enumerate(TITLES, 1):
            art[f"title-{n:02d}"] = title(t, n, words)
        for name, svg in art.items():
            with open(os.path.join(OUT, f"{name}-{theme}.svg"), "w", encoding="utf-8") as f:
                f.write(svg.render())
    print("Wrote", len(os.listdir(OUT)), "files to", OUT)


if __name__ == "__main__":
    main()
