"""
fractals.py — Fractal Geometry Generation

This module implements fractal-based geometry for the project:
  - L-system trees (recursive branching patterns)
  - Sierpinski triangle (recursive triangular subdivision)
  - Koch snowflake (recursive edge subdivision)

How L-System Trees Work:
  1. Start with an axiom string (e.g., "F")
  2. Apply production rules iteratively:
     F → F[+F]F[-F]F   (each F becomes a branching pattern)
  3. Interpret the resulting string as drawing commands:
     F = draw forward, + = turn right, - = turn left,
     & = pitch down, ^ = pitch up, [ = push state, ] = pop state
  4. Collect line segments (start→end pairs) as the fractal tree

Sierpinski Triangle:
  1. Start with one triangle  
  2. Subdivide into 4 smaller triangles, remove the center
  3. Repeat recursively

Koch Snowflake:
  1. Start with a line segment
  2. Replace middle third with two sides of an equilateral triangle
  3. Repeat recursively on each new segment

Interaction with other modules:
  - hagia_sophia.py calls generate_tree() to place fractal trees
    in the courtyard around the building exterior
  - renderer.py draws tree line segments using GL_LINES
  - The fractal patterns can be used as decorative overlay geometry
"""

import math
import numpy as np
from utils import Mesh


# ============================================================
# L-System Tree
# ============================================================

def generate_lsystem_string(axiom, rules, iterations):
    """
    Apply L-system production rules iteratively.

    Each character in the axiom is replaced according to the rules
    dictionary. Characters not in the rules are kept unchanged.

    Args:
        axiom: Starting string (e.g., "F")
        rules: Dict of replacement rules (e.g., {"F": "F[+F]F[-F]F"})
        iterations: Number of times to apply the rules

    Returns:
        The final L-system string after all iterations

    Example:
        axiom = "F"
        rules = {"F": "FF+[+F-F-F]-[-F+F+F]"}
        After 1 iteration: "FF+[+F-F-F]-[-F+F+F]"
        After 2 iterations: each F is replaced again...
    """
    current = axiom
    for _ in range(iterations):
        result = []
        for ch in current:
            result.append(rules.get(ch, ch))
        current = ''.join(result)
    return current


def interpret_lsystem_3d(lsystem_string, angle_deg=25.0, length=1.0,
                         length_decay=0.7, start_pos=(0, 0, 0)):
    """
    Interpret an L-system string as 3D drawing commands.

    This creates a "turtle graphics" interpreter that walks through
    the L-system string and generates line segments.

    Commands:
        F  — Move forward by 'length' and record a line segment
        f  — Move forward without drawing
        +  — Turn right by angle (yaw)
        -  — Turn left by angle (yaw)
        &  — Pitch down by angle
        ^  — Pitch up by angle
        \\  — Roll clockwise
        /  — Roll counter-clockwise
        [  — Push current state (position + direction) onto stack
        ]  — Pop state from stack (and reduce length for branches)

    Args:
        lsystem_string: The expanded L-system string
        angle_deg: Turning angle in degrees
        length: Initial segment length
        length_decay: Length multiplier after each '[' (makes branches shorter)
        start_pos: Starting (x, y, z) position

    Returns:
        List of ((x0,y0,z0), (x1,y1,z1), depth) line segment tuples
        where depth indicates branching level (for color/thickness)
    """
    angle_rad = math.radians(angle_deg)
    segments = []

    # State: position, heading (direction vector), up, right, current_length, depth
    pos = np.array(start_pos, dtype=np.float64)
    heading = np.array([0, 1, 0], dtype=np.float64)  # Start pointing up
    right_vec = np.array([1, 0, 0], dtype=np.float64)
    up_vec = np.array([0, 0, 1], dtype=np.float64)
    current_length = length
    depth = 0

    stack = []

    def rotate_around_axis(vec, axis, ang):
        """Rodrigues' rotation formula."""
        axis = axis / (np.linalg.norm(axis) + 1e-10)
        c = math.cos(ang)
        s = math.sin(ang)
        return vec * c + np.cross(axis, vec) * s + axis * np.dot(axis, vec) * (1 - c)

    for ch in lsystem_string:
        if ch == 'F':
            new_pos = pos + heading * current_length
            segments.append((tuple(pos), tuple(new_pos), depth))
            pos = new_pos
        elif ch == 'f':
            pos = pos + heading * current_length
        elif ch == '+':
            heading = rotate_around_axis(heading, up_vec, angle_rad)
            right_vec = rotate_around_axis(right_vec, up_vec, angle_rad)
        elif ch == '-':
            heading = rotate_around_axis(heading, up_vec, -angle_rad)
            right_vec = rotate_around_axis(right_vec, up_vec, -angle_rad)
        elif ch == '&':
            heading = rotate_around_axis(heading, right_vec, angle_rad)
            up_vec = rotate_around_axis(up_vec, right_vec, angle_rad)
        elif ch == '^':
            heading = rotate_around_axis(heading, right_vec, -angle_rad)
            up_vec = rotate_around_axis(up_vec, right_vec, -angle_rad)
        elif ch == '\\':
            right_vec = rotate_around_axis(right_vec, heading, angle_rad)
            up_vec = rotate_around_axis(up_vec, heading, angle_rad)
        elif ch == '/':
            right_vec = rotate_around_axis(right_vec, heading, -angle_rad)
            up_vec = rotate_around_axis(up_vec, heading, -angle_rad)
        elif ch == '[':
            stack.append((
                pos.copy(), heading.copy(), right_vec.copy(), up_vec.copy(),
                current_length, depth,
            ))
            current_length *= length_decay
            depth += 1
        elif ch == ']':
            if stack:
                pos, heading, right_vec, up_vec, current_length, depth = stack.pop()

    return segments


def generate_tree(position, height=8.0, iterations=3):
    """
    Generate a complete fractal tree at a given position.

    Uses an L-system that produces realistic branching:
      Axiom: "F"
      Rule:  F → FF+[+F-F-F]-[-F+F+F]

    This rule creates binary branching with slight variation,
    producing natural-looking tree silhouettes.

    Args:
        position: (x, y, z) base position of the tree trunk
        height: Overall tree height scale
        iterations: Fractal recursion depth (3-4 recommended)

    Returns:
        List of line segments [(start, end, depth), ...]
    """
    axiom = "F"
    rules = {"F": "FF+[+F-F-F]-[-F+F+F]"}

    lsystem_str = generate_lsystem_string(axiom, rules, iterations)
    segment_length = height / (2.0 ** iterations)

    return interpret_lsystem_3d(
        lsystem_str,
        angle_deg=22.5,
        length=segment_length,
        length_decay=0.72,
        start_pos=position,
    )


# ============================================================
# Sierpinski Triangle
# ============================================================

def sierpinski_triangle(center, size, iterations=4):
    """
    Generate a 2D Sierpinski triangle (fractal subdivision).

    Algorithm:
      1. Start with one equilateral triangle
      2. Find the midpoints of each edge
      3. Create 3 smaller triangles (top, bottom-left, bottom-right)
      4. The center triangle is removed (hole)
      5. Recurse on each of the 3 remaining triangles

    Args:
        center: (x, y, z) center position
        size: Side length of the initial triangle
        iterations: Recursion depth

    Returns:
        List of triangle vertex triples [((x,y,z), (x,y,z), (x,y,z)), ...]
    """
    cx, cy, cz = center
    h = size * math.sqrt(3) / 2

    # Initial equilateral triangle vertices
    top = (cx, cy + h * 2 / 3, cz)
    bl = (cx - size / 2, cy - h / 3, cz)
    br = (cx + size / 2, cy - h / 3, cz)

    return _sierpinski_recurse(top, bl, br, iterations)


def _sierpinski_recurse(p1, p2, p3, depth):
    """Recursive Sierpinski subdivision."""
    if depth == 0:
        return [(p1, p2, p3)]

    # Midpoints
    m12 = tuple((np.array(p1) + np.array(p2)) / 2)
    m23 = tuple((np.array(p2) + np.array(p3)) / 2)
    m31 = tuple((np.array(p3) + np.array(p1)) / 2)

    triangles = []
    triangles.extend(_sierpinski_recurse(p1, m12, m31, depth - 1))
    triangles.extend(_sierpinski_recurse(m12, p2, m23, depth - 1))
    triangles.extend(_sierpinski_recurse(m31, m23, p3, depth - 1))

    return triangles


# ============================================================
# Koch Snowflake
# ============================================================

def koch_snowflake_points(center, size, iterations=3):
    """
    Generate Koch snowflake edge points.

    The Koch snowflake starts with an equilateral triangle and
    recursively replaces each edge's middle third with an outward
    equilateral triangle bump.

    Args:
        center: (x, y, z) center position
        size: Initial triangle side length
        iterations: Recursion depth

    Returns:
        List of (x, y, z) points forming the snowflake perimeter
    """
    cx, cy, cz = center
    h = size * math.sqrt(3) / 2

    # Initial equilateral triangle (XZ plane at height cy)
    p1 = np.array([cx, cy, cz - h * 2 / 3])
    p2 = np.array([cx - size / 2, cy, cz + h / 3])
    p3 = np.array([cx + size / 2, cy, cz + h / 3])

    edges = [(p1, p2), (p2, p3), (p3, p1)]

    for _ in range(iterations):
        new_edges = []
        for start, end in edges:
            new_edges.extend(_koch_subdivide(start, end))
        edges = new_edges

    # Collect all start points
    points = [tuple(e[0]) for e in edges]
    return points


def _koch_subdivide(p1, p2):
    """
    Subdivide one edge into 4 Koch curve segments.

    The middle third is replaced with two sides of an equilateral
    triangle pointing outward. This creates the characteristic
    snowflake bump.
    """
    d = p2 - p1
    a = p1 + d / 3
    b = p1 + d * 2 / 3

    # Peak of the equilateral triangle bump
    # Rotate d/3 by 60 degrees around the Y axis
    dx, dy, dz = d / 3
    angle = math.pi / 3
    peak = a + np.array([
        dx * math.cos(angle) - dz * math.sin(angle),
        dy,
        dx * math.sin(angle) + dz * math.cos(angle),
    ])

    return [(p1, a), (a, peak), (peak, b), (b, p2)]
