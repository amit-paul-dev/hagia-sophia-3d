"""
utils.py — Constants, Mesh class, and math helpers.

This module provides:
  - Building dimension constants (scaled from real measurements)
  - The Mesh data class (stores vertices/normals/texcoords/indices)
  - Vector math helpers (normalize, cross, dot, lerp)
  - Geometry primitive constructors (box, cylinder, dome, cone, quad)

The Mesh class is the bridge between geometry generation and rendering:
  - hagia_sophia.py fills Mesh objects with vertex data
  - renderer.py reads Mesh objects and compiles them to display lists

All geometry is stored as Python lists of tuples, making future
conversion to numpy VBOs straightforward.
"""

import math
import numpy as np


# ============================================================
# Building Dimensions (approx 1 unit = 1 meter, simplified)
# ============================================================

# Main rectangular body
BUILDING_LENGTH = 80.0   # Z-axis (East-West)
BUILDING_WIDTH  = 70.0   # X-axis (North-South)
WALL_HEIGHT     = 24.0   # Main wall height
WALL_THICKNESS  = 3.0    # Wall thickness

# Central dome
DOME_RADIUS      = 15.0   # ~30m diameter
DOME_BASE_HEIGHT = 30.0   # Bottom of dome (top of drum)
DOME_SEGMENTS    = 48     # Smoothness of dome curvature

# Drum (cylinder between walls and dome)
DRUM_RADIUS = 16.0
DRUM_HEIGHT = 6.0         # From wall top to dome base
DRUM_BASE   = WALL_HEIGHT  # y = 24

# Semi-domes (east and west)
SEMI_DOME_RADIUS = 14.5
SEMI_DOME_OFFSET = 16.0   # Z-offset from center (moved closer to close the gap)

# Minarets (four corners)
MINARET_RADIUS     = 2.0
MINARET_HEIGHT     = 62.0
MINARET_CAP_HEIGHT = 8.0
MINARET_POSITIONS  = [
    ( 38.0, 0.0,  43.0),   # NE corner
    (-38.0, 0.0,  43.0),   # SE corner
    ( 38.0, 0.0, -43.0),   # NW corner
    (-38.0, 0.0, -43.0),   # SW corner
]

# Internal columns
COLUMN_RADIUS = 1.2
COLUMN_HEIGHT = 20.0
NUM_COLUMNS_PER_SIDE = 5
COLUMN_SPACING = 12.0
COLUMN_X_OFFSET = 18.0   # Distance from center axis

# Floor and ground
FLOOR_SIZE = 200.0
FLOOR_Y = 0.0

# Camera defaults
CAMERA_START_POS = [0.0, 6.0, -70.0]
CAMERA_SPEED     = 20.0
MOUSE_SENSITIVITY = 0.15

# Rendering quality
SEG_HIGH = 48
SEG_MED  = 32
SEG_LOW  = 16


# ============================================================
# Mesh Data Class
# ============================================================

class Mesh:
    """
    Stores geometry data for a single renderable object.

    Attributes:
        name         (str):   Human-readable label (e.g. "main_dome")
        vertices     (list):  [(x, y, z), ...] — vertex positions
        normals      (list):  [(nx, ny, nz), ...] — per-vertex normals
        texcoords    (list):  [(u, v), ...] — texture coordinates
        indices      (list):  [(i0, i1, i2), ...] — triangle index triples
        texture_name (str):   Key into TextureManager (e.g. "gold_mosaic")
        color        (tuple): Fallback RGB color if no texture

    The renderer reads these fields and compiles them into OpenGL
    display lists. For future modern-GL conversion, these lists
    would be uploaded to VBOs instead.
    """

    def __init__(self, name='unnamed'):
        self.name = name
        self.vertices = []
        self.normals = []
        self.texcoords = []
        self.indices = []
        self.texture_name = 'stone'
        self.color = (0.8, 0.8, 0.8)

    def vertex_count(self):
        return len(self.vertices)

    def triangle_count(self):
        return len(self.indices)


# ============================================================
# Vector Math Helpers
# ============================================================

def normalize(v):
    """Normalize a numpy vector (returns zero vector if length is 0)."""
    n = np.linalg.norm(v)
    return v / n if n > 1e-8 else v


def vec3(x, y, z):
    """Create a float32 numpy 3-vector."""
    return np.array([x, y, z], dtype=np.float32)


def lerp(a, b, t):
    """Linear interpolation: a*(1-t) + b*t."""
    return a + (b - a) * t


# ============================================================
# Geometry Primitive Constructors
# ============================================================

def create_box(name, x_min, y_min, z_min, x_max, y_max, z_max,
               texture_name='stone', tex_scale=5.0):
    """
    Create an axis-aligned box (rectangular prism) mesh.

    Each of the 6 faces has 4 unique vertices with correct outward
    normals and tiled texture coordinates. Winding is CCW.

    Args:
        name:         Label for this mesh
        x/y/z_min/max: Bounding box corners
        texture_name: Texture key for rendering
        tex_scale:    Texture tiling scale (lower = more repeats)

    Returns:
        Mesh object with 24 vertices and 12 triangles
    """
    mesh = Mesh(name)
    mesh.texture_name = texture_name

    w = abs(x_max - x_min)
    h = abs(y_max - y_min)
    d = abs(z_max - z_min)

    def add_face(v0, v1, v2, v3, normal, face_w, face_h):
        """Add a quad face as 2 triangles with tiled texcoords."""
        base = len(mesh.vertices)
        mesh.vertices.extend([v0, v1, v2, v3])
        mesh.normals.extend([normal] * 4)
        mesh.texcoords.extend([
            (0, 0),
            (face_w / tex_scale, 0),
            (face_w / tex_scale, face_h / tex_scale),
            (0, face_h / tex_scale),
        ])
        mesh.indices.extend([
            (base, base + 1, base + 2),
            (base, base + 2, base + 3),
        ])

    # Front face (+Z)
    add_face(
        (x_min, y_min, z_max), (x_max, y_min, z_max),
        (x_max, y_max, z_max), (x_min, y_max, z_max),
        (0, 0, 1), w, h
    )
    # Back face (-Z)
    add_face(
        (x_max, y_min, z_min), (x_min, y_min, z_min),
        (x_min, y_max, z_min), (x_max, y_max, z_min),
        (0, 0, -1), w, h
    )
    # Right face (+X)
    add_face(
        (x_max, y_min, z_max), (x_max, y_min, z_min),
        (x_max, y_max, z_min), (x_max, y_max, z_max),
        (1, 0, 0), d, h
    )
    # Left face (-X)
    add_face(
        (x_min, y_min, z_min), (x_min, y_min, z_max),
        (x_min, y_max, z_max), (x_min, y_max, z_min),
        (-1, 0, 0), d, h
    )
    # Top face (+Y)
    add_face(
        (x_min, y_max, z_min), (x_min, y_max, z_max),
        (x_max, y_max, z_max), (x_max, y_max, z_min),
        (0, 1, 0), d, w
    )
    # Bottom face (-Y)
    add_face(
        (x_min, y_min, z_max), (x_min, y_min, z_min),
        (x_max, y_min, z_min), (x_max, y_min, z_max),
        (0, -1, 0), d, w
    )

    return mesh


def create_cylinder(name, cx, cy, cz, radius, height,
                    segments=32, texture_name='stone', tex_scale=5.0):
    """
    Create a vertical cylinder mesh (no caps).

    The cylinder is centered at (cx, cy, cz) and extends
    upward by 'height' units (from cy to cy+height).

    Args:
        cx, cy, cz:  Base center position
        radius:      Cylinder radius
        height:      Cylinder height (extends in +Y)
        segments:    Number of radial subdivisions
        texture_name: Texture key
        tex_scale:   Texture tiling scale

    Returns:
        Mesh with segments*2 triangles forming the lateral surface
    """
    mesh = Mesh(name)
    mesh.texture_name = texture_name

    for i in range(segments + 1):
        theta = 2 * math.pi * i / segments
        nx = math.cos(theta)
        nz = math.sin(theta)
        x = cx + radius * nx
        z = cz + radius * nz
        u = i / segments * (2 * math.pi * radius / tex_scale)

        # Bottom vertex
        mesh.vertices.append((x, cy, z))
        mesh.normals.append((nx, 0, nz))
        mesh.texcoords.append((u, 0))

        # Top vertex
        mesh.vertices.append((x, cy + height, z))
        mesh.normals.append((nx, 0, nz))
        mesh.texcoords.append((u, height / tex_scale))

    for i in range(segments):
        b = i * 2
        mesh.indices.append((b, b + 2, b + 3))
        mesh.indices.append((b, b + 3, b + 1))

    return mesh


def create_dome(name, cx, cy, cz, radius, segments=32,
                texture_name='gold_mosaic', tex_scale=5.0):
    """
    Create a hemisphere (dome) mesh using spherical coordinates.

    The dome sits with its base at y=cy and apex at y=cy+radius.
    Phi sweeps from 0 (apex) to pi/2 (equator/base).
    Theta sweeps the full 360 degrees.

    This generates BOTH outward-facing and inward-facing geometry
    so the dome is visible from inside and outside.

    Args:
        cx, cy, cz: Center of the dome base circle
        radius:     Dome radius
        segments:   Radial and vertical resolution

    Returns:
        Mesh with smooth-shaded dome triangles
    """
    mesh = Mesh(name)
    mesh.texture_name = texture_name

    stacks = segments // 2
    slices = segments

    # --- Outer surface (normals pointing outward) ---
    for i in range(stacks + 1):
        phi = (math.pi / 2) * i / stacks
        for j in range(slices + 1):
            theta = 2 * math.pi * j / slices

            sp = math.sin(phi)
            cp = math.cos(phi)
            st = math.sin(theta)
            ct = math.cos(theta)

            x = cx + radius * sp * ct
            y = cy + radius * cp
            z = cz + radius * sp * st

            mesh.vertices.append((x, y, z))
            mesh.normals.append((sp * ct, cp, sp * st))
            mesh.texcoords.append((j / slices, i / stacks))

    for i in range(stacks):
        for j in range(slices):
            first = i * (slices + 1) + j
            second = first + slices + 1
            mesh.indices.append((first, second, first + 1))
            mesh.indices.append((second, second + 1, first + 1))

    # --- Inner surface (normals pointing inward) ---
    offset = len(mesh.vertices)
    for i in range(stacks + 1):
        phi = (math.pi / 2) * i / stacks
        for j in range(slices + 1):
            theta = 2 * math.pi * j / slices

            sp = math.sin(phi)
            cp = math.cos(phi)
            st = math.sin(theta)
            ct = math.cos(theta)

            x = cx + radius * sp * ct
            y = cy + radius * cp
            z = cz + radius * sp * st

            mesh.vertices.append((x, y, z))
            mesh.normals.append((-sp * ct, -cp, -sp * st))
            mesh.texcoords.append((j / slices, i / stacks))

    for i in range(stacks):
        for j in range(slices):
            first = offset + i * (slices + 1) + j
            second = first + slices + 1
            # Reversed winding for inner surface
            mesh.indices.append((first, first + 1, second))
            mesh.indices.append((second, first + 1, second + 1))

    return mesh


def create_semi_dome(name, cx, cy, cz, radius, angle_deg=0,
                     segments=32, texture_name='gold_mosaic'):
    """
    Create a semi-dome (half hemisphere).

    Like create_dome but only covers 180 degrees of azimuth.
    angle_deg controls the orientation:
        0   = dome surface extends toward +Z
        90  = dome surface extends toward +X
        180 = dome surface extends toward -Z
        270 = dome surface extends toward -X

    Args:
        cx, cy, cz: Center of the semi-dome base
        radius:     Semi-dome radius
        angle_deg:  Orientation angle in degrees

    Returns:
        Mesh with half-dome geometry
    """
    mesh = Mesh(name)
    mesh.texture_name = texture_name

    stacks = segments // 2
    half_slices = segments // 2
    angle_rad = math.radians(angle_deg)

    for i in range(stacks + 1):
        phi = (math.pi / 2) * i / stacks
        for j in range(half_slices + 1):
            theta = -math.pi / 2 + math.pi * j / half_slices + angle_rad

            sp = math.sin(phi)
            cp = math.cos(phi)
            st = math.sin(theta)
            ct = math.cos(theta)

            x = cx + radius * sp * ct
            y = cy + radius * cp
            z = cz + radius * sp * st

            mesh.vertices.append((x, y, z))
            mesh.normals.append((sp * ct, cp, sp * st))
            mesh.texcoords.append((j / half_slices, i / stacks))

    for i in range(stacks):
        for j in range(half_slices):
            first = i * (half_slices + 1) + j
            second = first + half_slices + 1
            mesh.indices.append((first, second, first + 1))
            mesh.indices.append((second, second + 1, first + 1))

    # Inner surface
    offset = len(mesh.vertices)
    for i in range(stacks + 1):
        phi = (math.pi / 2) * i / stacks
        for j in range(half_slices + 1):
            theta = -math.pi / 2 + math.pi * j / half_slices + angle_rad

            sp = math.sin(phi)
            cp = math.cos(phi)
            st = math.sin(theta)
            ct = math.cos(theta)

            x = cx + radius * sp * ct
            y = cy + radius * cp
            z = cz + radius * sp * st

            mesh.vertices.append((x, y, z))
            mesh.normals.append((-sp * ct, -cp, -sp * st))
            mesh.texcoords.append((j / half_slices, i / stacks))

    for i in range(stacks):
        for j in range(half_slices):
            first = offset + i * (half_slices + 1) + j
            second = first + half_slices + 1
            mesh.indices.append((first, first + 1, second))
            mesh.indices.append((second, first + 1, second + 1))

    return mesh


def create_cone(name, cx, cy, cz, radius, height,
                segments=32, texture_name='stone'):
    """
    Create a cone mesh. Base at cy, apex at cy+height.

    Args:
        cx, cy, cz: Base center position
        radius:     Base radius
        height:     Cone height (extends in +Y)
        segments:   Radial subdivisions

    Returns:
        Mesh with cone lateral surface triangles
    """
    mesh = Mesh(name)
    mesh.texture_name = texture_name

    # Apex vertex
    apex_idx = 0
    mesh.vertices.append((cx, cy + height, cz))
    mesh.normals.append((0, 1, 0))
    mesh.texcoords.append((0.5, 1))

    slope = radius / math.sqrt(radius**2 + height**2)
    ny = radius / math.sqrt(radius**2 + height**2)

    for i in range(segments + 1):
        theta = 2 * math.pi * i / segments
        ct = math.cos(theta)
        st = math.sin(theta)

        x = cx + radius * ct
        z = cz + radius * st

        nx = ct * height / math.sqrt(radius**2 + height**2)
        nz = st * height / math.sqrt(radius**2 + height**2)

        mesh.vertices.append((x, cy, z))
        mesh.normals.append((nx, ny, nz))
        mesh.texcoords.append((i / segments, 0))

    for i in range(segments):
        mesh.indices.append((apex_idx, i + 1, i + 2))

    return mesh


def create_quad(name, corners, normal, texture_name='stone', tex_scale=5.0):
    """
    Create a single quad (2 triangles) mesh from 4 corner positions.

    Args:
        corners: List of 4 (x,y,z) tuples in CCW order
        normal:  (nx, ny, nz) face normal
        texture_name: Texture key
        tex_scale: Tiling scale

    Returns:
        Mesh with 4 vertices and 2 triangles
    """
    mesh = Mesh(name)
    mesh.texture_name = texture_name

    # Compute texture extents from edge lengths
    import numpy as np
    c = [np.array(p) for p in corners]
    u_len = np.linalg.norm(c[1] - c[0])
    v_len = np.linalg.norm(c[3] - c[0])

    mesh.vertices = list(corners)
    mesh.normals = [normal] * 4
    mesh.texcoords = [
        (0, 0),
        (u_len / tex_scale, 0),
        (u_len / tex_scale, v_len / tex_scale),
        (0, v_len / tex_scale),
    ]
    mesh.indices = [(0, 1, 2), (0, 2, 3)]

    return mesh
