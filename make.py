#!/usr/bin/env python3
"""Draws assets/*.svg for README.md, and preview.html to try fonts in. Run: python3 make.py

To change the name's font, put a TTF or OTF in src/fonts and set TITLE_FONT and TITLE_WEIGHT.
"""
import base64, colorsys, functools, html, io, json, os, re, sys, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import markdown
from PIL import Image, ImageChops, ImageFont, ImageSequence
from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

HERE = Path(__file__).resolve().parent
SRC, OUT = HERE / "src", HERE / "assets"

TITLE_FONT, TITLE_WEIGHT = "Snowstorm.otf", 700
HEADINGS_TOO = True  # the section and project titles in that font, or in Inter

# The banner's rotating lines: the first, and the one under it.
QUOTES = [
    ("I make open source things.", "Mostly for Linux."),
    ("Meow!", "meow."),
    ("I patch kernels for fun.", "Then I reboot. A lot."),
    ("I speak Portuguese and English.", "And some C, C++, Python and Shell."),
    ("Do not pet the kernel.", "It panics."),
    ("Nine lives,", "most of them spent on bisecting."),
    ("Purring at 750 Hz.", "So is my kernel."),
    ("Knocking things off the table", "and bugs off the tracker."),
]
USER = "CatPieLeaf"
# My own packaging, so not someone else's project.
NOT_UPSTREAM = {"flathub/io.github.catpieleaf.Stud"}
SHOWN = 11  # projects in Upstream, which with the total makes rows of three
QUOTE_SECONDS = 4
# The intro: the emojis appear at these seconds, move into place at MOVE, and the rest pops in from POP.
APPEAR, MOVE, POP = (.3, .8, 1.3), 2.0, 2.3

# The grid UI, sampled from Stud's settings window, and how strongly each colour follows COLOURS["UI"].
# With UI at STUD they are exactly Stud's. The accent doesn't touch them.
STUD = "#aea6ff"
SHADES = {
    "BAR": ("#0d0c12", .03), "LIST": ("#0a090f", .02), "TOP": ("#141320", .06), "BOTTOM": ("#2c2a42", .2),
    "BUTTON": ("#222038", .14), "LINE": ("#373458", .25), "SOFT": ("#aeabc4", .3), "GRID": ("#809ec5", .8),
}
BAR, LIST, TOP, BOTTOM, BUTTON, LINE, SOFT, GRID = (f"@@{name}@@" for name in SHADES)
ACCENT, TEXT, SHADOW = "@@ACCENT@@", "@@TEXT@@", "@@SHADOW@@"
# How things appear once the emojis are in place: what they start from, and for how many seconds they move.
STYLES = {
    "Pop": {"POPFROM": "scale(.6)", "RISEFROM": "translateY(14px)", "LASTS": .45},
    "Fade": {"POPFROM": "none", "RISEFROM": "none", "LASTS": .9},
}
STYLE = "Pop"
OUTLINE = 6  # the name's outline, in % of its font size
# Each gradient's first and last colour. Pick them in preview.html, then set them here.
COLOURS = {"FILL": "#171627", "NAME1": "#ffa052", "NAME2": "#feb07c", "CAT1": "#ffa052", "CAT2": "#feb07c", "ACCENT": "#ed9d52", "UI": "#938aff"}
# The same for GitHub's light mode. Where Stud flips the lightness, these are darker oranges, to be seen on a light page.
LIGHT = {"FILL": "#ffffff", "NAME1": "#b84a00", "NAME2": "#d4681c", "CAT1": "#b84a00", "CAT2": "#d4681c", "ACCENT": "#9c4300", "UI": "#938aff"}


def b64(data, mime):
    return f"data:{mime};base64,{base64.b64encode(data).decode()}"


def trim(f, chars, flavor=None):
    o = subset.Options()
    o.layout_features = ["kern"]
    s = subset.Subsetter(o)
    s.populate(unicodes=[ord(c) for c in chars])
    s.subset(f)
    f.flavor = flavor
    buf = io.BytesIO()
    f.save(buf)
    return buf.getvalue()


@functools.cache
def ascii_font(file, weight=None):
    """The font with only ASCII in it, and at one weight if given. Slow for a big font, so done once."""
    f = TTFont(io.BytesIO(trim(TTFont(SRC / "fonts" / file, recalcTimestamp=False), map(chr, range(32, 127)))), recalcTimestamp=False)
    if weight and "fvar" in f:
        axes = {a.axisTag: a for a in f["fvar"].axes}
        pins = {t: a.defaultValue for t, a in axes.items()}
        if "wght" in axes:
            pins["wght"] = min(max(weight, axes["wght"].minValue), axes["wght"].maxValue)
        f = instancer.instantiateVariableFont(f, pins)
    buf = io.BytesIO()
    f.save(buf)
    return buf.getvalue()


def font(file, weight=None, chars=None):
    f = TTFont(io.BytesIO(ascii_font(file, weight)), recalcTimestamp=False)
    return b64(trim(f, chars or map(chr, range(32, 127)), "woff"), "font/woff")


def webp(im, **kw):
    buf = io.BytesIO()
    im.save(buf, "WEBP", quality=88, method=6, **kw)
    return b64(buf.getvalue(), "image/webp")


def cat_mask():
    """The avatar's white lines as a mask, which the gradient shows through."""
    alpha = Image.open(SRC / "avatar.png").convert("L").point(lambda v: 0 if v < 45 else min(255, 70 + int((v - 45) * 2.2)))
    w, h = alpha.size
    # The drawing is cut off at the bottom edge, so fade it out there.
    fade = Image.new("L", (1, h))
    fade.putdata([min(255, (h - 1 - y) * 255 // (h // 7)) for y in range(h)])
    im = Image.new("RGBA", (w, h), "white")
    im.putalpha(ImageChops.multiply(alpha, fade.resize((w, h))))
    return webp(im)


FRAMES, CELL = 30, 200


def cube_strip():
    im = Image.open(SRC / "stud-cube.webp")
    frames = [f.convert("RGBA").resize((CELL, CELL), Image.LANCZOS) for f in ImageSequence.Iterator(im)]
    frames = frames[::len(frames) // FRAMES][:FRAMES]
    strip = Image.new("RGBA", (CELL * FRAMES, CELL))
    for i, f in enumerate(frames):
        strip.paste(f, (i * CELL, 0))
    return webp(strip)


INTER = font("Inter.ttf")
CAT, CUBE = cat_mask(), cube_strip()
P03 = webp(Image.open(SRC / "p03-card.png").convert("RGBA").resize((279, 420), Image.LANCZOS))
def white(name):
    alpha = Image.open(SRC / f"{name}.png").convert("RGBA").getchannel("A").resize((54, 54), Image.LANCZOS)
    im = Image.new("RGBA", alpha.size, "white")
    im.putalpha(alpha)
    return webp(im)


ICONS = {"github": white("github"), "kofi": b64((SRC / "kofi.svg").read_bytes(), "image/svg+xml")}


EMOJI = {n: b64((SRC / "emoji" / f"{f}.svg").read_bytes(), "image/svg+xml")
         for n, f in (("cat", "1f63a"), ("pie", "1f370"), ("leaf", "1f341"))}

# The name is fitted into this box, here and by the preview's script.
NAME, BOX = "CatPieLeaf", {"x": 48, "middle": 84, "width": 480, "height": 76}
# What fill() and the preview put in: the fonts, and the name's place.
TEMPLATES = {}


def fit(data):
    """The name's font size, x and baseline for a static font."""
    l, t, r, b = ImageFont.truetype(io.BytesIO(data), 1000).getbbox(NAME, anchor="ls")
    k = min(BOX["width"] / (r - l), BOX["height"] / (b - t))
    return {"SIZE": k * 1000, "X": BOX["x"] - l * k, "Y": BOX["middle"] - (t + b) / 2 * k, "STROKE": k * 10 * OUTLINE}


def light(name, colour):
    """A dark colour in light mode: the rules of Stud's compute() in theme.cpp, but paler, as here most of the page is tiles."""
    h, l, s = colorsys.rgb_to_hls(*(int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)))
    if name in ("TOP", "BOTTOM"):  # the page is flipped, and half as far from white
        l, s = 1 - l / 2, min(1, s * 1.6)
    elif name in ("SOFT", "GRID", "TEXT"):  # so is text, which keeps its saturation
        l = 1 - l
    else:  # a surface stands a bit further from the page than in the dark, whose lightness is .1
        l, s = min(1, max(0, .95 - (l - .1) * 1.3)), min(1, s * 1.6)
    return "#" + "".join(f"{int(c * 255 + .5):02x}" for c in colorsys.hls_to_rgb(h, l, s))


def theme(colours, is_light):
    """Everything a mode colours, from its picked colours."""
    all = {**shades(colours["UI"]), "TEXT": "#f2f1f8"}
    if is_light:
        all = {name: light(name, colour) for name, colour in all.items()}
    return {**colours, **all, "SHADOW": "#00000030" if is_light else "#000", "GLOW": "00" if is_light else "55"}


def shades(ui):
    channels = lambda colour: [int(colour[i:i + 2], 16) for i in (1, 3, 5)]
    return {name: "#" + "".join(f"{min(255, max(0, int(c + (u - s) * share + .5))):02x}"
                                for c, u, s in zip(channels(colour), channels(ui), channels(STUD)))
            for name, (colour, share) in SHADES.items()}


def fill(template, values):
    for key, value in values.items():
        template = template.replace(f"@@{key}@@", f"{value:.2f}" if isinstance(value, float) else str(value))
    return template


def title():
    at = 'class="t" x="@@X@@" y="@@Y@@"'
    return (f'<linearGradient id="name" gradientUnits="userSpaceOnUse" x1="{BOX["x"]}" y1="0" x2="{BOX["x"] + BOX["width"]}" y2="0"><stop stop-color="@@NAME1@@"/><stop offset="1" stop-color="@@NAME2@@"/></linearGradient>'
            f'<g class="glow"><text {at} style="fill:none;stroke:url(#name);stroke-width:@@STROKE@@px;stroke-linejoin:round">{NAME}</text>'
            f'<text {at} style="fill:@@FILL@@">{NAME}</text></g>')


def emoji(name, x, y, size, attrs=""):
    return f'<image {attrs} x="{x}" y="{y}" width="{size}" height="{size}" href="{EMOJI[name]}"/>'


def after(seconds):
    """An animation delay counted from the start of the intro. The preview skips the intro while you edit."""
    return f"animation-delay:calc({seconds:.2f}s - var(--skip))"


def svg(name, w, h, label, body, css="", rise=None, stretch=False):
    if rise is not None:
        body = f'<g class="rise" style="{after(POP + rise)}">{body}</g>'
    # Each picture carries only the letters it uses.
    chars = set(html.unescape(re.sub(r"<[^>]*>", "", body)))
    TEMPLATES[name] = (f'''<svg xmlns="http://www.w3.org/2000/svg" {f'width="100%" height="{h}"' if stretch else f'width="{w}" height="{h}" viewBox="0 0 {w} {h}"'} role="img" aria-label="{html.escape(label)}">
<style>
svg{{--skip:@@SKIP@@s}}
{"@font-face{font-family:I;src:url(" + font("Inter.ttf", chars=chars) + ");font-weight:100 900}" if re.search(r'<text (?!class="[tmh][ "])', body) else ""}
{"@font-face{font-family:T;src:url(@@TITLE@@);font-weight:100 900}.t{font-family:T;font-size:@@SIZE@@px;font-weight:@@WEIGHT@@}" if 'class="t"' in body else ""}
{"@font-face{font-family:H;src:url(@@HEAD@@);font-weight:100 900}.h{font-family:H,sans-serif;font-weight:@@HEADWEIGHT@@}" if 'class="h"' in body else ""}
{"@font-face{font-family:M;src:url(" + font("mononoki-Regular.otf", chars=chars) + ")}" if 'class="m' in body else ""}
text{{font-family:I,sans-serif;font-size:14px;fill:{TEXT}}}
.m{{font-family:M,monospace;fill:{ACCENT}}} .s{{fill:{SOFT}}} .b{{font-weight:700}} .c{{text-anchor:middle}}
{".glow{filter:drop-shadow(0 0 5px @@NAME1@@@@GLOW@@)} .warm{filter:drop-shadow(0 0 6px @@CAT1@@@@GLOW@@)}" if "@@CAT1@@" in body else ""}
.drift{{animation:drift 4s linear infinite}} @keyframes drift{{to{{transform:translate(32px,32px)}}}}
.pop{{animation:pop @@LASTS@@s cubic-bezier(.2,1.5,.4,1) both;transform-box:fill-box;transform-origin:center}} @keyframes pop{{from{{opacity:0;transform:@@POPFROM@@}}}}
.rise{{animation:rise @@LASTS@@s ease-out both}} @keyframes rise{{from{{opacity:0;transform:@@RISEFROM@@}}}}
@keyframes hop{{0%,24%,100%{{transform:none}}12%{{transform:translateY(-7px)}}}}
.bob{{animation:bob 5s ease-in-out infinite alternate}} @keyframes bob{{to{{transform:translateY(-8px)}}}}
.spin{{animation:spin 4s steps({FRAMES}) infinite}} @keyframes spin{{to{{transform:translateX(-{FRAMES * CELL}px)}}}}
{css}
@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}
</style>
<defs>
<linearGradient id="page" x2="0" y2="1"><stop stop-color="{TOP}"/><stop offset="1" stop-color="{BOTTOM}"/></linearGradient>
<pattern id="grid" width="32" height="32" patternUnits="userSpaceOnUse"><path d="M32 .5H.5V32" fill="none" stroke="{GRID}" stroke-opacity=".12"/></pattern>
</defs>
{body}
</svg>''')


def page(w, h):
    """Stud's page. The grid drifts one cell down and right every 4 s, as fast as Stud's own (8 px/s)."""
    return (f'<rect width="{w}" height="{h}" fill="url(#page)"/>'
            f'<rect class="drift" x="-32" y="-32" width="{w + 32}" height="{h + 32}" fill="url(#grid)"/>')


def frame(w, h, colour=LINE):
    return f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" fill="none" stroke="{colour}"/>'


def cat(x, y, size):
    box = f'x="{x}" y="{y}" width="{size}" height="{size}"'
    return (f'<linearGradient id="cat" x2="1" y2="1"><stop offset=".15" stop-color="@@CAT1@@"/><stop offset=".85" stop-color="@@CAT2@@"/></linearGradient>'
            f'<mask id="lines" maskUnits="userSpaceOnUse" {box}><image {box} href="{CAT}"/></mask>'
            f'<g class="bob"><g class="warm"><rect {box} fill="url(#cat)" mask="url(#lines)"/></g></g>')


def cube(x, y, size):
    return (f'<svg x="{x}" y="{y}" width="{size}" height="{size}" viewBox="0 0 {CELL} {CELL}">'
            f'<image class="spin" width="{CELL * FRAMES}" height="{CELL}" href="{CUBE}"/></svg>')


def intro():
    """The username in emojis: big in the middle one at a time, then down to their place under the name."""
    end = MOVE + .5
    body, css = "", ".e{transform-box:fill-box;transform-origin:center}"
    for i, name in enumerate(EMOJI):
        x, y = 48 + 42 * i, 142
        big = f"translate({420 + (i - 1) * 130 - x - 16}px,{130 - y - 16}px) scale(%s)"
        at = lambda s: f"{s / end * 100:.1f}%"
        css += (f"@keyframes in{i}{{0%,{at(APPEAR[i])}{{opacity:0;transform:{big % .5}}}{at(APPEAR[i] + .15)}{{opacity:1;transform:{big % 3.6}}}"
                f"{at(APPEAR[i] + .3)},{at(MOVE)}{{opacity:1;transform:{big % 3}}}100%{{opacity:1;transform:none}}}}"
                f".e{i}{{animation:in{i} {end}s ease-in-out both,hop 3s ease-in-out infinite;"
                f"animation-delay:calc(0s - var(--skip)),calc({end + .8 + i * .35:.2f}s - var(--skip))}}")
        body += emoji(name, x, y, 32, f'class="e e{i}"')
    return body, css


def quotes():
    total, body = len(QUOTES) * QUOTE_SECONDS, ""
    for i, (first, second) in enumerate(QUOTES):
        body += (f'<g class="q" style="{after(POP + .2 + i * QUOTE_SECONDS)}"><text class="b" x="48" y="206" style="font-size:19px">{html.escape(first)}</text>'
                 f'<text class="s" x="48" y="232" style="font-size:16px">{html.escape(second)}</text></g>')
    pc = lambda s: f"{s / total * 100:.2f}%"
    css = (f".q{{opacity:0;animation:q {total}s infinite}}@keyframes q{{0%{{opacity:0;transform:translateY(8px)}}{pc(.35)},{pc(QUOTE_SECONDS - .35)}{{opacity:1;transform:none}}"
           f"{pc(QUOTE_SECONDS)},100%{{opacity:0;transform:translateY(-8px)}}}}"
           "@media (prefers-reduced-motion:reduce){.q:first-of-type{opacity:1}}")
    return body, css


def stencil(icon, x, y, size, colour):
    """A one-colour icon, in any colour."""
    box = f'x="{x}" y="{y}" width="{size}" height="{size}"'
    return (f'<mask id="icon" maskUnits="userSpaceOnUse" {box}><image {box} href="{icon}"/></mask>'
            f'<rect {box} fill="{colour}" mask="url(#icon)"/>')


# --- buttons: hard black shadow, like Stud's
def button(name, label, w, icon=None):
    art = stencil(ICONS[icon], 16, 10, 18, TEXT) if icon else ""
    svg(f"btn-{name}", w + 4, 42, label,
        f'<rect x="3" y="3" width="{w}" height="38" fill="{SHADOW}"/><rect x=".5" y=".5" width="{w}" height="37" fill="{BUTTON}" stroke="{LINE}"/>'
        f'{art}<text class="c" x="{w / 2 + (12 if icon else 0)}" y="24">{label}</text>', rise=.2)


def banner():
    w, h = 840, 260
    emojis, emoji_css = intro()
    lines, lines_css = quotes()
    svg("b-banner", w, h, "CatPieLeaf",
        page(w, h) + f'<g class="pop" style="{after(POP)}">{title()}</g><g>{lines}</g>'
        + f'<g class="pop" style="{after(POP + .1)}">{cat(556, 6, 254)}</g>' + emojis + frame(w, h), emoji_css + lines_css)


def get(url):
    headers = {"User-Agent": "readme-stats"}
    if url.startswith("https://api.github.com/") and os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=20) as answer:
        return answer.read()


def api(path):
    return json.loads(get("https://api.github.com/" + path))


def every(path, items=lambda page: page):
    """All the pages of a list."""
    found, page = [], 1
    while True:
        part = items(api(f"{path}&per_page=100&page={page}"))
        found += part
        if len(part) < 100:
            return found
        page += 1


def os_logo():
    """This computer's distro and its Simple Icons logo, or Tux when it has none."""
    release = dict(line.split("=", 1) for line in Path("/etc/os-release").read_text().splitlines() if "=" in line)
    distro = release["ID"].strip('"')
    for slug in (distro + "linux", distro, "linux"):
        try:
            icon = get(f"https://cdn.simpleicons.org/{slug}/white")
        except urllib.error.HTTPError as e:
            if e.code != 404:
                raise
            continue
        name = release["NAME"].strip('"') if slug == "linux" else re.search(r"<title>(.*?)</title>", icon.decode())[1]
        return {"name": name, "icon": b64(icon, "image/svg+xml")}


def fetch(old):
    repos = every(f"users/{USER}/repos?type=owner")
    merged = every(f"search/issues?q=author:{USER}+type:pr+is:merged+-user:{USER}", lambda page: page["items"])
    projects = {}
    for pr in merged:  # newest first, so ties stay in that order
        name = pr["repository_url"].split("/repos/")[1]
        if name not in NOT_UPSTREAM:
            projects[name] = projects.get(name, 0) + 1
    shown = sorted(projects, key=projects.get, reverse=True)[:SHOWN]
    with ThreadPoolExecutor(6) as pool:
        avatars = list(pool.map(lambda n: avatar(n.split("/")[0]), shown))
    return {
        "stars": sum(repo["stargazers_count"] for repo in repos),
        "commits": api(f"search/commits?q=author:{USER}&per_page=1")["total_count"],
        "prs": api(f"search/issues?q=author:{USER}+type:pr&per_page=1")["total_count"],
        "merged": sum(projects.values()), "projects": len(projects),
        "upstream": [{"name": n, "merged": projects[n], "avatar": a} for n, a in zip(shown, avatars)],
        # GitHub's machine runs another distro, so there the last one from my computer stays.
        "os": old["os"] if os.environ.get("CI") else os_logo(),
    }


@functools.cache
def avatar(owner):
    picture = Image.open(io.BytesIO(get(f"https://github.com/{owner}.png?size=80"))).convert("RGBA")
    return webp(picture.resize((72, 72), Image.LANCZOS))


def stats():
    """Fresh numbers, or the last ones when GitHub can't be reached."""
    file = SRC / "stats.json"
    old = json.loads(file.read_text()) if file.exists() else None
    try:
        new = fetch(old)
    except (OSError, KeyError) as e:
        if old is None:
            raise
        print(f"Kept the last stats: {e!r}", file=sys.stderr)
        return old
    file.write_text(json.dumps(new, indent=1))
    return new


def tile(name, label, w, h, body, rise, css="", edge=LINE):
    """A square-cornered box with Stud's hard shadow."""
    svg(name, w + 4, h + 4, label,
        f'<rect x="4" y="4" width="{w}" height="{h}" fill="{SHADOW}"/><svg width="{w}" height="{h}">{page(w, h)}{body}{frame(w, h, edge)}</svg>', css, rise)


def fact(name, label, value, rise, art=""):
    x = 72 if art else 18
    tile(f"b-{name}", f"{label}: {value}", 408, 68,
         f'{art}<text class="m" x="{x}" y="28">{label}</text><text class="b" x="{x}" y="51" style="font-size:16px">{value}</text>', rise,
         ".hand{animation:hand linear infinite}@keyframes hand{from{transform:rotate(var(--a))}to{transform:rotate(calc(var(--a) + 360deg))}}" if "hand" in art else "")


def small_clock():
    """Only decoration: the hands run fast and tell no time."""
    hand = lambda angle, seconds, length, width: (
        f'<path class="hand" style="--a:{angle}deg;animation-duration:{seconds}s" d="M0 0V-{length}" stroke="{TEXT}" stroke-width="{width}" stroke-linecap="round"/>')
    return (f'<g transform="translate(37 34)"><rect x="-20" y="-20" width="40" height="40" fill="none" stroke="{ACCENT}" stroke-width="2"/>'
            f'<path d="M0-16v3M0 13v3M-16 0h3M13 0h3" stroke="{SOFT}"/>{hand(300, 48, 9, 3)}{hand(60, 4, 13, 2)}</g>')


def line_icon(accent, white=""):
    """Square line art like the clock's: a 2px accent outline, with the details in white."""
    lines = f'<path d="{accent}" stroke="{ACCENT}"/>' + (f'<path d="{white}" stroke="{TEXT}"/>' if white else "")
    return f'<g transform="translate(37 34)" fill="none" stroke-width="2">{lines}</g>'


# Two speech bubbles, saying A and the Portuguese A with a tilde.
BUBBLES = line_icon("M-2 6H-12L-17 11V6H-20V-19H4V-13M-2-9H20V14H16V19L11 14H-2Z",
                    "M-15 1L-10.500-13L-6 1M-13.500-3.500H-7.500M4 10L9 -2L14 10M5.700 6H12.300M5-5Q7-7.500 9-5.500T13-6")
ENVELOPE = line_icon("M-20-14H20V14H-20Z", "M-16-10L0 3L16-10M-16 10L-7 2M16 10L7 2")


def upstream(project, i):
    owner, name = project["name"].split("/")
    n = project["merged"]
    width = ImageFont.truetype(io.BytesIO(ascii_font("Inter.ttf", 700)), 150).getlength(name) / 10
    size = min(15, 15 * 196 / width)  # the longest names shrink to fit
    tile(f"up-{owner}-{name}", f"{owner}/{name}: {n} merged", 268, 56,
         f'<image x="10" y="10" width="36" height="36" href="{project["avatar"]}"/><rect x="9.5" y="9.5" width="37" height="37" fill="none" stroke="{LINE}"/>'
         f'<text class="b" x="58" y="25" style="font-size:{size:.1f}px">{html.escape(name)}</text>'
         f'<text class="s" x="58" y="44" style="font-size:12px">{html.escape(owner)}</text>'
         f'<text class="m" x="256" y="44" style="text-anchor:end">{n} PR{"s" * (n > 1)}</text>', 1.24 + i * .04)


def total(s):
    tile("up-total", f"{s['merged']} PRs merged in {s['projects']} projects, {s['prs']} opened in total", 268, 56,
         f'<text class="b" x="28" y="38" style="font-size:28px;text-anchor:middle;fill:{ACCENT}" transform="translate(6 0)">{s["merged"]}</text>'
         f'<text class="b" x="66" y="25" style="font-size:15px">PRs merged</text>'
         f'<text class="s" x="66" y="44" style="font-size:12px">in {s["projects"]} projects, {s["prs"]} opened</text>', 1.2, edge=ACCENT)


def card(name, head, lines, art, tag, rise):
    w, h = 412, 190
    body = "".join(f'<text x="164" y="{84 + i * 21}">{t}</text>' for i, t in enumerate(lines))
    svg(f"b-{name}", w, h, f"{head}: {' '.join(lines)}",
        f'<rect x="4" y="4" width="{w - 4}" height="{h - 4}" fill="{SHADOW}"/><svg width="{w - 4}" height="{h - 4}">{page(w - 4, h - 4)}'
        f'<rect width="146" height="{h - 4}" fill="{LIST}"/><path d="M146.5 0V{h}" stroke="{LINE}"/>{art}'
        f'<text class="h" x="164" y="50" style="font-size:21px">{head}</text>{body}<text class="m" x="164" y="166">{tag}</text>{frame(w - 4, h - 4)}</svg>', rise=rise)


PAW = """
...XX..XX...
..XXX..XXX..
..XXX..XXX..
XX.XX..XX.XX
XXX......XXX
XXX.XXXX.XXX
.X.XXXXXX.X.
..XXXXXXXX..
..XXXXXXXX..
..XXX..XXX..
""".split()


def paw(x, y, pixel):
    """A pixel paw in the fursona's gradient, as one path."""
    dots = "".join(f"M{c} {r}h1v1h-1z" for r, row in enumerate(PAW) for c, dot in enumerate(row) if dot == "X")
    return (f'<linearGradient id="paw" x2="1" y2="1"><stop stop-color="@@CAT1@@"/><stop offset="1" stop-color="@@CAT2@@"/></linearGradient>'
            f'<path transform="translate({x} {y}) scale({pixel})" d="{dots}" fill="url(#paw)" shape-rendering="crispEdges"/>')


def header(name, text, icon, rise=None, note=""):
    """Stretches with the page, so that its text stays as big as the cards' titles."""
    svg(f"b-h-{name}", 840, 44, text,
        f'<rect width="100%" height="44" fill="{BAR}"/><rect width="4" height="44" fill="{ACCENT}"/>'
        + (paw(17, 12, 2) if icon == "paw" else emoji(icon, 18, 11, 22)) +
        f'<text class="h" x="50" y="29.500">{text}</text><text class="s note" x="100%" dx="-18" y="28">{note}</text>'
        f'<rect class="edge" x=".5" y=".5" width="100%" height="43" fill="none" stroke="{LINE}"/>',
        ".h{font-size:21px}.note{text-anchor:end;white-space:pre}.edge{width:calc(100% - 1px)}"
        # On a phone the cards shrink to this, too.
        "@media (max-width:411px){.h{font-size:17.300px}.note{font-size:11px}}", rise, stretch=True)


def unwrap(readme):
    return re.sub(r"<picture><source [^>]*>(<img [^>]*>)</picture>", r"\1", readme)


def wrap(readme):
    """Gives each picture its light version, which GitHub shows in light mode."""
    return re.sub(r'<img src="assets/([^"]*)"[^>]*>', lambda m: (
        f'<picture><source media="(prefers-color-scheme: light)" srcset="assets/light/{m[1]}">{m[0]}</picture>'), unwrap(readme))


def preview(values):
    choices = {}
    for f in sorted((SRC / "fonts").iterdir()):
        choices[f.name] = font(f.name)
    data = {"templates": TEMPLATES, "fonts": choices, "values": values, "box": BOX, "name": NAME,
            "font": TITLE_FONT, "weight": TITLE_WEIGHT, "inter": INTER, "colours": {"dark": COLOURS, "light": LIGHT}, "shades": SHADES, "stud": STUD, "outline": OUTLINE, "heads": HEADINGS_TOO, "styles": STYLES, "style": STYLE}
    body = markdown.markdown(unwrap((HERE / "README.md").read_text()), extensions=["md_in_html"])
    for mark, tag in (("<!-- about -->", '<div id="about">'), ("<!-- /about -->", "</div>")):
        assert mark in body, mark
        body = body.replace(mark, tag)
    page = (SRC / "preview.html").read_text()
    (HERE / "preview.html").write_text(page.replace("@@README@@", body).replace("@@DATA@@", json.dumps(data).replace("</", "<\\/")))


(OUT / "light").mkdir(parents=True, exist_ok=True)
button("github", "All repositories", 162, "github")
button("kofi", "Support me on Ko-fi", 188, "kofi")
banner()
header("about", "About me", "paw", .3)
fact("languages", "Languages", "Portuguese and English", .4, BUBBLES)
STATS = stats()
fact("os", "OS", STATS["os"]["name"], .5, stencil(STATS["os"]["icon"], 19, 16, 36, ACCENT))
fact("clock", "Timezone", "UTC-3", .6, small_clock())
fact("email", "Email", "catpieleaf@proton.me", .7, ENVELOPE)
header("projects", "Projects", "paw", .8, f"{STATS['stars']:,} stars   {STATS['commits']:,} commits")
header("upstream", "Upstream", "paw", 1.1, "Projects that merged my PRs")
total(STATS)
for i, project in enumerate(STATS["upstream"]):
    upstream(project, i)
card("stud", "Stud", ["Play Roblox on Linux:", "the real macOS client,", "running on your desktop."], cube(13, 33, 120), "C++", .9)
card("p03", "linux-p03", ["A patched desktop kernel", "for Fedora and openSUSE,", "built with LLVM."], f'<image x="24" y="19" width="98" height="148" href="{P03}"/>', "C and Shell", 1)

readme = (HERE / "README.md").read_text()
search = f"https://github.com/search?q=author%3A{USER}+type%3Apr+is%3Amerged+-user%3A{USER}&type=pullrequests"
squares = [f'  <a href="{search}"><img src="assets/up-total.svg" width="272" alt="{STATS["merged"]} PRs merged in {STATS["projects"]} projects"></a>']
for p in STATS["upstream"]:
    file, prs = p["name"].replace("/", "-"), f"https://github.com/{p['name']}/pulls?q=is%3Apr+author%3A{USER}"
    squares.append(f'  <a href="{prs}"><img src="assets/up-{file}.svg" width="272" alt="{p["name"]}: {p["merged"]} merged"></a>')
squares = "\n".join(squares)
readme, found = re.subn(r"(<!-- upstream -->\n).*?(<!-- /upstream -->)", lambda m: f'{m[1]}\n<p align="center">\n{squares}\n</p>\n\n{m[2]}', readme, flags=re.S)
assert found == 1, "README.md has lost its upstream marks"
readme = re.sub(r'alt="OS: [^"]*"', lambda m: f'alt="OS: {STATS["os"]["name"]}"', readme)
(HERE / "README.md").write_text(wrap(readme))

title_font = font(TITLE_FONT, TITLE_WEIGHT)
VALUES = {"TITLE": title_font, "WEIGHT": TITLE_WEIGHT, "HEAD": title_font if HEADINGS_TOO else INTER, "HEADWEIGHT": TITLE_WEIGHT if HEADINGS_TOO else 700, "SKIP": 0, **STYLES[STYLE],
          **fit(base64.b64decode(title_font.split(",")[1]))}
for old in OUT.rglob("up-*.svg"):
    old.unlink()
for name, template in TEMPLATES.items():
    for folder, colours in ((OUT, COLOURS), (OUT / "light", LIGHT)):
        done = fill(template, VALUES | theme(colours, colours is LIGHT))
        assert "@@" not in done, name
        (folder / f"{name}.svg").write_text(done)
preview(VALUES)
