"""
make_pptx.py -- Generate the Hagia Sophia 3D project presentation.

Requires: python-pptx  (pip install python-pptx)
Run:      python make_pptx.py
Output:   hagia_sophia_3d.pptx
"""

import io
import json
import os
import sys
import time
import urllib.request
import urllib.error
import urllib.parse

# Force UTF-8 output so emoji/unicode in print() works on Windows
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

# ── Colour palette ──────────────────────────────────────────────────────────
BG_DARK   = RGBColor(0x14, 0x14, 0x28)   # deep indigo-black
BG_MID    = RGBColor(0x1E, 0x1E, 0x3C)   # slightly lighter
GOLD      = RGBColor(0xC9, 0xA8, 0x4C)   # Byzantine gold
GOLD_LITE = RGBColor(0xE8, 0xCE, 0x7A)   # highlight gold
WHITE     = RGBColor(0xF4, 0xF1, 0xEC)   # warm white
GREY      = RGBColor(0xA8, 0xA4, 0x9C)   # muted
ACCENT    = RGBColor(0x5A, 0x7A, 0xA8)   # cool blue accent

# Slide size: 16:9 widescreen
W = Inches(13.33)
H = Inches(7.5)

# ── Image downloads ──────────────────────────────────────────────────────────
# Wikimedia Commons filenames — resolved at runtime via API
WIKI_FILES = {
    "exterior":      "Hagia_Sophia_Istanbul_2023.jpg",
    "interior_dome": "Hagia_Sophia_nave_from_gallery.jpg",
    "dome_closeup":  "Hagia_Sophia_interior_dome.jpg",
    "night":         "Hagia_Sophia_Mars_2013.jpg",
    "interior2":     "Hagia_Sophia_interior_main_nave.jpg",
    "minarets":      "Hagia_Sophia_from_the_Bosphorus_2013.jpg",
    "chandelier":    "Hagia_Sophia_chandelier.jpg",
    "mosaic":        "Hagia_Sophia_Deesis_mosaic2.jpg",
}

# Verified working Wikimedia Commons thumb URLs (found via API)
IMAGES = {
    "exterior": [
        "https://upload.wikimedia.org/wikipedia/commons/thumb/c/cb/"
        "Hagia_Sophia_Istanbul_July_2022-2.jpg/800px-Hagia_Sophia_Istanbul_July_2022-2.jpg",
    ],
    "interior_dome": [
        "https://upload.wikimedia.org/wikipedia/commons/thumb/e/e2/"
        "Hagia_Sophia_Interior_Dome.jpg/640px-Hagia_Sophia_Interior_Dome.jpg",
    ],
    "dome_closeup": [
        "https://upload.wikimedia.org/wikipedia/commons/thumb/2/29/"
        "Hagia_Sophia_2.jpg/640px-Hagia_Sophia_2.jpg",
    ],
    "night": [
        "https://upload.wikimedia.org/wikipedia/commons/thumb/8/8b/"
        "Hagia_Sophia_light.JPG/640px-Hagia_Sophia_light.JPG",
    ],
    "interior2": [
        "https://upload.wikimedia.org/wikipedia/commons/thumb/4/4b/"
        "Hagia_Sophia_central_nave.jpg/640px-Hagia_Sophia_central_nave.jpg",
    ],
    "minarets": [
        # use the main exterior (also shows minarets clearly)
        "https://upload.wikimedia.org/wikipedia/commons/thumb/c/cb/"
        "Hagia_Sophia_Istanbul_July_2022-2.jpg/640px-Hagia_Sophia_Istanbul_July_2022-2.jpg",
    ],
    "chandelier": [
        "https://upload.wikimedia.org/wikipedia/commons/thumb/4/43/"
        "Interior_of_Hagia_Sophia_with_the_chandeliers.jpg/"
        "640px-Interior_of_Hagia_Sophia_with_the_chandeliers.jpg",
    ],
    "mosaic": [
        "https://upload.wikimedia.org/wikipedia/commons/thumb/7/7e/"
        "Deesis_mosaic_Hagia_Sophia.jpg/640px-Deesis_mosaic_Hagia_Sophia.jpg",
    ],
}

_img_cache = {}

_HEADERS = {
    "User-Agent": (
        "HagiaSophia3DPresentation/1.0 "
        "(https://github.com/example/hagia-sophia-3d; educational) "
        "Python-urllib/3.10"
    ),
    "Accept": "image/webp,image/apng,image/*,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}

def _wikimedia_thumb_url(filename, width=640):
    """Query Wikimedia Commons API for a thumbnail URL."""
    api = (
        "https://en.wikipedia.org/w/api.php?action=query"
        "&titles=File:" + urllib.parse.quote(filename)
        + "&prop=imageinfo&iiprop=url&iiurlwidth=" + str(width)
        + "&format=json"
    )
    try:
        req = urllib.request.Request(api, headers=_HEADERS)
        with urllib.request.urlopen(req, timeout=12) as r:
            data = json.loads(r.read())
        pages = data.get("query", {}).get("pages", {})
        for page in pages.values():
            info = page.get("imageinfo", [{}])[0]
            return info.get("thumburl") or info.get("url")
    except Exception:
        pass
    return None

def _fetch(name):
    """Try each URL in order; return BytesIO on first success, else None."""
    if name in _img_cache:
        return io.BytesIO(_img_cache[name])

    urls = list(IMAGES.get(name, []))

    # Try Wikimedia API as additional fallback
    wiki_fn = WIKI_FILES.get(name)
    if wiki_fn:
        resolved = _wikimedia_thumb_url(wiki_fn, width=640)
        if resolved:
            urls.append(resolved)

    for url in urls:
        try:
            req = urllib.request.Request(url, headers=_HEADERS)
            with urllib.request.urlopen(req, timeout=18) as r:
                data = r.read()
            if len(data) < 5000:        # suspiciously small — skip
                raise ValueError("response too small: " + str(len(data)) + " bytes")
            _img_cache[name] = data
            print("  [OK] " + name + "  (" + str(len(data) // 1024) + " KB)")
            time.sleep(1.0)   # polite delay
            return io.BytesIO(data)
        except Exception as e:
            print("  [..] " + url.split("/")[-1][:50] + " -> " + str(e)[:70])
    print("  [--] " + name + ": all URLs failed, using placeholder")
    return None


# ── Low-level helpers ─────────────────────────────────────────────────────────

def _bg(slide, color=BG_DARK):
    """Fill slide background with a solid colour."""
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = color


def _rect(slide, l, t, w, h, fill=None, line_color=None, line_width=Pt(0)):
    """Add a coloured rectangle."""
    shape = slide.shapes.add_shape(1, l, t, w, h)   # MSO_SHAPE.RECTANGLE
    shape.line.width = line_width
    if fill is None:
        shape.fill.background()
    else:
        shape.fill.solid()
        shape.fill.fore_color.rgb = fill
    if line_color:
        shape.line.color.rgb = line_color
        shape.line.width = line_width if line_width else Pt(1)
    else:
        shape.line.fill.background()
    return shape


def _txt(slide, text, l, t, w, h,
         size=Pt(24), bold=False, color=WHITE,
         align=PP_ALIGN.LEFT, italic=False, wrap=True):
    """Add a text box."""
    tb = slide.shapes.add_textbox(l, t, w, h)
    tf = tb.text_frame
    tf.word_wrap = wrap
    p = tf.paragraphs[0]
    p.alignment = align
    run = p.add_run()
    run.text = text
    run.font.size = size
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = color
    run.font.name = "Segoe UI"
    return tb


def _bullet_box(slide, items, l, t, w, h,
                size=Pt(18), color=WHITE, bullet="▸ "):
    """Add a bulleted text box."""
    tb = slide.shapes.add_textbox(l, t, w, h)
    tf = tb.text_frame
    tf.word_wrap = True
    first = True
    for item in items:
        if first:
            p = tf.paragraphs[0]
            first = False
        else:
            p = tf.add_paragraph()
        p.space_before = Pt(4)
        run = p.add_run()
        run.text = bullet + item
        run.font.size = size
        run.font.color.rgb = color
        run.font.name = "Segoe UI"
    return tb


def _image(slide, name_or_stream, l, t, w, h):
    """Add an image (by name or BytesIO) at given position, centred."""
    stream = _fetch(name_or_stream) if isinstance(name_or_stream, str) else name_or_stream
    if stream is None:
        # fallback placeholder box
        _rect(slide, l, t, w, h, fill=RGBColor(0x30, 0x30, 0x50),
              line_color=GOLD, line_width=Pt(1))
        _txt(slide, "[ image ]", l, t + h // 3, w, h // 3,
             size=Pt(16), color=GREY, align=PP_ALIGN.CENTER)
        return
    try:
        slide.shapes.add_picture(stream, l, t, w, h)
    except Exception as e:
        print(f"  ✗ could not add image: {e}")


def _screenshot_placeholder(slide, l, t, w, h, label="Screenshot"):
    """Dashed-border placeholder box for a screenshot."""
    # box
    shape = slide.shapes.add_shape(1, l, t, w, h)
    shape.fill.solid()
    shape.fill.fore_color.rgb = RGBColor(0x1A, 0x1A, 0x30)
    shape.line.color.rgb = GOLD
    shape.line.width = Pt(1.5)
    shape.line.dash_style = 4      # DASH
    # camera icon text
    _txt(slide, "[ Screenshot: " + label + " ]", l, t + h // 2 - Inches(0.2),
         w, Inches(0.4), size=Pt(14), color=GOLD, align=PP_ALIGN.CENTER)


def _gold_bar(slide, t=Inches(0.08), thickness=Inches(0.06)):
    """Thin gold horizontal accent bar near the top."""
    _rect(slide, Inches(0), t, W, thickness, fill=GOLD)


def _section_header(slide, title, subtitle=None):
    """Large centred title + optional subtitle for section-intro slides."""
    _bg(slide, BG_DARK)
    # vertical gold strip on left
    _rect(slide, Inches(0), Inches(0), Inches(0.18), H, fill=GOLD)
    _txt(slide, title,
         Inches(0.4), Inches(2.6), Inches(12.5), Inches(1.4),
         size=Pt(54), bold=True, color=GOLD_LITE, align=PP_ALIGN.CENTER)
    if subtitle:
        _txt(slide, subtitle,
             Inches(0.4), Inches(4.1), Inches(12.5), Inches(0.8),
             size=Pt(22), color=GREY, align=PP_ALIGN.CENTER)


# ── Slide builders ────────────────────────────────────────────────────────────

def slide_title(prs):
    layout = prs.slide_layouts[6]          # blank
    sl = prs.slides.add_slide(layout)
    _bg(sl, BG_DARK)

    # Background image (faded)
    stream = _fetch("exterior")
    if stream:
        pic = sl.shapes.add_picture(stream, Inches(0), Inches(0), W, H)
        # push to back
        sl.shapes._spTree.remove(pic._element)
        sl.shapes._spTree.insert(2, pic._element)
        # dark overlay
        _rect(sl, Inches(0), Inches(0), W, H, fill=RGBColor(0x0A, 0x0A, 0x1E))
        # set alpha effect via transparency isn't directly possible in pptx
        # instead we add a semi-transparent rect (simulate with 75% dark)

    # Gold band
    _rect(sl, Inches(0), Inches(0), W, Inches(0.1), fill=GOLD)
    _rect(sl, Inches(0), H - Inches(0.1), W, Inches(0.1), fill=GOLD)

    # Title
    _txt(sl, "HAGIA SOPHIA",
         Inches(0.8), Inches(1.8), Inches(11.7), Inches(1.6),
         size=Pt(72), bold=True, color=GOLD_LITE, align=PP_ALIGN.CENTER)
    _txt(sl, "3D  WALKTHROUGH",
         Inches(0.8), Inches(3.2), Inches(11.7), Inches(0.9),
         size=Pt(42), bold=False, color=WHITE, align=PP_ALIGN.CENTER)

    # Subtitle
    _txt(sl, "Real-Time Interactive Visualization  ·  Python / PyOpenGL / GLSL",
         Inches(0.8), Inches(4.2), Inches(11.7), Inches(0.6),
         size=Pt(20), color=GREY, align=PP_ALIGN.CENTER)
    _txt(sl, "CSE 4208 · Computer Graphics Laboratory  ·  KUET  ·  April 14, 2026",
         Inches(0.8), Inches(5.0), Inches(11.7), Inches(0.5),
         size=Pt(16), color=GREY, align=PP_ALIGN.CENTER)

    # Decorative line
    _rect(sl, Inches(4.5), Inches(4.0), Inches(4.3), Inches(0.04), fill=GOLD)


def slide_real_building(prs):
    layout = prs.slide_layouts[6]
    sl = prs.slides.add_slide(layout)
    _bg(sl, BG_DARK)
    _gold_bar(sl)

    _txt(sl, "Istanbul, 537 CE", Inches(0.4), Inches(0.2), Inches(12.5), Inches(0.6),
         size=Pt(14), color=GOLD, bold=True)
    _txt(sl, "The Real Hagia Sophia",
         Inches(0.4), Inches(0.7), Inches(9), Inches(0.8),
         size=Pt(36), bold=True, color=WHITE)

    # Large exterior image left
    _image(sl, "exterior", Inches(0.3), Inches(1.6), Inches(6.2), Inches(5.2))

    # Right: interior image + facts
    _image(sl, "interior_dome", Inches(6.8), Inches(1.6), Inches(5.9), Inches(2.8))

    facts = [
        "Built 532–537 CE under Emperor Justinian I",
        "Dome: 31 m diameter · 55 m apex height",
        "World's largest cathedral for nearly 1,000 years",
        "40 drum windows flood the nave with light",
        "Later converted to an Ottoman mosque (1453)",
        "UNESCO World Heritage Site",
    ]
    _bullet_box(sl, facts, Inches(6.8), Inches(4.55), Inches(5.9), Inches(2.3),
                size=Pt(15), color=WHITE)


def slide_overview(prs):
    layout = prs.slide_layouts[6]
    sl = prs.slides.add_slide(layout)
    _bg(sl, BG_DARK)
    _gold_bar(sl)

    _txt(sl, "Project Overview",
         Inches(0.4), Inches(0.2), Inches(12.5), Inches(0.9),
         size=Pt(40), bold=True, color=GOLD_LITE)

    # Three columns
    cols = [
        ("🏛  What",  [
            "Full interactive 3D model",
            "Exterior + interior navigation",
            "Historically faithful geometry",
            "Procedural textures — no files",
            "Real-time shadow & lighting",
        ]),
        ("🎮  How",   [
            "First-person walkthrough",
            "Fly / Walk / Orbit modes",
            "Wall collision detection",
            "Day / Night cycle",
            "Guided tour mode",
        ]),
        ("🛠  Built With", [
            "Python 3.10",
            "PyOpenGL (OpenGL 2.1)",
            "GLSL 1.20 shaders",
            "Pygame 2 windowing",
            "Pillow + NumPy textures",
        ]),
    ]
    for k, (heading, items) in enumerate(cols):
        lx = Inches(0.3 + k * 4.35)
        _rect(sl, lx, Inches(1.25), Inches(4.1), Inches(5.8),
              fill=BG_MID, line_color=GOLD, line_width=Pt(1))
        _txt(sl, heading, lx + Inches(0.15), Inches(1.35),
             Inches(3.8), Inches(0.6),
             size=Pt(20), bold=True, color=GOLD)
        _bullet_box(sl, items,
                    lx + Inches(0.15), Inches(2.05),
                    Inches(3.8), Inches(4.8),
                    size=Pt(17), color=WHITE)


def slide_tech_stack(prs):
    layout = prs.slide_layouts[6]
    sl = prs.slides.add_slide(layout)
    _bg(sl, BG_DARK)
    _gold_bar(sl)

    _txt(sl, "Technology Stack",
         Inches(0.4), Inches(0.2), Inches(9), Inches(0.8),
         size=Pt(38), bold=True, color=GOLD_LITE)

    # Tech tiles
    techs = [
        ("Python 3.10",   "Application logic,\ngeometry generation,\nanimate everything"),
        ("PyOpenGL",      "OpenGL 2.1 compat\nfixed-function pipeline\n+ GLSL integration"),
        ("GLSL 1.20",     "Vertex & fragment\nshaders · Blinn-Phong\nPCF shadow mapping"),
        ("Pygame 2",      "Window creation\nOpenGL context\nkeyboard/mouse I/O"),
        ("Pillow + NumPy","18 procedural textures\ngenerated at startup\nno external assets"),
        ("FBO / Shadows", "2048² shadow map\nFramebuffer Object\nhardware PCF filter"),
    ]

    for k, (name, desc) in enumerate(techs):
        row, col = divmod(k, 3)
        lx = Inches(0.3 + col * 4.35)
        ty = Inches(1.3 + row * 2.85)
        _rect(sl, lx, ty, Inches(4.1), Inches(2.55),
              fill=BG_MID, line_color=GOLD, line_width=Pt(1))
        _txt(sl, name, lx + Inches(0.15), ty + Inches(0.12),
             Inches(3.8), Inches(0.55),
             size=Pt(20), bold=True, color=GOLD)
        _txt(sl, desc,  lx + Inches(0.15), ty + Inches(0.7),
             Inches(3.8), Inches(1.6),
             size=Pt(15), color=WHITE)


def slide_architecture(prs):
    layout = prs.slide_layouts[6]
    sl = prs.slides.add_slide(layout)
    _bg(sl, BG_DARK)
    _gold_bar(sl)

    _txt(sl, "Code Architecture",
         Inches(0.4), Inches(0.2), Inches(9), Inches(0.8),
         size=Pt(38), bold=True, color=GOLD_LITE)

    modules = [
        ("main.py",               "255",  "Entry point · event loop · key bindings"),
        ("renderer.py",           "494",  "Two-pass render · shadow FBO · GL state"),
        ("hagia_sophia.py",       "1445", "All building geometry as display lists"),
        ("interior_decorations.py","664", "Mihrab · chandelier · calligraphy"),
        ("shaders.py",            "270",  "GLSL depth + main shaders · PCF shadows"),
        ("lighting.py",           "297",  "8 lights · day/night cycle · fog"),
        ("textures.py",           "800",  "18 procedural textures via Pillow"),
        ("camera.py",             "283",  "Walk / Fly / Orbit · AABB collision"),
        ("animation.py",          "—",    "Day cycle · chandelier swing · particles"),
        ("hud.py",                "485",  "FPS · compass · minimap · HUD overlay"),
    ]

    # Header row
    _rect(sl, Inches(0.3), Inches(1.25), Inches(12.7), Inches(0.42), fill=GOLD)
    for x, lbl in [(0.3, "Module"), (4.6, "Lines"), (6.0, "Responsibility")]:
        _txt(sl, lbl, Inches(x + 0.1), Inches(1.27), Inches(4), Inches(0.38),
             size=Pt(14), bold=True, color=BG_DARK)

    row_colors = [BG_MID, BG_DARK]
    for i, (mod, lines, resp) in enumerate(modules):
        ty = Inches(1.67 + i * 0.52)
        _rect(sl, Inches(0.3), ty, Inches(12.7), Inches(0.5),
              fill=row_colors[i % 2])
        _txt(sl, mod,   Inches(0.45), ty + Pt(6), Inches(4),   Inches(0.46),
             size=Pt(14), bold=True, color=GOLD, italic=True)
        _txt(sl, lines, Inches(4.65), ty + Pt(6), Inches(1.2), Inches(0.46),
             size=Pt(14), color=GREY, align=PP_ALIGN.CENTER)
        _txt(sl, resp,  Inches(6.1),  ty + Pt(6), Inches(6.8), Inches(0.46),
             size=Pt(14), color=WHITE)


def slide_exterior(prs):
    layout = prs.slide_layouts[6]
    sl = prs.slides.add_slide(layout)
    _bg(sl, BG_DARK)
    _gold_bar(sl)

    _txt(sl, "Exterior Geometry",
         Inches(0.4), Inches(0.2), Inches(9), Inches(0.8),
         size=Pt(38), bold=True, color=GOLD_LITE)

    # Real photo left
    _image(sl, "minarets", Inches(0.3), Inches(1.2), Inches(4.4), Inches(3.6))
    _txt(sl, "Reference: Hagia Sophia, Istanbul",
         Inches(0.3), Inches(4.85), Inches(4.4), Inches(0.4),
         size=Pt(11), color=GREY, align=PP_ALIGN.CENTER)

    # Screenshot placeholder centre
    _screenshot_placeholder(sl, Inches(4.9), Inches(1.2), Inches(4.0), Inches(3.6),
                             "Exterior — 3D model")

    # Feature list right
    feats = [
        "4 Ottoman minarets (octagonal shaft + spire)",
        "N/S/E/W brick walls with glazed windows",
        "Stone pavement + grass two-zone ground",
        "L-system fractal trees (8 placements)",
        "Şadırvan fountain courtyard",
        "Narthex with Imperial Gate entrance",
    ]
    _bullet_box(sl, feats, Inches(9.1), Inches(1.2), Inches(4.0), Inches(4.0),
                size=Pt(15), color=WHITE)


def slide_dome_system(prs):
    layout = prs.slide_layouts[6]
    sl = prs.slides.add_slide(layout)
    _bg(sl, BG_DARK)
    _gold_bar(sl)

    _txt(sl, "The Dome Hierarchy",
         Inches(0.4), Inches(0.2), Inches(9), Inches(0.8),
         size=Pt(38), bold=True, color=GOLD_LITE)

    # Real dome photo
    _image(sl, "dome_closeup", Inches(0.3), Inches(1.2), Inches(4.4), Inches(3.6))

    # Screenshot placeholder
    _screenshot_placeholder(sl, Inches(4.9), Inches(1.2), Inches(4.0), Inches(3.6),
                             "Dome — exterior view from above")

    # Dome specs
    specs = [
        "Central dome: radius 15.5 m, 40-rib lead-grey shell",
        "40-window drum cylinder (DRUM_HEIGHT = 14 m)",
        "4 corner quarter-domes (135° arc, ys = 0.40)",
        "Roof-ceiling dome: r = 37.5, encloses nave",
        "Tier: roof → drum → main dome → lantern spire",
        "Curved pier caps follow the dome-surface equation",
    ]
    _bullet_box(sl, specs, Inches(9.1), Inches(1.2), Inches(4.0), Inches(4.0),
                size=Pt(15), color=WHITE)


def slide_interior(prs):
    layout = prs.slide_layouts[6]
    sl = prs.slides.add_slide(layout)
    _bg(sl, BG_DARK)
    _gold_bar(sl)

    _txt(sl, "Interior Space",
         Inches(0.4), Inches(0.2), Inches(9), Inches(0.8),
         size=Pt(38), bold=True, color=GOLD_LITE)

    _image(sl, "interior2", Inches(0.3), Inches(1.2), Inches(4.4), Inches(3.8))

    # Two screenshot placeholders
    _screenshot_placeholder(sl, Inches(4.9),  Inches(1.2), Inches(3.9), Inches(1.8),
                             "Interior — dome view")
    _screenshot_placeholder(sl, Inches(4.9),  Inches(3.2), Inches(3.9), Inches(1.8),
                             "Interior — nave floor")

    feats = [
        "Proconnesian marble floor + Omphalion disc",
        "Prayer rug overlay (NAVE_COL_X_OFFSET bound)",
        "16 nave columns per floor + 16 gallery columns",
        "4 great arches (spring 25 m, crown 47 m)",
        "Spherical pendentive transitions at pier tops",
        "Gallery floor at 9.5 m with marble parapet",
        "Mihrab (Iznik tile) + chandelier (animated)",
    ]
    _bullet_box(sl, feats, Inches(9.1), Inches(1.2), Inches(4.0), Inches(5.0),
                size=Pt(15), color=WHITE)


def slide_lighting(prs):
    layout = prs.slide_layouts[6]
    sl = prs.slides.add_slide(layout)
    _bg(sl, BG_DARK)
    _gold_bar(sl)

    _txt(sl, "Lighting & Shadows",
         Inches(0.4), Inches(0.2), Inches(9), Inches(0.8),
         size=Pt(38), bold=True, color=GOLD_LITE)

    # Night photo
    _image(sl, "night", Inches(0.3), Inches(1.2), Inches(4.4), Inches(2.8))

    # Chandelier photo
    _image(sl, "chandelier", Inches(0.3), Inches(4.15), Inches(4.4), Inches(2.8))

    # Two screenshots
    _screenshot_placeholder(sl, Inches(4.9), Inches(1.2), Inches(3.9), Inches(1.7),
                             "Midday — sun shadows")
    _screenshot_placeholder(sl, Inches(4.9), Inches(3.1), Inches(3.9), Inches(1.7),
                             "Night — artificial lights OFF")

    # Light table
    rows = [
        ("LIGHT0", "Sun / Moon",     "Directional · animated 24h"),
        ("LIGHT1", "Dome apex",      "Warm gold fill · toggleable"),
        ("LIGHT2", "Chandelier",     "Swings + moves with animation"),
        ("LIGHT3–4", "E/W apses",    "Cool white fill · toggleable"),
        ("LIGHT5–6", "N/S gallery",  "Soft white fill · toggleable"),
        ("LIGHT7", "Global fill",    "Low ambient warm base"),
        ("Key L",  "Toggle ALL 1–7", "Interior lights ON / OFF"),
    ]
    ty = Inches(1.2)
    _rect(sl, Inches(9.1), ty, Inches(4.1), Inches(0.38), fill=GOLD)
    _txt(sl, "Light", Inches(9.2), ty + Pt(4), Inches(0.8), Inches(0.32),
         size=Pt(12), bold=True, color=BG_DARK)
    _txt(sl, "Name",  Inches(10.05), ty + Pt(4), Inches(1.2), Inches(0.32),
         size=Pt(12), bold=True, color=BG_DARK)
    _txt(sl, "Role",  Inches(11.3),  ty + Pt(4), Inches(1.8), Inches(0.32),
         size=Pt(12), bold=True, color=BG_DARK)
    for i, (light, name, role) in enumerate(rows):
        ry = ty + Inches(0.38) + i * Inches(0.46)
        bg = BG_MID if i % 2 else BG_DARK
        _rect(sl, Inches(9.1), ry, Inches(4.1), Inches(0.44), fill=bg)
        _txt(sl, light, Inches(9.2),  ry + Pt(4), Inches(0.8), Inches(0.4),
             size=Pt(11), bold=True, color=GOLD)
        _txt(sl, name,  Inches(10.05), ry + Pt(4), Inches(1.2), Inches(0.4),
             size=Pt(11), color=WHITE)
        _txt(sl, role,  Inches(11.3),  ry + Pt(4), Inches(1.85), Inches(0.4),
             size=Pt(11), color=GREY)


def slide_shadows(prs):
    layout = prs.slide_layouts[6]
    sl = prs.slides.add_slide(layout)
    _bg(sl, BG_DARK)
    _gold_bar(sl)

    _txt(sl, "Modern GL: Per-Pixel Lighting & Shadows",
         Inches(0.4), Inches(0.2), Inches(12.5), Inches(0.8),
         size=Pt(33), bold=True, color=GOLD_LITE)

    # Pipeline diagram (text-based)
    steps = [
        ("① Shadow Pass",
         "Scene rendered from sun's orthographic POV\n"
         "→ depth written to 2048² FBO depth texture\n"
         "Hardware PCF via GL_COMPARE_R_TO_TEXTURE"),
        ("② Main Pass",
         "GLSL Blinn-Phong per fragment\n"
         "Shadow lookup via sampler2DShadow\n"
         "Shadow matrix: bias × lightProj × lightView"),
        ("③ Fog",
         "Exponential²   GL_EXP2\n"
         "Density = 0.004 (trees visible at ~150 m)\n"
         "Colour tracks sky_color for coherence"),
        ("④ Fallback",
         "Shader errors → fixed-function pipeline\n"
         "All geometry still renders with GL lights\n"
         "Zero code-path divergence in scene files"),
    ]

    for k, (title, body) in enumerate(steps):
        col, row = divmod(k, 2)
        lx = Inches(0.3 + col * 6.5)
        ty = Inches(1.2 + row * 2.7)
        _rect(sl, lx, ty, Inches(6.2), Inches(2.5),
              fill=BG_MID, line_color=GOLD, line_width=Pt(1.2))
        _txt(sl, title, lx + Inches(0.15), ty + Inches(0.1),
             Inches(5.9), Inches(0.55),
             size=Pt(20), bold=True, color=GOLD)
        _txt(sl, body,  lx + Inches(0.15), ty + Inches(0.7),
             Inches(5.9), Inches(1.6),
             size=Pt(15), color=WHITE)

    # Screenshot placeholder
    _screenshot_placeholder(sl, Inches(2.5), Inches(6.55), Inches(8.3), Inches(0.75),
                             "Shadow pass depth buffer  vs  final lit scene")


def slide_textures(prs):
    layout = prs.slide_layouts[6]
    sl = prs.slides.add_slide(layout)
    _bg(sl, BG_DARK)
    _gold_bar(sl)

    _txt(sl, "18 Procedural Textures — Zero External Files",
         Inches(0.4), Inches(0.2), Inches(12.5), Inches(0.8),
         size=Pt(32), bold=True, color=GOLD_LITE)

    _image(sl, "mosaic", Inches(0.3), Inches(1.2), Inches(4.4), Inches(3.5))

    tex_list = [
        "brick · stone · marble_white",
        "marble_green · marble_porphyry · marble_red",
        "marble_floor · gold_mosaic · iznik_tile",
        "wood · prayer_rug · calligraphy",
        "grass · omphalion · mosaic_seraph",
        "mosaic_deesis · dome_band · sky (legacy)",
    ]
    _bullet_box(sl, tex_list, Inches(5.0), Inches(1.2), Inches(8.0), Inches(3.5),
                size=Pt(18), color=WHITE, bullet="")

    # Generation pipeline
    _rect(sl, Inches(0.3), Inches(5.0), Inches(12.7), Inches(1.9),
          fill=BG_MID, line_color=GOLD, line_width=Pt(1))
    _txt(sl, "Generation pipeline:",
         Inches(0.5), Inches(5.05), Inches(3), Inches(0.4),
         size=Pt(14), bold=True, color=GOLD)
    pipeline = (
        "TextureManager.generate_all()  →  PIL.Image (NumPy noise + patterns)  "
        "→  glTexImage2D (GPU upload at startup)  →  glBindTexture per mesh"
    )
    _txt(sl, pipeline,
         Inches(0.5), Inches(5.5), Inches(12.3), Inches(1.3),
         size=Pt(15), color=WHITE)


def slide_interaction(prs):
    layout = prs.slide_layouts[6]
    sl = prs.slides.add_slide(layout)
    _bg(sl, BG_DARK)
    _gold_bar(sl)

    _txt(sl, "User Interaction",
         Inches(0.4), Inches(0.2), Inches(9), Inches(0.8),
         size=Pt(38), bold=True, color=GOLD_LITE)

    controls = [
        ("WASD",    "Move forward / strafe"),
        ("Mouse",   "Look (yaw + pitch)"),
        ("V",       "Walk  ↔  Fly mode"),
        ("O",       "Orbit (arc-ball) mode"),
        ("T",       "Start guided tour"),
        ("Space",   "Next tour waypoint"),
        ("L",       "Toggle interior lights ON/OFF"),
        ("G",       "Toggle fog"),
        ("M",       "Mini-map overlay"),
        ("F",       "Fullscreen"),
        ("P",       "Pause animations"),
        ("H",       "Controls help"),
        ("ESC",     "Quit"),
    ]

    col_w = Inches(6.2)
    for i, (key, action) in enumerate(controls):
        col = i // 7
        row = i % 7
        lx = Inches(0.3) + col * col_w
        ty = Inches(1.2) + row * Inches(0.72)
        bg = RGBColor(0x28, 0x28, 0x44) if row % 2 else BG_MID
        _rect(sl, lx, ty, col_w - Inches(0.1), Inches(0.68), fill=bg)
        # Key badge
        _rect(sl, lx + Inches(0.1), ty + Inches(0.1), Inches(1.4), Inches(0.46),
              fill=GOLD)
        _txt(sl, key, lx + Inches(0.15), ty + Inches(0.12),
             Inches(1.3), Inches(0.42),
             size=Pt(15), bold=True, color=BG_DARK, align=PP_ALIGN.CENTER)
        _txt(sl, action, lx + Inches(1.65), ty + Inches(0.12),
             col_w - Inches(1.9), Inches(0.42),
             size=Pt(15), color=WHITE)

    # HUD screenshot placeholder
    _screenshot_placeholder(sl, Inches(0.3), Inches(6.5), Inches(12.7), Inches(0.75),
                             "HUD: FPS counter · compass rose · time arc · mini-map · Lights ON/OFF indicator")


def slide_challenges(prs):
    layout = prs.slide_layouts[6]
    sl = prs.slides.add_slide(layout)
    _bg(sl, BG_DARK)
    _gold_bar(sl)

    _txt(sl, "Key Technical Challenges",
         Inches(0.4), Inches(0.2), Inches(12.5), Inches(0.8),
         size=Pt(36), bold=True, color=GOLD_LITE)

    challenges = [
        (
            "Face Culling & Winding Order",
            "gl_draw_dome emitted CW triangles for exterior surfaces.\n"
            "Fix: emit (φ₁, φ₀) for exterior, (φ₀, φ₁) for interior\n"
            "→ CCW winding from the correct viewing side.",
        ),
        (
            "Hybrid Fixed-Function + GLSL",
            "Display lists capture glMaterial calls; shader uniforms\n"
            "must be re-uploaded each frame. glColor resets needed\n"
            "to prevent colour state leak into shader v_color.",
        ),
        (
            "Shadow Matrix Stability",
            "Orthographic light projection (-120→120 all axes) covers\n"
            "full scene. Bias matrix (0.5 scale+offset) eliminates\n"
            "self-shadowing (peter panning).",
        ),
        (
            "Transparent Windows",
            "Opaque geometry first, then alpha-blend glass panes\n"
            "(α=0.38 sky-blue) with depth-writes disabled.\n"
            "Interior warm glow quad rendered on inner face.",
        ),
    ]

    for k, (title, body) in enumerate(challenges):
        col, row = divmod(k, 2)
        lx = Inches(0.3 + col * 6.5)
        ty = Inches(1.2 + row * 2.7)
        _rect(sl, lx, ty, Inches(6.2), Inches(2.5),
              fill=BG_MID, line_color=GOLD, line_width=Pt(1.2))
        _txt(sl, title, lx + Inches(0.15), ty + Inches(0.1),
             Inches(5.9), Inches(0.55),
             size=Pt(18), bold=True, color=GOLD)
        _txt(sl, body,  lx + Inches(0.15), ty + Inches(0.7),
             Inches(5.9), Inches(1.65),
             size=Pt(14), color=WHITE)


def slide_screenshots(prs):
    layout = prs.slide_layouts[6]
    sl = prs.slides.add_slide(layout)
    _bg(sl, BG_DARK)
    _gold_bar(sl)

    _txt(sl, "Rendered Scenes",
         Inches(0.4), Inches(0.2), Inches(12.5), Inches(0.8),
         size=Pt(38), bold=True, color=GOLD_LITE)

    _screenshot_placeholder(sl, Inches(0.3),  Inches(1.1), Inches(6.1), Inches(2.9),
                             "Exterior — orbit view")
    _screenshot_placeholder(sl, Inches(6.7),  Inches(1.1), Inches(6.1), Inches(2.9),
                             "Interior — dome mosaic looking up")
    _screenshot_placeholder(sl, Inches(0.3),  Inches(4.2), Inches(3.9), Inches(2.9),
                             "Night — lights OFF (moonlight only)")
    _screenshot_placeholder(sl, Inches(4.5),  Inches(4.2), Inches(3.9), Inches(2.9),
                             "Day — sun shadows on nave floor")
    _screenshot_placeholder(sl, Inches(8.7),  Inches(4.2), Inches(4.1), Inches(2.9),
                             "Walk mode — entering through gate")


def slide_conclusion(prs):
    layout = prs.slide_layouts[6]
    sl = prs.slides.add_slide(layout)
    _bg(sl, BG_DARK)

    # Full background (faded)
    stream = _fetch("exterior")
    if stream:
        pic = sl.shapes.add_picture(stream, Inches(0), Inches(0), W, H)
        sl.shapes._spTree.remove(pic._element)
        sl.shapes._spTree.insert(2, pic._element)

    # Heavy dark overlay
    _rect(sl, Inches(0), Inches(0), W, H, fill=RGBColor(0x08, 0x08, 0x18))

    _rect(sl, Inches(0), Inches(0), W, Inches(0.1), fill=GOLD)
    _rect(sl, Inches(0), H - Inches(0.1), W, Inches(0.1), fill=GOLD)

    _txt(sl, "What We Achieved",
         Inches(1), Inches(0.9), Inches(11.3), Inches(0.8),
         size=Pt(36), bold=True, color=GOLD_LITE, align=PP_ALIGN.CENTER)

    achievements = [
        "Complete procedural 3D model — no external assets",
        "Modern GLSL per-pixel Blinn-Phong + PCF shadow mapping",
        "Hybrid OpenGL pipeline: display lists + GLSL 1.20 shaders",
        "Interactive multi-mode camera with AABB wall collision",
        "18 procedural textures · 8 lights · animated day/night cycle",
        "Toggle-able artificial interior lighting (key L)",
        "L-system fractal trees · particle smoke · guided tour",
    ]
    _bullet_box(sl, achievements, Inches(1.8), Inches(1.9), Inches(9.7), Inches(3.5),
                size=Pt(19), color=WHITE)

    _rect(sl, Inches(3), Inches(5.6), Inches(7.3), Inches(0.06), fill=GOLD)

    future = "Future: PBR materials  ·  Environment reflections  ·  VR integration"
    _txt(sl, future,
         Inches(0.5), Inches(5.8), Inches(12.3), Inches(0.6),
         size=Pt(17), color=GREY, align=PP_ALIGN.CENTER, italic=True)

    _txt(sl, "CSE 4208 · KUET · April 14, 2026",
         Inches(0.5), Inches(6.5), Inches(12.3), Inches(0.6),
         size=Pt(16), color=GOLD, align=PP_ALIGN.CENTER)


# ── Assemble presentation ─────────────────────────────────────────────────────

def build():
    prs = Presentation()
    prs.slide_width  = W
    prs.slide_height = H

    print("Downloading images...")
    for name in IMAGES:
        _fetch(name)

    print("\nBuilding slides...")
    slide_title(prs);           print("  1/15 Title")
    slide_real_building(prs);   print("  2/15 Real Building")
    slide_overview(prs);        print("  3/15 Overview")
    slide_tech_stack(prs);      print("  4/15 Tech Stack")
    slide_architecture(prs);    print("  5/15 Architecture")
    slide_exterior(prs);        print("  6/15 Exterior")
    slide_dome_system(prs);     print("  7/15 Dome System")
    slide_interior(prs);        print("  8/15 Interior")
    slide_lighting(prs);        print("  9/15 Lighting")
    slide_shadows(prs);         print(" 10/15 Shadows / Modern GL")
    slide_textures(prs);        print(" 11/15 Textures")
    slide_interaction(prs);     print(" 12/15 Interaction")
    slide_challenges(prs);      print(" 13/15 Challenges")
    slide_screenshots(prs);     print(" 14/15 Screenshot grid")
    slide_conclusion(prs);      print(" 15/15 Conclusion")

    out = "hagia_sophia_3d.pptx"
    prs.save(out)
    print("\n[DONE] Saved -> " + out)
    return out


if __name__ == "__main__":
    build()
