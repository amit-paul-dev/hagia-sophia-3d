"""
hagia_sophia.py — Hagia Sophia Building Geometry (Fixed-Function OpenGL)

Each major building element is compiled into an OpenGL display list.
build(texture_manager) returns a list of display-list IDs.
The renderer calls glCallList(id) for each ID every frame.

Coordinate system (1 unit ≈ 1 metre):
  +X = North   (building width)
  +Y = Up
  +Z = East    (building length)
  Main entrance (Imperial Gate) faces West (−Z).

Construction order inside build():
  Ground & courtyard
  Exterior walls (N, S, E, W, narthex)
  Main dome shell (exterior + interior)
  Drum (exterior, 40-window cylinder)
  Semi-domes (2 main + 4 small)
  Four minarets
  Twelve buttresses
  Interior: floor, omphalion, columns, piers, great arches,
            pendentives, gallery, gallery parapet
"""

import math
from OpenGL.GL import (
    glNewList, glEndList, glCallList, glGenLists,
    glPushMatrix, glPopMatrix, glTranslatef, glRotatef, glScalef,
    glEnable, glDisable, GL_TEXTURE_2D, GL_LIGHTING,
    glBindTexture, GL_TEXTURE_2D as TEX2D,
    glBegin, glEnd, glVertex3f, glNormal3f, glTexCoord2f,
    GL_QUADS, GL_TRIANGLES, GL_TRIANGLE_FAN, GL_TRIANGLE_STRIP,
    GL_COMPILE, GL_LINES,
    glColor3f, glColor4f,
    glMaterialfv, glMaterialf,
    GL_FRONT_AND_BACK, GL_AMBIENT, GL_DIFFUSE, GL_SPECULAR,
    GL_SHININESS, GL_EMISSION,
)
from utils import (
    NAVE_LENGTH, NAVE_WIDTH, WALL_HEIGHT, WALL_THICKNESS,
    DOME_RADIUS, DOME_BASE_HEIGHT, DOME_APEX, DOME_SEGMENTS,
    DRUM_BASE, DRUM_HEIGHT, DRUM_RADIUS, DRUM_WINDOWS,
    SEMI_DOME_RADIUS, SEMI_DOME_BASE, SEMI_DOME_APEX, SEMI_DOME_OFFSET_Z,
    SMALL_DOME_RADIUS, SMALL_DOME_BASE,
    MINARET_HEIGHT, MINARET_BASE_H, MINARET_BASE_RADIUS,
    MINARET_SHAFT_R_BOT, MINARET_SHAFT_R_TOP, MINARET_SPIRE_H,
    MINARET_NECK_H, MINARET_POSITIONS, MINARET_SEREFE,
    COLUMN_R_GROUND, COLUMN_H_GROUND, COLUMN_R_GALLERY, COLUMN_H_GALLERY,
    GALLERY_FLOOR_Y, NAVE_COL_Z, NAVE_COL_X_OFFSET,
    PIER_SIZE, PIER_H, PIER_OFFSET,
    NARTHEX_DEPTH, EXONARTHEX_DEPTH, NARTHEX_H,
    COURTYARD_Z_OFFSET, COURTYARD_LENGTH, COURTYARD_WIDTH,
    FLOOR_Y, GROUND_SIZE, OMPHALION_R,
    SEG_HIGH, SEG_MED, SEG_LOW, SEG_OCT,
    set_material_marble_white, set_material_marble_green,
    set_material_porphyry, set_material_gold_mosaic,
    set_material_stone, set_material_wood,
    gl_draw_box, gl_draw_cylinder, gl_draw_dome, gl_draw_semi_dome,
    gl_draw_cone, gl_draw_disk, gl_draw_arch,
    gl_draw_octagonal_column, gl_draw_ring, gl_draw_quad,
)


class HagiaSophia:
    """
    Builds the complete Hagia Sophia model as OpenGL display lists.

    Usage::
        model = HagiaSophia(texture_manager)
        display_list_ids = model.build()
        # Pass display_list_ids to Renderer.

    The build() method must be called after GL context is initialised
    and after texture_manager.init_textures() has been called.
    """

    def __init__(self, texture_manager):
        self.tm  = texture_manager
        self.ids = []   # Accumulated display-list IDs

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def build(self):
        """
        Compile all building geometry into display lists.
        Returns list of (display_list_id, label) tuples.
        """
        print("Building Hagia Sophia geometry...")

        self._build_ground()
        self._build_trees()
        self._build_courtyard()
        self._build_exterior_walls()
        self._build_narthex()
        self._build_roof_ceiling()
        self._build_drum_exterior()
        self._build_dome_exterior()
        self._build_dome_interior()
        self._build_semi_domes()
        self._build_minarets()
        # self._build_buttresses()
        self._build_interior_floor()
        self._build_piers()
        # self._build_great_arches()
        self._build_nave_columns()
        self._build_gallery()
        self._build_pendentives()
        # self._build_small_semi_domes()

        print(f"  {len(self.ids)} display lists compiled.")
        return self.ids

    # ------------------------------------------------------------------
    # Ground and courtyard
    # ------------------------------------------------------------------

    def _build_ground(self):
        """
        Two-zone ground plane:
          1. Grass everywhere (full GROUND_SIZE × GROUND_SIZE quad)
          2. Stone pavement overdrawn at y+0.01 within 80 units of origin
        """
        lid = glGenLists(1)
        glNewList(lid, GL_COMPILE)
        glEnable(GL_TEXTURE_2D)

        s = GROUND_SIZE / 2.0
        y = FLOOR_Y

        glColor3f(1, 1, 1)   # ensure vertex color is white for shader

        # --- Outer grass zone (full ground) ---
        glMaterialfv(GL_FRONT_AND_BACK, GL_AMBIENT,  [0.08, 0.18, 0.05, 1.0])
        glMaterialfv(GL_FRONT_AND_BACK, GL_DIFFUSE,  [0.25, 0.52, 0.18, 1.0])
        glMaterialfv(GL_FRONT_AND_BACK, GL_SPECULAR, [0.04, 0.06, 0.02, 1.0])
        glMaterialf (GL_FRONT_AND_BACK, GL_SHININESS,  3.0)
        glMaterialfv(GL_FRONT_AND_BACK, GL_EMISSION, [0.0, 0.0, 0.0, 1.0])
        glBindTexture(GL_TEXTURE_2D, self.tm.get('grass'))
        scale_grass = GROUND_SIZE / 20.0   # tile 20×
        # Winding: (x0,z0),(x0,z1),(x1,z1),(x1,z0) → cross product gives +Y normal (front face up)
        glBegin(GL_QUADS)
        glNormal3f(0, 1, 0)
        glTexCoord2f(0, 0);                        glVertex3f(-s, y, -s)
        glTexCoord2f(0, scale_grass);              glVertex3f(-s, y,  s)
        glTexCoord2f(scale_grass, scale_grass);    glVertex3f( s, y,  s)
        glTexCoord2f(scale_grass, 0);              glVertex3f( s, y, -s)
        glEnd()

        # --- Stone pavement around the building (overdraws grass) ---
        set_material_stone()
        glBindTexture(GL_TEXTURE_2D, self.tm.get('stone'))
        pave = 80.0
        scale_stone = pave / 10.0
        glBegin(GL_QUADS)
        glNormal3f(0, 1, 0)
        glTexCoord2f(0, 0);                        glVertex3f(-pave, y + 0.01, -pave)
        glTexCoord2f(0, scale_stone);              glVertex3f(-pave, y + 0.01,  pave)
        glTexCoord2f(scale_stone, scale_stone);    glVertex3f( pave, y + 0.01,  pave)
        glTexCoord2f(scale_stone, 0);              glVertex3f( pave, y + 0.01, -pave)
        glEnd()

        glDisable(GL_TEXTURE_2D)
        glEndList()
        self.ids.append((lid, 'ground'))

    def _build_trees(self):
        """
        Place fractal L-system trees in the surrounding landscape.
        Trees are drawn as coloured GL_LINES segments generated by
        fractals.generate_tree(); deeper branches are lighter green.
        """
        from fractals import generate_tree

        lid = glGenLists(1)
        glNewList(lid, GL_COMPILE)
        glDisable(GL_TEXTURE_2D)
        glDisable(GL_LIGHTING)   # line segments look better unlit

        tree_positions = [
            (-90, 0, -80),  ( 90, 0, -80),
            (-90, 0,  80),  ( 90, 0,  80),
            (-110, 0,  0),  ( 110, 0,  0),
            (-70, 0, -110), ( 70, 0, -110),
            (-60, 0,  100), ( 60, 0,  100),
            (-130, 0, -40), ( 130, 0, -40),
        ]

        for pos in tree_positions:
            segments = generate_tree(pos, height=12.0, iterations=3)
            glBegin(GL_LINES)
            for (x0, y0, z0), (x1, y1, z1), depth in segments:
                t = min(1.0, depth / 5.0)
                # Trunk: dark brown; canopy tips: bright green
                glColor3f(0.28 - t * 0.08, 0.48 + t * 0.20, 0.08 + t * 0.04)
                glVertex3f(x0, y0, z0)
                glVertex3f(x1, y1, z1)
            glEnd()

        glEnable(GL_LIGHTING)
        glEnable(GL_TEXTURE_2D)
        glColor3f(1, 1, 1)   # reset colour
        glEndList()
        self.ids.append((lid, 'trees'))

    def _build_courtyard(self):
        """
        Rectangular atrium (şadırvan courtyard) in front of the western entrance.
        Paved with stone texture; a central octagonal fountain.
        """
        lid = glGenLists(1)
        glNewList(lid, GL_COMPILE)
        glEnable(GL_TEXTURE_2D)
        glBindTexture(GL_TEXTURE_2D, self.tm.get('marble_white'))
        set_material_marble_white()

        cz   = COURTYARD_Z_OFFSET
        hw   = COURTYARD_WIDTH / 2.0
        hl   = COURTYARD_LENGTH / 2.0
        y    = FLOOR_Y + 0.05
        tsc  = 5.0

        # Paved floor
        glBegin(GL_QUADS)
        glNormal3f(0, 1, 0)
        glTexCoord2f(0, 0);             glVertex3f(-hw, y, cz - hl)
        glTexCoord2f(hl / tsc, 0);      glVertex3f( hw, y, cz - hl)
        glTexCoord2f(hl / tsc, hw / tsc); glVertex3f(hw, y, cz + hl)
        glTexCoord2f(0, hw / tsc);      glVertex3f(-hw, y, cz + hl)
        glEnd()

        # Low perimeter wall (3 units high)
        glBindTexture(GL_TEXTURE_2D, self.tm.get('stone'))
        set_material_stone()
        wt = 0.8   # wall thickness
        wh = 3.0
        # North wall
        gl_draw_box(-hw, y, cz + hl - wt, hw, y + wh, cz + hl, tex_scale=4.0)
        # South wall
        gl_draw_box(-hw, y, cz - hl,      hw, y + wh, cz - hl + wt, tex_scale=4.0)
        # West wall (with gap in middle for entrance)
        gap = 4.0
        gl_draw_box(-hw, y, cz - hl + wt, -hw + wt, y + wh, cz + hl - wt, tex_scale=4.0)
        gl_draw_box( hw - wt, y, cz - hl + wt,  hw, y + wh, cz + hl - wt, tex_scale=4.0)

        # Central şadırvan (octagonal fountain basin)
        self._draw_fountain(0.0, y, cz)

        glDisable(GL_TEXTURE_2D)
        glEndList()
        self.ids.append((lid, 'courtyard'))

    def _draw_fountain(self, cx, cy, cz):
        """Octagonal marble fountain basin with 8 thin columns and a dome."""
        r_basin = 4.0
        h_basin = 0.8
        glBindTexture(GL_TEXTURE_2D, self.tm.get('marble_white'))
        set_material_marble_white()

        # Basin walls (octagonal)
        gl_draw_octagonal_column(cx, cy, cz, r_basin + 0.3, r_basin + 0.3, h_basin, segs=8)
        # Basin floor
        gl_draw_disk(cx, cy + 0.05, cz, r_basin, 8)

        # 8 thin columns
        for i in range(8):
            theta = 2 * math.pi * i / 8
            px = cx + r_basin * 0.65 * math.cos(theta)
            pz = cz + r_basin * 0.65 * math.sin(theta)
            gl_draw_cylinder(px, cy + h_basin, pz, 0.12, 0.12, 2.5, SEG_LOW)

        # Small dome on top
        glBindTexture(GL_TEXTURE_2D, self.tm.get('marble_white'))
        gl_draw_dome(cx, cy + h_basin + 2.5, cz, 1.8, 8, 16, y_scale=0.8)

    # ------------------------------------------------------------------
    # Exterior walls
    # ------------------------------------------------------------------

    def _build_exterior_walls(self):
        """
        Main rectangular nave block walls with Byzantine brick texture.
        North wall (+X), South wall (−X), East wall (+Z), West wall (−Z).
        Includes tympanum walls (above cornice to ~40 m) with arched windows.
        """
        lid = glGenLists(1)
        glNewList(lid, GL_COMPILE)
        glEnable(GL_TEXTURE_2D)
        glBindTexture(GL_TEXTURE_2D, self.tm.get('brick'))
        set_material_stone()

        hw = NAVE_WIDTH / 2.0    # ±37.5 in X
        hl = NAVE_LENGTH / 2.0   # ±37.5 in Z
        wt = WALL_THICKNESS
        wh = WALL_HEIGHT         # 25

        # ---- North wall (outer face at x = +hw) ----
        gl_draw_box(hw - wt, 0,  -hl,  hw,      wh, hl, tex_scale=8.0)

        # ---- South wall (outer face at x = −hw) ----
        gl_draw_box(-hw,     0,  -hl, -hw + wt, wh, hl, tex_scale=8.0)

        # ---- East wall (outer face at z = +hl) ----
        gl_draw_box(-hw + wt, 0,  hl - wt,  hw - wt, wh, hl,  tex_scale=8.0)

        # ---- West wall (outer face at z = −hl) ----
        gl_draw_box(-hw + wt, 0, -hl, hw - wt, wh, -hl + wt, tex_scale=8.0)

        # Arched windows on lower main walls (N and S, two rows of 7)
        # wall_base_y = 0 places rows at y≈2-8 and y≈10-16, within WALL_HEIGHT=25
        glBindTexture(GL_TEXTURE_2D, self.tm.get('stone'))
        self._draw_tympanum_windows(hw,  0, hl, side='N')
        self._draw_tympanum_windows(-hw, 0, hl, side='S')

        glDisable(GL_TEXTURE_2D)
        glEndList()
        self.ids.append((lid, 'exterior_walls'))

    def _draw_tympanum_windows(self, wall_x, wall_base_y, hl, side='N'):
        """
        Draw two rows of 7 windows on the N/S walls.
        Each window has:
          - an opaque stone border
          - a semi-transparent glass pane (sky-blue, alpha 0.38)
          - a warm golden glow on the interior face (light entering effect)
        """
        num    = 7
        win_w  = 2.5
        win_h  = 6.0
        border = 0.25
        spacing = (hl * 2 - win_w * num) / (num + 1)

        sign   = 1 if side == 'N' else -1
        face_x = wall_x + sign * 0.06   # just outside the wall face
        glow_x = wall_x - sign * 0.06   # just inside the wall face

        for row in range(2):
            y_base = wall_base_y + 2.0 + row * (win_h + 2.0)
            for i in range(num):
                z  = -hl + spacing + (win_w + spacing) * i + win_w / 2
                zL = z - win_w / 2
                zR = z + win_w / 2
                yB = y_base
                yT = y_base + win_h

                glDisable(GL_TEXTURE_2D)

                # ---- Stone border (opaque, darker masonry) ----
                glBegin(GL_QUADS)
                glNormal3f(float(sign), 0, 0)
                glColor3f(0.40, 0.35, 0.30)
                glVertex3f(face_x, yB - border, zL - border)
                glVertex3f(face_x, yB - border, zR + border)
                glVertex3f(face_x, yT + border, zR + border)
                glVertex3f(face_x, yT + border, zL - border)
                glEnd()

                # ---- Glass pane (semi-transparent sky-blue) ----
                glBegin(GL_QUADS)
                glNormal3f(float(sign), 0, 0)
                glColor4f(0.55, 0.74, 0.94, 0.38)
                glVertex3f(face_x + sign * 0.02, yB, zL)
                glVertex3f(face_x + sign * 0.02, yB, zR)
                glVertex3f(face_x + sign * 0.02, yT, zR)
                glVertex3f(face_x + sign * 0.02, yT, zL)
                glEnd()

                # ---- Interior warm glow (golden light, visible from inside) ----
                gw = win_w * 0.65
                glBegin(GL_QUADS)
                glNormal3f(float(-sign), 0, 0)
                glColor4f(0.96, 0.84, 0.52, 0.55)
                glVertex3f(glow_x, yB + win_h * 0.06, z - gw / 2)
                glVertex3f(glow_x, yB + win_h * 0.06, z + gw / 2)
                glVertex3f(glow_x, yT - win_h * 0.06, z + gw / 2)
                glVertex3f(glow_x, yT - win_h * 0.06, z - gw / 2)
                glEnd()

                glColor3f(1, 1, 1)
                glEnable(GL_TEXTURE_2D)
                glBindTexture(GL_TEXTURE_2D, self.tm.get('brick'))

    # ------------------------------------------------------------------
    # Narthex (inner + outer vestibule)
    # ------------------------------------------------------------------

    def _build_narthex(self):
        """
        Two-storey narthex on the western façade:
        - Inner narthex (esonarthex): 10 units deep
        - Outer narthex (exonarthex): 5 units deep
        Nine arched bays each, stone columns, arched openings.
        """
        lid = glGenLists(1)
        glNewList(lid, GL_COMPILE)
        glEnable(GL_TEXTURE_2D)
        glBindTexture(GL_TEXTURE_2D, self.tm.get('marble_white'))
        set_material_marble_white()

        hw   = NAVE_WIDTH / 2.0    # 37.5
        hl   = NAVE_LENGTH / 2.0   # 37.5
        wt   = WALL_THICKNESS

        # Inner narthex box
        iz0 = -hl - NARTHEX_DEPTH
        iz1 = -hl
        gl_draw_box(-hw, 0, iz0, hw, NARTHEX_H, iz1, tex_scale=6.0)

        # Outer narthex box
        oz0 = iz0 - EXONARTHEX_DEPTH
        oz1 = iz0
        glBindTexture(GL_TEXTURE_2D, self.tm.get('stone'))
        gl_draw_box(-hw, 0, oz0, hw, NARTHEX_H - 4, oz1, tex_scale=6.0)

        # Stone steps leading to narthex entrance (5 steps, full width)
        step_h = 0.3
        step_d = 0.5
        for step in range(5):
            sy0 = FLOOR_Y - (5 - step) * step_h
            sz0 = oz0 - step * step_d
            gl_draw_box(-hw, sy0, sz0, hw, sy0 + step_h, sz0 + step_d, tex_scale=4.0)

        # Narthex columns (8 per narthex bay, simplified to posts)
        glBindTexture(GL_TEXTURE_2D, self.tm.get('marble_green'))
        set_material_marble_green()
        num_cols = 8
        for i in range(num_cols + 1):
            z = -hw + (hw * 2) * i / num_cols
            # Inner narthex columns
            gl_draw_cylinder(z if abs(z) <= hw else hw * math.copysign(1, z),
                             0, iz0 + wt * 0.5, 0.45, 0.45, NARTHEX_H, SEG_LOW)
            # Outer narthex columns
            gl_draw_cylinder(z if abs(z) <= hw else hw * math.copysign(1, z),
                             0, oz0 + wt * 0.5, 0.40, 0.40, NARTHEX_H - 4, SEG_LOW)

        # Imperial Gate (central arched doorway in inner narthex)
        self._draw_imperial_gate(0.0, 0.0, iz1 - 0.1)

        # ---- Main entrance door on the outer narthex face ----
        self._draw_entrance_door(0.0, 0.0, oz0)

        glDisable(GL_TEXTURE_2D)
        glEndList()
        self.ids.append((lid, 'narthex'))

    def _draw_imperial_gate(self, cx, cy, cz):
        """
        Imperial Gate: wide arched doorway with gold mosaic lunette above.
        """
        door_w = 4.0
        door_h = 8.0
        arch_r = door_w / 2.0

        # Door jambs
        glBindTexture(GL_TEXTURE_2D, self.tm.get('marble_white'))
        set_material_marble_white()
        gl_draw_box(cx - door_w / 2 - 0.5, cy, cz - 0.3,
                    cx - door_w / 2,       cy + door_h, cz + 0.3, tex_scale=2.0)
        gl_draw_box(cx + door_w / 2,       cy, cz - 0.3,
                    cx + door_w / 2 + 0.5, cy + door_h, cz + 0.3, tex_scale=2.0)

        # Gold mosaic lunette above the arch
        glBindTexture(GL_TEXTURE_2D, self.tm.get('gold_mosaic'))
        set_material_gold_mosaic()
        # Semicircle approximated as a flat quad
        lh = 2.0
        gl_draw_quad(
            (cx - door_w / 2, cy + door_h,     cz),
            (cx + door_w / 2, cy + door_h,     cz),
            (cx + door_w / 2, cy + door_h + lh, cz),
            (cx - door_w / 2, cy + door_h + lh, cz),
            0, 0, 1
        )

    def _draw_entrance_door(self, cx, cy, cz):
        """
        Main entrance doorway on the outer narthex face.
        A large wooden double-door with stone frame and arch.
        """
        door_w = 6.0
        door_h = 10.0
        frame_t = 0.6

        # Stone door frame (left, right, top)
        glBindTexture(GL_TEXTURE_2D, self.tm.get('stone'))
        set_material_stone()
        gl_draw_box(cx - door_w/2 - frame_t, cy, cz - 0.3,
                    cx - door_w/2,            cy + door_h + frame_t, cz + 0.3,
                    tex_scale=2.0)
        gl_draw_box(cx + door_w/2,            cy, cz - 0.3,
                    cx + door_w/2 + frame_t,  cy + door_h + frame_t, cz + 0.3,
                    tex_scale=2.0)
        gl_draw_box(cx - door_w/2 - frame_t, cy + door_h, cz - 0.3,
                    cx + door_w/2 + frame_t, cy + door_h + frame_t, cz + 0.3,
                    tex_scale=2.0)

        # Wooden door panels (two panels, slightly recessed)
        glBindTexture(GL_TEXTURE_2D, self.tm.get('wood'))
        set_material_wood()
        panel_gap = 0.2
        for sign in (-1, 1):
            px0 = cx + sign * panel_gap / 2
            px1 = cx + sign * (door_w / 2 - 0.1)
            x0 = min(px0, px1)
            x1 = max(px0, px1)
            gl_draw_box(x0, cy + 0.1, cz - 0.15,
                        x1, cy + door_h - 0.1, cz + 0.15,
                        tex_scale=3.0)

        # Arch above the door
        glBindTexture(GL_TEXTURE_2D, self.tm.get('stone'))
        set_material_stone()
        arch_r = door_w / 2 + frame_t
        arch_segs = 16
        glBegin(GL_TRIANGLE_FAN)
        glNormal3f(0, 0, -1)
        glTexCoord2f(0.5, 0.5)
        glVertex3f(cx, cy + door_h + arch_r * 0.5, cz - 0.01)
        for i in range(arch_segs + 1):
            a = math.pi * i / arch_segs
            ax = cx + arch_r * math.cos(a)
            ay = cy + door_h + arch_r * 0.5 * math.sin(a)
            glTexCoord2f(0.5 + 0.5 * math.cos(a), 0.5 * math.sin(a))
            glVertex3f(ax, ay, cz - 0.01)
        glEnd()

    # ------------------------------------------------------------------
    # Roof dome — a large shallow dome that fully encloses the building
    # ------------------------------------------------------------------

    def _build_roof_ceiling(self):
        """
        Large shallow dome covering the entire nave footprint.
        This seals the interior from the sky. The main decorative dome,
        drum, semi-domes and pendentives sit above/within this shell.

        Exterior: lead-grey surface visible from outside.
        Interior: flat gold-mosaic ceiling visible from inside.
        """
        lid = glGenLists(1)
        glNewList(lid, GL_COMPILE)
        glEnable(GL_TEXTURE_2D)
        glColor3f(1, 1, 1)

        hw = NAVE_WIDTH  / 2.0   # 37.5
        hl = NAVE_LENGTH / 2.0   # 37.5

        # Roof dome radius = hw (= hl = 37.5) so the base circle sits exactly
        # on the exterior wall edges, matching the building width.
        # (Half-diagonal ~53 extended well beyond the walls.)
        roof_r      = hw                                   # 37.5
        roof_y      = WALL_HEIGHT                         # 25.0
        roof_yscale = (DRUM_BASE - WALL_HEIGHT) / roof_r  # 22/37.5 ≈ 0.587

        # Exterior surface (outward normals, lead-grey material)
        glBindTexture(GL_TEXTURE_2D, self.tm.get('marble_white'))
        glMaterialfv(GL_FRONT_AND_BACK, GL_AMBIENT,  [0.22, 0.23, 0.24, 1.0])
        glMaterialfv(GL_FRONT_AND_BACK, GL_DIFFUSE,  [0.50, 0.52, 0.55, 1.0])
        glMaterialfv(GL_FRONT_AND_BACK, GL_SPECULAR, [0.15, 0.15, 0.17, 1.0])
        glMaterialf (GL_FRONT_AND_BACK, GL_SHININESS, 8.0)
        glMaterialfv(GL_FRONT_AND_BACK, GL_EMISSION, [0.0, 0.0, 0.0, 1.0])

        gl_draw_dome(0, roof_y, 0, roof_r, stacks=16, slices=32,
                     inward=False, y_scale=roof_yscale)

        # Interior ceiling (inward normals, gold mosaic)
        glBindTexture(GL_TEXTURE_2D, self.tm.get('gold_mosaic'))
        set_material_gold_mosaic()

        gl_draw_dome(0, roof_y, 0, roof_r - 0.5, stacks=16, slices=32,
                     inward=True, y_scale=roof_yscale)

        glDisable(GL_TEXTURE_2D)
        glEndList()
        self.ids.append((lid, 'roof_ceiling'))

    # ------------------------------------------------------------------
    # Drum exterior (40-window cylinder)
    # ------------------------------------------------------------------

    def _build_drum_exterior(self):
        """
        Cylindrical drum (y = DRUM_BASE to DRUM_BASE+DRUM_HEIGHT).
        40 evenly-spaced arched window openings (rendered as recessed dark quads).
        Vertical marble ribs between each window.
        """
        lid = glGenLists(1)
        glNewList(lid, GL_COMPILE)
        glEnable(GL_TEXTURE_2D)
        glBindTexture(GL_TEXTURE_2D, self.tm.get('marble_white'))
        set_material_marble_white()

        r  = DRUM_RADIUS
        yb = DRUM_BASE
        yh = DRUM_HEIGHT
        n  = DRUM_WINDOWS

        win_w_ang = 0.035   # window angular half-width in radians
        rib_w_ang = 0.025

        # Outer drum cylinder (solid, full cylinder)
        gl_draw_cylinder(0, yb, 0, r + 0.3, r + 0.3, yh, n * 2, tex_sx=8.0, tex_sy=2.0)

        # Window openings: dark recessed rectangles
        glDisable(GL_TEXTURE_2D)
        for i in range(n):
            theta = 2 * math.pi * i / n
            # Window centre on the drum face
            wx = (r + 0.1) * math.cos(theta)
            wz = (r + 0.1) * math.sin(theta)
            nx = math.cos(theta)
            nz = math.sin(theta)

            win_w = 2 * r * math.sin(win_w_ang)
            win_h = yh * 0.70
            win_y0 = yb + yh * 0.15

            # Tangent direction
            tx = -math.sin(theta)
            tz = math.cos(theta)

            # Dark window quad (slightly inside the drum)
            ri = r - 0.05
            glBegin(GL_QUADS)
            glNormal3f(nx, 0, nz)
            glColor3f(0.08, 0.06, 0.04)   # dark interior
            hw2 = win_w / 2.0
            glVertex3f(wx - tx * hw2, win_y0,           wz - tz * hw2)
            glVertex3f(wx + tx * hw2, win_y0,           wz + tz * hw2)
            glVertex3f(wx + tx * hw2, win_y0 + win_h,   wz + tz * hw2)
            glVertex3f(wx - tx * hw2, win_y0 + win_h,   wz - tz * hw2)
            glEnd()

            # Warm window glow (slightly in front of dark quad)
            glBegin(GL_QUADS)
            glNormal3f(nx, 0, nz)
            glColor3f(0.95, 0.85, 0.60)
            hw3 = win_w * 0.35
            glVertex3f(wx - tx * hw3, win_y0 + win_h * 0.05,  wz - tz * hw3)
            glVertex3f(wx + tx * hw3, win_y0 + win_h * 0.05,  wz + tz * hw3)
            glVertex3f(wx + tx * hw3, win_y0 + win_h * 0.88,  wz + tz * hw3)
            glVertex3f(wx - tx * hw3, win_y0 + win_h * 0.88,  wz - tz * hw3)
            glEnd()

        glColor3f(1, 1, 1)
        glEnable(GL_TEXTURE_2D)

        # Ribs (vertical raised strips from drum base to dome)
        glBindTexture(GL_TEXTURE_2D, self.tm.get('marble_white'))
        for i in range(n):
            theta = 2 * math.pi * i / n + math.pi / n  # halfway between windows
            rx = (r + 0.35) * math.cos(theta)
            rz = (r + 0.35) * math.sin(theta)
            # Rib as a thin rectangular strip
            tx = -math.sin(theta) * 0.18
            tz = math.cos(theta) * 0.18
            nx = math.cos(theta)
            nz_ = math.sin(theta)
            glBegin(GL_QUADS)
            glNormal3f(nx, 0, nz_)
            glTexCoord2f(0, 0); glVertex3f(rx - tx, yb, rz - tz)
            glTexCoord2f(1, 0); glVertex3f(rx + tx, yb, rz + tz)
            glTexCoord2f(1, 2); glVertex3f(rx + tx, yb + yh, rz + tz)
            glTexCoord2f(0, 2); glVertex3f(rx - tx, yb + yh, rz - tz)
            glEnd()

        glDisable(GL_TEXTURE_2D)
        glEndList()
        self.ids.append((lid, 'drum_exterior'))

    # ------------------------------------------------------------------
    # Dome exterior
    # ------------------------------------------------------------------

    def _build_dome_exterior(self):
        """
        Exterior dome shell: near-hemisphere (y_scale=0.9) on top of drum.
        40 lead-grey ribs run from drum rim to lantern apex.
        """
        lid = glGenLists(1)
        glNewList(lid, GL_COMPILE)
        glEnable(GL_TEXTURE_2D)
        glBindTexture(GL_TEXTURE_2D, self.tm.get('marble_white'))

        # Exterior dome surface: lead-grey colour
        glMaterialfv(GL_FRONT_AND_BACK, GL_AMBIENT,  [0.22, 0.23, 0.24, 1.0])
        glMaterialfv(GL_FRONT_AND_BACK, GL_DIFFUSE,  [0.55, 0.57, 0.60, 1.0])
        glMaterialfv(GL_FRONT_AND_BACK, GL_SPECULAR, [0.20, 0.20, 0.22, 1.0])
        glMaterialf (GL_FRONT_AND_BACK, GL_SHININESS, 12.0)
        glMaterialfv(GL_FRONT_AND_BACK, GL_EMISSION, [0.0, 0.0, 0.0, 1.0])

        r   = DOME_RADIUS
        yb  = DOME_BASE_HEIGHT
        ys  = 0.88   # slight flattening

        gl_draw_dome(0, yb, 0, r, stacks=20, slices=DOME_SEGMENTS,
                     inward=False, y_scale=ys)

        # 40 exterior ribs on dome surface
        for i in range(DOME_SEGMENTS):
            theta = 2 * math.pi * i / DOME_SEGMENTS
            rib_w = 0.18
            tx    = -math.sin(theta) * rib_w
            tz    =  math.cos(theta) * rib_w

            glBegin(GL_TRIANGLE_STRIP)
            for s in range(21):
                phi = math.pi * 0.5 * s / 20
                sp, cp = math.sin(phi), math.cos(phi)
                rx = (r + 0.25) * sp * math.cos(theta)
                ry = yb + r * cp * ys
                rz_ = (r + 0.25) * sp * math.sin(theta)
                glNormal3f(sp * math.cos(theta), cp, sp * math.sin(theta))
                glTexCoord2f(0, s / 20)
                glVertex3f(rx - tx * sp, ry, rz_ - tz * sp)
                glTexCoord2f(1, s / 20)
                glVertex3f(rx + tx * sp, ry, rz_ + tz * sp)
            glEnd()

        # Lantern (small cylinder on apex)
        apex_y = yb + r * ys
        glBindTexture(GL_TEXTURE_2D, self.tm.get('marble_white'))
        gl_draw_cylinder(0, apex_y, 0, 1.2, 1.0, 2.5, SEG_OCT)
        gl_draw_cone(0, apex_y + 2.5, 0, 0.6, 2.0, SEG_OCT)

        glDisable(GL_TEXTURE_2D)
        glEndList()
        self.ids.append((lid, 'dome_exterior'))

    # ------------------------------------------------------------------
    # Dome interior (gold mosaic)
    # ------------------------------------------------------------------

    def _build_dome_interior(self):
        """
        Interior dome surface rendered with gold mosaic texture.
        A dark inscription band rings the drum interior.
        Window slots cast warm-coloured rectangles.
        """
        lid = glGenLists(1)
        glNewList(lid, GL_COMPILE)

        glEnable(GL_TEXTURE_2D)
        glBindTexture(GL_TEXTURE_2D, self.tm.get('gold_mosaic'))
        set_material_gold_mosaic()

        r  = DOME_RADIUS - 0.4   # Interior radius (slightly smaller)
        yb = DOME_BASE_HEIGHT
        ys = 0.88

        gl_draw_dome(0, yb, 0, r, stacks=20, slices=DOME_SEGMENTS,
                     inward=True, y_scale=ys)

        # Drum interior (gold mosaic surface)
        gl_draw_cylinder(0, DRUM_BASE, 0, r, r, DRUM_HEIGHT,
                         DOME_SEGMENTS, tex_sx=8.0, tex_sy=1.5)

        # Inscription band at drum base (inner face)
        glBindTexture(GL_TEXTURE_2D, self.tm.get('dome_band'))
        band_h = 2.5
        r_band = r + 0.05
        # Texture is a horizontal strip mapped around the cylinder
        glBegin(GL_TRIANGLE_STRIP)
        n = DOME_SEGMENTS
        for i in range(n + 1):
            theta = 2 * math.pi * i / n
            ct, st = math.cos(theta), math.sin(theta)
            nx, nz = -ct, -st   # inward normals
            glNormal3f(nx, 0, nz)
            u = i / n * 4   # tile the band texture 4×
            glTexCoord2f(u, 0); glVertex3f(r_band * ct, DRUM_BASE,          r_band * st)
            glTexCoord2f(u, 1); glVertex3f(r_band * ct, DRUM_BASE + band_h, r_band * st)
        glEnd()

        # Window slots: warm-glow quads inside the drum windows
        for i in range(DOME_SEGMENTS):
            theta = 2 * math.pi * i / n
            wx = (r - 0.1) * math.cos(theta)
            wz = (r - 0.1) * math.sin(theta)
            tx = -math.sin(theta)
            tz =  math.cos(theta)
            win_w = 1.2
            win_h = DRUM_HEIGHT * 0.60
            win_y0 = DRUM_BASE + DRUM_HEIGHT * 0.20

            glDisable(GL_TEXTURE_2D)
            glBegin(GL_QUADS)
            glNormal3f(-math.cos(theta), 0, -math.sin(theta))
            glColor3f(0.95, 0.88, 0.65)
            hw2 = win_w / 2.0
            glVertex3f(wx - tx * hw2, win_y0,          wz - tz * hw2)
            glVertex3f(wx + tx * hw2, win_y0,          wz + tz * hw2)
            glVertex3f(wx + tx * hw2, win_y0 + win_h,  wz + tz * hw2)
            glVertex3f(wx - tx * hw2, win_y0 + win_h,  wz - tz * hw2)
            glEnd()
            glColor3f(1, 1, 1)
            glEnable(GL_TEXTURE_2D)
            glBindTexture(GL_TEXTURE_2D, self.tm.get('gold_mosaic'))

        glDisable(GL_TEXTURE_2D)
        glEndList()
        self.ids.append((lid, 'dome_interior'))

    # ------------------------------------------------------------------
    # Semi-domes
    # ------------------------------------------------------------------

    def _build_semi_domes(self):
        """
        Two main semi-domes (East/West) and four small exedrae semi-domes.
        Each has exterior (lead-grey) and interior (gold mosaic) surfaces.
        """
        lid = glGenLists(1)
        glNewList(lid, GL_COMPILE)

        hw = NAVE_WIDTH  / 2.0   # 37.5
        hl = NAVE_LENGTH / 2.0   # 37.5
        r  = SEMI_DOME_RADIUS    # 20.0  — sphere radius unchanged
        yb = WALL_HEIGHT         # 25.0  — spring from top of main walls
        ys = 0.40                # flatter profile (was 0.90)

        # Four corner domes, each spanning 135° (was 90°) so the base arc
        # aligns with the central dome's footprint at the diagonal corners.
        # Each dome is centred at ic=(hw-r) inside the nave; the span is
        # extended ±22.5° beyond the previous 90° quadrant so the equatorial
        # edges sweep close to both outer walls.
        #
        #   Corner   mid-angle   span
        #   NE        45°       -22.5° →  112.5°
        #   NW       315°       247.5° →  382.5°   (382.5° = 360+22.5°)
        #   SE       135°        67.5° →  202.5°
        #   SW       225°       157.5° →  292.5°
        ic = hw - r   # = 17.5
        corner_configs = [
            (+ic, +ic,  -22.5,  112.5),   # NE
            (+ic, -ic,  247.5,  382.5),   # NW
            (-ic, +ic,   67.5,  202.5),   # SE
            (-ic, -ic,  157.5,  292.5),   # SW
        ]

        for cx, cz, ang_s, ang_e in corner_configs:
            # Exterior surface (lead-grey marble)
            glEnable(GL_TEXTURE_2D)
            glBindTexture(GL_TEXTURE_2D, self.tm.get('marble_white'))
            glMaterialfv(GL_FRONT_AND_BACK, GL_AMBIENT,  [0.22, 0.23, 0.24, 1.0])
            glMaterialfv(GL_FRONT_AND_BACK, GL_DIFFUSE,  [0.55, 0.57, 0.60, 1.0])
            glMaterialfv(GL_FRONT_AND_BACK, GL_SPECULAR, [0.12, 0.12, 0.14, 1.0])
            glMaterialf (GL_FRONT_AND_BACK, GL_SHININESS, 8.0)
            glMaterialfv(GL_FRONT_AND_BACK, GL_EMISSION, [0.0, 0.0, 0.0, 1.0])
            gl_draw_semi_dome(cx, yb, cz, r, 16, 20,
                              angle_start_deg=ang_s, angle_end_deg=ang_e,
                              inward=False, y_scale=ys)

            # Interior surface (gold mosaic)
            glBindTexture(GL_TEXTURE_2D, self.tm.get('gold_mosaic'))
            set_material_gold_mosaic()
            gl_draw_semi_dome(cx, yb, cz, r - 0.4, 16, 20,
                              angle_start_deg=ang_s, angle_end_deg=ang_e,
                              inward=True, y_scale=ys)

        glDisable(GL_TEXTURE_2D)
        glEndList()
        self.ids.append((lid, 'semi_domes'))

    def _draw_semi_dome_windows(self, center_z, base_y, dome_r, angle_start_deg):
        """Draw 5 arched windows in the tympanum of a semi-dome."""
        n = 5
        # Tympanum is the flat vertical face of the semi-dome
        # For east semi-dome (center_z > 0), face is at z = center_z - dome_r ... approximately
        # We'll draw windows as dark quads on the tympanum face
        # Tympanum face is the inner flat cut of the semi-dome
        face_z  = center_z - math.copysign(dome_r * 0.95, center_z)
        nz_sign = -math.copysign(1.0, center_z)

        win_w = dome_r * 0.28
        win_h = dome_r * 0.50
        y_base = base_y + dome_r * 0.15

        glDisable(GL_TEXTURE_2D)
        for i in range(n):
            t    = (i + 0.5) / n
            angle = math.radians(angle_start_deg + 180 * t)
            wx   = dome_r * 0.7 * math.cos(angle)

            glBegin(GL_QUADS)
            glNormal3f(0, 0, float(nz_sign))
            glColor3f(0.10, 0.08, 0.06)
            glVertex3f(wx - win_w / 2, y_base,          face_z)
            glVertex3f(wx + win_w / 2, y_base,          face_z)
            glVertex3f(wx + win_w / 2, y_base + win_h,  face_z)
            glVertex3f(wx - win_w / 2, y_base + win_h,  face_z)
            glEnd()
        glColor3f(1, 1, 1)
        glEnable(GL_TEXTURE_2D)

    # ------------------------------------------------------------------
    # Minarets
    # ------------------------------------------------------------------

    def _build_minarets(self):
        """
        Four Ottoman minarets, one at each corner.
        Each has: octagonal base → tapered octagonal shaft → şerefe balconies
        → cylindrical neck → conical spire.
        NE/SE minarets have TWO balconies; NW/SW have ONE.
        """
        lid = glGenLists(1)
        glNewList(lid, GL_COMPILE)
        glEnable(GL_TEXTURE_2D)
        glBindTexture(GL_TEXTURE_2D, self.tm.get('marble_white'))
        set_material_marble_white()

        for idx, (mx, my, mz) in enumerate(MINARET_POSITIONS):
            self._draw_single_minaret(mx, my, mz, MINARET_SEREFE[idx])

        glDisable(GL_TEXTURE_2D)
        glEndList()
        self.ids.append((lid, 'minarets'))

    def _draw_single_minaret(self, mx, my, mz, serefe_heights):
        """
        Draw one complete minaret at position (mx, my, mz).
        A rectangular stone connection block fills the gap between the
        minaret octagonal base and the nearest building wall corners,
        so the minaret visually grows out of the masonry.
        """
        r_top = MINARET_SHAFT_R_TOP
        r_bot = MINARET_SHAFT_R_BOT
        segs  = SEG_OCT

        hw = NAVE_WIDTH  / 2.0
        hl = NAVE_LENGTH / 2.0

        # ── Connection block: fills the gap between minaret and building wall ──
        glBindTexture(GL_TEXTURE_2D, self.tm.get('stone'))
        set_material_stone()

        br = MINARET_BASE_RADIUS
        bh = MINARET_BASE_H
        sign_x = 1.0 if mx > 0 else -1.0
        sign_z = 1.0 if mz > 0 else -1.0
        wall_x = sign_x * hw
        wall_z = sign_z * hl

        if sign_x > 0:
            cx0, cx1 = wall_x, mx + br
        else:
            cx0, cx1 = mx - br, wall_x
        gl_draw_box(cx0, my, mz - br, cx1, my + bh, mz + br, tex_scale=3.0)

        if sign_z > 0:
            cz0, cz1 = wall_z, mz + br
        else:
            cz0, cz1 = mz - br, wall_z
        gl_draw_box(mx - br, my, cz0, mx + br, my + bh, cz1, tex_scale=3.0)

        # ── Octagonal stone base ──
        glBindTexture(GL_TEXTURE_2D, self.tm.get('marble_white'))
        set_material_marble_white()

        gl_draw_octagonal_column(mx, my, mz,
                                  MINARET_BASE_RADIUS, MINARET_BASE_RADIUS,
                                  MINARET_BASE_H, segs)
        gl_draw_disk(mx, my + MINARET_BASE_H, mz, MINARET_BASE_RADIUS, segs)

        # ── Shaft ends at the HIGHEST balcony ──
        valid_heights = [h for h in serefe_heights if h is not None]
        top_balcony_y = my + max(valid_heights) if valid_heights else my + 55.0
        shaft_h = top_balcony_y - (my + MINARET_BASE_H)

        gl_draw_octagonal_column(mx, my + MINARET_BASE_H, mz,
                                  r_bot, r_top, shaft_h, segs)

        # ── şerefe balconies ──
        balcony_r = r_top + 1.2
        balcony_t = 0.5

        for h in serefe_heights:
            if h is None:
                continue
            by = my + h
            # Muqarnas corbel (8 stacked concentric rings)
            for layer in range(8):
                cr   = r_top + 0.2 + (balcony_r - r_top - 0.2) * (layer / 7.0)
                cy_l = by - balcony_t * 1.5 + layer * balcony_t * 1.5 / 8
                gl_draw_ring(mx, cy_l, mz, r_top + 0.05, cr, segs)
            # Balcony floor and railing
            gl_draw_ring(mx, by, mz, r_top, balcony_r, segs)
            gl_draw_cylinder(mx, by, mz, balcony_r - 0.05, balcony_r - 0.05,
                              0.5, segs)

        # ── Neck starts at top balcony ──
        neck_y = top_balcony_y
        gl_draw_cylinder(mx, neck_y, mz, r_top, r_top, MINARET_NECK_H, segs)
        gl_draw_disk(mx, neck_y, mz, r_top, segs, ny=-1.0)

        # ── Conical spire ──
        spire_y = neck_y + MINARET_NECK_H
        gl_draw_cone(mx, spire_y, mz, r_top, MINARET_SPIRE_H, segs)

        # Crescent on top (drawn as thin lines)
        glDisable(GL_TEXTURE_2D)
        apex_y = spire_y + MINARET_SPIRE_H + 0.2
        glBegin(GL_LINES)
        glNormal3f(0, 1, 0)
        glColor3f(0.90, 0.80, 0.30)
        # Crescent arc
        cr_r = 0.5
        for k in range(16):
            a0 = math.pi * 0.3 + math.pi * 1.4 * k / 16
            a1 = math.pi * 0.3 + math.pi * 1.4 * (k + 1) / 16
            glVertex3f(mx + cr_r * math.cos(a0), apex_y + cr_r * math.sin(a0) + 0.5, mz)
            glVertex3f(mx + cr_r * math.cos(a1), apex_y + cr_r * math.sin(a1) + 0.5, mz)
        glEnd()
        glColor3f(1, 1, 1)
        glEnable(GL_TEXTURE_2D)
        glBindTexture(GL_TEXTURE_2D, self.tm.get('marble_white'))

    # ------------------------------------------------------------------
    # Buttresses
    # ------------------------------------------------------------------

    def _build_buttresses(self):
        """
        12 large flying buttresses on the N and S walls (6 each side).
        Each buttress: 6 wide × 3 deep, rising from ground to cornice.
        """
        lid = glGenLists(1)
        glNewList(lid, GL_COMPILE)
        glEnable(GL_TEXTURE_2D)
        glBindTexture(GL_TEXTURE_2D, self.tm.get('brick'))
        set_material_stone()

        hw   = NAVE_WIDTH / 2.0
        hl   = NAVE_LENGTH / 2.0
        wh   = WALL_HEIGHT
        bw   = 6.0   # buttress width (Z)
        bd   = 3.0   # buttress depth (X)
        num  = 6

        spacing = (hl * 2 - bw * num) / (num + 1)

        for i in range(num):
            z0 = -hl + spacing + (bw + spacing) * i
            z1 = z0 + bw
            # North buttresses
            gl_draw_box(hw,       0, z0, hw + bd, wh, z1, tex_scale=4.0)
            # South buttresses
            gl_draw_box(-hw - bd, 0, z0, -hw,     wh, z1, tex_scale=4.0)

        glDisable(GL_TEXTURE_2D)
        glEndList()
        self.ids.append((lid, 'buttresses'))

    # ------------------------------------------------------------------
    # Interior floor
    # ------------------------------------------------------------------

    def _build_interior_floor(self):
        """
        Marble nave floor with alternating Proconnesian/Thessalian slab panels.
        The Omphalion disc is at the centre.
        Prayer rug texture overlaid on the main nave area.
        """
        lid = glGenLists(1)
        glNewList(lid, GL_COMPILE)
        glEnable(GL_TEXTURE_2D)
        glColor3f(1, 1, 1)

        hw = NAVE_WIDTH  / 2.0
        hl = NAVE_LENGTH / 2.0
        y  = FLOOR_Y + 0.05

        # Main nave marble floor
        # Winding: (x0,z0),(x0,z1),(x1,z1),(x1,z0) → +Y normal faces up (correct)
        glBindTexture(GL_TEXTURE_2D, self.tm.get('marble_floor'))
        set_material_marble_white()
        scale = NAVE_LENGTH / 8.0
        glBegin(GL_QUADS)
        glNormal3f(0, 1, 0)
        glTexCoord2f(0, 0);         glVertex3f(-hw, y, -hl)
        glTexCoord2f(0, scale);     glVertex3f(-hw, y,  hl)
        glTexCoord2f(scale, scale); glVertex3f( hw, y,  hl)
        glTexCoord2f(scale, 0);     glVertex3f( hw, y, -hl)
        glEnd()

        # Extend floor into the narthex
        nz0 = -hl - NARTHEX_DEPTH - EXONARTHEX_DEPTH
        glBegin(GL_QUADS)
        glNormal3f(0, 1, 0)
        glTexCoord2f(0, 0);     glVertex3f(-hw, y, nz0)
        glTexCoord2f(0, 2);     glVertex3f(-hw, y,  -hl)
        glTexCoord2f(scale, 2); glVertex3f( hw, y,  -hl)
        glTexCoord2f(scale, 0); glVertex3f( hw, y,  nz0)
        glEnd()

        # Prayer rug overlay (slightly above floor)
        glBindTexture(GL_TEXTURE_2D, self.tm.get('prayer_rug'))
        yr = y + 0.01
        rw = NAVE_COL_X_OFFSET - 1.0
        rl = hl * 1.85
        glBegin(GL_QUADS)
        glNormal3f(0, 1, 0)
        glTexCoord2f(0, 0);   glVertex3f(-rw, yr, -rl / 2)
        glTexCoord2f(0, 20);  glVertex3f(-rw, yr,  rl / 2)
        glTexCoord2f(20, 20); glVertex3f( rw, yr,  rl / 2)
        glTexCoord2f(20, 0);  glVertex3f( rw, yr, -rl / 2)
        glEnd()

        # Omphalion disc (marble inlaid medallion)
        glBindTexture(GL_TEXTURE_2D, self.tm.get('omphalion'))
        set_material_marble_white()
        yo = y + 0.03
        gl_draw_disk(0, yo, 0, OMPHALION_R, SEG_MED)

        glDisable(GL_TEXTURE_2D)
        glEndList()
        self.ids.append((lid, 'interior_floor'))

    # ------------------------------------------------------------------
    # Main structural piers
    # ------------------------------------------------------------------

    def _build_piers(self):
        """
        Four massive square piers (8×8 units) clad in white marble.

        Each pier has:
          • A marble shaft rising to ph_shaft = 33 m.
          • A curved cap whose surface follows the enclosing roof-dome equation
            y = roof_cy + roof_r * roof_yscale * sqrt(1 - (d/roof_r)²).
            This makes the cap geometry a fragment of the actual dome surface:
            the inward corner (closer to dome axis) is tallest and the outward
            corner (farthest) is shortest, giving an arch-curve cross-section on
            every face of the pier that mimics the dome's curvature.
          • 4 side-filler strips connecting the flat shaft top to the curved cap.

        Calligraphy roundels hang on their faces.
        """
        lid = glGenLists(1)
        glNewList(lid, GL_COMPILE)
        glEnable(GL_TEXTURE_2D)
        glBindTexture(GL_TEXTURE_2D, self.tm.get('marble_white'))
        set_material_marble_white()

        ps       = PIER_SIZE / 2.0   # half-size = 4.0
        ph_shaft = 33.0              # shaft height (increased from 28)
        n        = 8                 # grid resolution for curved cap

        # Roof-dome surface parameters (must match _build_roof_ceiling)
        roof_r  = NAVE_WIDTH / 2.0                          # 37.5
        roof_cy = WALL_HEIGHT                               # 25.0
        roof_ys = (DRUM_BASE - WALL_HEIGHT) / roof_r        # ≈ 0.587

        def cap_y(hx, hz):
            """Dome surface height at world (hx, hz), floored to ph_shaft."""
            d = math.sqrt(hx * hx + hz * hz)
            if d >= roof_r:
                return ph_shaft
            return max(ph_shaft,
                       roof_cy + roof_r * roof_ys
                       * math.sqrt(1.0 - (d / roof_r) ** 2))

        pier_positions = [
            ( PIER_OFFSET,  PIER_OFFSET),   # NE
            (-PIER_OFFSET,  PIER_OFFSET),   # SE
            ( PIER_OFFSET, -PIER_OFFSET),   # NW
            (-PIER_OFFSET, -PIER_OFFSET),   # SW
        ]

        for px, pz in pier_positions:
            # ── Shaft ──────────────────────────────────────────────────
            gl_draw_box(px - ps, 0, pz - ps, px + ps, ph_shaft, pz + ps,
                        tex_scale=5.0)

            glDisable(GL_TEXTURE_2D)

            # ── Curved top cap (grid of quads following dome surface) ──
            # Normal is approximately +Y for this shallow curved surface.
            glNormal3f(0, 1, 0)
            for i in range(n):
                x0 = px - ps + (2.0 * ps * i)       / n
                x1 = px - ps + (2.0 * ps * (i + 1)) / n
                for j in range(n):
                    z0 = pz - ps + (2.0 * ps * j)       / n
                    z1 = pz - ps + (2.0 * ps * (j + 1)) / n
                    y00 = cap_y(x0, z0)
                    y10 = cap_y(x1, z0)
                    y11 = cap_y(x1, z1)
                    y01 = cap_y(x0, z1)
                    glBegin(GL_QUADS)
                    glVertex3f(x0, y00, z0)
                    glVertex3f(x0, y01, z1)
                    glVertex3f(x1, y11, z1)
                    glVertex3f(x1, y10, z0)
                    glEnd()

            # ── Side filler strips (shaft-top → curved cap edge) ───────
            # Winding orders derived so outward normal is correct for each face.

            # +X face (normal +X): z increases, bottom vertex before top
            glBegin(GL_TRIANGLE_STRIP)
            glNormal3f(1, 0, 0)
            for j in range(n + 1):
                z  = pz - ps + (2.0 * ps * j) / n
                yt = cap_y(px + ps, z)
                glVertex3f(px + ps, ph_shaft, z)
                glVertex3f(px + ps, yt,       z)
            glEnd()

            # -X face (normal -X): z decreases, bottom vertex before top
            glBegin(GL_TRIANGLE_STRIP)
            glNormal3f(-1, 0, 0)
            for j in range(n + 1):
                z  = pz + ps - (2.0 * ps * j) / n
                yt = cap_y(px - ps, z)
                glVertex3f(px - ps, ph_shaft, z)
                glVertex3f(px - ps, yt,       z)
            glEnd()

            # +Z face (normal +Z): x decreases, bottom vertex before top
            glBegin(GL_TRIANGLE_STRIP)
            glNormal3f(0, 0, 1)
            for i in range(n + 1):
                x  = px + ps - (2.0 * ps * i) / n
                yt = cap_y(x, pz + ps)
                glVertex3f(x, ph_shaft, pz + ps)
                glVertex3f(x, yt,       pz + ps)
            glEnd()

            # -Z face (normal -Z): x increases, bottom vertex before top
            glBegin(GL_TRIANGLE_STRIP)
            glNormal3f(0, 0, -1)
            for i in range(n + 1):
                x  = px - ps + (2.0 * ps * i) / n
                yt = cap_y(x, pz - ps)
                glVertex3f(x, ph_shaft, pz - ps)
                glVertex3f(x, yt,       pz - ps)
            glEnd()

            glEnable(GL_TEXTURE_2D)
            glBindTexture(GL_TEXTURE_2D, self.tm.get('marble_white'))
            set_material_marble_white()

        # Calligraphy roundels on pier faces (at 20 m height)
        glBindTexture(GL_TEXTURE_2D, self.tm.get('calligraphy'))
        set_material_gold_mosaic()
        roundel_r = 5.0
        roundel_y = 20.0

        for i, (px, pz) in enumerate(pier_positions):
            # East face (+Z)
            gl_draw_quad(
                (px - roundel_r, roundel_y - roundel_r, pz + ps + 0.05),
                (px + roundel_r, roundel_y - roundel_r, pz + ps + 0.05),
                (px + roundel_r, roundel_y + roundel_r, pz + ps + 0.05),
                (px - roundel_r, roundel_y + roundel_r, pz + ps + 0.05),
                0, 0, 1
            )
            # West face (−Z)
            gl_draw_quad(
                (px + roundel_r, roundel_y - roundel_r, pz - ps - 0.05),
                (px - roundel_r, roundel_y - roundel_r, pz - ps - 0.05),
                (px - roundel_r, roundel_y + roundel_r, pz - ps - 0.05),
                (px + roundel_r, roundel_y + roundel_r, pz - ps - 0.05),
                0, 0, -1
            )

        glDisable(GL_TEXTURE_2D)
        glEndList()
        self.ids.append((lid, 'piers'))

    # ------------------------------------------------------------------
    # Four great arches
    # ------------------------------------------------------------------

    def _build_great_arches(self):
        """
        Four great semicircular arches springing from the wall cornice (Y=25)
        and crowning at the drum base (Y=47). Each arch is centred on the
        PIER_OFFSET line so it spans between the two facing piers.
        """
        lid = glGenLists(1)
        glNewList(lid, GL_COMPILE)
        glEnable(GL_TEXTURE_2D)
        glBindTexture(GL_TEXTURE_2D, self.tm.get('gold_mosaic'))
        set_material_gold_mosaic()

        # Arch geometry
        arch_r_out = DRUM_BASE - WALL_HEIGHT   # = 47 - 25 = 22.0  (crown at Y=47)
        arch_r_in  = arch_r_out * 0.80         # inner soffit radius = 17.6
        arch_thick = WALL_THICKNESS            # = 4.0  (depth of arch band)
        spring_y   = WALL_HEIGHT               # = 25.0  (feet sit on the cornice)

        arch_configs = [
            # (cx,          cy,        cz,           thick)
            ( 0,          spring_y,  PIER_OFFSET,  arch_thick),  # North arch
            ( 0,          spring_y, -PIER_OFFSET,  arch_thick),  # South arch
            ( PIER_OFFSET, spring_y,  0,            arch_thick),  # East arch
            (-PIER_OFFSET, spring_y,  0,            arch_thick),  # West arch
        ]

        for cx, cy, cz, thick in arch_configs:
            # N/S arches (cz != 0) span in the X direction → need 90° Y-rotation
            # E/W arches (cx != 0) span in the Z direction → no rotation needed
            is_ns = abs(cz) > abs(cx)
            glPushMatrix()
            glTranslatef(cx, cy, cz)
            if is_ns:                          # ← was "if not is_ns" — now FIXED
                glRotatef(90, 0, 1, 0)
            gl_draw_arch(0, 0, 0,
                        inner_r=arch_r_in,
                        outer_r=arch_r_out,
                        thickness=thick,
                        angle_start=0,
                        angle_end=180,
                        segs=20)
            glPopMatrix()

        glDisable(GL_TEXTURE_2D)
        glEndList()
        self.ids.append((lid, 'great_arches'))
    # ------------------------------------------------------------------
    # Interior nave columns
    # ------------------------------------------------------------------

    def _build_nave_columns(self):
        """
        Interior nave columns: 8 porphyry columns per side on ground floor,
        8 green marble columns per side in the gallery.

        The columns support the arcade arches between nave and aisles.
        Each column: fluted cylinder, Attic base, impost capital.
        """
        lid = glGenLists(1)
        glNewList(lid, GL_COMPILE)
        glEnable(GL_TEXTURE_2D)

        y_ground = FLOOR_Y + 0.1
        xo = NAVE_COL_X_OFFSET   # ±15

        # Ground-floor porphyry columns
        glBindTexture(GL_TEXTURE_2D, self.tm.get('marble_porphyry'))
        set_material_porphyry()

        for zc in NAVE_COL_Z:
            for sign in (+1, -1):
                xc = sign * xo
                self._draw_column(xc, y_ground, zc,
                                  COLUMN_R_GROUND, COLUMN_H_GROUND,
                                  porphyry=True)

        # Arcade arches between columns (ground floor)
        glBindTexture(GL_TEXTURE_2D, self.tm.get('marble_white'))
        set_material_marble_white()
        self._draw_arcade_arches(xo, y_ground, COLUMN_H_GROUND, NAVE_COL_Z)
        self._draw_arcade_arches(-xo, y_ground, COLUMN_H_GROUND, NAVE_COL_Z)

        # Gallery-floor green marble columns
        y_gallery = GALLERY_FLOOR_Y + 0.1
        glBindTexture(GL_TEXTURE_2D, self.tm.get('marble_green'))
        set_material_marble_green()

        for zc in NAVE_COL_Z:
            for sign in (+1, -1):
                xc = sign * xo
                self._draw_column(xc, y_gallery, zc,
                                  COLUMN_R_GALLERY, COLUMN_H_GALLERY,
                                  porphyry=False)

        glDisable(GL_TEXTURE_2D)
        glEndList()
        self.ids.append((lid, 'nave_columns'))

    def _draw_column(self, cx, cy, cz, r, h, porphyry=True):
        """Draw one column: plinth + shaft + impost capital."""
        # Plinth (square base)
        ps = r * 1.8
        gl_draw_box(cx - ps, cy, cz - ps, cx + ps, cy + 0.4, cz + ps, tex_scale=1.0)
        cy += 0.4

        # Attic base (two tori)
        gl_draw_cylinder(cx, cy, cz, r * 1.3, r, 0.4, SEG_MED)
        cy += 0.4

        # Shaft (slightly tapered cylinder)
        gl_draw_cylinder(cx, cy, cz, r, r * 0.92, h - 0.8, SEG_MED, tex_sx=3.0, tex_sy=2.0)
        cy += h - 0.8

        # Capital block (trapezoidal impost)
        gl_draw_cylinder(cx, cy, cz, r * 0.95, r * 1.6, 0.9, SEG_MED)
        cy += 0.9
        gl_draw_box(cx - r * 1.7, cy, cz - r * 1.7,
                    cx + r * 1.7, cy + 0.5, cz + r * 1.7, tex_scale=1.0)

    def _draw_arcade_arches(self, xc, y_base, col_h, z_positions):
        """Draw small semicircular arches connecting adjacent columns."""
        cap_h = col_h + 0.4 + 0.9 + 0.5   # total column height
        arch_y = y_base + cap_h - 0.5      # arch spring height

        for i in range(len(z_positions) - 1):
            z0 = z_positions[i]
            z1 = z_positions[i + 1]
            zmid = (z0 + z1) / 2.0
            span = abs(z1 - z0)
            r_arch = span / 2.0
            thick = 1.5

            glPushMatrix()
            glTranslatef(xc, arch_y, zmid)
            glRotatef(90, 0, 1, 0)   # arch rises in Y, spans in Z
            gl_draw_arch(0, 0, 0,
                         inner_r=r_arch * 0.7, outer_r=r_arch,
                         thickness=thick,
                         angle_start=0, angle_end=180,
                         segs=10)
            glPopMatrix()

    # ------------------------------------------------------------------
    # Gallery (upper level)
    # ------------------------------------------------------------------

    def _build_gallery(self):
        """
        Upper gallery runs along N, S, and W sides at GALLERY_FLOOR_Y height.
        Marble floor, low balustrade parapet visible to nave below.
        """
        lid = glGenLists(1)
        glNewList(lid, GL_COMPILE)
        glEnable(GL_TEXTURE_2D)
        glBindTexture(GL_TEXTURE_2D, self.tm.get('marble_white'))
        set_material_marble_white()

        gy  = GALLERY_FLOOR_Y
        gh  = 0.15    # gallery floor thickness
        gw  = 10.0    # gallery width (in X from outer wall)
        hw  = NAVE_WIDTH  / 2.0
        hl  = NAVE_LENGTH / 2.0

        # Gallery floor slabs (N, S, W sides)
        # North gallery
        gl_draw_box(hw - gw, gy - gh, -hl, hw, gy, hl, tex_scale=6.0)
        # South gallery
        gl_draw_box(-hw, gy - gh, -hl, -hw + gw, gy, hl, tex_scale=6.0)
        # West gallery
        gl_draw_box(-hw + gw, gy - gh, -hl, hw - gw, gy, -hl + gw, tex_scale=6.0)

        # Parapet (marble balustrade, 1 unit high)
        pb = 1.0
        pr = hw - gw + 0.1    # inner edge of gallery
        # N parapet (facing nave, inner face)
        gl_draw_box(hw - gw - 0.1, gy, -hl, hw - gw, gy + pb, hl, tex_scale=4.0)
        # S parapet
        gl_draw_box(-hw + gw, gy, -hl, -hw + gw + 0.1, gy + pb, hl, tex_scale=4.0)
        # W parapet
        gl_draw_box(-hw + gw + 0.1, gy, -hl + gw - 0.1, hw - gw - 0.1, gy + pb, -hl + gw, tex_scale=4.0)

        glDisable(GL_TEXTURE_2D)
        glEndList()
        self.ids.append((lid, 'gallery'))

    # ------------------------------------------------------------------
    # Pendentives (spherical triangles in corners)
    # ------------------------------------------------------------------

    def _build_pendentives(self):
        """
        Four spherical-triangle pendentives, each a portion of a sphere
        centred at the top of one corner pier (Y = PIER_H).
        The sphere radius equals the distance from the pier-top to the
        drum circle edge at DRUM_BASE height.
        """
        lid = glGenLists(1)
        glNewList(lid, GL_COMPILE)
        glEnable(GL_TEXTURE_2D)
        glBindTexture(GL_TEXTURE_2D, self.tm.get('mosaic_seraph'))
        set_material_gold_mosaic()

        # Sphere centre: top of each corner pier
        sphere_cy = PIER_H

        # Sphere radius: distance from pier-top to drum circle edge
        r_horiz = PIER_OFFSET - DRUM_RADIUS   # horizontal gap to drum
        r_vert  = DRUM_BASE - PIER_H          # vertical gap to drum base
        r_pend  = math.sqrt(r_horiz ** 2 + r_vert ** 2) * 1.05

        corners = [
            ( PIER_OFFSET,  PIER_OFFSET),   # NE
            (-PIER_OFFSET,  PIER_OFFSET),   # SE
            ( PIER_OFFSET, -PIER_OFFSET),   # NW
            (-PIER_OFFSET, -PIER_OFFSET),   # SW
        ]
        quadrants = [(0, 90), (270, 360), (90, 180), (180, 270)]

        stacks = 14
        slices = 14

        for (px, pz), (az0, az1) in zip(corners, quadrants):
            cx, cz = px, pz
            cy = sphere_cy

            # phi range: from drum-base level down to wall-cornice level
            phi_min = math.asin(max(-1.0, min(1.0, (DRUM_BASE - cy) / r_pend)))
            phi_max = math.asin(max(-1.0, min(1.0, (WALL_HEIGHT - cy) / r_pend)))
            if phi_min >= phi_max:
                continue

            a0r = math.radians(az0)
            a1r = math.radians(az1)

            glBegin(GL_TRIANGLE_STRIP)
            for i in range(stacks + 1):
                phi = phi_min + (phi_max - phi_min) * i / stacks
                sp, cp = math.sin(phi), math.cos(phi)
                for j in range(slices + 1):
                    theta = a0r + (a1r - a0r) * j / slices
                    ct, st = math.cos(theta), math.sin(theta)

                    x = cx + r_pend * cp * ct
                    y = cy + r_pend * sp
                    z = cz + r_pend * cp * st
                    glNormal3f(-cp * ct, -sp, -cp * st)   # inward normal
                    glTexCoord2f(j / slices, i / stacks)
                    glVertex3f(x, y, z)

                    phi2 = phi_min + (phi_max - phi_min) * (i + 1) / stacks
                    sp2, cp2 = math.sin(phi2), math.cos(phi2)
                    x2 = cx + r_pend * cp2 * ct
                    y2 = cy + r_pend * sp2
                    z2 = cz + r_pend * cp2 * st
                    glNormal3f(-cp2 * ct, -sp2, -cp2 * st)
                    glTexCoord2f(j / slices, (i + 1) / stacks)
                    glVertex3f(x2, y2, z2)
            glEnd()

        glDisable(GL_TEXTURE_2D)
        glEndList()
        self.ids.append((lid, 'pendentives'))
