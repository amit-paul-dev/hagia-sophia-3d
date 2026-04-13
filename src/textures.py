"""
textures.py — Procedural Texture Generation (Pillow-based)

All textures are generated entirely in software using numpy + PIL.
No external image files are required.

Texture catalogue:
  marble_white    Proconnesian white marble (grey veins on off-white)
  marble_green    Thessalian green marble (white veins on forest green)
  marble_porphyry Egyptian porphyry (white flecks on purple-red)
  marble_red      Red porphyry (white flecks on crimson)
  gold_mosaic     Interior dome (shimmering gold tesserae grid)
  iznik_tile      Mihrab decoration (8-pointed star pattern, blue on white)
  brick           Byzantine wall (alternating brick/limestone bands)
  stone           Exterior ashlar (large cream blocks with grey joints)
  wood            Dark walnut furniture (grain + carved panel hint)
  prayer_rug      Nave floor cover (red with gold geometric border)
  calligraphy     Pier roundels (dark-green disc, gold border)
  sky             Gradient sky (for background quad)
  grass           Ground vegetation

Usage:
  tm = TextureManager()
  tm.init_textures()        # generates and uploads all textures
  tex_id = tm.get('brick')  # returns OpenGL texture ID (0 if unknown)
"""

import math
import random
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from OpenGL.GL import (
    glGenTextures, glBindTexture, glTexParameteri,
    glTexImage2D, glGenerateMipmap,
    GL_TEXTURE_2D, GL_REPEAT, GL_LINEAR_MIPMAP_LINEAR, GL_LINEAR,
    GL_TEXTURE_WRAP_S, GL_TEXTURE_WRAP_T,
    GL_TEXTURE_MIN_FILTER, GL_TEXTURE_MAG_FILTER,
    GL_RGBA, GL_UNSIGNED_BYTE,
)


class TextureManager:
    """
    Central registry mapping texture name strings to OpenGL texture IDs.

    Interaction:
      hagia_sophia.py / interior_decorations.py call tm.get(name) before
      creating display lists, embedding the returned GL texture ID.
      renderer.py calls tm.get(name) to bind textures for fallback paths.
    """

    def __init__(self):
        self.textures = {}   # name → GL texture ID

    def init_textures(self):
        """Generate all procedural textures and upload them to the GPU."""
        generators = {
            'marble_white':    lambda: gen_marble_white(512),
            'marble_green':    lambda: gen_marble_green(512),
            'marble_porphyry': lambda: gen_marble_porphyry(512),
            'marble_red':      lambda: gen_marble_red(512),
            'gold_mosaic':     lambda: gen_gold_mosaic(512),
            'iznik_tile':      lambda: gen_iznik_tile(512),
            'brick':           lambda: gen_brick(512),
            'stone':           lambda: gen_stone(512),
            'wood':            lambda: gen_wood(512),
            'prayer_rug':      lambda: gen_prayer_rug(512),
            'calligraphy':     lambda: gen_calligraphy_roundel(512),
            'sky':             lambda: gen_sky(512),
            'grass':           lambda: gen_grass(256),
            'marble_floor':    lambda: gen_marble_floor(512),
            'omphalion':       lambda: gen_omphalion(512),
            'mosaic_seraph':   lambda: gen_seraph_mosaic(512),
            'mosaic_deesis':   lambda: gen_deesis_mosaic(512),
            'dome_band':       lambda: gen_dome_band(512, 128),
        }
        print("Generating textures...")
        for name, fn in generators.items():
            print(f"  [gen] {name}")
            img = fn()
            self.textures[name] = self._upload(img)
        print(f"  Done: {len(self.textures)} textures.")

    def _upload(self, pil_img):
        """Convert a PIL Image to an OpenGL texture and return its ID."""
        img_rgba = pil_img.convert('RGBA')
        w, h = img_rgba.size
        data = img_rgba.tobytes()

        tex_id = glGenTextures(1)
        glBindTexture(GL_TEXTURE_2D, tex_id)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_REPEAT)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_REPEAT)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR_MIPMAP_LINEAR)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR)
        glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, w, h, 0, GL_RGBA, GL_UNSIGNED_BYTE, data)
        glGenerateMipmap(GL_TEXTURE_2D)
        return tex_id

    def get(self, name):
        """Return GL texture ID for name, or 0 if not found."""
        return self.textures.get(name, 0)

    def cleanup(self):
        from OpenGL.GL import glDeleteTextures
        for tid in self.textures.values():
            glDeleteTextures(1, [tid])
        self.textures.clear()


# ============================================================
# Noise helpers
# ============================================================

def _perlin_layer(arr, freq, angle, amp):
    """Add one sine-wave layer to a 2-D float array (in-place)."""
    h, w = arr.shape
    xs = np.linspace(0, freq, w)
    ys = np.linspace(0, freq, h)
    xx, yy = np.meshgrid(xs, ys)
    ca, sa = math.cos(angle), math.sin(angle)
    arr += amp * np.sin(xx * ca + yy * sa)


def _make_noise(size, layers=4, base_freq=3.0, base_amp=1.0, seed=0):
    """Return a [size×size] float array with layered directional sine noise."""
    rng = random.Random(seed)
    arr = np.zeros((size, size), dtype=np.float32)
    for k in range(layers):
        freq  = base_freq * (2 ** k)
        amp   = base_amp  / (2 ** k)
        angle = rng.uniform(0, math.pi)
        _perlin_layer(arr, freq, angle, amp)
    return arr


def _normalise_01(arr):
    lo, hi = arr.min(), arr.max()
    if hi > lo:
        return (arr - lo) / (hi - lo)
    return np.zeros_like(arr)


# ============================================================
# Marble generators
# ============================================================

def _gen_marble(size, base_rgb, vein_rgb, fleck=False, seed=0):
    """
    Generic marble texture.
    base_rgb / vein_rgb : (R,G,B) tuples 0-255.
    fleck=True → mineral dot flecks instead of continuous veins.
    """
    rng = np.random.RandomState(seed)
    img = Image.new('RGB', (size, size), base_rgb)
    arr = np.array(img, dtype=np.float32)

    noise = _make_noise(size, layers=4, base_freq=4.0, seed=seed)
    noise = _normalise_01(noise)

    if fleck:
        # Random mineral flecks
        mask = (noise > 0.80).astype(np.float32)
        mask = np.stack([mask] * 3, axis=-1)
        target = np.array(vein_rgb, dtype=np.float32)
        arr = arr * (1 - mask) + target * mask
    else:
        # Vein lines: narrow threshold bands
        vein_mask = np.abs(noise - 0.5)
        vein_mask = (vein_mask < 0.06).astype(np.float32)
        # Blur the vein slightly
        from PIL import Image as PILImg
        vm_img = PILImg.fromarray((vein_mask * 255).astype(np.uint8))
        vm_img = vm_img.filter(ImageFilter.GaussianBlur(radius=1))
        vein_mask = np.array(vm_img, dtype=np.float32) / 255.0
        vein_mask = np.stack([vein_mask] * 3, axis=-1)
        target = np.array(vein_rgb, dtype=np.float32)
        arr = arr * (1 - vein_mask) + target * vein_mask

    # Subtle surface variation (±5 per channel)
    noise2 = rng.randint(-5, 6, (size, size, 3)).astype(np.float32)
    arr = np.clip(arr + noise2, 0, 255)

    return Image.fromarray(arr.astype(np.uint8), 'RGB')


def gen_marble_white(size):
    """Proconnesian white marble: off-white base, grey veins."""
    return _gen_marble(size, (240, 235, 220), (155, 148, 135), seed=1)


def gen_marble_green(size):
    """Thessalian green marble: forest-green base, white veins."""
    return _gen_marble(size, (50, 88, 58), (220, 225, 215), seed=2)


def gen_marble_porphyry(size):
    """Egyptian porphyry: deep purple-red with white mineral flecks."""
    return _gen_marble(size, (90, 35, 55), (220, 215, 215), fleck=True, seed=3)


def gen_marble_red(size):
    """Red porphyry: crimson with white speckle."""
    return _gen_marble(size, (120, 20, 30), (215, 210, 210), fleck=True, seed=7)


# ============================================================
# Gold mosaic
# ============================================================

def gen_gold_mosaic(size):
    """
    512×512 shimmering gold mosaic tesserae.

    Each tile is ~8 px; grout lines are 1 px dark.
    Tile colour is varied ±15 in brightness using HSV space.
    """
    from PIL import ImageColor
    import colorsys

    tile   = 8
    grout  = 1
    cell   = tile + grout

    img  = Image.new('RGB', (size, size), (80, 60, 20))
    draw = ImageDraw.Draw(img)
    rng  = random.Random(42)

    for row in range(size // cell + 1):
        for col in range(size // cell + 1):
            x0 = col * cell
            y0 = row * cell
            x1 = min(x0 + tile, size - 1)
            y1 = min(y0 + tile, size - 1)

            # Base gold hue with random brightness variation
            h = 0.12 + rng.uniform(-0.02, 0.02)
            s = 0.75 + rng.uniform(-0.10, 0.10)
            v = 0.72 + rng.uniform(-0.15, 0.15)
            r, g, b = colorsys.hsv_to_rgb(h, s, v)

            draw.rectangle([x0, y0, x1, y1],
                           fill=(int(r * 255), int(g * 255), int(b * 255)))

    return img.filter(ImageFilter.GaussianBlur(radius=0.3))


# ============================================================
# Iznik tile
# ============================================================

def gen_iznik_tile(size):
    """
    Classic Ottoman Iznik ceramic tile:
    white base, cobalt-blue 8-pointed star grid, turquoise fill.
    """
    img  = Image.new('RGB', (size, size), (248, 245, 235))
    draw = ImageDraw.Draw(img)

    COBALT    = (20,  60, 160)
    TURQUOISE = (55, 165, 155)
    BLACK     = (20,  20,  20)

    cell = size // 4   # 4 repeats of the pattern tile

    def draw_8star(cx, cy, r):
        """Draw an 8-pointed star centred at (cx, cy) with radius r."""
        pts = []
        inner_r = r * 0.42
        for i in range(16):
            angle = math.pi * i / 8 - math.pi / 16
            rad   = r if i % 2 == 0 else inner_r
            pts.append((cx + rad * math.cos(angle),
                         cy + rad * math.sin(angle)))
        draw.polygon(pts, fill=COBALT, outline=BLACK)

    for row in range(5):
        for col in range(5):
            cx = col * cell + cell // 2
            cy = row * cell + cell // 2
            draw_8star(cx, cy, cell * 0.40)

            # Fill squares between stars with turquoise squares
            if col < 4 and row < 4:
                sq_cx = cx + cell // 2
                sq_cy = cy + cell // 2
                half  = cell * 0.15
                pts   = [
                    (sq_cx, sq_cy - half * 2),
                    (sq_cx + half * 2, sq_cy),
                    (sq_cx, sq_cy + half * 2),
                    (sq_cx - half * 2, sq_cy),
                ]
                draw.polygon(pts, fill=TURQUOISE, outline=BLACK)

    return img.filter(ImageFilter.GaussianBlur(radius=0.5))


# ============================================================
# Byzantine brick
# ============================================================

def gen_brick(size):
    """
    Byzantine wall: alternating double-brick + triple-limestone bands.

    Pattern (heights in pixels for 512-px texture at real scale ~50 cm/m):
      4 px red-brick × 2 rows
      1 px mortar
      4 px limestone × 3 rows
      1 px mortar
    """
    img  = Image.new('RGB', (size, size), (215, 200, 175))
    draw = ImageDraw.Draw(img)

    BRICK_CLR  = (170,  80,  55)
    STONE_CLR  = (240, 235, 220)
    MORTAR_CLR = (195, 185, 165)

    rng = random.Random(10)

    brick_h  = 10
    mortar_h = 2
    stone_h  = 14

    y = 0
    row_idx = 0
    while y < size:
        # 2 brick courses, then 3 stone courses (Roman opus mixtum pattern)
        for _ in range(2):
            # Brick row (with horizontal joint noise)
            for yy in range(brick_h):
                for x in range(size):
                    r = BRICK_CLR[0] + rng.randint(-8, 8)
                    g = BRICK_CLR[1] + rng.randint(-6, 6)
                    b = BRICK_CLR[2] + rng.randint(-6, 6)
                    draw.point((x, min(y + yy, size - 1)), fill=(r, g, b))
            # Vertical brick joints (offset every other row)
            offset = (brick_h * row_idx % 2) * 32
            for jx in range(offset, size, 64):
                draw.line([(jx, y), (jx, min(y + brick_h - 1, size - 1))],
                          fill=MORTAR_CLR, width=2)
            y = min(y + brick_h, size)
            row_idx += 1
            # Mortar joint
            if y < size - 1:
                draw.rectangle([0, y, size - 1, min(y + mortar_h, size - 1)], fill=MORTAR_CLR)
            y = min(y + mortar_h, size)

        for _ in range(3):
            # Stone course
            for yy in range(stone_h):
                for x in range(size):
                    r = STONE_CLR[0] + rng.randint(-5, 5)
                    g = STONE_CLR[1] + rng.randint(-5, 5)
                    b = STONE_CLR[2] + rng.randint(-5, 5)
                    draw.point((x, min(y + yy, size - 1)), fill=(r, g, b))
            # Stone block joints
            for jx in range(0, size, 96):
                draw.line([(jx, y), (jx, min(y + stone_h - 1, size - 1))],
                          fill=MORTAR_CLR, width=2)
            y = min(y + stone_h, size)
            # Mortar joint
            if y < size - 1:
                draw.rectangle([0, y, size - 1, min(y + mortar_h, size - 1)], fill=MORTAR_CLR)
            y = min(y + mortar_h, size)

    return img


# ============================================================
# Exterior ashlar stone
# ============================================================

def gen_stone(size):
    """Large cream ashlar blocks with grey joints and surface weathering."""
    rng = np.random.RandomState(5)
    base = np.full((size, size, 3), (225, 215, 190), dtype=np.float32)

    # Surface noise
    noise = rng.randint(-8, 9, (size, size, 3)).astype(np.float32)
    base = np.clip(base + noise, 0, 255)

    img  = Image.fromarray(base.astype(np.uint8), 'RGB')
    draw = ImageDraw.Draw(img)

    JOINT = (145, 132, 115)
    # Horizontal joints every 48 px
    for y in range(0, size, 48):
        draw.line([(0, y), (size, y)], fill=JOINT, width=2)
    # Vertical joints every 80 px, offset alternate rows
    for row, y in enumerate(range(0, size, 48)):
        offset = 40 if row % 2 else 0
        for x in range(offset, size, 80):
            draw.line([(x, y), (x, y + 48)], fill=JOINT, width=2)

    return img


# ============================================================
# Wood
# ============================================================

def gen_wood(size):
    """Dark walnut with horizontal grain lines."""
    rng = random.Random(20)
    img  = Image.new('RGB', (size, size), (80, 45, 20))
    draw = ImageDraw.Draw(img)

    for y in range(0, size, 3):
        offset = rng.uniform(0, size)
        amp    = rng.uniform(1, 3)
        freq   = rng.uniform(0.01, 0.05)
        shade  = rng.randint(-12, 13)
        base   = (80 + shade, 45 + shade // 2, 20 + shade // 3)
        base   = tuple(max(0, min(255, v)) for v in base)
        for x in range(size):
            dy = int(amp * math.sin(x * freq + offset))
            py = min(size - 1, max(0, y + dy))
            draw.point((x, py), fill=base)

    # Carved panel: lighter diamond / arabesque overlay
    CARVE = (110, 68, 32)
    cell  = size // 4
    for row in range(5):
        for col in range(5):
            cx = col * cell
            cy = row * cell
            half = cell // 2
            draw.line([(cx, cy + half), (cx + half, cy),
                       (cx + cell, cy + half), (cx + half, cy + cell),
                       (cx, cy + half)], fill=CARVE, width=1)

    return img.filter(ImageFilter.GaussianBlur(radius=0.4))


# ============================================================
# Prayer rug
# ============================================================

def gen_prayer_rug(size):
    """Deep red prayer rug with gold geometric border and mihrab arches."""
    img  = Image.new('RGB', (size, size), (160, 25, 25))
    draw = ImageDraw.Draw(img)

    GOLD  = (200, 165, 40)
    RED2  = (130, 18, 18)

    # Outer border
    bw = size // 16
    draw.rectangle([0, 0, size - 1, size - 1], outline=GOLD, width=bw)
    # Inner border line
    draw.rectangle([bw + 4, bw + 4, size - bw - 5, size - bw - 5],
                   outline=GOLD, width=2)

    # Geometric key pattern along border (simplified)
    step = bw // 2
    for i in range(0, size, step * 2):
        draw.rectangle([i, 2, i + step - 1, bw - 2], fill=GOLD)
        draw.rectangle([2, i, bw - 2, i + step - 1], fill=GOLD)
        draw.rectangle([size - bw + 2, i, size - 3, i + step - 1], fill=GOLD)
        draw.rectangle([i, size - bw + 2, i + step - 1, size - 3], fill=GOLD)

    # Repeating mihrab-arch cells
    arch_w = 80
    arch_h = 100
    cols   = size // arch_w
    for col in range(cols):
        cx = col * arch_w + arch_w // 2
        # Arch shape: rectangle + semicircle top
        ax0 = cx - arch_w // 3
        ax1 = cx + arch_w // 3
        ay0 = bw + 20
        ay1 = bw + 20 + arch_h * 2 // 3
        draw.rectangle([ax0, ay1, ax1, ay1 + arch_h // 3], fill=RED2, outline=GOLD, width=1)
        draw.arc([ax0, ay0, ax1, ay0 + arch_h // 2],
                 start=180, end=0, fill=GOLD, width=2)

    # Central medallion
    r = size // 8
    cx, cy = size // 2, size // 2
    draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=GOLD, width=3)
    draw.ellipse([cx - r // 2, cy - r // 2, cx + r // 2, cy + r // 2],
                 outline=GOLD, width=2)

    return img


# ============================================================
# Calligraphy roundel
# ============================================================

def gen_calligraphy_roundel(size):
    """
    Dark-green disc with a gold ring border and abstract calligraphic
    brushstroke pattern (used for the 8 pier medallions).
    """
    img  = Image.new('RGB', (size, size), (15, 15, 15))
    draw = ImageDraw.Draw(img)

    BG   = (20, 70, 35)
    GOLD = (200, 165, 40)

    # Green disc
    r = size // 2 - 4
    draw.ellipse([4, 4, size - 5, size - 5], fill=BG)

    # Gold border ring
    draw.ellipse([4, 4, size - 5, size - 5], outline=GOLD, width=8)
    draw.ellipse([20, 20, size - 21, size - 21], outline=GOLD, width=3)

    # Stylised calligraphic strokes (thick arcs in gold, suggest Arabic letters)
    cx, cy = size // 2, size // 2
    # Vertical main stroke
    draw.line([(cx, cy - r * 3 // 5), (cx, cy + r * 2 // 5)], fill=GOLD, width=14)
    # Horizontal cross-bar
    draw.line([(cx - r * 2 // 5, cy - r // 5), (cx + r * 2 // 5, cy - r // 5)],
              fill=GOLD, width=10)
    # Lower swash left
    draw.arc([cx - r * 2 // 3, cy, cx + r // 8, cy + r * 2 // 3],
             start=0, end=180, fill=GOLD, width=10)
    # Upper dot
    draw.ellipse([cx - 12, cy - r * 2 // 3 - 12,
                  cx + 12, cy - r * 2 // 3 + 12], fill=GOLD)

    return img


# ============================================================
# Marble floor (large panel grid)
# ============================================================

def gen_marble_floor(size):
    """
    Alternating white-marble and green-marble 2×2-unit slabs.
    The texture tiles at 1 unit = 64 px (so 2×2 u slabs = 128×128 px cells).
    """
    img  = Image.new('RGB', (size, size), (240, 235, 220))
    cell = size // 4   # 4 cells across = 4 slab pairs

    WHITE = (235, 230, 215)
    GREEN = (50, 85, 55)
    GROUT = (130, 125, 118)

    for row in range(4):
        for col in range(4):
            x0, y0 = col * cell, row * cell
            x1, y1 = x0 + cell - 1, y0 + cell - 1
            if (row + col) % 2 == 0:
                base = WHITE
            else:
                base = GREEN
            # Draw slab with simple veining noise
            rng = np.random.RandomState((row * 4 + col) * 7)
            slab = np.full((cell, cell, 3), base, dtype=np.float32)
            noise = rng.randint(-6, 7, (cell, cell, 3)).astype(np.float32)
            slab = np.clip(slab + noise, 0, 255)
            slab_img = Image.fromarray(slab.astype(np.uint8), 'RGB')
            img.paste(slab_img, (x0, y0))

    # Grout lines
    draw = ImageDraw.Draw(img)
    for i in range(0, size + 1, cell):
        draw.line([(i, 0), (i, size)], fill=GROUT, width=2)
        draw.line([(0, i), (size, i)], fill=GROUT, width=2)

    return img


# ============================================================
# Omphalion
# ============================================================

def gen_omphalion(size):
    """
    Byzantine imperial coronation disc: concentric rings of red porphyry
    and green serpentine marble with an interlocking-circle centre.
    """
    img  = Image.new('RGB', (size, size), (240, 235, 220))
    draw = ImageDraw.Draw(img)

    cx, cy = size // 2, size // 2
    RED   = (150, 30,  30)
    GREEN = (40,  90,  50)
    WHITE = (235, 228, 215)
    GOLD  = (190, 155, 40)

    rings = 6
    for i in range(rings, 0, -1):
        r = (cx - 8) * i // rings
        col = RED if i % 2 == 1 else GREEN
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col)

    # Interlocking circles (geometric centre)
    rc = cx // 4
    for dx, dy in [(0, 0), (rc, 0), (-rc, 0), (0, rc), (0, -rc)]:
        draw.ellipse([cx + dx - rc, cy + dy - rc,
                      cx + dx + rc, cy + dy + rc],
                     outline=GOLD, width=4)

    # Outer gold border
    draw.ellipse([8, 8, size - 9, size - 9], outline=GOLD, width=6)

    return img


# ============================================================
# Seraph pendentive mosaic
# ============================================================

def gen_seraph_mosaic(size):
    """
    Six-winged seraph in a circular gold medallion.
    Concentric feather arcs in gold, blue, red radiating from a central oval.
    """
    img  = Image.new('RGB', (size, size), (180, 145, 30))
    draw = ImageDraw.Draw(img)

    GOLD = (200, 165, 40)
    BLUE = (30,  60, 160)
    RED  = (160, 30,  30)
    DARK = (60,  40,  10)

    cx, cy = size // 2, size // 2

    # Wing feather arcs (3 pairs of wings)
    for wing in range(6):
        angle_off = wing * 60
        for layer in range(8):
            r_outer = cx * (0.9 - layer * 0.08)
            r_inner = r_outer * 0.7
            col = [GOLD, BLUE, RED][layer % 3]
            draw.arc([cx - r_outer, cy - r_outer, cx + r_outer, cy + r_outer],
                     start=angle_off - 25, end=angle_off + 25, fill=col, width=6)
            draw.arc([cx - r_inner, cy - r_inner, cx + r_inner, cy + r_inner],
                     start=angle_off - 20, end=angle_off + 20, fill=DARK, width=2)

    # Central face (oval)
    face_r = cx // 5
    draw.ellipse([cx - face_r, cy - face_r * 5 // 4,
                  cx + face_r, cy + face_r * 5 // 4],
                 fill=(220, 195, 160))
    # Eyes
    draw.ellipse([cx - 8, cy - 6, cx - 2, cy + 2], fill=(40, 30, 20))
    draw.ellipse([cx + 2, cy - 6, cx + 8, cy + 2],  fill=(40, 30, 20))

    # Gold disc border
    draw.ellipse([4, 4, size - 5, size - 5], outline=GOLD, width=10)

    return img


# ============================================================
# Deësis mosaic
# ============================================================

def gen_deesis_mosaic(size):
    """
    Simplified Byzantine Deësis mosaic: Christ centre flanked by Virgin and Baptist.
    Gold-tesserae background, stylised Byzantine figures.
    """
    h_tex = size * 2 // 3   # aspect ratio of the panel
    img   = Image.new('RGB', (size, h_tex), (180, 145, 30))
    draw  = ImageDraw.Draw(img)

    GOLD  = (200, 165, 40)
    BLUE  = (40,  60, 140)
    BROWN = (100, 60,  30)
    SKIN  = (215, 185, 150)
    WHITE = (240, 235, 225)

    # Gold mosaic background (tesserae)
    rng = random.Random(99)
    tile = 6
    for row in range(h_tex // tile + 1):
        for col in range(size // tile + 1):
            v = rng.randint(-20, 21)
            c = (min(255, max(0, GOLD[0] + v)),
                 min(255, max(0, GOLD[1] + v)),
                 min(255, max(0, GOLD[2] + v)))
            draw.rectangle([col * tile, row * tile,
                             col * tile + tile - 2, row * tile + tile - 2], fill=c)

    # Three figures (simplified)
    positions = [
        (size // 2,  BLUE),    # Christ centre
        (size // 5,  BLUE),    # Virgin left
        (size * 4 // 5, BROWN),# Baptist right
    ]
    fig_w = size // 6
    fig_h = h_tex * 5 // 6

    for fx, robe_col in positions:
        # Body
        draw.rectangle([fx - fig_w // 2, h_tex - fig_h,
                         fx + fig_w // 2, h_tex], fill=robe_col)
        # Head
        head_r = fig_w // 2
        draw.ellipse([fx - head_r, h_tex - fig_h - head_r * 2,
                       fx + head_r, h_tex - fig_h], fill=SKIN)
        # Halo
        draw.ellipse([fx - head_r - 8, h_tex - fig_h - head_r * 2 - 8,
                       fx + head_r + 8, h_tex - fig_h + 8],
                     outline=GOLD, width=6)

    # Resize to full square (with black bar at bottom)
    full = Image.new('RGB', (size, size), (20, 15, 10))
    full.paste(img, (0, (size - h_tex) // 2))
    return full


# ============================================================
# Dome band (Arabic inscription ring)
# ============================================================

def gen_dome_band(width, height):
    """
    Horizontal strip of stylised Arabic calligraphic inscription.
    Mapped around the inside of the drum ring.
    """
    img  = Image.new('RGB', (width, height), (245, 240, 225))
    draw = ImageDraw.Draw(img)

    DARK = (30, 30, 30)
    GOLD = (160, 128, 30)

    # Border lines
    draw.rectangle([0, 0, width - 1, height - 1], outline=DARK, width=3)
    draw.line([(0, height // 4), (width, height // 4)], fill=DARK, width=2)
    draw.line([(0, height * 3 // 4), (width, height * 3 // 4)], fill=DARK, width=2)

    # Stylised calligraphy strokes (repeating rhythm across the band)
    rng = random.Random(77)
    x = 20
    while x < width - 20:
        stroke_type = rng.randint(0, 3)
        sw = rng.randint(30, 70)
        if stroke_type == 0:
            draw.arc([x, height // 5, x + sw, height * 4 // 5],
                     start=0, end=180, fill=DARK, width=5)
        elif stroke_type == 1:
            draw.line([(x, height // 5), (x, height * 4 // 5)],
                      fill=DARK, width=6)
            draw.line([(x, height // 5), (x + sw // 2, height // 5)],
                      fill=DARK, width=4)
        elif stroke_type == 2:
            draw.line([(x, height // 2), (x + sw, height // 2)],
                      fill=DARK, width=5)
            draw.ellipse([x + sw - 10, height // 2 - 10,
                           x + sw + 10, height // 2 + 10], fill=DARK)
        else:
            draw.arc([x, height // 4, x + sw, height * 3 // 4],
                     start=200, end=340, fill=DARK, width=4)
        x += sw + rng.randint(10, 25)

    return img


# ============================================================
# Sky
# ============================================================

def gen_sky(size):
    """Vertical gradient sky (deep blue at top → lighter blue at horizon)."""
    img  = Image.new('RGB', (size, size))
    draw = ImageDraw.Draw(img)

    TOP    = (30,  80, 160)
    BOTTOM = (160, 200, 230)

    for y in range(size):
        t = y / (size - 1)
        r = int(TOP[0] + (BOTTOM[0] - TOP[0]) * t)
        g = int(TOP[1] + (BOTTOM[1] - TOP[1]) * t)
        b = int(TOP[2] + (BOTTOM[2] - TOP[2]) * t)
        draw.line([(0, y), (size, y)], fill=(r, g, b))

    return img


# ============================================================
# Grass
# ============================================================

def gen_grass(size):
    """Simple green grass with blade noise."""
    rng  = random.Random(30)
    img  = Image.new('RGB', (size, size), (60, 100, 40))
    draw = ImageDraw.Draw(img)

    for _ in range(size * size // 4):
        x = rng.randint(0, size - 1)
        y = rng.randint(0, size - 1)
        g = rng.randint(80, 120)
        r = g - rng.randint(10, 30)
        b = rng.randint(20, 45)
        draw.point((x, y), fill=(r, g, b))

    return img
