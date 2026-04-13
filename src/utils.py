"""
utils.py — Constants, Mesh class, and math/geometry helpers.

All building dimensions are at 1 unit ≈ 1 metre, based on real
Hagia Sophia measurements (Istanbul, 537 CE).

Coordinate system used throughout the project:
  +X = North
  +Y = Up
  +Z = East
  Building centred at origin, main entrance on the West (−Z) side.
"""

import math
import numpy as np

# ============================================================
# Building Dimensions
# ============================================================

# --- Main nave block ---
NAVE_LENGTH     = 75.0   # E-W (Z-axis)
NAVE_WIDTH      = 75.0   # N-S (X-axis)
WALL_HEIGHT     = 25.0   # Main cornice height
WALL_THICKNESS  = 4.0

# --- Central dome ---
DOME_RADIUS      = 15.5   # ~31 m diameter
DOME_SEGMENTS    = 40     # Radial segments (also = number of drum windows)

# --- Drum ---
DRUM_BASE    = 47.0       # Y of drum bottom
DRUM_HEIGHT  = 14.0       # 47 → 61 (taller drum, narrow windows)
DRUM_RADIUS  = DOME_RADIUS
DRUM_WINDOWS = 40

# DOME_BASE_HEIGHT sits on top of the drum
DOME_BASE_HEIGHT = DRUM_BASE + DRUM_HEIGHT   # = 61
DOME_APEX        = DOME_BASE_HEIGHT + 15.0   # = 76

# --- Semi-domes (east and west) ---
SEMI_DOME_RADIUS   = 20.0
SEMI_DOME_BASE     = 30.0   # Y where semi-dome springs from
SEMI_DOME_APEX     = 50.0
# Centres the semi-dome at the E/W pier line, well inside the building
SEMI_DOME_OFFSET_Z = 20.0   # ±Z from building centre

# --- Small exedra semi-domes (four, flanking main semi-domes) ---
SMALL_DOME_RADIUS = 10.0
SMALL_DOME_BASE   = 22.0

# --- Minarets ---
MINARET_HEIGHT       = 82.0
MINARET_BASE_H       = 6.0
MINARET_BASE_RADIUS  = 2.5
MINARET_SHAFT_R_BOT  = 1.5
MINARET_SHAFT_R_TOP  = 0.75
MINARET_SPIRE_H      = 8.0
MINARET_NECK_H       = 3.0

# Minaret centres placed right at/overlapping the building wall corners
# so the octagonal base (r=2.5) merges visually with the masonry.
# Eastern pair → NE/SE corners of the main nave east end (z≈+37)
# Western pair → NW/SW corners of the outer narthex (z≈−51)
MINARET_POSITIONS = [
    ( 38.5, 0.0,  35.0),   # NE — east-end north corner
    (-38.5, 0.0,  35.0),   # SE — east-end south corner
    ( 38.5, 0.0, -51.0),   # NW — narthex north-west corner
    (-38.5, 0.0, -51.0),   # SW — narthex south-west corner
]

# Balcony heights: (h1, h2) — None means only one balcony
MINARET_SEREFE = [
    (50.0, 65.0),   # NE  — two balconies
    (50.0, 65.0),   # SE  — two balconies
    (55.0, None),   # NW  — one balcony
    (55.0, None),   # SW  — one balcony
]

# --- Interior columns ---
COLUMN_R_GROUND   = 0.8
COLUMN_H_GROUND   = 7.0
COLUMN_R_GALLERY  = 0.65
COLUMN_H_GALLERY  = 5.5
# Gallery floor just above the column capitals
# Total ground column height = plinth(0.4)+base(0.4)+shaft(h-0.8)+capital(0.9+0.5) = h+1.4
GALLERY_FLOOR_Y   = 9.5    # matches COLUMN_H_GROUND + capital stack

# Nave column Z positions — 8 positions, evenly spaced
NAVE_COL_Z = [-31.5, -22.5, -13.5, -4.5, 4.5, 13.5, 22.5, 31.5]
# Narrow aisles (~8 units), wide nave (~17 units)
NAVE_COL_X_OFFSET = 29.0   # ±X from centre to column row

# --- Main structural piers (4) ---
PIER_SIZE   = 8.0
PIER_H      = 40.0   # Rise to pendentive level
PIER_OFFSET = 20.0   # Distance from building centre to pier centreline (X and Z)

# --- Gallery ---
GALLERY_H         = 5.0    # Height of gallery storey

# --- Narthex (inner + outer) ---
NARTHEX_DEPTH     = 10.0
EXONARTHEX_DEPTH  =  5.0
NARTHEX_H         = 18.0

# --- Courtyard (atrium) ---
# Eastern courtyard wall is flush with the exonarthex front (Z ≈ -52.5).
# Centre = exonarthex_end - COURTYARD_LENGTH/2 - 1 gap ≈ -52.5 - 40 - 1 = -93.5
COURTYARD_Z_OFFSET = -93.5   # Centre Z of courtyard
COURTYARD_LENGTH   = 80.0
COURTYARD_WIDTH    = 60.0

# --- Floor ---
FLOOR_Y       = 0.0
GROUND_SIZE   = 300.0
OMPHALION_R   = 5.0

# --- Camera defaults ---
CAMERA_START_POS  = [0.0, 1.7, -82.0]
CAMERA_SPEED      = 15.0
MOUSE_SENSITIVITY = 0.15

# --- Rendering quality ---
SEG_HIGH = 40
SEG_MED  = 24
SEG_LOW  = 12
SEG_OCT  =  8   # Octagonal (minarets)

# --- Debug ---
DEBUG_MODE = False


# ============================================================
# Mesh Data Class (for renderer compatibility)
# ============================================================

class Mesh:
    """
    Stores indexed triangle geometry for one renderable object.

    Fields:
      vertices     [(x,y,z), …]
      normals      [(nx,ny,nz), …]
      texcoords    [(u,v), …]
      indices      [(i0,i1,i2), …]
      texture_name  str key into TextureManager
      color        (r,g,b) fallback when no texture
    """

    def __init__(self, name='unnamed'):
        self.name         = name
        self.vertices     = []
        self.normals      = []
        self.texcoords    = []
        self.indices      = []
        self.texture_name = 'stone'
        self.color        = (0.8, 0.8, 0.8)

    def vertex_count(self):   return len(self.vertices)
    def triangle_count(self): return len(self.indices)


# ============================================================
# Vector Math
# ============================================================

def normalize(v):
    """Return unit vector; returns v unchanged if near-zero length."""
    n = np.linalg.norm(v)
    return v / n if n > 1e-8 else v


def vec3(x, y, z):
    return np.array([x, y, z], dtype=np.float32)


def lerp(a, b, t):
    return a + (b - a) * t


def look_at_matrix(eye, center, up):
    """4×4 view matrix equivalent to gluLookAt."""
    f = normalize(center - eye)
    s = normalize(np.cross(f, normalize(up)))
    u = np.cross(s, f)
    m = np.identity(4, dtype=np.float32)
    m[0, :3] = s
    m[1, :3] = u
    m[2, :3] = -f
    m[0, 3]  = -np.dot(s, eye)
    m[1, 3]  = -np.dot(u, eye)
    m[2, 3]  =  np.dot(f, eye)
    return m


def perspective_matrix(fov_deg, aspect, near, far):
    """4×4 perspective projection matrix."""
    f = 1.0 / math.tan(math.radians(fov_deg) / 2.0)
    m = np.zeros((4, 4), dtype=np.float32)
    m[0, 0] = f / aspect
    m[1, 1] = f
    m[2, 2] = (far + near) / (near - far)
    m[2, 3] = -1.0
    m[3, 2] = (2.0 * far * near) / (near - far)
    return m


# ============================================================
# Fixed-Function OpenGL Material Helpers
# ============================================================

def set_material_marble_white():
    from OpenGL.GL import glMaterialfv, glMaterialf, GL_FRONT_AND_BACK
    from OpenGL.GL import GL_AMBIENT, GL_DIFFUSE, GL_SPECULAR, GL_SHININESS, GL_EMISSION
    glMaterialfv(GL_FRONT_AND_BACK, GL_AMBIENT,  [0.28, 0.27, 0.25, 1.0])
    glMaterialfv(GL_FRONT_AND_BACK, GL_DIFFUSE,  [0.90, 0.88, 0.84, 1.0])
    glMaterialfv(GL_FRONT_AND_BACK, GL_SPECULAR, [0.55, 0.54, 0.50, 1.0])
    glMaterialf (GL_FRONT_AND_BACK, GL_SHININESS, 32.0)
    glMaterialfv(GL_FRONT_AND_BACK, GL_EMISSION, [0.00, 0.00, 0.00, 1.0])


def set_material_marble_green():
    from OpenGL.GL import glMaterialfv, glMaterialf, GL_FRONT_AND_BACK
    from OpenGL.GL import GL_AMBIENT, GL_DIFFUSE, GL_SPECULAR, GL_SHININESS, GL_EMISSION
    glMaterialfv(GL_FRONT_AND_BACK, GL_AMBIENT,  [0.08, 0.20, 0.10, 1.0])
    glMaterialfv(GL_FRONT_AND_BACK, GL_DIFFUSE,  [0.20, 0.55, 0.25, 1.0])
    glMaterialfv(GL_FRONT_AND_BACK, GL_SPECULAR, [0.40, 0.50, 0.40, 1.0])
    glMaterialf (GL_FRONT_AND_BACK, GL_SHININESS, 40.0)
    glMaterialfv(GL_FRONT_AND_BACK, GL_EMISSION, [0.00, 0.00, 0.00, 1.0])


def set_material_porphyry():
    from OpenGL.GL import glMaterialfv, glMaterialf, GL_FRONT_AND_BACK
    from OpenGL.GL import GL_AMBIENT, GL_DIFFUSE, GL_SPECULAR, GL_SHININESS, GL_EMISSION
    glMaterialfv(GL_FRONT_AND_BACK, GL_AMBIENT,  [0.20, 0.07, 0.12, 1.0])
    glMaterialfv(GL_FRONT_AND_BACK, GL_DIFFUSE,  [0.50, 0.18, 0.28, 1.0])
    glMaterialfv(GL_FRONT_AND_BACK, GL_SPECULAR, [0.40, 0.20, 0.28, 1.0])
    glMaterialf (GL_FRONT_AND_BACK, GL_SHININESS, 48.0)
    glMaterialfv(GL_FRONT_AND_BACK, GL_EMISSION, [0.00, 0.00, 0.00, 1.0])


def set_material_gold_mosaic():
    from OpenGL.GL import glMaterialfv, glMaterialf, GL_FRONT_AND_BACK
    from OpenGL.GL import GL_AMBIENT, GL_DIFFUSE, GL_SPECULAR, GL_SHININESS, GL_EMISSION
    glMaterialfv(GL_FRONT_AND_BACK, GL_AMBIENT,  [0.30, 0.24, 0.08, 1.0])
    glMaterialfv(GL_FRONT_AND_BACK, GL_DIFFUSE,  [0.80, 0.70, 0.25, 1.0])
    glMaterialfv(GL_FRONT_AND_BACK, GL_SPECULAR, [0.60, 0.55, 0.20, 1.0])
    glMaterialf (GL_FRONT_AND_BACK, GL_SHININESS, 64.0)
    glMaterialfv(GL_FRONT_AND_BACK, GL_EMISSION, [0.10, 0.08, 0.02, 1.0])


def set_material_stone():
    from OpenGL.GL import glMaterialfv, glMaterialf, GL_FRONT_AND_BACK
    from OpenGL.GL import GL_AMBIENT, GL_DIFFUSE, GL_SPECULAR, GL_SHININESS, GL_EMISSION
    glMaterialfv(GL_FRONT_AND_BACK, GL_AMBIENT,  [0.18, 0.17, 0.15, 1.0])
    glMaterialfv(GL_FRONT_AND_BACK, GL_DIFFUSE,  [0.72, 0.68, 0.60, 1.0])
    glMaterialfv(GL_FRONT_AND_BACK, GL_SPECULAR, [0.08, 0.08, 0.07, 1.0])
    glMaterialf (GL_FRONT_AND_BACK, GL_SHININESS,  4.0)
    glMaterialfv(GL_FRONT_AND_BACK, GL_EMISSION, [0.00, 0.00, 0.00, 1.0])


def set_material_wood():
    from OpenGL.GL import glMaterialfv, glMaterialf, GL_FRONT_AND_BACK
    from OpenGL.GL import GL_AMBIENT, GL_DIFFUSE, GL_SPECULAR, GL_SHININESS, GL_EMISSION
    glMaterialfv(GL_FRONT_AND_BACK, GL_AMBIENT,  [0.12, 0.07, 0.03, 1.0])
    glMaterialfv(GL_FRONT_AND_BACK, GL_DIFFUSE,  [0.35, 0.20, 0.08, 1.0])
    glMaterialfv(GL_FRONT_AND_BACK, GL_SPECULAR, [0.10, 0.08, 0.05, 1.0])
    glMaterialf (GL_FRONT_AND_BACK, GL_SHININESS,  8.0)
    glMaterialfv(GL_FRONT_AND_BACK, GL_EMISSION, [0.00, 0.00, 0.00, 1.0])


def set_material_iznik():
    from OpenGL.GL import glMaterialfv, glMaterialf, GL_FRONT_AND_BACK
    from OpenGL.GL import GL_AMBIENT, GL_DIFFUSE, GL_SPECULAR, GL_SHININESS, GL_EMISSION
    glMaterialfv(GL_FRONT_AND_BACK, GL_AMBIENT,  [0.25, 0.25, 0.28, 1.0])
    glMaterialfv(GL_FRONT_AND_BACK, GL_DIFFUSE,  [0.85, 0.88, 0.92, 1.0])
    glMaterialfv(GL_FRONT_AND_BACK, GL_SPECULAR, [0.60, 0.62, 0.65, 1.0])
    glMaterialf (GL_FRONT_AND_BACK, GL_SHININESS, 80.0)
    glMaterialfv(GL_FRONT_AND_BACK, GL_EMISSION, [0.02, 0.02, 0.03, 1.0])


# ============================================================
# Low-level geometry helpers (GL immediate mode)
# ============================================================

def gl_draw_cylinder(cx, cy, cz, r_bot, r_top, height, segs, tex_sx=1.0, tex_sy=1.0):
    """
    Draw a (possibly tapered) cylinder aligned on +Y, centred at (cx,cy,cz).
    tex_sx / tex_sy control texture repetitions on the lateral surface.
    Generates smooth normals for lighting.
    """
    from OpenGL.GL import glBegin, glEnd, glVertex3f, glNormal3f, glTexCoord2f
    from OpenGL.GL import GL_TRIANGLE_STRIP

    glBegin(GL_TRIANGLE_STRIP)
    for i in range(segs + 1):
        theta = 2.0 * math.pi * i / segs
        ct, st = math.cos(theta), math.sin(theta)

        # Outward normal (averaged for taper)
        slope = (r_bot - r_top) / height
        nlen  = math.sqrt(1.0 + slope * slope)
        nx, nz = ct / nlen, st / nlen
        ny     = slope / nlen

        u = (i / segs) * tex_sx

        # Bottom vertex
        glNormal3f(nx, ny, nz)
        glTexCoord2f(u, 0.0)
        glVertex3f(cx + r_bot * ct, cy, cz + r_bot * st)

        # Top vertex
        glNormal3f(nx, ny, nz)
        glTexCoord2f(u, tex_sy)
        glVertex3f(cx + r_top * ct, cy + height, cz + r_top * st)
    glEnd()


def gl_draw_disk(cx, cy, cz, r, segs, nx=0.0, ny=1.0, nz=0.0):
    """Draw a filled circle / disk (GL_TRIANGLE_FAN) on a given plane."""
    from OpenGL.GL import glBegin, glEnd, glVertex3f, glNormal3f, glTexCoord2f
    from OpenGL.GL import GL_TRIANGLE_FAN

    glNormal3f(nx, ny, nz)
    glBegin(GL_TRIANGLE_FAN)
    glTexCoord2f(0.5, 0.5)
    glVertex3f(cx, cy, cz)
    for i in range(segs + 1):
        theta = 2.0 * math.pi * i / segs
        ct, st = math.cos(theta), math.sin(theta)
        glTexCoord2f(0.5 + 0.5 * ct, 0.5 + 0.5 * st)
        glVertex3f(cx + r * ct, cy, cz + r * st)
    glEnd()


def gl_draw_cone(cx, cy, cz, r_base, height, segs):
    """Draw a cone: base at (cx,cy,cz), apex at (cx, cy+height, cz)."""
    from OpenGL.GL import glBegin, glEnd, glVertex3f, glNormal3f, glTexCoord2f
    from OpenGL.GL import GL_TRIANGLES

    slope_ny = r_base / math.sqrt(r_base**2 + height**2)

    glBegin(GL_TRIANGLES)
    for i in range(segs):
        a0 = 2.0 * math.pi * i / segs
        a1 = 2.0 * math.pi * (i + 1) / segs
        ct0, st0 = math.cos(a0), math.sin(a0)
        ct1, st1 = math.cos(a1), math.sin(a1)

        # Apex
        glNormal3f(0.0, 1.0, 0.0)
        glTexCoord2f(0.5, 1.0)
        glVertex3f(cx, cy + height, cz)

        glNormal3f(ct1 / math.sqrt(1 + slope_ny**2), slope_ny, st1 / math.sqrt(1 + slope_ny**2))
        glTexCoord2f(i / segs, 0.0)
        glVertex3f(cx + r_base * ct1, cy, cz + r_base * st1)

        glNormal3f(ct0 / math.sqrt(1 + slope_ny**2), slope_ny, st0 / math.sqrt(1 + slope_ny**2))
        glTexCoord2f((i + 1) / segs, 0.0)
        glVertex3f(cx + r_base * ct0, cy, cz + r_base * st0)
    glEnd()


def gl_draw_dome(cx, cy, cz, radius, stacks, slices, inward=False, y_scale=1.0):
    """
    Draw a hemisphere dome shell.
    inward=True flips normals to face inward (for interior rendering).
    y_scale < 1.0 slightly flattens the dome.

    Vertex order per strip:
      exterior (inward=False): phi1 then phi0  → CCW from outside (correct front-face)
      interior (inward=True):  phi0 then phi1  → CCW from inside  (correct front-face)
    """
    from OpenGL.GL import glBegin, glEnd, glVertex3f, glNormal3f, glTexCoord2f
    from OpenGL.GL import GL_TRIANGLE_STRIP

    sign = -1.0 if inward else 1.0

    for i in range(stacks):
        phi0 = math.pi * 0.5 * i / stacks
        phi1 = math.pi * 0.5 * (i + 1) / stacks

        # Exterior: emit equator-side vertex first so triangles wind CCW from outside.
        # Interior: emit apex-side vertex first so triangles wind CCW from inside.
        phi_pair = (phi0, phi1) if inward else (phi1, phi0)

        glBegin(GL_TRIANGLE_STRIP)
        for j in range(slices + 1):
            theta = 2.0 * math.pi * j / slices

            for phi in phi_pair:
                sp, cp = math.sin(phi), math.cos(phi)
                st, ct = math.sin(theta), math.cos(theta)

                nx = sign * sp * ct
                ny = sign * cp
                nz = sign * sp * st

                x = cx + radius * sp * ct
                y = cy + radius * cp * y_scale
                z = cz + radius * sp * st

                u = j / slices
                v = phi / (math.pi * 0.5)

                glNormal3f(nx, ny, nz)
                glTexCoord2f(u, v)
                glVertex3f(x, y, z)
        glEnd()


def gl_draw_semi_dome(cx, cy, cz, radius, stacks, slices,
                      angle_start_deg=0, angle_end_deg=180,
                      inward=False, y_scale=1.0):
    """
    Draw a partial dome shell spanning [angle_start_deg, angle_end_deg]
    in azimuth, phi from 0 (apex) to pi/2 (equator).
    """
    from OpenGL.GL import glBegin, glEnd, glVertex3f, glNormal3f, glTexCoord2f
    from OpenGL.GL import GL_TRIANGLE_STRIP

    sign = -1.0 if inward else 1.0
    a0 = math.radians(angle_start_deg)
    a1 = math.radians(angle_end_deg)

    for i in range(stacks):
        phi0 = math.pi * 0.5 * i / stacks
        phi1 = math.pi * 0.5 * (i + 1) / stacks

        phi_pair = (phi0, phi1) if inward else (phi1, phi0)

        glBegin(GL_TRIANGLE_STRIP)
        for j in range(slices + 1):
            theta = a0 + (a1 - a0) * j / slices

            for phi in phi_pair:
                sp, cp = math.sin(phi), math.cos(phi)
                st, ct = math.sin(theta), math.cos(theta)

                nx = sign * sp * ct
                ny = sign * cp
                nz = sign * sp * st

                x = cx + radius * sp * ct
                y = cy + radius * cp * y_scale
                z = cz + radius * sp * st

                u = (theta - a0) / (a1 - a0)
                v = phi / (math.pi * 0.5)

                glNormal3f(nx, ny, nz)
                glTexCoord2f(u, v)
                glVertex3f(x, y, z)
        glEnd()


def gl_draw_box(x0, y0, z0, x1, y1, z1, tex_scale=5.0):
    """Draw an axis-aligned box with normals and tiled texcoords."""
    from OpenGL.GL import glBegin, glEnd, glVertex3f, glNormal3f, glTexCoord2f, GL_QUADS

    def face(verts, n, uw, uh):
        glNormal3f(*n)
        glBegin(GL_QUADS)
        glTexCoord2f(0, 0);                     glVertex3f(*verts[0])
        glTexCoord2f(uw / tex_scale, 0);        glVertex3f(*verts[1])
        glTexCoord2f(uw / tex_scale, uh / tex_scale); glVertex3f(*verts[2])
        glTexCoord2f(0, uh / tex_scale);        glVertex3f(*verts[3])
        glEnd()

    dx, dy, dz = x1 - x0, y1 - y0, z1 - z0

    face([(x0,y0,z1),(x1,y0,z1),(x1,y1,z1),(x0,y1,z1)], (0,0,1),  dx, dy)
    face([(x1,y0,z0),(x0,y0,z0),(x0,y1,z0),(x1,y1,z0)], (0,0,-1), dx, dy)
    face([(x1,y0,z1),(x1,y0,z0),(x1,y1,z0),(x1,y1,z1)], (1,0,0),  dz, dy)
    face([(x0,y0,z0),(x0,y0,z1),(x0,y1,z1),(x0,y1,z0)], (-1,0,0), dz, dy)
    face([(x0,y1,z0),(x0,y1,z1),(x1,y1,z1),(x1,y1,z0)], (0,1,0),  dz, dx)
    face([(x0,y0,z1),(x0,y0,z0),(x1,y0,z0),(x1,y0,z1)], (0,-1,0), dz, dx)


def gl_draw_arch(cx, cy, cz, inner_r, outer_r, thickness,
                 angle_start=0, angle_end=180, segs=18,
                 axis='xz'):
    """
    Draw a thick masonry arch ring (like a Roman arch) as a GL_QUADS strip.

    cx, cy, cz   — centre of the arch's circle
    inner_r      — inner radius of arch ring
    outer_r      — outer radius of arch ring
    arch_h       — half-thickness in the axis perpendicular to the arch plane
    angle_start/end — sweep angles in degrees (default: 0=right → 180=left,
                       i.e. a semicircular arch rising in Y)
    axis='xz'    — arch ring lies in the XZ plane (arch rises in X or Z)
    """
    from OpenGL.GL import glBegin, glEnd, glVertex3f, glNormal3f, glTexCoord2f
    from OpenGL.GL import GL_QUADS

    steps = max(2, segs)
    half_t = thickness / 2.0

    for k in range(steps):
        a0 = math.radians(angle_start + (angle_end - angle_start) * k / steps)
        a1 = math.radians(angle_start + (angle_end - angle_start) * (k + 1) / steps)

        # arch lying in X-Y plane (arch rises in Y, spans in X)
        xi0, yi0 = cx + inner_r * math.cos(a0), cy + inner_r * math.sin(a0)
        xi1, yi1 = cx + inner_r * math.cos(a1), cy + inner_r * math.sin(a1)
        xo0, yo0 = cx + outer_r * math.cos(a0), cy + outer_r * math.sin(a0)
        xo1, yo1 = cx + outer_r * math.cos(a1), cy + outer_r * math.sin(a1)

        # Front face
        glNormal3f(0, 0, 1)
        glBegin(GL_QUADS)
        glTexCoord2f(k / steps, 0);       glVertex3f(xi0, yi0, cz + half_t)
        glTexCoord2f((k+1)/steps, 0);     glVertex3f(xi1, yi1, cz + half_t)
        glTexCoord2f((k+1)/steps, 1);     glVertex3f(xo1, yo1, cz + half_t)
        glTexCoord2f(k / steps, 1);       glVertex3f(xo0, yo0, cz + half_t)
        glEnd()

        # Back face
        glNormal3f(0, 0, -1)
        glBegin(GL_QUADS)
        glTexCoord2f(k / steps, 0);       glVertex3f(xi0, yi0, cz - half_t)
        glTexCoord2f(k / steps, 1);       glVertex3f(xo0, yo0, cz - half_t)
        glTexCoord2f((k+1)/steps, 1);     glVertex3f(xo1, yo1, cz - half_t)
        glTexCoord2f((k+1)/steps, 0);     glVertex3f(xi1, yi1, cz - half_t)
        glEnd()

        # Outer extrados
        mid_nx0 = math.cos(a0); mid_ny0 = math.sin(a0)
        mid_nx1 = math.cos(a1); mid_ny1 = math.sin(a1)
        glBegin(GL_QUADS)
        glNormal3f(mid_nx0, mid_ny0, 0)
        glTexCoord2f(0, 0); glVertex3f(xo0, yo0, cz + half_t)
        glTexCoord2f(1, 0); glVertex3f(xo0, yo0, cz - half_t)
        glNormal3f(mid_nx1, mid_ny1, 0)
        glTexCoord2f(1, 1); glVertex3f(xo1, yo1, cz - half_t)
        glTexCoord2f(0, 1); glVertex3f(xo1, yo1, cz + half_t)
        glEnd()

        # Inner intrados (soffit)
        glBegin(GL_QUADS)
        glNormal3f(-mid_nx0, -mid_ny0, 0)
        glTexCoord2f(0, 0); glVertex3f(xi0, yi0, cz + half_t)
        glTexCoord2f(0, 1); glVertex3f(xi0, yi0, cz - half_t)
        glNormal3f(-mid_nx1, -mid_ny1, 0)
        glTexCoord2f(1, 1); glVertex3f(xi1, yi1, cz - half_t)
        glTexCoord2f(1, 0); glVertex3f(xi1, yi1, cz + half_t)
        glEnd()


def gl_draw_octagonal_column(cx, cy_base, cz, r_bot, r_top, height, segs=8):
    """
    Draw a tapered octagonal prism aligned on +Y.
    Used for minaret shafts.
    """
    from OpenGL.GL import glBegin, glEnd, glVertex3f, glNormal3f, glTexCoord2f, GL_QUADS

    angles = [2.0 * math.pi * i / segs for i in range(segs + 1)]

    for i in range(segs):
        a0, a1 = angles[i], angles[i + 1]
        a_mid  = (a0 + a1) / 2.0

        # Face normal (outward, perpendicular to face)
        nx = math.cos(a_mid)
        nz = math.sin(a_mid)

        x0_b = cx + r_bot * math.cos(a0); z0_b = cz + r_bot * math.sin(a0)
        x1_b = cx + r_bot * math.cos(a1); z1_b = cz + r_bot * math.sin(a1)
        x0_t = cx + r_top * math.cos(a0); z0_t = cz + r_top * math.sin(a0)
        x1_t = cx + r_top * math.cos(a1); z1_t = cz + r_top * math.sin(a1)

        glNormal3f(nx, 0.0, nz)
        glBegin(GL_QUADS)
        glTexCoord2f(0.0, 0.0); glVertex3f(x0_b, cy_base,          z0_b)
        glTexCoord2f(1.0, 0.0); glVertex3f(x1_b, cy_base,          z1_b)
        glTexCoord2f(1.0, 1.0); glVertex3f(x1_t, cy_base + height, z1_t)
        glTexCoord2f(0.0, 1.0); glVertex3f(x0_t, cy_base + height, z0_t)
        glEnd()


def gl_draw_ring(cx, cy, cz, inner_r, outer_r, segs=32):
    """Draw a flat annular ring (donut cross-section) in the XZ plane."""
    from OpenGL.GL import glBegin, glEnd, glVertex3f, glNormal3f, glTexCoord2f, GL_QUADS

    glNormal3f(0, 1, 0)
    glBegin(GL_QUADS)
    for i in range(segs):
        a0 = 2.0 * math.pi * i / segs
        a1 = 2.0 * math.pi * (i + 1) / segs
        c0, s0 = math.cos(a0), math.sin(a0)
        c1, s1 = math.cos(a1), math.sin(a1)

        glTexCoord2f(0.5 + 0.5 * c0, 0.5 + 0.5 * s0)
        glVertex3f(cx + inner_r * c0, cy, cz + inner_r * s0)
        glTexCoord2f(0.5 + 0.5 * c1, 0.5 + 0.5 * s1)
        glVertex3f(cx + inner_r * c1, cy, cz + inner_r * s1)
        glTexCoord2f(0.5 + 0.5 * c1, 0.5 + 0.5 * s1)
        glVertex3f(cx + outer_r * c1, cy, cz + outer_r * s1)
        glTexCoord2f(0.5 + 0.5 * c0, 0.5 + 0.5 * s0)
        glVertex3f(cx + outer_r * c0, cy, cz + outer_r * s0)
    glEnd()


def gl_draw_quad(p0, p1, p2, p3, nx, ny, nz, u0=0, v0=0, u1=1, v1=1):
    """Draw a textured quad with a single flat normal."""
    from OpenGL.GL import glBegin, glEnd, glVertex3f, glNormal3f, glTexCoord2f, GL_QUADS

    glNormal3f(nx, ny, nz)
    glBegin(GL_QUADS)
    glTexCoord2f(u0, v0); glVertex3f(*p0)
    glTexCoord2f(u1, v0); glVertex3f(*p1)
    glTexCoord2f(u1, v1); glVertex3f(*p2)
    glTexCoord2f(u0, v1); glVertex3f(*p3)
    glEnd()


# ============================================================
# Legacy Mesh primitive constructors (kept for renderer compat)
# ============================================================

def create_box(name, x_min, y_min, z_min, x_max, y_max, z_max,
               texture_name='stone', tex_scale=5.0):
    """Create an axis-aligned box Mesh (24 verts, 12 triangles)."""
    mesh = Mesh(name)
    mesh.texture_name = texture_name

    dx = abs(x_max - x_min)
    dy = abs(y_max - y_min)
    dz = abs(z_max - z_min)

    def add_face(v0, v1, v2, v3, normal, fw, fh):
        b = len(mesh.vertices)
        mesh.vertices.extend([v0, v1, v2, v3])
        mesh.normals.extend([normal] * 4)
        mesh.texcoords.extend([(0,0),(fw/tex_scale,0),(fw/tex_scale,fh/tex_scale),(0,fh/tex_scale)])
        mesh.indices.extend([(b,b+1,b+2),(b,b+2,b+3)])

    add_face((x_min,y_min,z_max),(x_max,y_min,z_max),(x_max,y_max,z_max),(x_min,y_max,z_max),(0,0,1),dx,dy)
    add_face((x_max,y_min,z_min),(x_min,y_min,z_min),(x_min,y_max,z_min),(x_max,y_max,z_min),(0,0,-1),dx,dy)
    add_face((x_max,y_min,z_max),(x_max,y_min,z_min),(x_max,y_max,z_min),(x_max,y_max,z_max),(1,0,0),dz,dy)
    add_face((x_min,y_min,z_min),(x_min,y_min,z_max),(x_min,y_max,z_max),(x_min,y_max,z_min),(-1,0,0),dz,dy)
    add_face((x_min,y_max,z_min),(x_min,y_max,z_max),(x_max,y_max,z_max),(x_max,y_max,z_min),(0,1,0),dz,dx)
    add_face((x_min,y_min,z_max),(x_min,y_min,z_min),(x_max,y_min,z_min),(x_max,y_min,z_max),(0,-1,0),dz,dx)
    return mesh
