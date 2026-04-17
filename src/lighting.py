"""
lighting.py — Fixed-Function OpenGL Lighting (GL_LIGHT0 … GL_LIGHT7)
              + shader-facing accessors for modern-GL renderer.

Eight light sources are used:
  LIGHT0  Directional sun  (animated day/night)
  LIGHT1  Dome-apex point  (warm gold interior glow)
  LIGHT2  Chandelier ring  (warm yellow, updated each frame by animation)
  LIGHT3  East apse point  (cool white)
  LIGHT4  West fill point  (cool white)
  LIGHT5  North gallery    (soft white)
  LIGHT6  South gallery    (soft white)
  LIGHT7  Global ambient   (dim directional, always on)

LIGHT1-7 are the «artificial» interior lights that can be toggled on/off
at runtime via toggle_artificial_lights().  When off, only the sun/moon
(LIGHT0) illuminates the scene, making the interior dramatically darker.

Material properties are set via glMaterialfv per mesh in hagia_sophia.py /
interior_decorations.py (using the set_material_* helpers in utils.py).
"""

import math
import numpy as np
from OpenGL.GL import (
    glEnable, glDisable,
    glLightfv, glLightf, glLightModelfv, glLightModeli,
    GL_LIGHTING, GL_NORMALIZE,
    GL_LIGHT0, GL_LIGHT1, GL_LIGHT2, GL_LIGHT3,
    GL_LIGHT4, GL_LIGHT5, GL_LIGHT6, GL_LIGHT7,
    GL_AMBIENT, GL_DIFFUSE, GL_SPECULAR, GL_POSITION,
    GL_SPOT_DIRECTION, GL_CONSTANT_ATTENUATION,
    GL_LINEAR_ATTENUATION, GL_QUADRATIC_ATTENUATION,
    GL_LIGHT_MODEL_AMBIENT, GL_LIGHT_MODEL_TWO_SIDE,
    GL_COLOR_MATERIAL, GL_FRONT_AND_BACK, GL_AMBIENT_AND_DIFFUSE,
    glColorMaterial,
)


class Lighting:
    """
    Manages all OpenGL fixed-function light sources.

    Call setup() once after GL context is created.
    Call apply() every frame (updates sun position from sun_angle).
    sun_angle is set by AnimationManager from the DayNightCycle.
    """

    def __init__(self):
        self.sun_angle  = 60.0    # degrees; 0=horizon, 90=noon
        self.fog_enabled = True
        self.fog_color   = [0.65, 0.70, 0.80, 1.0]
        self.night_boost = 1.0    # Multiplier for interior lights (night = 3×)
        self.sky_color   = (0.45, 0.60, 0.85, 1.0)   # updated by animation

        # Artificial interior lights toggle (GL_LIGHT1 … GL_LIGHT7)
        self.artificial_lights_on = True

        # Fixed interior light positions
        self._interior_lights = [
            # (GL_LIGHT, pos, ambient, diffuse, specular, const, lin, quad)
            (GL_LIGHT1, [0.0, 65.0, 0.0],
             [0.10, 0.09, 0.04], [0.60, 0.54, 0.35], [0.40, 0.36, 0.20],
             1.0, 0.004, 0.00008),

            (GL_LIGHT2, [0.0, 15.0, 0.0],   # Updated each frame by chandelier
             [0.12, 0.10, 0.05], [0.70, 0.60, 0.38], [0.30, 0.26, 0.15],
             1.0, 0.010, 0.00020),

            (GL_LIGHT3, [0.0, 10.0, 35.0],
             [0.04, 0.04, 0.05], [0.28, 0.28, 0.35], [0.10, 0.10, 0.12],
             1.0, 0.008, 0.00010),

            (GL_LIGHT4, [0.0, 10.0, -35.0],
             [0.04, 0.04, 0.05], [0.28, 0.28, 0.35], [0.10, 0.10, 0.12],
             1.0, 0.008, 0.00010),

            (GL_LIGHT5, [20.0, 18.0, 0.0],
             [0.03, 0.03, 0.04], [0.22, 0.22, 0.24], [0.08, 0.08, 0.09],
             1.0, 0.012, 0.00015),

            (GL_LIGHT6, [-20.0, 18.0, 0.0],
             [0.03, 0.03, 0.04], [0.22, 0.22, 0.24], [0.08, 0.08, 0.09],
             1.0, 0.012, 0.00015),

            (GL_LIGHT7, [0.0, 1.0, 0.0],
             [0.18, 0.16, 0.14], [0.18, 0.16, 0.14], [0.0, 0.0, 0.0],
             1.0, 0.0, 0.0),
        ]

    # ------------------------------------------------------------------
    def setup(self):
        """One-time GL lighting initialisation (call after GL context)."""
        glEnable(GL_LIGHTING)
        glEnable(GL_NORMALIZE)

        # Two-sided lighting (interior surfaces seen from both sides)
        glLightModeli(GL_LIGHT_MODEL_TWO_SIDE, 1)

        # Very low global ambient so we rely on our own lights
        glLightModelfv(GL_LIGHT_MODEL_AMBIENT, [0.05, 0.05, 0.06, 1.0])

        # GL_COLOR_MATERIAL so glColor feeds AMBIENT+DIFFUSE for quick tinting
        glEnable(GL_COLOR_MATERIAL)
        glColorMaterial(GL_FRONT_AND_BACK, GL_AMBIENT_AND_DIFFUSE)

        # Enable all 8 lights
        for gl_light in (GL_LIGHT0, GL_LIGHT1, GL_LIGHT2, GL_LIGHT3,
                          GL_LIGHT4, GL_LIGHT5, GL_LIGHT6, GL_LIGHT7):
            glEnable(gl_light)

        # Set fixed interior lights (they don't change position)
        self._apply_interior_lights(night_boost=1.0)

    # ------------------------------------------------------------------
    def apply(self):
        """
        Update light parameters that change per frame.
        Called once per frame before rendering.
        """
        self._update_sun()
        self._apply_interior_lights(self.night_boost)
        self._apply_fog()

    # ------------------------------------------------------------------
    def _update_sun(self):
        """Compute sun position and colour from self.sun_angle."""
        ang  = math.radians(self.sun_angle)
        # Sun orbits on a great circle with 40° inclination
        sx   =  math.cos(ang) * 100.0
        sy   =  math.sin(ang) * 80.0 + 10.0
        sz   =  math.sin(ang) * 60.0

        elev = max(0.0, math.sin(ang))

        # Colour: warm orange at dawn/dusk, white at noon, off at night
        if elev < 0.01:
            # Night: moon-like blue-white fill
            sun_r, sun_g, sun_b = 0.08, 0.08, 0.14
            amb_r, amb_g, amb_b = 0.02, 0.02, 0.04
        elif elev < 0.15:
            # Dawn/dusk: deep orange
            t = elev / 0.15
            sun_r = 0.90 * t + 0.08 * (1 - t)
            sun_g = 0.45 * t + 0.08 * (1 - t)
            sun_b = 0.20 * t + 0.14 * (1 - t)
            amb_r, amb_g, amb_b = sun_r * 0.15, sun_g * 0.15, sun_b * 0.12
        else:
            # Day: warm white
            t = min(1.0, (elev - 0.15) / 0.6)
            sun_r = 0.90 + t * 0.10
            sun_g = 0.80 + t * 0.15
            sun_b = 0.70 + t * 0.20
            amb_r, amb_g, amb_b = 0.15, 0.14, 0.12

        glLightfv(GL_LIGHT0, GL_POSITION, [sx, sy, sz, 0.0])  # w=0 → directional
        glLightfv(GL_LIGHT0, GL_AMBIENT,  [amb_r, amb_g, amb_b, 1.0])
        glLightfv(GL_LIGHT0, GL_DIFFUSE,  [sun_r, sun_g, sun_b, 1.0])
        glLightfv(GL_LIGHT0, GL_SPECULAR, [sun_r * 0.8, sun_g * 0.8, sun_b * 0.8, 1.0])

    # ------------------------------------------------------------------
    def _apply_interior_lights(self, night_boost=1.0):
        """Apply fixed interior light positions and night-boosted colours.

        When artificial_lights_on is False every interior light unit is
        disabled so only the sun/moon (LIGHT0) contributes, producing a
        dramatically darker interior.
        """
        if not self.artificial_lights_on:
            for (gl_light, *_rest) in self._interior_lights:
                glDisable(gl_light)
            return

        for (gl_light, pos, amb, diff, spec, c, lin, quad) in self._interior_lights:
            glEnable(gl_light)          # re-enable after a previous toggle-off
            b = night_boost
            glLightfv(gl_light, GL_POSITION, pos + [1.0])  # w=1 → point
            glLightfv(gl_light, GL_AMBIENT,  [v * b for v in amb] + [1.0])
            glLightfv(gl_light, GL_DIFFUSE,  [v * b for v in diff] + [1.0])
            glLightfv(gl_light, GL_SPECULAR, [v * b for v in spec] + [1.0])
            glLightf(gl_light,  GL_CONSTANT_ATTENUATION,   c)
            glLightf(gl_light,  GL_LINEAR_ATTENUATION,     lin)
            glLightf(gl_light,  GL_QUADRATIC_ATTENUATION,  quad)

    # ------------------------------------------------------------------
    def toggle_artificial_lights(self):
        """Toggle all interior artificial lights (LIGHT1-7) on or off.

        Returns the new state (True = on).
        """
        self.artificial_lights_on = not self.artificial_lights_on
        return self.artificial_lights_on

    # ------------------------------------------------------------------
    def update_chandelier_position(self, pos):
        """Called by animation manager to move LIGHT2 with chandelier."""
        glLightfv(GL_LIGHT2, GL_POSITION, list(pos) + [1.0])

    # ------------------------------------------------------------------
    def _apply_fog(self):
        """Configure OpenGL fog based on current sky colour."""
        from OpenGL.GL import (glFogi, glFogfv, glFogf, GL_FOG, GL_FOG_MODE,
                                GL_EXP2, GL_FOG_DENSITY, GL_FOG_COLOR,
                                GL_FOG_START, GL_FOG_END, GL_LINEAR)
        if self.fog_enabled:
            glEnable(GL_FOG)
            glFogi(GL_FOG_MODE, GL_EXP2)
            glFogf(GL_FOG_DENSITY, 0.004)   # less aggressive; distant grass/trees visible
            glFogfv(GL_FOG_COLOR, self.fog_color)
        else:
            glDisable(GL_FOG)

    # ------------------------------------------------------------------
    def toggle_fog(self):
        self.fog_enabled = not self.fog_enabled

    # ==================================================================
    # Shader-facing accessors (used by the modern-GL renderer)
    # ==================================================================

    def get_sun_direction(self):
        """Return normalised sun direction vector in world space."""
        ang = math.radians(self.sun_angle)
        sx = math.cos(ang) * 100.0
        sy = math.sin(ang) * 80.0 + 10.0
        sz = math.sin(ang) * 60.0
        ln = math.sqrt(sx * sx + sy * sy + sz * sz)
        if ln < 1e-6:
            return (0.0, 1.0, 0.0)
        return (sx / ln, sy / ln, sz / ln)

    def get_sun_color(self):
        """Return (r, g, b) sun diffuse colour for current angle."""
        ang = math.radians(self.sun_angle)
        elev = max(0.0, math.sin(ang))
        if elev < 0.01:
            return (0.08, 0.08, 0.14)
        elif elev < 0.15:
            t = elev / 0.15
            return (0.90 * t + 0.08 * (1 - t),
                    0.45 * t + 0.08 * (1 - t),
                    0.20 * t + 0.14 * (1 - t))
        else:
            t = min(1.0, (elev - 0.15) / 0.6)
            return (0.90 + t * 0.10, 0.80 + t * 0.15, 0.70 + t * 0.20)

    def get_sun_ambient(self):
        """Return (r, g, b) ambient term for current sun angle."""
        ang = math.radians(self.sun_angle)
        elev = max(0.0, math.sin(ang))
        if elev < 0.01:
            return (0.02, 0.02, 0.04)
        elif elev < 0.15:
            sc = self.get_sun_color()
            return (sc[0] * 0.15, sc[1] * 0.15, sc[2] * 0.12)
        else:
            return (0.15, 0.14, 0.12)

    def get_interior_lights(self):
        """
        Return list of dicts for each active point light (position, colour,
        attenuation), with night_boost already applied to colour.

        Returns an empty list when artificial_lights_on is False so the
        modern-GL shader path skips all point-light contributions.
        """
        if not self.artificial_lights_on:
            return []

        b = self.night_boost
        result = []
        for (gl_light, pos, amb, diff, spec, c, lin, quad) in self._interior_lights:
            result.append({
                'position': list(pos),
                'color':    [d * b for d in diff],
                'constant': c,
                'linear':   lin,
                'quadratic': quad,
            })
        return result

    def get_light_view_matrix(self):
        """4x4 look-at matrix from the sun position toward the origin."""
        sd = self.get_sun_direction()
        eye = np.array([sd[0] * 150.0, sd[1] * 150.0, sd[2] * 150.0],
                       dtype=np.float32)
        center = np.array([0.0, 0.0, 0.0], dtype=np.float32)
        up = np.array([0.0, 1.0, 0.0], dtype=np.float32)
        # Avoid degenerate up vector when sun is directly overhead
        if abs(np.dot(eye / np.linalg.norm(eye), up)) > 0.99:
            up = np.array([0.0, 0.0, 1.0], dtype=np.float32)
        return self._look_at(eye, center, up)

    def get_light_projection(self):
        """Orthographic projection matrix covering the scene for shadows."""
        return self._ortho(-120, 120, -120, 120, 1.0, 400.0)

    # ------------------------------------------------------------------
    # Matrix helpers (pure numpy, no GL calls)
    # ------------------------------------------------------------------

    @staticmethod
    def _look_at(eye, center, up):
        f = center - eye
        f = f / np.linalg.norm(f)
        s = np.cross(f, up)
        s = s / np.linalg.norm(s)
        u = np.cross(s, f)
        m = np.identity(4, dtype=np.float32)
        m[0, :3] = s
        m[1, :3] = u
        m[2, :3] = -f
        m[0, 3] = -np.dot(s, eye)
        m[1, 3] = -np.dot(u, eye)
        m[2, 3] =  np.dot(f, eye)
        return m

    @staticmethod
    def _ortho(left, right, bottom, top, near, far):
        m = np.zeros((4, 4), dtype=np.float32)
        m[0, 0] =  2.0 / (right - left)
        m[1, 1] =  2.0 / (top - bottom)
        m[2, 2] = -2.0 / (far - near)
        m[0, 3] = -(right + left) / (right - left)
        m[1, 3] = -(top + bottom) / (top - bottom)
        m[2, 3] = -(far + near) / (far - near)
        m[3, 3] =  1.0
        return m
