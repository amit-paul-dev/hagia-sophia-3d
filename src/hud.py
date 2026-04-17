"""
hud.py — 2D Heads-Up Display (Pygame + OpenGL ortho projection)

Draws:
  FPS counter         Top-left
  Mode indicator      Camera mode (Walk/Fly/Orbit)
  Compass rose        Top-right (N/S/E/W ring)
  Time-of-day arc     Sun/moon position indicator
  Info card           Bottom-centre (location name + historical note)
  Controls help       (H to toggle; fades after 5 s)
  Mini-map            (M to toggle; top-down 2D plan)

Implementation:
  All 2D rendering uses Pygame's font system with a temporary orthographic
  projection (glOrtho) so we can use GL_QUADS for background boxes and
  Pygame's surface-blit trick for text.

  Text-rendering path:
    1. Render string with pygame.font.Font → RGBA surface
    2. glTexSubImage2D into a small scratch texture
    3. Draw a textured quad at the correct screen position
"""

import math
import pygame
import numpy as np
from OpenGL.GL import (
    glMatrixMode, glPushMatrix, glPopMatrix,
    glLoadIdentity, glOrtho,
    glEnable, glDisable, GL_TEXTURE_2D, GL_BLEND,
    glBlendFunc, GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA,
    glBindTexture, glTexImage2D, glTexSubImage2D,
    GL_TEXTURE_2D as TEX2D,
    GL_RGBA, GL_UNSIGNED_BYTE,
    glGenTextures, glTexParameteri,
    GL_TEXTURE_WRAP_S, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE,
    GL_TEXTURE_MIN_FILTER, GL_TEXTURE_MAG_FILTER, GL_LINEAR,
    glBegin, glEnd, glVertex2f, glTexCoord2f,
    GL_QUADS, GL_TRIANGLE_FAN, GL_LINE_LOOP, GL_LINES,
    glColor4f, glColor3f,
    GL_PROJECTION, GL_MODELVIEW,
    glDepthMask, GL_FALSE, GL_TRUE,
    glLineWidth,
    GL_LIGHTING,
    glUseProgram,
)

# ------------------------------------------------------------------
# Constants
# ------------------------------------------------------------------

COMPASS_RADIUS  = 38
COMPASS_X       = 70     # from right edge
COMPASS_Y       = 70     # from top edge
HELP_FADE_TIME  = 5.0    # seconds before controls help fades

CONTROLS_TEXT = [
    "WASD        Move",
    "Mouse       Look",
    "Scroll      Speed",
    "V           Walk / Fly mode",
    "O           Orbit mode",
    "T           Guided tour",
    "Space       Next viewpoint (tour)",
    "H           Toggle this help",
    "F           Fullscreen",
    "G           Toggle fog",
    "L           Interior lights on/off",
    "P           Pause animations",
    "ESC         Quit",
]


class HUD:
    """
    2-D heads-up display rendered via OpenGL orthographic projection.

    render() is called once per frame after the 3D scene is drawn.
    """

    def __init__(self, width, height):
        self.width  = width
        self.height = height

        self.show_help   = True
        self.help_timer  = 0.0   # seconds since last key press
        self.show_minimap = False

        self._init_fonts()
        self._init_text_texture()

        # Info card state
        self._info_label  = None
        self._info_text   = None
        self._info_alpha  = 0.0
        self._info_target = 0.0

    def resize(self, width, height):
        self.width  = width
        self.height = height

    def toggle_help(self):
        self.show_help  = not self.show_help
        self.help_timer = 0.0

    def toggle_minimap(self):
        self.show_minimap = not self.show_minimap

    # ------------------------------------------------------------------
    # Main render entry point
    # ------------------------------------------------------------------

    def render(self, fps, camera, animations, lighting=None):
        """
        Draw all 2D HUD elements.
        Called after 3D rendering each frame.

        lighting: optional Lighting instance; used to show the artificial
                  light on/off indicator in the top-left corner.
        """
        dt = 1.0 / max(1.0, fps)
        self._update_info_card(animations, dt)

        self._begin_2d()

        # FPS + mode
        mode_str = camera.mode.upper()
        self._draw_text(f"FPS: {fps:.0f}  [{mode_str}]",
                        8, 8, (255, 230, 100))

        # Artificial light indicator (lamp icon + ON/OFF label)
        if lighting is not None:
            self._draw_light_indicator(lighting.artificial_lights_on)

        # Compass rose (top-right)
        cx = self.width  - COMPASS_X
        cy = COMPASS_Y
        self._draw_compass(cx, cy, camera.yaw)

        # Time-of-day arc
        self._draw_time_arc(cx, COMPASS_Y + COMPASS_RADIUS + 28, animations.day_night)

        # Controls help
        if self.show_help:
            self._draw_help()

        # Tour info card
        if animations.guided_tour.active:
            label, info = animations.guided_tour.get_current_info()
            self._info_label  = label
            self._info_text   = info
            self._info_target = 1.0
        else:
            self._info_target = 0.0

        if self._info_alpha > 0.02:
            self._draw_info_card()

        # Mini-map
        if self.show_minimap:
            self._draw_minimap(camera)

        self._end_2d()

    # ------------------------------------------------------------------
    # Info card update
    # ------------------------------------------------------------------

    def _update_info_card(self, animations, dt):
        """Fade info card in/out."""
        target = self._info_target
        if abs(self._info_alpha - target) < 0.02:
            self._info_alpha = target
        else:
            speed = 2.0
            self._info_alpha += (target - self._info_alpha) * speed * dt
            self._info_alpha  = max(0.0, min(1.0, self._info_alpha))

    # ------------------------------------------------------------------
    # 2D mode setup
    # ------------------------------------------------------------------

    def _begin_2d(self):
        """Switch to orthographic 2D projection for HUD rendering."""
        glUseProgram(0)   # deactivate any GLSL shader
        glMatrixMode(GL_PROJECTION)
        glPushMatrix()
        glLoadIdentity()
        glOrtho(0, self.width, self.height, 0, -1, 1)
        glMatrixMode(GL_MODELVIEW)
        glPushMatrix()
        glLoadIdentity()

        glDisable(GL_LIGHTING)
        glEnable(GL_BLEND)
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
        glDepthMask(GL_FALSE)

    def _end_2d(self):
        """Restore 3D projection."""
        glDepthMask(GL_TRUE)
        glMatrixMode(GL_PROJECTION)
        glPopMatrix()
        glMatrixMode(GL_MODELVIEW)
        glPopMatrix()
        glEnable(GL_LIGHTING)

    # ------------------------------------------------------------------
    # Compass rose
    # ------------------------------------------------------------------

    def _draw_compass(self, cx, cy, yaw_deg):
        """Draw a simple compass ring with N/S/E/W labels."""
        glDisable(GL_TEXTURE_2D)
        r = COMPASS_RADIUS

        # Background circle (semi-transparent dark)
        glColor4f(0.0, 0.0, 0.0, 0.45)
        glBegin(GL_TRIANGLE_FAN)
        glVertex2f(cx, cy)
        for i in range(33):
            a = 2 * math.pi * i / 32
            glVertex2f(cx + r * math.cos(a), cy + r * math.sin(a))
        glEnd()

        # Ring
        glColor4f(0.7, 0.7, 0.5, 0.8)
        glLineWidth(1.5)
        glBegin(GL_LINE_LOOP)
        for i in range(32):
            a = 2 * math.pi * i / 32
            glVertex2f(cx + r * math.cos(a), cy + r * math.sin(a))
        glEnd()

        # Cardinal tick marks
        for deg, label_char in [(0, 'N'), (90, 'E'), (180, 'S'), (270, 'W')]:
            # Adjust for camera yaw: bearing 0 = North (+Z in our system)
            # Camera yaw: 90° = looking toward +Z (East in real world)
            # Our +Z = East (Istanbul convention), so North = yaw 0°
            angle_screen = math.radians(deg - (yaw_deg - 90))
            tx = cx + (r - 6) * math.sin(angle_screen)
            ty = cy - (r - 6) * math.cos(angle_screen)
            col = (255, 80, 60) if label_char == 'N' else (200, 195, 160)
            self._draw_text(label_char, int(tx) - 4, int(ty) - 6, col)

        # Heading needle (points in current look direction)
        needle_a = math.radians(-(yaw_deg - 90))   # screen up = North
        nx = cx + (r - 8) * math.sin(needle_a)
        ny = cy - (r - 8) * math.cos(needle_a)
        glColor4f(1.0, 0.3, 0.3, 0.9)
        glLineWidth(2.5)
        glBegin(GL_LINES)
        glVertex2f(cx, cy)
        glVertex2f(nx, ny)
        glEnd()
        glLineWidth(1.5)
        glColor4f(1, 1, 1, 1)

    # ------------------------------------------------------------------
    # Time-of-day arc
    # ------------------------------------------------------------------

    def _draw_time_arc(self, cx, cy, day_night):
        """Small arc showing sun/moon position in the sky."""
        glDisable(GL_TEXTURE_2D)
        tod = day_night.time_of_day
        r   = 20

        # Background
        glColor4f(0.0, 0.0, 0.0, 0.35)
        glBegin(GL_TRIANGLE_FAN)
        glVertex2f(cx, cy)
        for i in range(33):
            a = 2 * math.pi * i / 32
            glVertex2f(cx + r * math.cos(a), cy + r * math.sin(a))
        glEnd()

        # Day arc (6 AM → 6 PM = top half = screen up)
        sun_angle_norm = ((tod - 6.0) / 12.0) * math.pi   # 0 at 6AM, π at 6PM
        sun_x = cx + (r - 5) * math.cos(sun_angle_norm - math.pi / 2)
        sun_y = cy + (r - 5) * math.sin(sun_angle_norm - math.pi / 2)

        is_day = 6.0 < tod < 18.0
        glColor4f(1.0 if is_day else 0.8,
                  0.85 if is_day else 0.85,
                  0.3 if is_day else 0.9,
                  0.9)
        glBegin(GL_TRIANGLE_FAN)
        glVertex2f(sun_x, sun_y)
        for i in range(9):
            a = 2 * math.pi * i / 8
            glVertex2f(sun_x + 4 * math.cos(a), sun_y + 4 * math.sin(a))
        glEnd()

    # ------------------------------------------------------------------
    # Artificial light indicator
    # ------------------------------------------------------------------

    def _draw_light_indicator(self, lights_on):
        """
        Draw a small oil-lamp / bulb icon with ON / OFF label on the
        second line of the top-left HUD area (below the FPS counter).

          [●] Interior lights: ON       ← warm amber glow
          [○] Interior lights: OFF      ← grey hollow circle
        """
        x, y = 8, 28          # pixel position (below FPS line)
        r    = 6               # circle radius

        glDisable(GL_TEXTURE_2D)

        # Filled glow halo when ON
        if lights_on:
            glColor4f(1.0, 0.75, 0.20, 0.25)
            glBegin(GL_TRIANGLE_FAN)
            glVertex2f(x + r, y + r)
            for i in range(17):
                a = 2 * math.pi * i / 16
                glVertex2f(x + r + (r + 4) * math.cos(a),
                           y + r + (r + 4) * math.sin(a))
            glEnd()

        # Solid circle fill
        if lights_on:
            glColor4f(1.0, 0.80, 0.25, 0.95)   # warm amber
        else:
            glColor4f(0.35, 0.32, 0.28, 0.80)  # dim grey

        glBegin(GL_TRIANGLE_FAN)
        glVertex2f(x + r, y + r)
        for i in range(17):
            a = 2 * math.pi * i / 16
            glVertex2f(x + r + r * math.cos(a),
                       y + r + r * math.sin(a))
        glEnd()

        # Circle border
        if lights_on:
            glColor4f(1.0, 0.90, 0.50, 1.0)
        else:
            glColor4f(0.55, 0.50, 0.44, 0.90)
        glLineWidth(1.5)
        glBegin(GL_LINE_LOOP)
        for i in range(16):
            a = 2 * math.pi * i / 16
            glVertex2f(x + r + r * math.cos(a),
                       y + r + r * math.sin(a))
        glEnd()
        glLineWidth(1.5)

        # Label text
        label_col = (255, 210, 80) if lights_on else (140, 130, 115)
        state_str = "ON" if lights_on else "OFF"
        self._draw_text(f"Lights: {state_str}  [L]",
                        x + r * 2 + 6, y + 2, label_col)

    # ------------------------------------------------------------------
    # Controls help
    # ------------------------------------------------------------------

    def _draw_help(self):
        """Render the controls help panel (bottom-left)."""
        panel_x = 10
        panel_y = self.height - len(CONTROLS_TEXT) * 18 - 20
        panel_w = 220
        panel_h = len(CONTROLS_TEXT) * 18 + 10

        glDisable(GL_TEXTURE_2D)
        glColor4f(0.0, 0.0, 0.0, 0.55)
        glBegin(GL_QUADS)
        glVertex2f(panel_x, panel_y)
        glVertex2f(panel_x + panel_w, panel_y)
        glVertex2f(panel_x + panel_w, panel_y + panel_h)
        glVertex2f(panel_x, panel_y + panel_h)
        glEnd()

        for i, line in enumerate(CONTROLS_TEXT):
            self._draw_text(line, panel_x + 6, panel_y + 4 + i * 18, (210, 205, 185))

    # ------------------------------------------------------------------
    # Info card
    # ------------------------------------------------------------------

    def _draw_info_card(self):
        """Render location name and historical note at bottom-centre."""
        if not self._info_label:
            return

        alpha = self._info_alpha
        w   = 500
        h   = 80
        x   = (self.width - w) // 2
        y   = self.height - h - 20

        glDisable(GL_TEXTURE_2D)
        glColor4f(0.0, 0.0, 0.0, 0.60 * alpha)
        glBegin(GL_QUADS)
        glVertex2f(x, y)
        glVertex2f(x + w, y)
        glVertex2f(x + w, y + h)
        glVertex2f(x, y + h)
        glEnd()

        # Gold border
        glColor4f(0.80, 0.65, 0.20, 0.85 * alpha)
        glLineWidth(1.5)
        glBegin(GL_LINE_LOOP)
        glVertex2f(x, y); glVertex2f(x + w, y)
        glVertex2f(x + w, y + h); glVertex2f(x, y + h)
        glEnd()
        glLineWidth(1.5)

        col = (230, 210, 120)
        self._draw_text(self._info_label or "", x + 10, y + 8, col)
        if self._info_text:
            lines = (self._info_text or "").split('\n')
            for i, ln in enumerate(lines):
                self._draw_text(ln, x + 10, y + 28 + i * 18, (195, 190, 175))

    # ------------------------------------------------------------------
    # Mini-map
    # ------------------------------------------------------------------

    def _draw_minimap(self, camera):
        """
        Top-down 2D building plan with player dot.
        Building footprint 75×75 scaled to 120×120 pixels.
        """
        mw, mh = 130, 130
        mx = self.width - mw - 10
        my = self.height - mh - 10
        scale = mw / 80.0

        glDisable(GL_TEXTURE_2D)
        # Background
        glColor4f(0.08, 0.06, 0.04, 0.72)
        glBegin(GL_QUADS)
        glVertex2f(mx, my); glVertex2f(mx + mw, my)
        glVertex2f(mx + mw, my + mh); glVertex2f(mx, my + mh)
        glEnd()

        # Building footprint
        def world_to_map(wx, wz):
            px = mx + mw / 2 + wx * scale
            py = my + mh / 2 + wz * scale
            return px, py

        glColor4f(0.55, 0.50, 0.40, 0.9)
        from utils import NAVE_WIDTH, NAVE_LENGTH
        hw = NAVE_WIDTH  / 2.0
        hl = NAVE_LENGTH / 2.0
        corners = [(-hw, -hl), (hw, -hl), (hw, hl), (-hw, hl)]
        glBegin(GL_LINE_LOOP)
        for wx, wz in corners:
            px, py = world_to_map(wx, wz)
            glVertex2f(px, py)
        glEnd()

        # Dome circle
        glColor4f(0.75, 0.65, 0.20, 0.8)
        from utils import DOME_RADIUS
        glBegin(GL_LINE_LOOP)
        for i in range(24):
            a = 2 * math.pi * i / 24
            px, py = world_to_map(DOME_RADIUS * math.cos(a), DOME_RADIUS * math.sin(a))
            glVertex2f(px, py)
        glEnd()

        # Player dot
        px, py = world_to_map(camera.position[0], camera.position[2])
        glColor4f(1.0, 0.3, 0.3, 1.0)
        glBegin(GL_TRIANGLE_FAN)
        glVertex2f(px, py)
        for i in range(9):
            a = 2 * math.pi * i / 8
            glVertex2f(px + 4 * math.cos(a), py + 4 * math.sin(a))
        glEnd()

        # Look direction arrow
        yaw_r = math.radians(camera.yaw)
        lx = px + 10 * math.cos(yaw_r)
        ly = py + 10 * math.sin(yaw_r)
        glColor4f(1.0, 0.9, 0.3, 0.9)
        glBegin(GL_LINES)
        glVertex2f(px, py); glVertex2f(lx, ly)
        glEnd()

    # ------------------------------------------------------------------
    # Text rendering via Pygame font + scratch GL texture
    # ------------------------------------------------------------------

    def _init_fonts(self):
        """Initialise Pygame font module and create font objects."""
        if not pygame.font.get_init():
            pygame.font.init()
        try:
            self._font_sm  = pygame.font.SysFont('Arial', 14)
            self._font_med = pygame.font.SysFont('Arial', 16)
            self._font_lg  = pygame.font.SysFont('Arial', 20, bold=True)
        except Exception:
            self._font_sm  = pygame.font.Font(None, 18)
            self._font_med = pygame.font.Font(None, 20)
            self._font_lg  = pygame.font.Font(None, 24)

    def _init_text_texture(self):
        """Create a single reusable GL texture for text rendering."""
        self._txt_tex_size = 512
        self._txt_tex      = glGenTextures(1)
        glBindTexture(TEX2D, self._txt_tex)
        glTexParameteri(TEX2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE)
        glTexParameteri(TEX2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE)
        glTexParameteri(TEX2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR)
        glTexParameteri(TEX2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR)
        blank = b'\x00' * (self._txt_tex_size ** 2 * 4)
        glTexImage2D(TEX2D, 0, GL_RGBA,
                     self._txt_tex_size, self._txt_tex_size, 0,
                     GL_RGBA, GL_UNSIGNED_BYTE, blank)

    def _draw_text(self, text, x, y, color=(255, 255, 255)):
        """
        Render a text string at screen position (x, y).
        Uses Pygame font to create RGBA surface, uploads to scratch texture,
        draws a textured quad.
        """
        surf    = self._font_sm.render(text, True, color)
        tw, th  = surf.get_size()
        if tw == 0 or th == 0:
            return

        # Cap to texture size
        tw = min(tw, self._txt_tex_size)
        th = min(th, self._txt_tex_size)
        surf = surf.subsurface((0, 0, tw, th))

        # flipped=False: pygame row-0 (top of text) stored first, maps
        # to GL texcoord v=0 which is assigned to the top of the screen quad
        # → text appears right-side up.
        raw = pygame.image.tobytes(surf, 'RGBA', False)

        glBindTexture(TEX2D, self._txt_tex)
        glTexSubImage2D(TEX2D, 0, 0, 0, tw, th, GL_RGBA, GL_UNSIGNED_BYTE, raw)

        u = tw / self._txt_tex_size
        v = th / self._txt_tex_size

        glEnable(GL_TEXTURE_2D)
        glColor4f(1, 1, 1, 1)
        glBegin(GL_QUADS)
        glTexCoord2f(0, v); glVertex2f(x,      y + th)
        glTexCoord2f(u, v); glVertex2f(x + tw, y + th)
        glTexCoord2f(u, 0); glVertex2f(x + tw, y)
        glTexCoord2f(0, 0); glVertex2f(x,      y)
        glEnd()
        glDisable(GL_TEXTURE_2D)
