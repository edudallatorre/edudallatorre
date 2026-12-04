#!/usr/bin/env python3
"""
Render the profile README's cards as animated SVGs into cards/.

Design: WF + AI, the visual language of dallatorre.dev. Bege is the paper; preto is
the ink, the frame and the shadow. Colours are flat, always inside a frame, and the
text on them is always black. Every shadow is hard and points straight down.
Montserrat opens (titles, numbers, labels), Questrial explains (body), Dela Gothic
One signs (the dallatorre.dev wordmark only).

Every card is a standalone SVG shown through <img>, so it can only use what GitHub
allows there: inline CSS animations, SMIL and fonts embedded as data URIs (no JS,
no external requests). Fonts are subset WOFFs in fonts/ (SIL OFL).

Live numbers come from data/contributions.json (fetch_contributions.py) and the
public GitHub API (years on GitHub, public repos, followers, stars).

Run by .github/workflows/update-profile-art.yml after fetch_contributions.py.
"""
import base64
import datetime
import json
import os
import re
from html import escape

from fontTools.ttLib import TTFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
DATA = os.path.join(ROOT, "data", "contributions.json")
OUT = os.path.join(ROOT, "cards")
FONTS = os.path.join(ROOT, "fonts")
PORTRAIT = os.path.join(ROOT, "eduardo-ascii.svg")
USER = "edudallatorre"

# ---- WF + AI tokens -----------------------------------------------------------
BEGE = "#FCFBF8"        # papel, cartão
BEGE_2 = "#EFEBE0"      # papel 2
PRETO = "#101011"       # tinta, moldura, sombra
VERDE = "#00C96B"
LARANJA = "#FF5E00"
PESSEGO = "#FFC2B6"
ROXO = "#968FFA"
LILAS = "#BAB7FC"
VERDE_MEDIO = "#92DEAB"
VERDE_CLARO = "#B6EAC6"
DARK_TINTA = "#FCFBF8"  # título sobre o papel escuro do GitHub
CORPO = ".78"           # corpo: tinta a 78%
APOIO = ".6"            # rótulo/apoio: tinta a 60%
EASE = "cubic-bezier(.22,1,.36,1)"
W = 880  # full card width, GitHub's README column at 100%

MONT = "Montserrat, system-ui, -apple-system, sans-serif"
QUES = "Questrial, system-ui, -apple-system, sans-serif"
DELA = "'Dela Gothic One', Montserrat, sans-serif"

FONT_FILES = {
    "m600": ("Montserrat", 600, "montserrat-600.woff"),
    "m700": ("Montserrat", 700, "montserrat-700.woff"),
    "m900": ("Montserrat", 900, "montserrat-900.woff"),
    "q": ("Questrial", 400, "questrial-400.woff"),
    "dela": ("Dela Gothic One", 400, "delagothic-400.woff"),
}

BASE_CSS = f"""
text{{font-variant-numeric:tabular-nums}}
@keyframes rise{{from{{opacity:0;transform:translateY(16px)}}to{{opacity:1;transform:none}}}}
@keyframes fade{{from{{opacity:0}}to{{opacity:1}}}}
@keyframes grow{{from{{transform:scaleY(0)}}to{{transform:scaleY(1)}}}}
@keyframes pop{{0%{{opacity:0;transform:scale(.3)}}70%{{opacity:1;transform:scale(1.12)}}100%{{opacity:1;transform:none}}}}
@keyframes tile{{0%{{opacity:0;transform:translateY(60px) scale(.7)}}100%{{opacity:1;transform:none}}}}
@keyframes sink{{0%,78%,100%{{transform:none}}84%,92%{{transform:translateY(4px)}}}}
@keyframes hide{{0%,78%,100%{{opacity:1}}84%,92%{{opacity:0}}}}
@keyframes nudge{{0%,100%{{transform:none}}50%{{transform:translate(3px,-3px)}}}}
@keyframes blink{{0%,49%{{opacity:1}}50%,100%{{opacity:0}}}}
.r{{opacity:0;animation:rise .8s {EASE} both;transform-box:fill-box}}
.f{{opacity:0;animation:fade .9s {EASE} both}}
.g{{transform-box:fill-box;transform-origin:bottom;transform:scaleY(0);animation:grow .8s {EASE} both}}
.p{{opacity:0;transform-box:fill-box;transform-origin:center;animation:pop .45s {EASE} both}}
.ti{{opacity:0;transform-box:fill-box;transform-origin:50% 60%;animation:tile .7s {EASE} both}}
.sk{{animation:sink 4s {EASE} infinite}}
.sh{{animation:hide 4s {EASE} infinite}}
.n{{transform-box:fill-box;animation:nudge 1.8s {EASE} infinite}}
.bl{{animation:blink 1s step-end infinite}}
@media (prefers-reduced-motion: reduce){{.r,.f,.g,.p,.ti,.sk,.sh,.n,.bl{{animation:none!important;opacity:1!important;transform:none!important}}}}
"""
STATIC_CSS = ".r,.f,.g,.p,.ti,.sk,.sh,.n,.bl{animation:none!important;opacity:1!important;transform:none!important}"


def font_face(keys):
    out = []
    for k in keys:
        fam, weight, fn = FONT_FILES[k]
        b64 = base64.b64encode(open(os.path.join(FONTS, fn), "rb").read()).decode()
        out.append(
            f"@font-face{{font-family:'{fam}';font-weight:{weight};"
            f"src:url(data:font/woff;base64,{b64}) format('woff')}}"
        )
    return "".join(out)


# ---- text measuring (to size pills around text) ------------------------------
_metrics = {}


def measure(text, key, size, tracking=0.0):
    if key not in _metrics:
        f = TTFont(os.path.join(FONTS, FONT_FILES[key][2]))
        _metrics[key] = (f.getBestCmap(), f["hmtx"].metrics, f["head"].unitsPerEm)
    cmap, hmtx, upm = _metrics[key]
    units = sum(hmtx.get(cmap.get(ord(c), ".notdef"), (upm // 2, 0))[0] for c in text)
    return units / upm * size + tracking * size * max(len(text) - 1, 0)


GAP = 12          # gap between cards, baked into the SVGs (GitHub's own spacing is uneven)
SHADOW = 12       # cartão: sombra dura de 12px
COL = W / 3       # each card in a row of three is exactly a third of the column


def svg(w, h, body, fonts, label, extra_css=""):
    css = font_face(fonts) + BASE_CSS + extra_css
    if os.environ.get("STATIC"):  # preview: show every animation at its end state
        css += STATIC_CSS
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:.3f}" height="{h}" viewBox="0 0 {w:.3f} {h}" '
        f'role="img" aria-label="{escape(label)}"><title>{escape(label)}</title>'
        f"<style>{css}</style>{body}</svg>"
    )


def write(name, content):
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, name), "w") as f:
        f.write(content)
    print(f"wrote cards/{name} ({len(content) // 1024} KB)")


def d(s):  # animation delay attribute
    return f'style="animation-delay:{s:.2f}s"'


def wrap(text, n):
    lines, line = [], ""
    for word in text.split():
        if line and len(line) + 1 + len(word) > n:
            lines.append(line)
            line = word
        else:
            line = f"{line} {word}".strip()
    return lines + [line] if line else lines


def text_lines(x, y, lines, lh, attrs):
    return "".join(
        f'<text x="{x}" y="{y + i * lh}" {attrs}>{escape(l)}</text>' for i, l in enumerate(lines)
    )


def framed(x, y, w, h, r, fill, stroke=4, shadow=SHADOW):
    """A card as the system draws it: hard shadow straight down, then the flat fill in a frame.
    The stroke sits inside (x, y, w, h), so the outer edge is exactly the box."""
    s = stroke / 2
    out = ""
    if shadow:
        out += f'<rect x="{x}" y="{y + shadow}" width="{w}" height="{h}" rx="{r}" fill="{PRETO}"/>'
    out += (f'<rect x="{x + s}" y="{y + s}" width="{w - stroke}" height="{h - stroke}" rx="{r - s}" '
            f'fill="{fill}" stroke="{PRETO}" stroke-width="{stroke}"/>')
    return out


def pill(x, y, text, fill, key="m600", size=15, pad=14, h=30, stroke=2, shadow=0, color=PRETO):
    """.tag — the text label: 2px pill, Montserrat 600, flat colour or bege."""
    w = measure(text, key, size) + pad * 2
    return w, (framed(x, y, w, h, h / 2, fill, stroke, shadow)
               + f'<text x="{x + w / 2:.1f}" y="{y + h / 2 + size * 0.36:.1f}" text-anchor="middle" '
               f'font-family="{MONT}" font-weight="600" font-size="{size}" fill="{color}">{escape(text)}</text>')


def icon_button(cx, cy, glyph, cls="", delay=0):
    """Botão de ícone: 42px bege circle, 2px frame, 4px hard shadow, that 'sinks' now and then."""
    return (
        f'<g>'
        f'<circle class="sh" style="animation-delay:{delay:.2f}s" cx="{cx}" cy="{cy + 4}" r="21" fill="{PRETO}"/>'
        f'<g class="sk" style="animation-delay:{delay:.2f}s">'
        f'<circle cx="{cx}" cy="{cy}" r="20" fill="{BEGE}" stroke="{PRETO}" stroke-width="2"/>'
        f'<text class="{cls}" x="{cx}" y="{cy + 6}" text-anchor="middle" font-family="{MONT}" '
        f'font-weight="700" font-size="17" fill="{PRETO}">{glyph}</text></g></g>'
    )


# ---- 1 · hero -------------------------------------------------------------------
def hero():
    card_h = 480
    h = card_h + SHADOW + GAP
    src = open(PORTRAIT).read()
    fs = re.search(r'<text xml:space="preserve"[^>]*font-size="([\d.]+)"', src).group(1)
    rows = re.findall(r'<text xml:space="preserve"[^>]*\by="([\d.]+)"[^>]*>(.*?)</text>', src, re.S)
    portrait = []
    for i, (y, txt) in enumerate(rows):
        # rows "print" top to bottom like a slow terminal
        portrait.append(
            f'<text class="f" style="animation-delay:{0.3 + i * 0.018:.3f}s;animation-duration:.35s" '
            f'xml:space="preserve" x="20" y="{y}" fill="{PRETO}" font-size="{fs}" font-weight="700" '
            f'textLength="800" lengthAdjust="spacing">{txt}</text>'
        )
    # photo frame on the right: 4px, loose on the paper -> radius 24
    px, py, ps = 504, 44, 340
    s = (ps - 24) / 800
    eye_w, eye = pill(48, 48, "Full-stack developer · Southampton, UK", VERDE_CLARO, size=15, shadow=3)
    # title: Montserrat 900, the second line inside the pill with an 8px hard shadow
    t_size = 72
    l2 = "Dalla Torre"
    l2_w = measure(l2, "m900", t_size, -0.025) + 44
    lead = wrap("Full-stack developer from Brazil, building for the web from the UK. "
                "I love to share what I know and learn from the community.", 44)
    body = f"""
{framed(8, 0, W - 16, card_h, 40, BEGE)}
<g class="f" {d(0)}>{eye}</g>
<text class="r" {d(0.15)} x="46" y="168" font-family="{MONT}" font-weight="900" font-size="{t_size}" letter-spacing="-1.8" fill="{PRETO}">Eduardo</text>
<g class="r" {d(0.3)}>
  {framed(36, 190, l2_w, 92, 46, VERDE, stroke=3, shadow=8)}
  <text x="{36 + 22}" y="{190 + 70}" font-family="{MONT}" font-weight="900" font-size="{t_size}" letter-spacing="-1.8" fill="{PRETO}">{l2}</text>
</g>
<g class="r" {d(0.55)}>
  {text_lines(48, 334, lead, 28, f'font-family="{QUES}" font-size="19" fill="{PRETO}" fill-opacity="{CORPO}"')}
</g>
<g class="f" {d(0.8)}>
  <text x="48" y="438" font-family="{DELA}" font-size="23" letter-spacing="-.23" fill="{PRETO}">dallatorre.dev</text>
  {icon_button(48 + measure("dallatorre.dev", "dela", 23) + 32, 430, "&#8599;", "n", 1.6)}
</g>
<g class="f" {d(0.2)}>{framed(px, py, ps, ps + 46, 24, BEGE, stroke=4, shadow=0)}
  <text x="{px + 18}" y="{py + 30}" font-family="{MONT}" font-weight="600" font-size="13" fill="{PRETO}" fill-opacity="{APOIO}">du@github: ~$ ./portrait.sh</text>
  <rect x="{px}" y="{py + 44}" width="{ps}" height="2" fill="{PRETO}"/>
</g>
<g transform="translate({px + 12} {py + 52}) scale({s:.4f}) translate(-20 -37)" font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace">
  {''.join(portrait)}
</g>
"""
    write("hero.svg", svg(W, h, body, ["m600", "m700", "m900", "q", "dela"],
                          "Eduardo Dalla Torre. Full-stack developer from Brazil, building for the web from Southampton, UK."))


# ---- 2 · colour tiles -------------------------------------------------------------
TILE_W, TILE_H = (W - 16 - 2 * GAP) / 3, 214   # 280: row spans x 8..872 like the full cards


def count_up(num, word, x, y, begin, dur=1.1, frames=18):
    """Number counts up from 0 with SMIL <set> frames (works inside <img>), easing out."""
    m = re.match(r"([\d.]+)(.*)", num)
    val, suf = float(m.group(1)), m.group(2)
    dec = len(m.group(1).split(".")[1]) if "." in m.group(1) else 0
    attrs = f'font-family="{MONT}" font-weight="900" font-size="52" letter-spacing="-1.3" fill="{PRETO}"'
    tail = (f'<tspan dx="8" font-weight="600" font-size="22" letter-spacing="0">{escape(word)}</tspan>')
    if os.environ.get("STATIC"):
        return f'<text x="{x}" y="{y}" {attrs}>{escape(num)}{tail}</text>'
    out = []
    for i in range(frames + 1):
        e = 1 - (1 - i / frames) ** 3
        txt = num if i == frames else f"{val * e:.{dec}f}{suf}"
        on = begin + dur * i / frames
        off = "" if i == frames else f'<set attributeName="opacity" to="0" begin="{begin + dur * (i + 1) / frames:.3f}s"/>'
        out.append(f'<text x="{x}" y="{y}" {attrs} opacity="0">{escape(txt)}{tail}'
                   f'<set attributeName="opacity" to="1" begin="{on:.3f}s"/>{off}</text>')
    return "".join(out)


def tile(name, label, color, num, word, blurb, delay, pos, tilt):
    lines = wrap(blurb, 33)
    blurb_svg = "".join(
        f'<text x="24" y="{150 + i * 21}" font-family="{QUES}" font-size="15" fill="{PRETO}" '
        f'fill-opacity=".86">{escape(l)}</text>'
        for i, l in enumerate(lines)
    )
    _, tag = pill(22, 22, label, BEGE, size=14, h=28, pad=12)
    cx, cy = TILE_W / 2, TILE_H / 2
    body = f"""
<g transform="translate({8 + pos * (TILE_W + GAP - COL):.3f} 6)"><g class="ti" {d(delay)}>
 <g transform="rotate({tilt} {cx:.1f} {cy})">
  {framed(0, 0, TILE_W, TILE_H, 32, color)}
  {tag}
  {icon_button(TILE_W - 44, 36, "&#8594;", "", delay + 1.2)}
  {count_up(num, word, 22, 118, delay + 0.4)}
  <g class="r" {d(delay + 0.6)}>{blurb_svg}</g>
 </g>
</g></g>
"""
    write(f"{name}.svg", svg(COL, TILE_H + SHADOW + 6 + GAP, body, ["m600", "m700", "m900", "q"],
                             f"{label}: {num} {word}. {blurb}"))


# ---- 3 · activity (monthly bars) ------------------------------------------------------
def activity(data):
    card_h = 340
    monthly = data["monthly"][-12:]
    best = max(monthly, key=lambda m: m["total"])
    top = max(best["total"], 1)
    x0, x1, base, maxh, gap = 44, 590, 286, 136, 10
    bw = (x1 - x0 - gap * (len(monthly) - 1)) / len(monthly)
    bars = []
    for i, m in enumerate(monthly):
        partial = i == len(monthly) - 1
        is_best = m is best and m["total"] > 0
        bh = max(6, round(m["total"] / top * maxh))
        x = x0 + i * (bw + gap)
        fill = VERDE if is_best else (BEGE_2 if partial or m["total"] == 0 else PRETO)
        label = datetime.date.fromisoformat(m["month"] + "-01").strftime("%b")
        delay = 2.2 + i * 0.07
        bars.append(
            f'<rect class="g" style="animation-delay:{delay:.2f}s" x="{x + 1:.1f}" y="{base - bh + 1}" '
            f'width="{bw - 2:.1f}" height="{bh - 2}" rx="6" fill="{fill}" stroke="{PRETO}" stroke-width="2">'
            f'<title>{label}: {m["total"]:,}</title></rect>'
            f'<text class="f" style="animation-delay:{delay:.2f}s" x="{x + bw / 2:.1f}" y="{base + 24}" '
            f'text-anchor="middle" font-family="{MONT}" font-weight="600" font-size="12" fill="{PRETO}" '
            f'fill-opacity="{APOIO}">{label}</text>'
        )
        if is_best:
            tw, tag = pill(0, 0, f'{m["total"]:,}', VERDE_CLARO, size=12, h=24, pad=9)
            bars.append(f'<g transform="translate({x + bw / 2 - tw / 2:.1f} {base - bh - 34})"><g class="p" style="animation-delay:3.2s">{tag}</g></g>')
    cs = data["current_streak"]["length"]
    ls = data["longest_streak"]["length"]
    streak_note = "current streak, and the longest" if cs >= ls else f"current streak, longest {ls}"
    total_days = len(data["days"])
    stats = [
        (f'{cs}', "days", streak_note),
        (f'{data["active_days"]}', f"/ {total_days}", "days with a commit"),
        (f'{data["best_day"]["count"]}', "", "on the busiest day"),
    ]
    side = []
    for i, (big, unit, small) in enumerate(stats):
        y = 104 + i * 86
        side.append(
            f'<g class="r" {d(2.6 + i * 0.15)}>'
            f'<text x="636" y="{y}" font-family="{MONT}" font-weight="900" font-size="38" letter-spacing="-.8" fill="{PRETO}">{big}'
            f'<tspan dx="6" font-weight="600" font-size="18" letter-spacing="0" fill-opacity="{APOIO}">{escape(unit)}</tspan></text>'
            f'<text x="636" y="{y + 25}" font-family="{QUES}" font-size="15" fill="{PRETO}" fill-opacity="{CORPO}">{small}</text></g>'
        )
        if i < 2:
            side.append(f'<rect class="f" {d(2.6)} x="636" y="{y + 44}" width="200" height="2" fill="{PRETO}"/>')
    body = f"""
{framed(8, 0, W - 16, card_h, 40, BEGE)}
<text class="f" {d(1.9)} x="44" y="62" font-family="{MONT}" font-weight="600" font-size="17" fill="{PRETO}" fill-opacity="{APOIO}">The last 12 months on GitHub</text>
<text class="r" {d(2.0)} x="42" y="112" font-family="{MONT}" font-weight="900" font-size="44" letter-spacing="-1.1" fill="{PRETO}">{data["total_contributions"]:,} <tspan font-weight="700" letter-spacing="-.4">contributions</tspan></text>
<rect class="f" {d(1.9)} x="604" y="44" width="2" height="{card_h - 88}" fill="{PRETO}"/>
{''.join(bars)}
{''.join(side)}
"""
    write("activity.svg", svg(W, card_h + SHADOW + GAP, body, ["m600", "m700", "m900", "q"],
                              f'{data["total_contributions"]:,} contributions in the last year, {cs}-day streak'))


# ---- 4 · repo cards ------------------------------------------------------------------
REPO_W, REPO_H = TILE_W, 196
# (repo, description, fallback language, tag colour) — the API fills in language and stars
REPOS = [
    ("token-saver", "Hackathon build: a dashboard that tracks AI token spend and where to save it.", "HTML", VERDE),
    ("carbon_intensity", "Consumes the UK carbon intensity API with the Symfony framework.", "Twig", LILAS),
    ("todolist", "A task list built with Java and Spring Boot.", "Java", PESSEGO),
]


def repo_card(i, name, desc, lang, color, stars):
    delay = 4.6 + i * 0.12
    meta = f"★ {stars}  ·  public repo" if stars else "public repo"
    _, tag = pill(22, 24, lang, color, size=13, h=26, pad=11)
    body = f"""
<g transform="translate({8 + i * (REPO_W + GAP - COL):.3f} 0)"><g class="r" {d(delay)}>
  {framed(0, 0, REPO_W, REPO_H, 32, BEGE)}
  {tag}
  <text x="24" y="86" font-family="{MONT}" font-weight="700" font-size="19" fill="{PRETO}">{escape(name)}</text>
  {text_lines(24, 114, wrap(desc, 35)[:2], 21, f'font-family="{QUES}" font-size="15" fill="{PRETO}" fill-opacity="{CORPO}"')}
  <text x="24" y="{REPO_H - 24}" font-family="{MONT}" font-weight="600" font-size="13" fill="{PRETO}" fill-opacity="{APOIO}">{escape(meta)}</text>
  {icon_button(REPO_W - 44, 38, "&#8599;", "", delay + 2)}
</g></g>
"""
    write(f"repo-{name}.svg", svg(COL, REPO_H + SHADOW + GAP, body, ["m600", "m700", "q"], f"{name}: {desc}"))


def section_title(text, theme):
    """Título de seção: Montserrat 700, no pill, no full stop."""
    fg = DARK_TINTA if theme == "dark" else PRETO
    body = (f'<text class="r" {d(4.4)} x="6" y="46" font-family="{MONT}" font-weight="700" '
            f'font-size="34" letter-spacing="-.34" fill="{fg}">{escape(text)}</text>')
    write(f"title-coding-{theme}.svg", svg(W, 66, body, ["m700"], text))


# ---- 5 · green contribution graph -----------------------------------------------------
GREEN = [BEGE_2, VERDE_CLARO, VERDE_MEDIO, VERDE, PRETO]


def thresholds(days):
    """Levels follow your own quartiles, so a quiet year still reads."""
    c = sorted(x["count"] for x in days if x["count"])
    if not c:
        return [1, 1, 1]
    q = lambda p: c[min(len(c) - 1, int(len(c) * p))]
    return [q(.25), q(.5), q(.75)]


def heatmap(data):
    days = data["days"]
    t1, t2, t3 = thresholds(days)
    level = lambda c: 0 if c == 0 else 1 if c <= t1 else 2 if c <= t2 else 3 if c <= t3 else 4
    first = datetime.date.fromisoformat(days[0]["date"])
    lead = (first.weekday() + 1) % 7  # sunday = 0
    cell, step, gx, gy = 12, 15, 46, 104
    cells, months, seen = [], [], set()
    for i, day in enumerate(days):
        col, row = divmod(i + lead, 7)
        date = datetime.date.fromisoformat(day["date"])
        if date.day <= 7 and (date.year, date.month) not in seen and row == 0:
            seen.add((date.year, date.month))
            months.append((col, date.strftime("%b")))
        c = day["count"]
        lv = level(c)
        stroke = f' stroke="{PRETO}" stroke-width="1.5"' if lv else ""
        cells.append(
            f'<rect class="p" style="animation-delay:{1.0 + col * 0.03 + row * 0.02:.2f}s" x="{gx + col * step}" '
            f'y="{gy + row * step}" width="{cell}" height="{cell}" rx="3" fill="{GREEN[lv]}"{stroke}>'
            f'<title>{day["date"]}: {c} contribution{"s" if c != 1 else ""}</title></rect>'
        )
    ncols = (len(days) + lead + 6) // 7
    right = gx + ncols * step - 3
    ly = gy + 7 * step + 18
    labels = "".join(
        f'<text x="{gx + col * step}" y="{ly}" font-family="{MONT}" font-weight="600" font-size="12" '
        f'fill="{PRETO}" fill-opacity="{APOIO}">{m}</text>'
        for col, m in months if col < ncols - 15
    )
    legend_x = right - 34 - len(GREEN) * 15
    legend = "".join(
        f'<rect x="{legend_x + i * 15}" y="{ly - 10}" width="12" height="12" rx="3" fill="{c}"'
        f'{f" stroke={chr(34)}{PRETO}{chr(34)} stroke-width={chr(34)}1.5{chr(34)}" if i else ""}/>'
        for i, c in enumerate(GREEN)
    )
    card_h = ly + 40
    tw, tag = pill(0, 0, "Refreshed daily", VERDE_CLARO, size=14, h=28, pad=13, shadow=3)
    body = f"""
{framed(8, 0, W - 16, card_h, 40, BEGE)}
<text class="r" {d(0.8)} x="44" y="70" font-family="{MONT}" font-weight="700" font-size="32" letter-spacing="-.32" fill="{PRETO}">Every day on GitHub</text>
<g transform="translate({right - tw:.1f} 46)"><g class="f" {d(0.8)}>{tag}</g></g>
{''.join(cells)}
<g class="f" {d(2.4)}>{labels}
<text x="{legend_x - 8}" y="{ly}" text-anchor="end" font-family="{MONT}" font-weight="600" font-size="12" fill="{PRETO}" fill-opacity="{APOIO}">less</text>
{legend}
<text x="{legend_x + len(GREEN) * 15 + 3}" y="{ly}" font-family="{MONT}" font-weight="600" font-size="12" fill="{PRETO}" fill-opacity="{APOIO}">more</text></g>
"""
    write("heatmap.svg", svg(W, card_h + SHADOW + GAP, body, ["m600", "m700"],
                             f'Contribution graph: {data["total_contributions"]:,} contributions in the last year'))


# ---- live GitHub numbers ------------------------------------------------------------
def github():
    """Profile + repo numbers from the public API; offline, fall back to the last known values."""
    info = {"years": "7", "repos": "25", "followers": "73", "repos_live": {}}
    try:
        import requests

        hdr = {"User-Agent": "profile-readme-bot/1.0"}
        if os.environ.get("GITHUB_TOKEN"):
            hdr["Authorization"] = f"Bearer {os.environ['GITHUB_TOKEN']}"
        r = requests.get(f"https://api.github.com/users/{USER}", headers=hdr, timeout=10)
        if r.ok:
            u = r.json()
            since = datetime.date.fromisoformat(u["created_at"][:10])
            info["years"] = str((datetime.date.today() - since).days // 365)
            info["repos"] = str(u["public_repos"])
            info["followers"] = str(u["followers"])
        for name, *_ in REPOS:
            r = requests.get(f"https://api.github.com/repos/{USER}/{name}", headers=hdr, timeout=10)
            if r.ok:
                info["repos_live"][name] = r.json()
    except Exception as e:  # offline: keep going with fallbacks
        print(f"github api unavailable: {e}")
    return info


if __name__ == "__main__":
    data = json.load(open(DATA))
    gh = github()
    hero()
    tile("code", "Code", VERDE, gh["years"], "years",
         "Full-stack on GitHub: Laravel, Symfony, Spring Boot, React and Node.", 3.1, 0, -1.5)
    tile("build", "Build", LILAS, gh["repos"], "repos",
         "Public projects, from my first C++ in college to hackathon builds.", 3.35, 1, 1.2)
    tile("share", "Share", PESSEGO, gh["followers"], "followers",
         "Sharing what I know, and learning from the community.", 3.6, 2, -1)
    activity(data)
    for i, (name, desc, lang, color) in enumerate(REPOS):
        live = gh["repos_live"].get(name, {})
        repo_card(i, name, desc, live.get("language") or lang, color,
                  live.get("stargazers_count", 0))
    section_title("What I'm coding", "dark")
    section_title("What I'm coding", "light")
    heatmap(data)
