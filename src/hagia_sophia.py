"""
hagia_sophia.py — Hagia Sophia Building Geometry

This is the CORE geometry module. It procedurally constructs the
entire Hagia Sophia model using the primitive functions from utils.py.

Architecture breakdown:
  ┌─────────────────────────────────────────────┐
  │                  MAIN DOME                   │  y=30 → y=45
  │               (hemisphere r=15)              │
  ├──────┬──────────────────────────────┬───────┤
  │SEMI  │           DRUM              │ SEMI  │  y=24 → y=30
  │DOME  │     (cylinder r=16)         │ DOME  │
  │WEST  │                             │ EAST  │
  ├──────┴──────────────────────────────┴───────┤
  │              MAIN WALLS                      │  y=0 → y=24
  │   ┌──COLUMNS──┐   ┌──COLUMNS──┐             │
  │   │           │   │           │              │
  │   │   ARCHES  │   │   ARCHES  │              │
  │   └───────────┘   └───────────┘              │
  ├──────────────────────────────────────────────┤
  │              FLOOR                           │  y=0
  └──────────────────────────────────────────────┘

  MINARETS at four corners (cylinders + cones)
  BUTTRESSES on north/south exterior walls
  FRACTAL TREES in courtyard
  GROUND PLANE extends 200 units

Coordinate system:
  X = North(+) / South(-)
  Y = Up(+) / Down(-)
  Z = East(+) / West(-)
  Building centered at origin, entrance on west (-Z)

Interaction with other modules:
  - utils.py provides Mesh class and create_* primitives
  - curves.py provides Bezier arch generation
  - fractals.py provides L-system tree generation
  - renderer.py compiles these meshes into display lists
  - main.py creates a HagiaSophia instance and calls build()
"""

import math
from utils import (
    Mesh, create_box, create_cylinder, create_dome,
    create_semi_dome, create_cone, create_quad,
    WALL_HEIGHT, WALL_THICKNESS, DOME_RADIUS, DOME_BASE_HEIGHT,
    DOME_SEGMENTS, DRUM_RADIUS, DRUM_HEIGHT, DRUM_BASE,
    SEMI_DOME_RADIUS, SEMI_DOME_OFFSET, MINARET_RADIUS,
    MINARET_HEIGHT, MINARET_CAP_HEIGHT, MINARET_POSITIONS,
    COLUMN_RADIUS, COLUMN_HEIGHT, NUM_COLUMNS_PER_SIDE,
    COLUMN_SPACING, COLUMN_X_OFFSET, FLOOR_SIZE,
    BUILDING_LENGTH, BUILDING_WIDTH,
)
from curves import bezier_arch_points, generate_arch_mesh_from_points
from fractals import generate_tree, sierpinski_triangle, koch_snowflake_points


class HagiaSophia:
    """
    Complete Hagia Sophia 3D model builder.

    Usage:
        model = HagiaSophia()
        meshes, trees, fractals = model.build()
        # meshes:   list of Mesh objects for textured rendering
        # trees:    list of tree line-segment data for GL_LINES
        # fractals: dict with sierpinski and koch data for GL_LINES/GL_TRIANGLES
    """

    def __init__(self):
        self.meshes = []
        self.trees = []
        self.fractal_data = {}

    def build(self):
        """
        Construct all geometry and return renderable data.

        Building steps (in order):
          1. Ground plane and floor
          2. Main walls (N, S, E, W)
          3. Roof slabs (aisle and apse roofs)
          4. Semi-dome connection walls (fill gaps below apses)
          5. Buttresses (exterior structural support)
          6. Drum (cylindrical base for the dome)
          7. Main dome (hemisphere)
          8. Semi-domes (east and west apses)
          9. Minarets (4 corner towers with conical caps)
          10. Internal columns (two rows)
          11. Arches (Bezier curve profiles)
          12. Entrance/narthex
          13. Decorative elements
          14. Fractal trees (L-system)
          15. Fractal patterns (Sierpinski, Koch)

        Returns:
            (meshes, trees, fractal_data) tuple
        """
        print("Building Hagia Sophia geometry...")

        self._build_ground()
        print("  [OK] Ground plane")

        self._build_floor()
        print("  [OK] Interior floor")

        self._build_main_walls()
        print("  [OK] Main walls")

        self._build_roof()
        print("  [OK] Roof slabs")

        self._build_semi_dome_connections()
        print("  [OK] Semi-dome connecting walls")

        self._build_buttresses()
        print("  [OK] Buttresses")

        self._build_drum()
        print("  [OK] Drum")

        self._build_main_dome()
        print("  [OK] Main dome")

        self._build_semi_domes()
        print("  [OK] Semi-domes")

        self._build_minarets()
        print("  [OK] Minarets")

        self._build_columns()
        print("  [OK] Columns")

        self._build_arches()
        print("  [OK] Arches")

        self._build_entrance()
        print("  [OK] Entrance/narthex")

        self._build_interior_details()
        print("  [OK] Interior details")

        self._build_courtyard()
        print("  [OK] Courtyard")

        self._build_fractal_trees()
        print("  [OK] Fractal trees")

        self._build_fractal_patterns()
        print("  [OK] Fractal patterns")

        total_verts = sum(m.vertex_count() for m in self.meshes)
        total_tris = sum(m.triangle_count() for m in self.meshes)
        print(f"\nGeometry complete: {len(self.meshes)} meshes, "
              f"{total_verts} vertices, {total_tris} triangles")

        return self.meshes, self.trees, self.fractal_data

    # ============================================================
    # Ground and Floor
    # ============================================================

    def _build_ground(self):
        """Large ground plane extending around the building."""
        s = FLOOR_SIZE
        ground = create_quad(
            'ground',
            [(-s, -0.1, -s), (s, -0.1, -s), (s, -0.1, s), (-s, -0.1, s)],
            (0, 1, 0),
            texture_name='grass',
            tex_scale=10.0,
        )
        self.meshes.append(ground)

    def _build_floor(self):
        """Interior marble floor."""
        hw = BUILDING_WIDTH / 2 - WALL_THICKNESS
        hl = BUILDING_LENGTH / 2 - WALL_THICKNESS
        floor = create_quad(
            'floor',
            [(-hw, 0.01, -hl), (hw, 0.01, -hl),
             (hw, 0.01, hl), (-hw, 0.01, hl)],
            (0, 1, 0),
            texture_name='marble_floor',
            tex_scale=8.0,
        )
        self.meshes.append(floor)

    # ============================================================
    # Main Walls
    # ============================================================

    def _build_main_walls(self):
        """
        Create the four main walls of the rectangular nave.
        The west wall has an entrance opening.
        """
        hw = BUILDING_WIDTH / 2
        hl = BUILDING_LENGTH / 2
        t = WALL_THICKNESS
        h = WALL_HEIGHT

        # North wall (full, x = +hw-t to +hw)
        self.meshes.append(create_box(
            'north_wall', hw - t, 0, -hl, hw, h, hl,
            texture_name='stone', tex_scale=8.0,
        ))

        # South wall (full, x = -hw to -hw+t)
        self.meshes.append(create_box(
            'south_wall', -hw, 0, -hl, -hw + t, h, hl,
            texture_name='stone', tex_scale=8.0,
        ))

        # East wall (full)
        self.meshes.append(create_box(
            'east_wall', -hw, 0, hl - t, hw, h, hl,
            texture_name='stone', tex_scale=8.0,
        ))

        # West wall — split into two sections with entrance gap in center
        entrance_half_w = 6.0  # 12m wide entrance
        entrance_h = 14.0      # 14m tall entrance

        # West wall left section
        self.meshes.append(create_box(
            'west_wall_left', -hw, 0, -hl, -entrance_half_w, h, -hl + t,
            texture_name='stone', tex_scale=8.0,
        ))
        # West wall right section
        self.meshes.append(create_box(
            'west_wall_right', entrance_half_w, 0, -hl, hw, h, -hl + t,
            texture_name='stone', tex_scale=8.0,
        ))
        # West wall above entrance
        self.meshes.append(create_box(
            'west_wall_top', -entrance_half_w, entrance_h, -hl,
            entrance_half_w, h, -hl + t,
            texture_name='stone', tex_scale=8.0,
        ))

        # Upper walls / clerestory (above main wall, below drum)
        upper_h = DRUM_BASE + DRUM_HEIGHT
        upper_t = t * 0.7
        self.meshes.append(create_box(
            'upper_north', hw - upper_t, h, -hl * 0.5,
            hw, upper_h, hl * 0.5,
            texture_name='stone', tex_scale=6.0,
        ))
        self.meshes.append(create_box(
            'upper_south', -hw, h, -hl * 0.5,
            -hw + upper_t, upper_h, hl * 0.5,
            texture_name='stone', tex_scale=6.0,
        ))

    # ============================================================
    # Buttresses
    # ============================================================

    def _build_buttresses(self):
        """
        External flying buttresses on north and south walls.
        These support the weight of the dome and walls.
        """
        hw = BUILDING_WIDTH / 2
        h = WALL_HEIGHT

        # North buttresses (4 evenly spaced)
        for i in range(4):
            z = -25 + i * 16
            self.meshes.append(create_box(
                f'buttress_n_{i}', hw, 0, z - 2, hw + 5, h * 0.8, z + 2,
                texture_name='stone', tex_scale=4.0,
            ))
            # Sloped top
            self.meshes.append(create_box(
                f'buttress_n_top_{i}', hw, h * 0.7, z - 1.5,
                hw + 3, h, z + 1.5,
                texture_name='stone', tex_scale=4.0,
            ))

        # South buttresses (mirror)
        for i in range(4):
            z = -25 + i * 16
            self.meshes.append(create_box(
                f'buttress_s_{i}', -hw - 5, 0, z - 2, -hw, h * 0.8, z + 2,
                texture_name='stone', tex_scale=4.0,
            ))
            self.meshes.append(create_box(
                f'buttress_s_top_{i}', -hw - 3, h * 0.7, z - 1.5,
                -hw, h, z + 1.5,
                texture_name='stone', tex_scale=4.0,
            ))

    # ============================================================
    # Drum (cylindrical base for the dome)
    # ============================================================

    def _build_drum(self):
        """
        Cylindrical drum that transitions from the square walls
        to the circular dome base. Contains windows.
        """
        drum = create_cylinder(
            'drum', 0, DRUM_BASE, 0,
            DRUM_RADIUS, DRUM_HEIGHT,
            segments=DOME_SEGMENTS,
            texture_name='stone', tex_scale=6.0,
        )
        self.meshes.append(drum)

        # Window simulation: lighter colored bands on the drum
        # (Real windows would require more complex geometry)
        window_drum = create_cylinder(
            'drum_windows', 0, DRUM_BASE + 1, 0,
            DRUM_RADIUS + 0.1, DRUM_HEIGHT - 2,
            segments=DOME_SEGMENTS,
            texture_name='marble_white', tex_scale=3.0,
        )
        self.meshes.append(window_drum)

    # ============================================================
    # Main Dome
    # ============================================================

    def _build_main_dome(self):
        """
        The iconic hemisphere dome — heart of the Hagia Sophia.
        Rendered with gold mosaic texture on the interior.
        """
        dome = create_dome(
            'main_dome',
            0, DOME_BASE_HEIGHT, 0,
            DOME_RADIUS,
            segments=DOME_SEGMENTS,
            texture_name='gold_mosaic',
        )
        self.meshes.append(dome)

    # ============================================================
    # Semi-Domes
    # ============================================================

    def _build_semi_domes(self):
        """
        Two large half-domes on the east and west sides.
        They extend the vaulted space and buttress the main dome.
        """
        # East semi-dome (extends toward +Z, opens toward center)
        east_sd = create_semi_dome(
            'semi_dome_east',
            0, DRUM_BASE, SEMI_DOME_OFFSET,
            SEMI_DOME_RADIUS,
            angle_deg=90,  # extends in +Z direction
            segments=DOME_SEGMENTS,
            texture_name='gold_mosaic',
        )
        self.meshes.append(east_sd)

        # West semi-dome (extends toward -Z)
        west_sd = create_semi_dome(
            'semi_dome_west',
            0, DRUM_BASE, -SEMI_DOME_OFFSET,
            SEMI_DOME_RADIUS,
            angle_deg=270,
            segments=DOME_SEGMENTS,
            texture_name='gold_mosaic',
        )
        self.meshes.append(west_sd)

        # Smaller quarter-domes at corners of semi-domes
        quarter_r = 7.0
        quarter_positions = [
            ('quarter_ne', 15, DRUM_BASE - 4, SEMI_DOME_OFFSET + 8, 45),
            ('quarter_se', -15, DRUM_BASE - 4, SEMI_DOME_OFFSET + 8, 135),
            ('quarter_nw', 15, DRUM_BASE - 4, -SEMI_DOME_OFFSET - 8, 315),
            ('quarter_sw', -15, DRUM_BASE - 4, -SEMI_DOME_OFFSET - 8, 225),
        ]
        for name, x, y, z, angle in quarter_positions:
            # The top curved shell
            qd = create_semi_dome(
                name, x, y, z, quarter_r,
                angle_deg=angle, segments=24,
                texture_name='gold_mosaic',
            )
            self.meshes.append(qd)
            
            # The cylindrical wall supporting the quarter dome, down to the ground
            qd_base = create_cylinder(
                f'{name}_base', x, 0, z, quarter_r, y,
                segments=24, texture_name='stone', tex_scale=4.0
            )
            self.meshes.append(qd_base)

    # ============================================================
    # Minarets
    # ============================================================

    def _build_minarets(self):
        """
        Four tall minarets at the building corners.
        Each consists of a tall cylinder shaft, conical cap,
        and decorative balcony rings.
        """
        for i, (mx, my, mz) in enumerate(MINARET_POSITIONS):
            # Main shaft
            shaft = create_cylinder(
                f'minaret_shaft_{i}', mx, my, mz,
                MINARET_RADIUS, MINARET_HEIGHT,
                segments=24,
                texture_name='dark_stone', tex_scale=4.0,
            )
            self.meshes.append(shaft)

            # Conical cap
            cap = create_cone(
                f'minaret_cap_{i}', mx, my + MINARET_HEIGHT, mz,
                MINARET_RADIUS * 1.2, MINARET_CAP_HEIGHT,
                segments=24,
                texture_name='dark_stone',
            )
            self.meshes.append(cap)

            # Balcony rings (wider cylinders at certain heights)
            for bh in [MINARET_HEIGHT * 0.4, MINARET_HEIGHT * 0.65,
                       MINARET_HEIGHT * 0.85]:
                balcony = create_cylinder(
                    f'minaret_balcony_{i}_{int(bh)}',
                    mx, my + bh, mz,
                    MINARET_RADIUS * 1.8, 1.5,
                    segments=16,
                    texture_name='stone', tex_scale=2.0,
                )
                self.meshes.append(balcony)

            # Base (wider at the bottom)
            base = create_cylinder(
                f'minaret_base_{i}', mx, my, mz,
                MINARET_RADIUS * 2.0, 5.0,
                segments=20,
                texture_name='stone', tex_scale=3.0,
            )
            self.meshes.append(base)

    # ============================================================
    # Internal Columns
    # ============================================================

    def _build_columns(self):
        """
        Two rows of columns supporting the gallery level.
        Columns are smooth cylinders with marble texture.
        """
        for side in [-1, 1]:  # North and South rows
            for i in range(NUM_COLUMNS_PER_SIDE):
                z = -20 + i * COLUMN_SPACING
                x = side * COLUMN_X_OFFSET

                # Column shaft
                col = create_cylinder(
                    f'column_{side}_{i}', x, 0, z,
                    COLUMN_RADIUS, COLUMN_HEIGHT,
                    segments=20,
                    texture_name='marble_white', tex_scale=3.0,
                )
                self.meshes.append(col)

                # Column capital (wider top)
                cap = create_cylinder(
                    f'column_cap_{side}_{i}', x, COLUMN_HEIGHT, z,
                    COLUMN_RADIUS * 1.6, 1.0,
                    segments=16,
                    texture_name='marble_white', tex_scale=2.0,
                )
                self.meshes.append(cap)

                # Column base (wider bottom)
                base = create_cylinder(
                    f'column_base_{side}_{i}', x, 0, z,
                    COLUMN_RADIUS * 1.5, 0.8,
                    segments=16,
                    texture_name='marble_white', tex_scale=2.0,
                )
                self.meshes.append(base)

    # ============================================================
    # Arches (using Bezier Curves)
    # ============================================================

    def _build_arches(self):
        """
        Pointed arches between columns — created using Bezier curves.
        These demonstrate the 'Curves' topic from the course.
        """
        arch_top = COLUMN_HEIGHT + 2.0

        for side in [-1, 1]:
            x = side * COLUMN_X_OFFSET
            for i in range(NUM_COLUMNS_PER_SIDE - 1):
                z_start = -20 + i * COLUMN_SPACING
                z_end = z_start + COLUMN_SPACING

                # Arch profile in the XY plane, extruded in Z
                # Start point (on top of left column)
                start = (x, COLUMN_HEIGHT, z_start)
                # Apex (halfway between columns, higher up)
                apex = (x, arch_top, (z_start + z_end) / 2)
                # End point (on top of right column)
                end = (x, COLUMN_HEIGHT, z_end)

                arch_pts = bezier_arch_points(start, apex, end, num_points=16)
                arch_mesh = generate_arch_mesh_from_points(
                    f'arch_{side}_{i}', arch_pts,
                    depth=0.8, width=1.0,
                    texture_name='stone',
                )
                self.meshes.append(arch_mesh)

        # Main entrance arch
        hl = BUILDING_LENGTH / 2
        entrance_arch_pts = bezier_arch_points(
            (-6, 0, -hl + WALL_THICKNESS),
            (0, 14, -hl + WALL_THICKNESS),
            (6, 0, -hl + WALL_THICKNESS),
            num_points=24,
        )
        entrance_arch = generate_arch_mesh_from_points(
            'entrance_arch', entrance_arch_pts,
            depth=WALL_THICKNESS, width=1.2,
            texture_name='marble_white',
        )
        self.meshes.append(entrance_arch)

    # ============================================================
    # Entrance / Narthex
    # ============================================================

    def _build_entrance(self):
        """
        Western entrance vestibule (narthex).
        A smaller rectangular structure in front of the main entrance.
        """
        hl = BUILDING_LENGTH / 2
        narthex_depth = 8.0
        narthex_h = 12.0

        # Narthex side walls
        self.meshes.append(create_box(
            'narthex_north', 6, 0, -hl - narthex_depth, 8, narthex_h, -hl,
            texture_name='stone', tex_scale=4.0,
        ))
        self.meshes.append(create_box(
            'narthex_south', -8, 0, -hl - narthex_depth, -6, narthex_h, -hl,
            texture_name='stone', tex_scale=4.0,
        ))
        # Narthex roof
        self.meshes.append(create_box(
            'narthex_roof', -8, narthex_h, -hl - narthex_depth,
            8, narthex_h + 1, -hl,
            texture_name='stone', tex_scale=4.0,
        ))
        # Narthex floor
        narthex_floor = create_quad(
            'narthex_floor',
            [(-8, 0.01, -hl - narthex_depth), (8, 0.01, -hl - narthex_depth),
             (8, 0.01, -hl), (-8, 0.01, -hl)],
            (0, 1, 0),
            texture_name='marble_floor', tex_scale=4.0,
        )
        self.meshes.append(narthex_floor)

    # ============================================================
    # Interior Details
    # ============================================================

    def _build_interior_details(self):
        """
        Simplified interior decorative elements:
        - Mihrab niche (apse on the east wall)
        - Chandelier mount point (geometry for animation)
        - Gallery railings
        """
        # Mihrab niche — a small semi-dome on the east interior wall
        hw = BUILDING_WIDTH / 2
        hl = BUILDING_LENGTH / 2
        mihrab = create_semi_dome(
            'mihrab', 0, 2, hl - WALL_THICKNESS - 1,
            3.0, angle_deg=90, segments=16,
            texture_name='gold_mosaic',
        )
        self.meshes.append(mihrab)

        # Mihrab frame
        self.meshes.append(create_box(
            'mihrab_frame_left', -3.5, 0, hl - WALL_THICKNESS - 0.5,
            -3.0, 8, hl - WALL_THICKNESS + 0.5,
            texture_name='marble_white', tex_scale=2.0,
        ))
        self.meshes.append(create_box(
            'mihrab_frame_right', 3.0, 0, hl - WALL_THICKNESS - 0.5,
            3.5, 8, hl - WALL_THICKNESS + 0.5,
            texture_name='marble_white', tex_scale=2.0,
        ))

        # Gallery floor (elevated platform on north and south sides)
        gallery_h = 10.0
        gallery_depth = 8.0
        for side_name, x_start, x_end in [
            ('gallery_north', hw - WALL_THICKNESS - gallery_depth,
             hw - WALL_THICKNESS),
            ('gallery_south', -hw + WALL_THICKNESS,
             -hw + WALL_THICKNESS + gallery_depth),
        ]:
            gallery_floor = create_quad(
                side_name,
                [(x_start, gallery_h, -hl + WALL_THICKNESS),
                 (x_end, gallery_h, -hl + WALL_THICKNESS),
                 (x_end, gallery_h, hl - WALL_THICKNESS),
                 (x_start, gallery_h, hl - WALL_THICKNESS)],
                (0, 1, 0),
                texture_name='marble_white', tex_scale=6.0,
            )
            self.meshes.append(gallery_floor)

        # Chandelier base cylinder (will be animated in animation.py)
        chandelier_base = create_cylinder(
            'chandelier_mount', 0, DOME_BASE_HEIGHT - 2, 0,
            0.3, 2.0, segments=8,
            texture_name='gold_mosaic', tex_scale=1.0,
        )
        self.meshes.append(chandelier_base)

    # ============================================================
    # Courtyard
    # ============================================================

    def _build_courtyard(self):
        """
        Courtyard area in front of the entrance (west side).
        Includes a central fountain and pathways.
        """
        hl = BUILDING_LENGTH / 2

        # Stone pathway to entrance
        path = create_quad(
            'entrance_path',
            [(-4, 0.02, -hl - 8), (4, 0.02, -hl - 8),
             (4, 0.02, -hl - 40), (-4, 0.02, -hl - 40)],
            (0, 1, 0),
            texture_name='stone', tex_scale=4.0,
        )
        self.meshes.append(path)

        # Fountain base (octagonal pool)
        fountain_y = 0.3
        fountain_r = 3.0
        fountain_cx, fountain_cz = 0, -hl - 25

        # Fountain rim (cylinder)
        rim = create_cylinder(
            'fountain_rim', fountain_cx, 0, fountain_cz,
            fountain_r, fountain_y,
            segments=16, texture_name='marble_white', tex_scale=2.0,
        )
        self.meshes.append(rim)

        # Fountain center pedestal
        pedestal = create_cylinder(
            'fountain_pedestal', fountain_cx, 0, fountain_cz,
            0.5, 2.0, segments=12,
            texture_name='marble_white', tex_scale=1.0,
        )
        self.meshes.append(pedestal)

        # Fountain bowl
        bowl = create_cone(
            'fountain_bowl', fountain_cx, 2.0, fountain_cz,
            1.5, 0.8, segments=12,
            texture_name='marble_white',
        )
        self.meshes.append(bowl)

        # Low courtyard walls
        for x_offset in [-20, 20]:
            self.meshes.append(create_box(
                f'courtyard_wall_{x_offset}',
                x_offset - 0.5, 0, -hl - 10,
                x_offset + 0.5, 2, -hl - 40,
                texture_name='stone', tex_scale=3.0,
            ))

    # ============================================================
    # Roof Slabs
    # ============================================================

    def _build_roof(self):
        """
        Add flat roof slabs covering the N/S aisles and the flanks
        of the east and west apses.

        Coordinate key:
          hw = inner face of N or S wall  (~33.5)
          hl = inner face of E or W wall  (~38.5)
          dr = drum radius + buffer        (~17)  — centre hole left open
          WALL_HEIGHT  = 24  (aisle/nave roof level)
          DRUM_BASE    = 30  (apse shoulder roof level)
        """
        hw   = BUILDING_WIDTH  / 2 - WALL_THICKNESS  # 33.5
        hl   = BUILDING_LENGTH / 2 - WALL_THICKNESS  # 38.5
        dr   = DRUM_RADIUS + 1                        # 17  — keep drum open
        y_lo = WALL_HEIGHT                            # 24
        y_hi = DRUM_BASE                              # 30
        sd_r = SEMI_DOME_RADIUS                       # 13
        sd_z = SEMI_DOME_OFFSET                       # 22

        # ── North aisle roof (full length of building) ──────────
        # Covers the strip between the drum and the north outer wall
        self.meshes.append(create_quad(
            'roof_north_aisle',
            [(dr, y_lo, -hl), (hw, y_lo, -hl),
             (hw, y_lo,  hl), (dr, y_lo,  hl)],
            (0, 1, 0), texture_name='stone', tex_scale=10.0,
        ))

        # ── South aisle roof ─────────────────────────────────────
        self.meshes.append(create_quad(
            'roof_south_aisle',
            [(-hw, y_lo, -hl), (-dr, y_lo, -hl),
             (-dr, y_lo,  hl), (-hw, y_lo,  hl)],
            (0, 1, 0), texture_name='stone', tex_scale=10.0,
        ))

        # ── East-apse shoulder roofs (N and S flanks of east apse)
        # Sits at DRUM_BASE (30) above the connecting walls added below
        self.meshes.append(create_quad(
            'roof_east_n',
            [(sd_r, y_hi, sd_z), (hw, y_hi, sd_z),
             (hw,   y_hi, hl),   (sd_r, y_hi, hl)],
            (0, 1, 0), texture_name='stone', tex_scale=6.0,
        ))
        self.meshes.append(create_quad(
            'roof_east_s',
            [(-hw, y_hi, sd_z), (-sd_r, y_hi, sd_z),
             (-sd_r, y_hi, hl), (-hw,   y_hi, hl)],
            (0, 1, 0), texture_name='stone', tex_scale=6.0,
        ))

        # ── West-apse shoulder roofs ─────────────────────────────
        self.meshes.append(create_quad(
            'roof_west_n',
            [(sd_r, y_hi, -hl), (hw,   y_hi, -hl),
             (hw,   y_hi, -sd_z), (sd_r, y_hi, -sd_z)],
            (0, 1, 0), texture_name='stone', tex_scale=6.0,
        ))
        self.meshes.append(create_quad(
            'roof_west_s',
            [(-hw, y_hi, -hl),   (-sd_r, y_hi, -hl),
             (-sd_r, y_hi, -sd_z), (-hw, y_hi, -sd_z)],
            (0, 1, 0), texture_name='stone', tex_scale=6.0,
        ))

    # ============================================================
    # Semi-Dome Connecting Walls
    # ============================================================

    def _build_semi_dome_connections(self):
        """
        Fill the gaps that make the semi-domes look disconnected.

        The semi-domes float at y=DRUM_BASE (30). Below them, on
        the north and south sides, there is empty air.  These
        walls fill that space so the apses look like integral
        parts of the building rather than hovering bubbles.

        For the EAST apse (semi-dome centre at z=+22, r=13):
          - The apse shell spans z = [22, 35] (back half)
          - NE wall: box covering x=[+13, hw], z=[22, hl], y=[0, 30]
          - SE wall: box covering x=[-hw, -13], z=[22, hl], y=[0, 30]

        For the WEST apse (mirror in z):
          - NW wall:  x=[+13, hw], z=[-hl, -22]
          - SW wall:  x=[-hw, -13], z=[-hl, -22]

        Central N/S piers (supports between the two apses):
          - Fill x=[dr, hw], z=[-22, +22] at height [0, 30]
            (the massive flanking piers of a real Hagia Sophia)
        """
        hw   = BUILDING_WIDTH  / 2 - WALL_THICKNESS  # 33.5
        hl   = BUILDING_LENGTH / 2 - WALL_THICKNESS  # 38.5
        dr   = DRUM_RADIUS                            # 16
        sd_r = SEMI_DOME_RADIUS                       # 13
        sd_z = SEMI_DOME_OFFSET                       # 22
        h    = DRUM_BASE                              # 30

        # ── East apse ─────────────────────────────────────────────
        # North flank wall (beside apse shell on the north side)
        self.meshes.append(create_box(
            'east_apse_n', sd_r, 0, sd_z, hw, h, hl,
            texture_name='stone', tex_scale=6.0,
        ))
        # South flank wall
        self.meshes.append(create_box(
            'east_apse_s', -hw, 0, sd_z, -sd_r, h, hl,
            texture_name='stone', tex_scale=6.0,
        ))

        # ── West apse ─────────────────────────────────────────────
        self.meshes.append(create_box(
            'west_apse_n', sd_r, 0, -hl, hw, h, -sd_z,
            texture_name='stone', tex_scale=6.0,
        ))
        self.meshes.append(create_box(
            'west_apse_s', -hw, 0, -hl, -sd_r, h, -sd_z,
            texture_name='stone', tex_scale=6.0,
        ))

        # ── Central flanking piers (N and S of main dome) ─────────
        # These fill the gap between the drum and the N/S outer walls
        # for the entire central Z span (between the two apses)
        self.meshes.append(create_box(
            'pier_north', dr, 0, -sd_z, hw, h, sd_z,
            texture_name='stone', tex_scale=8.0,
        ))
        self.meshes.append(create_box(
            'pier_south', -hw, 0, -sd_z, -dr, h, sd_z,
            texture_name='stone', tex_scale=8.0,
        ))

    # ============================================================
    # Fractal Trees (L-System)
    # ============================================================

    def _build_fractal_trees(self):
        """
        Generate fractal trees around the building exterior
        using L-system recursive branching.

        Trees are stored as line segments rather than meshes,
        because they are rendered with GL_LINES in the renderer.
        """
        tree_positions = [
            (50, 0, -40),
            (-50, 0, -40),
            (50, 0, 0),
            (-50, 0, 0),
            (50, 0, 40),
            (-50, 0, 40),
            (25, 0, -60),
            (-25, 0, -60),
        ]

        for pos in tree_positions:
            tree_segs = generate_tree(pos, height=10.0, iterations=3)
            self.trees.append(tree_segs)

    # ============================================================
    # Fractal Patterns (Sierpinski + Koch)
    # ============================================================

    def _build_fractal_patterns(self):
        """
        Generate decorative fractal patterns:
        - Sierpinski triangles on the courtyard ground
        - Koch snowflake pattern near the entrance

        These demonstrate the 'Fractals' topic from the course.
        """
        hl = BUILDING_LENGTH / 2

        # Sierpinski triangle on the ground near the entrance
        sierpinski = sierpinski_triangle(
            center=(0, 0.03, -hl - 30),
            size=8.0,
            iterations=4,
        )
        self.fractal_data['sierpinski'] = sierpinski

        # Koch snowflake pattern near the fountain
        koch = koch_snowflake_points(
            center=(0, 0.04, -hl - 25),
            size=5.0,
            iterations=3,
        )
        self.fractal_data['koch'] = koch
