"""
interior_decorations.py — Interior furnishings and decorative elements.

Creates OpenGL display lists for:
  Mihrab          — prayer niche with Iznik tiles and muqarnas
  Minbar          — white marble pulpit with staircase
  Chandelier ring — suspended lamp ring (static frame; animation moves it)
  Mosaic panels   — Deësis, Empress Zoe, Virgin and Child in apse
  Prayer furniture — kürsü lectern, wooden screen
  Suspended lamps  — glass teardrop lamps in aisles
  Interior apse    — east apse semi-dome with Virgin mosaic

Usage:
  dec = InteriorDecorations(texture_manager)
  ids = dec.build()
"""

import math
from OpenGL.GL import (
    glNewList, glEndList, glGenLists, GL_COMPILE,
    glEnable, glDisable, GL_TEXTURE_2D,
    glBindTexture,
    glBegin, glEnd, glVertex3f, glNormal3f, glTexCoord2f,
    glColor3f, glColor4f,
    GL_QUADS, GL_TRIANGLES, GL_TRIANGLE_FAN, GL_TRIANGLE_STRIP,
    GL_LINES, GL_LINE_LOOP, GL_POINTS,
    glMaterialfv, glMaterialf,
    GL_FRONT_AND_BACK, GL_AMBIENT, GL_DIFFUSE, GL_SPECULAR,
    GL_SHININESS, GL_EMISSION,
    glPushMatrix, glPopMatrix, glTranslatef, glRotatef, glScalef,
    GL_BLEND, glBlendFunc, GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA,
    GL_DEPTH_TEST, glDepthMask,
)
from utils import (
    FLOOR_Y, NAVE_WIDTH, NAVE_LENGTH, GALLERY_FLOOR_Y,
    WALL_THICKNESS,
    DOME_RADIUS, DRUM_BASE, SEMI_DOME_OFFSET_Z,
    SEG_MED, SEG_LOW, SEG_OCT,
    set_material_marble_white, set_material_marble_green,
    set_material_porphyry, set_material_gold_mosaic,
    set_material_stone, set_material_wood, set_material_iznik,
    gl_draw_box, gl_draw_cylinder, gl_draw_disk, gl_draw_cone,
    gl_draw_octagonal_column, gl_draw_ring, gl_draw_quad,
    gl_draw_dome,
)


class InteriorDecorations:
    """
    Builds all interior furnishings and decorative elements.

    build() returns a list of (display_list_id, label) tuples,
    identical in form to HagiaSophia.build() output, so the renderer
    can handle both uniformly.
    """

    def __init__(self, texture_manager):
        self.tm  = texture_manager
        self.ids = []

    def build(self):
        """Compile all interior decorations into display lists."""
        print("Building interior decorations...")

        self._build_mihrab()
        self._build_minbar()
        self._build_chandelier_frame()
        self._build_mosaic_panels()
        self._build_kursu()
        self._build_suspended_lamps()
        self._build_sultan_loge()
        self._build_ablution_fountain()

        print(f"  {len(self.ids)} decoration display lists compiled.")
        return self.ids

    # ------------------------------------------------------------------
    # Mihrab
    # ------------------------------------------------------------------

    def _build_mihrab(self):
        """
        Mihrab: pointed horseshoe-arch prayer niche in the south wall.
        Recessed 1.5 m into the wall, covered in Iznik tile.
        Muqarnas (stalactite) hood above the arch opening.
        """
        lid = glGenLists(1)
        glNewList(lid, GL_COMPILE)
        glEnable(GL_TEXTURE_2D)

        # Position: south wall inner face, slightly east of qibla centre
        mx  = -NAVE_WIDTH / 2.0 + WALL_THICKNESS   # = -37.5 + 4.0 = -33.5
        mz  =  2.0                        # slightly east of qibla true direction
        my  =  FLOOR_Y

        niche_w = 3.0
        niche_h = 7.0
        niche_d = 1.5

        # Iznik-tiled niche interior (back wall and sides)
        glBindTexture(GL_TEXTURE_2D, self.tm.get('iznik_tile'))
        set_material_iznik()

        # Back wall of niche
        gl_draw_quad(
            (mx + niche_d, my,          mz - niche_w / 2),
            (mx + niche_d, my,          mz + niche_w / 2),
            (mx + niche_d, my + niche_h, mz + niche_w / 2),
            (mx + niche_d, my + niche_h, mz - niche_w / 2),
            1, 0, 0
        )
        # Left side
        gl_draw_quad(
            (mx,          my,           mz - niche_w / 2),
            (mx + niche_d, my,          mz - niche_w / 2),
            (mx + niche_d, my + niche_h, mz - niche_w / 2),
            (mx,          my + niche_h, mz - niche_w / 2),
            0, 0, -1
        )
        # Right side
        gl_draw_quad(
            (mx + niche_d, my,          mz + niche_w / 2),
            (mx,           my,          mz + niche_w / 2),
            (mx,           my + niche_h, mz + niche_w / 2),
            (mx + niche_d, my + niche_h, mz + niche_w / 2),
            0, 0, 1
        )

        # Marble frame around niche
        glBindTexture(GL_TEXTURE_2D, self.tm.get('marble_white'))
        set_material_marble_white()
        fw = 0.5   # frame width
        fh = niche_h + 1.0
        # Left jamb
        gl_draw_box(mx - fw, my, mz - niche_w / 2 - fw,
                    mx,      my + fh, mz - niche_w / 2, tex_scale=2.0)
        # Right jamb
        gl_draw_box(mx - fw, my, mz + niche_w / 2,
                    mx,      my + fh, mz + niche_w / 2 + fw, tex_scale=2.0)
        # Lintel/arch surround
        gl_draw_box(mx - fw, my + niche_h, mz - niche_w / 2 - fw,
                    mx,      my + niche_h + 2.0, mz + niche_w / 2 + fw, tex_scale=2.0)

        # Muqarnas hood (3 tiers of stacked corbels above arch)
        self._draw_muqarnas(mx - fw / 2, my + niche_h + 0.5, mz, niche_w / 2 + fw)

        # Two flanking marble columns
        for sign in (-1, +1):
            col_z = mz + sign * (niche_w / 2 + fw * 0.4)
            gl_draw_cylinder(mx - 0.2, my, col_z, 0.25, 0.25, niche_h + 0.5, SEG_LOW)
            gl_draw_cylinder(mx - 0.2, my + niche_h + 0.5, col_z, 0.25, 0.40, 0.5, SEG_LOW)

        # Gold calligraphy inscription above mihrab (Basmallah band)
        glBindTexture(GL_TEXTURE_2D, self.tm.get('dome_band'))
        set_material_gold_mosaic()
        bh = 1.0
        gl_draw_quad(
            (mx - 0.05, my + niche_h + 2.0, mz - niche_w / 2 - fw),
            (mx - 0.05, my + niche_h + 2.0, mz + niche_w / 2 + fw),
            (mx - 0.05, my + niche_h + 2.0 + bh, mz + niche_w / 2 + fw),
            (mx - 0.05, my + niche_h + 2.0 + bh, mz - niche_w / 2 - fw),
            1, 0, 0
        )

        glDisable(GL_TEXTURE_2D)
        glEndList()
        self.ids.append((lid, 'mihrab'))

    def _draw_muqarnas(self, base_x, base_y, cz, half_w):
        """
        Draw muqarnas stalactite hood as stacked tiers of smaller niches.
        3 tiers, each tier has more, smaller niches.
        """
        tiers = 3
        for tier in range(tiers):
            n_niches = 3 + tier * 2
            tier_h   = 0.6
            tier_y   = base_y + tier * tier_h
            tier_inset = tier * 0.08

            for j in range(n_niches):
                t   = j / n_niches
                nz  = cz - half_w + (2 * half_w) * (t + 0.5 / n_niches)
                nw2 = half_w / n_niches * 0.7
                nh  = tier_h * 0.6
                nx  = base_x - tier_inset

                glDisable(GL_TEXTURE_2D)
                glBegin(GL_QUADS)
                glNormal3f(1, 0, 0)
                glColor3f(0.88, 0.85, 0.78)
                glVertex3f(nx, tier_y,       nz - nw2)
                glVertex3f(nx, tier_y,       nz + nw2)
                glVertex3f(nx, tier_y + nh,  nz + nw2)
                glVertex3f(nx, tier_y + nh,  nz - nw2)
                glEnd()
                # Niche shadow
                glBegin(GL_QUADS)
                glNormal3f(1, 0, 0)
                glColor3f(0.35, 0.30, 0.25)
                d = 0.18
                glVertex3f(nx + d, tier_y + nh * 0.1, nz - nw2 + d)
                glVertex3f(nx + d, tier_y + nh * 0.1, nz + nw2 - d)
                glVertex3f(nx + d, tier_y + nh,        nz + nw2 - d)
                glVertex3f(nx + d, tier_y + nh,        nz - nw2 + d)
                glEnd()
                glColor3f(1, 1, 1)
                glEnable(GL_TEXTURE_2D)

    # ------------------------------------------------------------------
    # Minbar (pulpit)
    # ------------------------------------------------------------------

    def _build_minbar(self):
        """
        Ottoman white marble minbar:
        Platform base → 12-step staircase with panelled screens →
        landing → small conical cap.
        Located to the north (right) of the mihrab.
        """
        lid = glGenLists(1)
        glNewList(lid, GL_COMPILE)
        glEnable(GL_TEXTURE_2D)
        glBindTexture(GL_TEXTURE_2D, self.tm.get('marble_white'))
        set_material_marble_white()

        bx  = -NAVE_WIDTH / 2.0 + 1.0
        bz  =  8.0    # north of mihrab
        by  =  FLOOR_Y

        # Base platform
        gl_draw_box(bx, by, bz, bx + 3.0, by + 0.5, bz + 2.0, tex_scale=1.5)

        # Staircase (12 steps, rises ~3.6 m)
        steps  = 12
        rise   = 0.3
        run    = 0.5
        sw     = 1.0   # stair width

        for s in range(steps):
            sx0 = bx + s * run
            sy0 = by + 0.5 + s * rise
            sz0 = bz + 0.5 - sw / 2
            gl_draw_box(sx0, sy0, sz0, sx0 + run, sy0 + rise, sz0 + sw,
                        tex_scale=1.0)

        # Screen panels on both sides of staircase (geometric lattice)
        stair_len = steps * run
        stair_h   = steps * rise + 0.5
        glBindTexture(GL_TEXTURE_2D, self.tm.get('marble_white'))
        # Left screen
        gl_draw_box(bx, by + 0.5, bz + 0.5,
                    bx + stair_len, by + stair_h, bz + 0.5 + 0.12, tex_scale=2.0)
        # Right screen
        gl_draw_box(bx, by + 0.5, bz + 0.5 + sw - 0.12,
                    bx + stair_len, by + stair_h, bz + 0.5 + sw, tex_scale=2.0)

        # Entry arch at base of staircase
        glPushMatrix()
        glTranslatef(bx + 0.05, by + 0.5, bz + 0.5 + sw / 2)
        glRotatef(90, 0, 1, 0)
        from utils import gl_draw_arch
        gl_draw_arch(0, 0, 0, inner_r=0.7, outer_r=1.0,
                     thickness=0.25, angle_start=0, angle_end=180, segs=8)
        glPopMatrix()

        # Landing platform
        top_x   = bx + stair_len
        top_y   = by + 0.5 + steps * rise
        top_z0  = bz + 0.5 - sw / 2 - 0.15
        top_z1  = bz + 0.5 + sw + 0.15
        gl_draw_box(top_x, top_y, top_z0, top_x + 1.5, top_y + 0.2, top_z1,
                    tex_scale=1.0)

        # Railing on landing
        rl_y = top_y + 0.2
        gl_draw_box(top_x, rl_y, top_z0, top_x + 1.5, rl_y + 0.7, top_z0 + 0.1, tex_scale=1.0)
        gl_draw_box(top_x, rl_y, top_z1 - 0.1, top_x + 1.5, rl_y + 0.7, top_z1, tex_scale=1.0)

        # Conical cap / külahlı (octagonal kiosk with pointed spire)
        kiosk_y = rl_y + 0.7
        kiosk_cx = top_x + 0.75
        kiosk_cz = (top_z0 + top_z1) / 2.0
        gl_draw_octagonal_column(kiosk_cx, kiosk_y, kiosk_cz, 0.8, 0.6, 1.5, SEG_OCT)
        gl_draw_cone(kiosk_cx, kiosk_y + 1.5, kiosk_cz, 0.7, 2.5, SEG_OCT)

        glDisable(GL_TEXTURE_2D)
        glEndList()
        self.ids.append((lid, 'minbar'))

    # ------------------------------------------------------------------
    # Chandelier frame (static ring — animation module handles sway)
    # ------------------------------------------------------------------

    def _build_chandelier_frame(self):
        """
        The famous polyelaion chandelier ring:
        28-unit diameter ring suspended at 15 units height.
        300 lamp points, 32 hanging glass teardrop lanterns.
        The ring position is updated each frame by the animation system.
        This display list is re-called from animation's chandelier offset.
        """
        lid = glGenLists(1)
        glNewList(lid, GL_COMPILE)

        glDisable(GL_TEXTURE_2D)

        # Main ring frame (gold/bronze colour)
        ring_r  = 14.0   # 28-unit diameter
        ring_cy = 0.0    # y offset from chandelier anchor (0 = ring centre)
        segs    = 60

        glMaterialfv(GL_FRONT_AND_BACK, GL_AMBIENT,  [0.25, 0.20, 0.05, 1.0])
        glMaterialfv(GL_FRONT_AND_BACK, GL_DIFFUSE,  [0.80, 0.65, 0.20, 1.0])
        glMaterialfv(GL_FRONT_AND_BACK, GL_SPECULAR, [0.60, 0.50, 0.20, 1.0])
        glMaterialf (GL_FRONT_AND_BACK, GL_SHININESS, 40.0)
        glMaterialfv(GL_FRONT_AND_BACK, GL_EMISSION, [0.05, 0.04, 0.01, 1.0])

        # Ring torus (approximate as a tube of cylinders around a circle)
        tube_r = 0.25
        for i in range(segs):
            a0 = 2 * math.pi * i / segs
            a1 = 2 * math.pi * (i + 1) / segs
            x0 = ring_r * math.cos(a0); z0 = ring_r * math.sin(a0)
            x1 = ring_r * math.cos(a1); z1 = ring_r * math.sin(a1)

            seg_len = math.sqrt((x1 - x0) ** 2 + (z1 - z0) ** 2)
            nx = (z1 - z0) / seg_len
            nz = -(x1 - x0) / seg_len

            # Tube segment as a quad strip
            glBegin(GL_QUADS)
            for t in range(6):
                phi0 = 2 * math.pi * t / 6
                phi1 = 2 * math.pi * (t + 1) / 6
                for (a, x, z) in [(a0, x0, z0), (a1, x1, z1)]:
                    for phi in (phi0, phi1):
                        dy = tube_r * math.sin(phi)
                        dr = tube_r * math.cos(phi)
                        bx = -math.sin(a) * dr
                        bz =  math.cos(a) * dr
                        glNormal3f(bx / tube_r, dy / tube_r, bz / tube_r)
                        glVertex3f(x + bx, ring_cy + dy, z + bz)
            glEnd()

        # 300 lamp points (oil lamp holders) on the ring
        glMaterialfv(GL_FRONT_AND_BACK, GL_EMISSION, [0.8, 0.70, 0.4, 1.0])
        glMaterialfv(GL_FRONT_AND_BACK, GL_DIFFUSE,  [1.0, 0.90, 0.5, 1.0])
        glBegin(GL_POINTS)
        for i in range(300):
            theta = 2 * math.pi * i / 300
            rx = ring_r * math.cos(theta)
            rz = ring_r * math.sin(theta)
            glVertex3f(rx, ring_cy, rz)
        glEnd()

        # 8 main suspension chains (from ring up to ceiling anchors)
        glMaterialfv(GL_FRONT_AND_BACK, GL_EMISSION, [0.0, 0.0, 0.0, 1.0])
        glMaterialfv(GL_FRONT_AND_BACK, GL_DIFFUSE,  [0.60, 0.50, 0.20, 1.0])
        chain_top_y = 30.0 - 15.0   # distance from ring to ceiling anchors
        glBegin(GL_LINES)
        for i in range(8):
            theta = 2 * math.pi * i / 8
            rx = ring_r * math.cos(theta)
            rz = ring_r * math.sin(theta)
            glVertex3f(rx, ring_cy, rz)
            glVertex3f(rx * 0.6, chain_top_y, rz * 0.6)
        glEnd()

        # 32 hanging glass lanterns (teardrop shapes)
        glMaterialfv(GL_FRONT_AND_BACK, GL_EMISSION, [0.4, 0.3, 0.1, 1.0])
        lantern_colors = [
            (0.9, 0.2, 0.1, 0.8),   # red
            (0.1, 0.2, 0.9, 0.8),   # blue
            (0.1, 0.7, 0.2, 0.8),   # green
            (0.9, 0.6, 0.1, 0.8),   # amber
        ]
        for i in range(32):
            theta = 2 * math.pi * i / 32
            lx = ring_r * math.cos(theta)
            lz = ring_r * math.sin(theta)
            ly = ring_cy - 1.5   # hang below ring

            col = lantern_colors[i % 4]
            glMaterialfv(GL_FRONT_AND_BACK, GL_DIFFUSE,  list(col[:3]) + [1.0])
            glMaterialfv(GL_FRONT_AND_BACK, GL_EMISSION, [col[0] * 0.4, col[1] * 0.4, col[2] * 0.4, 1.0])

            # Teardrop: sphere on bottom + cone on top
            gl_draw_dome(lx, ly - 0.3, lz, 0.3, 4, 6, y_scale=1.2)
            gl_draw_cone(lx, ly - 0.3, lz, 0.3, 0.5, 6)

            # Short chain
            glMaterialfv(GL_FRONT_AND_BACK, GL_DIFFUSE, [0.5, 0.4, 0.2, 1.0])
            glMaterialfv(GL_FRONT_AND_BACK, GL_EMISSION, [0.0, 0.0, 0.0, 1.0])
            glBegin(GL_LINES)
            glVertex3f(lx, ring_cy, lz)
            glVertex3f(lx, ly + 0.2, lz)
            glEnd()

        # 12 ostrich eggs
        glMaterialfv(GL_FRONT_AND_BACK, GL_DIFFUSE,  [0.95, 0.92, 0.88, 1.0])
        glMaterialfv(GL_FRONT_AND_BACK, GL_EMISSION, [0.0, 0.0, 0.0, 1.0])
        glMaterialfv(GL_FRONT_AND_BACK, GL_SPECULAR, [0.3, 0.3, 0.3, 1.0])
        glMaterialf (GL_FRONT_AND_BACK, GL_SHININESS, 20.0)
        for i in range(12):
            theta = 2 * math.pi * i / 12
            ex = (ring_r - 1.5) * math.cos(theta)
            ez = (ring_r - 1.5) * math.sin(theta)
            gl_draw_dome(ex, ring_cy - 0.4, ez, 0.28, 4, 6, y_scale=1.4)
            gl_draw_dome(ex, ring_cy - 0.4, ez, 0.28, 4, 6, y_scale=-1.4)

        glEnable(GL_TEXTURE_2D)
        glEndList()
        self.ids.append((lid, 'chandelier_frame'))

    # ------------------------------------------------------------------
    # Byzantine mosaic panels
    # ------------------------------------------------------------------

    def _build_mosaic_panels(self):
        """
        Large mosaic panels on gallery walls.
        Deësis Mosaic (south gallery), Virgin and Child (east apse).
        """
        lid = glGenLists(1)
        glNewList(lid, GL_COMPILE)
        glEnable(GL_TEXTURE_2D)
        set_material_gold_mosaic()

        hw = NAVE_WIDTH  / 2.0
        hl = NAVE_LENGTH / 2.0
        gy = GALLERY_FLOOR_Y

        # Deësis Mosaic — south gallery, upper level
        # 6 wide × 4 tall rectangular panel
        glBindTexture(GL_TEXTURE_2D, self.tm.get('mosaic_deesis'))
        panel_w = 6.0
        panel_h = 4.0
        dz  =  10.0   # east of centre
        dxf = -hw + 10.1  # on the south gallery inner wall
        gl_draw_quad(
            (dxf, gy + 1.0,          dz - panel_w / 2),
            (dxf, gy + 1.0,          dz + panel_w / 2),
            (dxf, gy + 1.0 + panel_h, dz + panel_w / 2),
            (dxf, gy + 1.0 + panel_h, dz - panel_w / 2),
            1, 0, 0
        )

        # Virgin and Child — east semi-dome apse
        # 8-unit diameter semicircular panel at east wall
        glBindTexture(GL_TEXTURE_2D, self.tm.get('mosaic_seraph'))
        ap_r = 8.0
        ap_z = hl - 1.0
        ap_y = SEMI_DOME_OFFSET_Z * 0.4
        glBegin(GL_TRIANGLE_FAN)
        glNormal3f(0, 0, -1)
        glTexCoord2f(0.5, 0.5)
        glVertex3f(0, ap_y + ap_r * 0.6, ap_z)
        for i in range(SEG_MED + 1):
            a = math.pi * i / SEG_MED
            glTexCoord2f(0.5 - 0.5 * math.cos(a), 0.5 + 0.5 * math.sin(a))
            glVertex3f(ap_r * math.cos(a), ap_y + ap_r * math.sin(a), ap_z)
        glEnd()

        glDisable(GL_TEXTURE_2D)
        glEndList()
        self.ids.append((lid, 'mosaic_panels'))

    # ------------------------------------------------------------------
    # Kürsü (Quran reading stand)
    # ------------------------------------------------------------------

    def _build_kursu(self):
        """
        Tall hexagonal wooden lectern near the mihrab.
        X-frame base, hexagonal top with carved panels.
        """
        lid = glGenLists(1)
        glNewList(lid, GL_COMPILE)
        glEnable(GL_TEXTURE_2D)
        glBindTexture(GL_TEXTURE_2D, self.tm.get('wood'))
        set_material_wood()

        # Position: between mihrab and minbar
        kx = -NAVE_WIDTH / 2.0 + 2.0
        kz =  5.0
        ky = FLOOR_Y

        # X-frame base (two crossing bars)
        glDisable(GL_TEXTURE_2D)
        glMaterialfv(GL_FRONT_AND_BACK, GL_DIFFUSE, [0.30, 0.17, 0.07, 1.0])
        glBegin(GL_LINES)
        glNormal3f(0, 1, 0)
        glColor3f(0.30, 0.17, 0.07)
        for sign in (+1, -1):
            glVertex3f(kx - 0.6 * sign, ky,        kz - 0.6)
            glVertex3f(kx + 0.6 * sign, ky + 1.8,  kz + 0.6)
        glEnd()
        glColor3f(1, 1, 1)
        glEnable(GL_TEXTURE_2D)
        glBindTexture(GL_TEXTURE_2D, self.tm.get('wood'))

        # Hexagonal top stand
        gl_draw_octagonal_column(kx, ky + 1.8, kz, 0.5, 0.4, 0.3, segs=6)
        gl_draw_disk(kx, ky + 2.1, kz, 0.6, 6)

        glDisable(GL_TEXTURE_2D)
        glEndList()
        self.ids.append((lid, 'kursu'))

    # ------------------------------------------------------------------
    # Suspended aisle lamps
    # ------------------------------------------------------------------

    def _build_suspended_lamps(self):
        """
        Clusters of 3-5 coloured glass mosque lamps in the aisles.
        Teardrop shapes hanging from chains.
        """
        lid = glGenLists(1)
        glNewList(lid, GL_COMPILE)

        hw  = NAVE_WIDTH  / 2.0
        hl  = NAVE_LENGTH / 2.0
        xo  = 22.0   # aisle x position (between nave columns and wall)

        lamp_colors = [
            (0.9, 0.1, 0.1),   # ruby red
            (0.1, 0.1, 0.8),   # cobalt blue
            (0.1, 0.65, 0.15), # emerald green
            (0.9, 0.55, 0.1),  # amber
        ]
        hang_y = 10.0   # hang height from ground

        # North and south aisle lamp clusters
        for xs in (+xo, -xo):
            for zi in range(-3, 4):
                cz = zi * 9.0

                glDisable(GL_TEXTURE_2D)
                for k in range(4):
                    lx = xs + (k - 1.5) * 0.8
                    lz = cz + (k % 2 - 0.5) * 0.5
                    col = lamp_colors[k % 4]

                    glMaterialfv(GL_FRONT_AND_BACK, GL_DIFFUSE,
                                 [col[0], col[1], col[2], 0.9])
                    glMaterialfv(GL_FRONT_AND_BACK, GL_EMISSION,
                                 [col[0] * 0.5, col[1] * 0.5, col[2] * 0.5, 1.0])
                    glMaterialfv(GL_FRONT_AND_BACK, GL_SPECULAR, [0.7, 0.7, 0.7, 1.0])
                    glMaterialf (GL_FRONT_AND_BACK, GL_SHININESS, 60.0)

                    # Teardrop lamp body
                    gl_draw_dome(lx, hang_y, lz, 0.35, 4, 8, y_scale=1.3)
                    glMaterialfv(GL_FRONT_AND_BACK, GL_EMISSION, [0.0, 0.0, 0.0, 1.0])
                    gl_draw_cone(lx, hang_y, lz, 0.35, 0.55, 8)

                    # Chain link to ceiling
                    glMaterialfv(GL_FRONT_AND_BACK, GL_DIFFUSE, [0.5, 0.4, 0.2, 1.0])
                    glBegin(GL_LINES)
                    glNormal3f(0, 1, 0)
                    glVertex3f(lx, hang_y + 0.55, lz)
                    glVertex3f(lx, hang_y + 3.5,  lz)
                    glEnd()

        glMaterialfv(GL_FRONT_AND_BACK, GL_EMISSION, [0.0, 0.0, 0.0, 1.0])
        glEnable(GL_TEXTURE_2D)
        glEndList()
        self.ids.append((lid, 'suspended_lamps'))

    # ------------------------------------------------------------------
    # Sultan's loge
    # ------------------------------------------------------------------

    def _build_sultan_loge(self):
        """
        Hünkâr Mahfili: elevated private gallery box in the SE upper gallery.
        Gilt columns, bronze screen, small domed interior.
        """
        lid = glGenLists(1)
        glNewList(lid, GL_COMPILE)
        glEnable(GL_TEXTURE_2D)

        # Position: SE gallery
        lx  = -NAVE_WIDTH / 2.0 + 4.5
        ly  = GALLERY_FLOOR_Y + 0.5
        lz  =  NAVE_LENGTH / 2.0 - 8.0
        lw  = 6.0; ld = 5.0; lh = 3.0

        glBindTexture(GL_TEXTURE_2D, self.tm.get('marble_white'))
        set_material_marble_white()

        # Floor
        gl_draw_box(lx, ly, lz - ld, lx + lw, ly + 0.2, lz, tex_scale=2.0)

        # 4 gilt support columns
        glBindTexture(GL_TEXTURE_2D, self.tm.get('marble_porphyry'))
        set_material_porphyry()
        for (cx, cz) in [(lx + 0.5, lz - ld + 0.5), (lx + lw - 0.5, lz - ld + 0.5),
                          (lx + 0.5, lz - 0.5),       (lx + lw - 0.5, lz - 0.5)]:
            gl_draw_cylinder(cx, GALLERY_FLOOR_Y - 5, cz, 0.2, 0.2, ly - GALLERY_FLOOR_Y + 5, SEG_LOW)

        # Screen walls (3 sides)
        glBindTexture(GL_TEXTURE_2D, self.tm.get('marble_white'))
        set_material_marble_white()
        # Back wall
        gl_draw_box(lx, ly + 0.2, lz - ld, lx + lw, ly + lh, lz - ld + 0.1, tex_scale=2.0)
        # Side walls
        gl_draw_box(lx,           ly + 0.2, lz - ld, lx + 0.1, ly + lh, lz, tex_scale=2.0)
        gl_draw_box(lx + lw - 0.1, ly + 0.2, lz - ld, lx + lw, ly + lh, lz, tex_scale=2.0)

        # Small domed ceiling
        glBindTexture(GL_TEXTURE_2D, self.tm.get('gold_mosaic'))
        set_material_gold_mosaic()
        gl_draw_dome(lx + lw / 2, ly + lh, lz - ld / 2, lw / 2 * 0.8,
                     stacks=6, slices=12, inward=True, y_scale=0.6)

        glDisable(GL_TEXTURE_2D)
        glEndList()
        self.ids.append((lid, 'sultan_loge'))

    # ------------------------------------------------------------------
    # Ablution fountain (interior south aisle)
    # ------------------------------------------------------------------

    def _build_ablution_fountain(self):
        """Small interior marble ablution basin in the south aisle."""
        lid = glGenLists(1)
        glNewList(lid, GL_COMPILE)
        glEnable(GL_TEXTURE_2D)
        glBindTexture(GL_TEXTURE_2D, self.tm.get('marble_white'))
        set_material_marble_white()

        # Position: south aisle
        fx = -NAVE_WIDTH / 2.0 + 6.0
        fz = -15.0
        fy = FLOOR_Y

        # Pedestal
        gl_draw_cylinder(fx, fy, fz, 0.3, 0.25, 1.0, SEG_LOW)
        # Octagonal basin
        gl_draw_octagonal_column(fx, fy + 1.0, fz, 1.2, 1.2, 0.4, segs=8)
        gl_draw_ring(fx, fy + 1.4, fz, 0.8, 1.2, segs=8)

        # Spout arms (4)
        for i in range(4):
            theta = math.pi / 2 * i
            sx = fx + 0.6 * math.cos(theta)
            sz = fz + 0.6 * math.sin(theta)
            glDisable(GL_TEXTURE_2D)
            glBegin(GL_LINES)
            glNormal3f(0, 1, 0)
            glColor3f(0.80, 0.65, 0.20)
            glVertex3f(fx, fy + 1.6, fz)
            glVertex3f(sx, fy + 1.4, sz)
            glEnd()
            glColor3f(1, 1, 1)
            glEnable(GL_TEXTURE_2D)
            glBindTexture(GL_TEXTURE_2D, self.tm.get('marble_white'))

        glDisable(GL_TEXTURE_2D)
        glEndList()
        self.ids.append((lid, 'ablution_fountain'))
