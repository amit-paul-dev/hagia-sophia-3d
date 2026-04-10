"""
textures.py — Procedural Texture Generation and Management

All textures are generated FROM SCRATCH using numpy and PIL.
No external image files are downloaded.

This module provides:
  - TextureManager: Loads/manages all OpenGL textures
  - Procedural generators for: marble, brick, stone, gold mosaic,
    dark stone, dome interior, wood, sky, grass

How texture generation works:
  1. A generator function creates a PIL Image using numpy math
  2. Patterns are built via sine waves, noise, and drawing primitives
  3. The TextureManager converts each PIL Image into an OpenGL texture
     (glTexImage2D + mipmaps)
  4. Other modules reference textures by string name (e.g. "marble_floor")

Interaction with other modules:
  - main.py creates TextureManager and calls init_textures() at startup
  - renderer.py calls texture_manager.bind(name) before drawing each mesh
  - hagia_sophia.py sets mesh.texture_name to choose which texture to use
"""

import math
import random
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from OpenGL.GL import *


class TextureManager:
    """
    Central registry of all OpenGL textures.

    Usage:
        tm = TextureManager()
        tm.init_textures()          # Generate all textures at startup
        tm.bind('marble_floor')     # Bind a texture before rendering
        tex_id = tm.get('brick')    # Get raw GL texture ID
    """

    def __init__(self):
        self.textures = {}  # name → OpenGL texture ID

    def init_textures(self):
        """Generate and upload all procedural textures to the GPU."""
        generators = {
            'marble_white':   lambda: generate_marble_texture(256),
            'marble_floor':   lambda: generate_floor_marble_texture(512),
            'brick':          lambda: generate_brick_texture(256),
            'stone':          lambda: generate_stone_texture(256),
            'gold_mosaic':    lambda: generate_gold_mosaic_texture(256),
            'dark_stone':     lambda: generate_dark_stone_texture(256),
            'dome_interior':  lambda: generate_dome_interior_texture(256),
            'wood':           lambda: generate_wood_texture(256),
            'sky':            lambda: generate_sky_texture(512),
            'grass':          lambda: generate_grass_texture(256),
        }

        print("Generating textures...")
        for name, gen_func in generators.items():
            print(f"  [gen] {name}")
            img = gen_func()
            self.textures[name] = self._upload_texture(img)
        print(f"Done! {len(self.textures)} textures loaded.")

    def _upload_texture(self, pil_image):
        """
        Upload a PIL Image to the GPU as an OpenGL texture.

        Steps:
          1. Convert to RGBA bytes
          2. Generate a GL texture ID
          3. Set wrapping to GL_REPEAT (tiles seamlessly)
          4. Set filtering to LINEAR_MIPMAP_LINEAR (smooth at all distances)
          5. Upload pixel data with glTexImage2D
          6. Auto-generate mipmaps
        """
        img_data = pil_image.convert('RGBA').tobytes()
        width, height = pil_image.size

        tex_id = glGenTextures(1)
        glBindTexture(GL_TEXTURE_2D, tex_id)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_REPEAT)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_REPEAT)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR_MIPMAP_LINEAR)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR)
        glTexImage2D(
            GL_TEXTURE_2D, 0, GL_RGBA,
            width, height, 0,
            GL_RGBA, GL_UNSIGNED_BYTE, img_data,
        )
        glGenerateMipmap(GL_TEXTURE_2D)

        return tex_id

    def bind(self, name):
        """Bind a named texture for rendering. No-op if name unknown."""
        tex_id = self.textures.get(name)
        if tex_id is not None:
            glEnable(GL_TEXTURE_2D)
            glBindTexture(GL_TEXTURE_2D, tex_id)
        else:
            glDisable(GL_TEXTURE_2D)

    def get(self, name):
        """Get raw GL texture ID by name."""
        return self.textures.get(name, 0)

    def cleanup(self):
        """Delete all GPU textures."""
        for tex_id in self.textures.values():
            glDeleteTextures([tex_id])
        self.textures.clear()


# ============================================================
# Noise Utility
# ============================================================

def _fast_noise(width, height, scale=4.0, seed=42):
    """
    Generate smooth noise using PIL resize interpolation.

    Instead of implementing full Perlin noise, we:
      1. Create a small random grid
      2. Resize it to full size with bilinear interpolation
    This gives smooth, organic-looking noise very quickly.

    Args:
        width, height: Output size
        scale: Controls noise frequency (higher = more detail)
        seed: Random seed for reproducibility

    Returns:
        numpy float32 array in [0, 1] range, shape (height, width)
    """
    np.random.seed(seed)
    grid_w = max(4, int(width / scale / 4))
    grid_h = max(4, int(height / scale / 4))
    small = np.random.rand(grid_h, grid_w).astype(np.float32)

    small_img = Image.fromarray((small * 255).astype(np.uint8), mode='L')
    large_img = small_img.resize((width, height), Image.BILINEAR)
    return np.array(large_img).astype(np.float32) / 255.0


# ============================================================
# Texture Generators (all return PIL Image objects)
# ============================================================

def generate_marble_texture(size=256):
    """
    White/gray marble with veining.

    Algorithm: Use sine waves modulated by smooth noise to create
    organic vein patterns typical of marble stone.
    """
    x = np.linspace(0, 1, size).reshape(1, -1)
    x = np.broadcast_to(x, (size, size))

    noise1 = _fast_noise(size, size, scale=2.0, seed=42)
    noise2 = _fast_noise(size, size, scale=0.8, seed=43)

    vein = np.sin(x * 6 * np.pi + noise1 * 8 + noise2 * 3)
    vein = (vein + 1) / 2  # normalize to [0, 1]

    r = np.clip(210 + vein * 40, 0, 255)
    g = np.clip(205 + vein * 35, 0, 255)
    b = np.clip(195 + vein * 25, 0, 255)

    pixels = np.stack([r, g, b], axis=-1).astype(np.uint8)
    img = Image.fromarray(pixels)
    return img.filter(ImageFilter.GaussianBlur(radius=1))


def generate_floor_marble_texture(size=512):
    """
    Checkered marble floor with alternating light and dark tiles.

    Each tile gets slight color variation for realism.
    """
    img = Image.new('RGB', (size, size))
    draw = ImageDraw.Draw(img)
    tile_size = size // 8

    for row in range(8):
        for col in range(8):
            base = (220, 215, 210) if (row + col) % 2 == 0 else (60, 55, 50)
            variation = random.randint(-8, 8)
            color = tuple(max(0, min(255, c + variation)) for c in base)
            x0, y0 = col * tile_size, row * tile_size
            draw.rectangle([x0, y0, x0 + tile_size - 1, y0 + tile_size - 1],
                           fill=color)

    return img.filter(ImageFilter.GaussianBlur(radius=0.5))


def generate_brick_texture(size=256):
    """
    Red/brown brick wall texture with mortar lines.

    Creates a running-bond pattern where alternate rows are offset.
    """
    img = Image.new('RGB', (size, size), (200, 190, 170))  # mortar color
    draw = ImageDraw.Draw(img)

    brick_h = size // 8
    brick_w = size // 4
    mortar = 3

    for row in range(9):
        y = row * brick_h
        offset = (brick_w // 2) if row % 2 else 0

        for col in range(-1, 5):
            x = col * brick_w + offset
            r = 160 + random.randint(-20, 20)
            g = 100 + random.randint(-15, 15)
            b = 70 + random.randint(-10, 10)
            draw.rectangle(
                [x + mortar, y + mortar,
                 x + brick_w - mortar, y + brick_h - mortar],
                fill=(r, g, b),
            )

    return img.filter(ImageFilter.GaussianBlur(radius=0.3))


def generate_stone_texture(size=256):
    """
    Light sandstone texture using smooth noise.
    """
    noise = _fast_noise(size, size, scale=1.0, seed=44)
    base = (190 + noise * 40).clip(0, 255)

    r = base.copy()
    g = (base - 10).clip(0, 255)
    b = (base - 25).clip(0, 255)

    pixels = np.stack([r, g, b], axis=-1).astype(np.uint8)
    img = Image.fromarray(pixels)
    return img.filter(ImageFilter.GaussianBlur(radius=1))


def generate_gold_mosaic_texture(size=256):
    """
    Gold/amber mosaic tile texture for dome interiors.

    Creates a grid of small tiles with warm gold color variations,
    simulating Byzantine mosaic work.
    """
    img = Image.new('RGB', (size, size), (200, 170, 80))
    draw = ImageDraw.Draw(img)
    tile_size = size // 16

    for row in range(16):
        for col in range(16):
            r = 180 + random.randint(0, 60)
            g = 150 + random.randint(0, 40)
            b = 50 + random.randint(0, 40)
            x0 = col * tile_size + 1
            y0 = row * tile_size + 1
            draw.rectangle(
                [x0, y0, x0 + tile_size - 2, y0 + tile_size - 2],
                fill=(r, g, b),
            )

    return img.filter(ImageFilter.GaussianBlur(radius=0.5))


def generate_dark_stone_texture(size=256):
    """
    Dark stone texture for minarets and exterior accents.
    """
    noise = _fast_noise(size, size, scale=1.5, seed=45)
    base = (100 + noise * 30).clip(0, 255)

    r = base.copy()
    g = (base - 5).clip(0, 255)
    b = (base - 10).clip(0, 255)

    pixels = np.stack([r, g, b], axis=-1).astype(np.uint8)
    img = Image.fromarray(pixels)
    return img.filter(ImageFilter.GaussianBlur(radius=1))


def generate_dome_interior_texture(size=256):
    """
    Rich dome interior texture with radial mosaic patterns.

    Creates concentric rings of small colored dots simulating
    Byzantine ceiling mosaic decoration.
    """
    img = Image.new('RGB', (size, size), (180, 150, 70))
    draw = ImageDraw.Draw(img)

    center = size // 2
    for ring in range(4, center, 6):
        segments = max(8, ring // 3)
        for i in range(segments):
            angle = 2 * math.pi * i / segments
            x = center + int(ring * math.cos(angle))
            y = center + int(ring * math.sin(angle))
            r = 160 + random.randint(0, 80)
            g = 130 + random.randint(0, 50)
            b = 30 + random.randint(0, 40)
            draw.ellipse([x - 2, y - 2, x + 2, y + 2], fill=(r, g, b))

    return img.filter(ImageFilter.GaussianBlur(radius=1))


def generate_wood_texture(size=256):
    """
    Wood grain texture using horizontal sine waves.
    """
    y_coords = np.linspace(0, 1, size).reshape(-1, 1)
    x_coords = np.linspace(0, 1, size).reshape(1, -1)
    y_coords = np.broadcast_to(y_coords, (size, size))
    x_coords = np.broadcast_to(x_coords, (size, size))

    grain = np.sin(y_coords * 30 * np.pi + np.sin(x_coords * 5 * np.pi) * 3)
    grain = (grain + 1) / 2

    r = np.clip(120 + grain * 60, 0, 255)
    g = np.clip(80 + grain * 40, 0, 255)
    b = np.clip(40 + grain * 20, 0, 255)

    pixels = np.stack([r, g, b], axis=-1).astype(np.uint8)
    img = Image.fromarray(pixels)
    return img.filter(ImageFilter.GaussianBlur(radius=0.5))


def generate_sky_texture(size=512):
    """
    Sky gradient from deep blue (top) to warm horizon (bottom).
    """
    t = np.linspace(0, 1, size).reshape(-1, 1)
    t = np.broadcast_to(t, (size, size))

    r = np.clip(40 + t * 170, 0, 255)
    g = np.clip(80 + t * 140, 0, 255)
    b = np.clip(200 - t * 40, 0, 255)

    pixels = np.stack([r, g, b], axis=-1).astype(np.uint8)
    return Image.fromarray(pixels)


def generate_grass_texture(size=256):
    """
    Simple grass/ground texture using noise.
    """
    noise = _fast_noise(size, size, scale=1.0, seed=46)

    r = np.clip(50 + noise * 25, 0, 255)
    g = np.clip(90 + noise * 50, 0, 255)
    b = np.clip(35 + noise * 15, 0, 255)

    pixels = np.stack([r, g, b], axis=-1).astype(np.uint8)
    img = Image.fromarray(pixels)
    return img.filter(ImageFilter.GaussianBlur(radius=0.5))
