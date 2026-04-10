"""
curves.py — Bezier and B-Spline Curve Utilities

This module implements parametric curve evaluation for:
  - Bezier curves (any degree)
  - B-Spline curves (cubic)
  - Arch shape generation using Bezier curves

These curves are used in the building model for:
  - Arch profiles between columns (pointed/horseshoe arches)
  - Dome profile curves
  - Minaret balcony decorations
  - Window frame shapes

How it works:
  1. Control points define the curve shape
  2. The evaluate function samples the curve at N points
  3. The resulting points can be used to create geometry
     (e.g., extruded along a path to make 3D arches)

Mathematical basis:
  - Bezier: B(t) = Σ C(n,i) * (1-t)^(n-i) * t^i * P_i
  - B-Spline: Uses basis functions with knot vector

Interaction with other modules:
  - hagia_sophia.py calls bezier_arch_points() to get arch profiles,
    then extrudes them into 3D mesh geometry
  - main.py can use curves for animated camera paths
"""

import math
import numpy as np


def bezier_point(control_points, t):
    """
    Evaluate a Bezier curve at parameter t using de Casteljau's algorithm.

    De Casteljau's algorithm recursively interpolates between control
    points until a single point remains. This is numerically stable
    and works for any number of control points (any degree).

    Args:
        control_points: List of (x, y, z) tuples — the control polygon
        t: Parameter value in [0, 1]

    Returns:
        (x, y, z) tuple — the point on the curve at parameter t
    """
    points = [np.array(p, dtype=np.float64) for p in control_points]

    # Recursive linear interpolation
    while len(points) > 1:
        new_points = []
        for i in range(len(points) - 1):
            new_points.append(points[i] * (1 - t) + points[i + 1] * t)
        points = new_points

    return tuple(points[0])


def bezier_curve(control_points, num_points=32):
    """
    Evaluate a Bezier curve at evenly spaced parameter values.

    Args:
        control_points: List of (x, y, z) control points
        num_points: Number of points to sample on the curve

    Returns:
        List of (x, y, z) tuples along the curve
    """
    return [bezier_point(control_points, t / (num_points - 1))
            for t in range(num_points)]


def bspline_basis(i, k, t, knots):
    """
    Evaluate the i-th B-spline basis function of order k at parameter t.

    Uses the Cox-de Boor recursion formula:
      N_{i,1}(t) = 1 if knots[i] <= t < knots[i+1], else 0
      N_{i,k}(t) = w1 * N_{i,k-1}(t) + w2 * N_{i+1,k-1}(t)

    Args:
        i: Basis function index
        k: Order (degree + 1)
        t: Parameter value
        knots: Knot vector

    Returns:
        float — basis function value at t
    """
    if k == 1:
        return 1.0 if knots[i] <= t < knots[i + 1] else 0.0

    d1 = knots[i + k - 1] - knots[i]
    d2 = knots[i + k] - knots[i + 1]

    w1 = ((t - knots[i]) / d1 * bspline_basis(i, k - 1, t, knots)
          if d1 > 0 else 0.0)
    w2 = ((knots[i + k] - t) / d2 * bspline_basis(i + 1, k - 1, t, knots)
          if d2 > 0 else 0.0)

    return w1 + w2


def bspline_curve(control_points, num_points=32, degree=3):
    """
    Evaluate a B-spline curve with uniform knot vector.

    B-splines provide smoother curves than Bezier for many control
    points, with local control (moving one point only affects nearby
    curve segments).

    Args:
        control_points: List of (x, y, z) control points
        num_points: Number of output points
        degree: Curve degree (3 = cubic, the most common)

    Returns:
        List of (x, y, z) points along the B-spline curve
    """
    n = len(control_points)
    order = degree + 1

    if n < order:
        return list(control_points)

    # Uniform clamped knot vector
    knots = ([0] * order +
             list(range(1, n - degree)) +
             [n - degree] * order)
    knots = [float(k) for k in knots]

    t_max = knots[-order]
    points_out = []

    for idx in range(num_points):
        t = t_max * idx / (num_points - 1)
        # Clamp to avoid edge case
        t = min(t, t_max - 1e-6)

        pt = np.zeros(3, dtype=np.float64)
        for i in range(n):
            basis = bspline_basis(i, order, t, knots)
            pt += basis * np.array(control_points[i], dtype=np.float64)

        points_out.append(tuple(pt))

    return points_out


def bezier_arch_points(start, apex, end, num_points=20):
    """
    Generate points for a pointed arch using two Bezier curves.

    A pointed arch (common in Byzantine/Islamic architecture) is formed
    by two quadratic Bezier curves meeting at the apex:
      - Left curve: start → left_control → apex
      - Right curve: apex → right_control → end

    The control points are placed to create the characteristic
    pointed shape of Byzantine arches.

    Args:
        start: (x, y, z) left base of the arch
        apex:  (x, y, z) top of the arch
        end:   (x, y, z) right base of the arch
        num_points: Total points (split between left and right halves)

    Returns:
        List of (x, y, z) points tracing the arch from start to end
    """
    s = np.array(start, dtype=np.float64)
    a = np.array(apex, dtype=np.float64)
    e = np.array(end, dtype=np.float64)

    # Control points for pointed arch shape:
    # Pull controls inward and upward for a pointed look
    mid_left = s + (a - s) * 0.5
    mid_left[1] = a[1]  # Raise to apex height

    mid_right = e + (a - e) * 0.5
    mid_right[1] = a[1]

    left_ctrl_pts = [tuple(s), tuple(mid_left), tuple(a)]
    right_ctrl_pts = [tuple(a), tuple(mid_right), tuple(e)]

    half = num_points // 2
    left_pts = bezier_curve(left_ctrl_pts, half)
    right_pts = bezier_curve(right_ctrl_pts, half)

    # Combine (skip duplicate apex point)
    return left_pts + right_pts[1:]


def generate_arch_mesh_from_points(name, arch_points, depth, width=0.5,
                                   texture_name='stone'):
    """
    Extrude arch profile points into a 3D arch mesh.

    Takes a 2D arch profile and extrudes it along the depth axis
    to create a solid arch with front and back faces.

    Args:
        name: Mesh name
        arch_points: List of (x, y, z) points defining arch profile
        depth: How deep to extrude the arch (in Z direction)
        width: Thickness of the arch band
        texture_name: Texture key

    Returns:
        Mesh with extruded arch geometry
    """
    from utils import Mesh

    mesh = Mesh(name)
    mesh.texture_name = texture_name

    n = len(arch_points)

    for i in range(n):
        px, py, pz = arch_points[i]

        # Compute normal (approximate from neighbors)
        if i == 0:
            dx = arch_points[1][0] - px
            dy = arch_points[1][1] - py
        elif i == n - 1:
            dx = px - arch_points[i - 1][0]
            dy = py - arch_points[i - 1][1]
        else:
            dx = arch_points[i + 1][0] - arch_points[i - 1][0]
            dy = arch_points[i + 1][1] - arch_points[i - 1][1]

        length = math.sqrt(dx * dx + dy * dy) + 1e-8
        # Normal perpendicular to tangent (outward)
        nx, ny = -dy / length, dx / length

        # Inner and outer edges
        inner_x = px - nx * width * 0.5
        inner_y = py - ny * width * 0.5
        outer_x = px + nx * width * 0.5
        outer_y = py + ny * width * 0.5

        u = i / n

        # Front face vertices (z = pz)
        mesh.vertices.append((inner_x, inner_y, pz))
        mesh.normals.append((0, 0, -1))
        mesh.texcoords.append((u, 0))

        mesh.vertices.append((outer_x, outer_y, pz))
        mesh.normals.append((0, 0, -1))
        mesh.texcoords.append((u, 1))

        # Back face vertices (z = pz + depth)
        mesh.vertices.append((inner_x, inner_y, pz + depth))
        mesh.normals.append((0, 0, 1))
        mesh.texcoords.append((u, 0))

        mesh.vertices.append((outer_x, outer_y, pz + depth))
        mesh.normals.append((0, 0, 1))
        mesh.texcoords.append((u, 1))

    # Connect quads between consecutive arch points
    for i in range(n - 1):
        base = i * 4

        # Front face quad (inner-outer at z=pz)
        mesh.indices.append((base, base + 1, base + 5))
        mesh.indices.append((base, base + 5, base + 4))

        # Back face quad (inner-outer at z=pz+depth)
        mesh.indices.append((base + 2, base + 6, base + 7))
        mesh.indices.append((base + 2, base + 7, base + 3))

        # Outer surface (connects outer edges front to back)
        mesh.indices.append((base + 1, base + 3, base + 7))
        mesh.indices.append((base + 1, base + 7, base + 5))

        # Inner surface
        mesh.indices.append((base, base + 4, base + 6))
        mesh.indices.append((base, base + 6, base + 2))

    return mesh
