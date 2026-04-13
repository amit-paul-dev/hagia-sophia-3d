"""
renderer.py — Hybrid Fixed-Function + Modern-GL Renderer

Two-pass rendering when GLSL shaders are available:
  Pass 1  Shadow map — render depth from sun's perspective into a 2048x2048 FBO
  Pass 2  Main scene — per-pixel Blinn-Phong + shadow lookup via GLSL 1.20

Falls back to the legacy fixed-function pipeline if shader compilation or
FBO creation fails (shader_ok == False).

Frame rendering order:
  1. Shadow pass   (depth only, light POV)
  2. Clear + camera setup
  3. Lit geometry   (shader active)
  4. Unlit geometry (trees, chandelier, particles, light shafts, stars)
  5. HUD            (drawn by hud.py, orthographic)
"""

import math
import traceback
import numpy as np
from OpenGL.GL import *
from OpenGL.GLU import gluPerspective, gluLookAt

from shaders import ShaderManager

# Labels drawn WITHOUT the lighting shader (unlit / special blend)
_UNLIT_LABELS = frozenset({'trees'})

# Shadow map resolution
_SHADOW_SIZE = 2048


class Renderer:
    """
    Manages scene rendering with optional modern-GL enhancements.

    Attributes:
      display_lists   list of (gl_list_id, label)
      shader_ok       True when shaders + shadow FBO are available
    """

    def __init__(self):
        self.display_lists = []
        self.width         = 1280
        self.height        = 720
        self.fog_enabled   = True
        self.shader_ok     = False

        self._shaders      = None
        self._shadow_fbo   = 0
        self._shadow_tex   = 0

    # ==================================================================
    # Initialisation
    # ==================================================================

    def init_gl(self, width, height):
        """Set up core GL state, then attempt shader + FBO creation."""
        glEnable(GL_DEPTH_TEST)
        glDepthFunc(GL_LEQUAL)
        # Face culling is disabled: the dome strips produce CW-wound triangles
        # when viewed from directly above, so they would be incorrectly culled.
        # All materials use GL_FRONT_AND_BACK so double-sided lighting is correct.
        glDisable(GL_CULL_FACE)

        glEnable(GL_BLEND)
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)

        glEnable(GL_TEXTURE_2D)
        glTexEnvi(GL_TEXTURE_ENV, GL_TEXTURE_ENV_MODE, GL_MODULATE)
        glShadeModel(GL_SMOOTH)

        glPointSize(3.0)
        glLineWidth(1.5)
        glClearColor(0.40, 0.55, 0.80, 1.0)

        self.resize(width, height)

        self._init_shaders_and_fbo()

    def _init_shaders_and_fbo(self):
        """Compile shaders and create the shadow FBO. Non-fatal on failure."""
        try:
            sm = ShaderManager()
            sm.init()
            if not sm.ok:
                return

            fbo, tex = self._create_shadow_fbo(_SHADOW_SIZE)
            if fbo == 0:
                return

            self._shaders    = sm
            self._shadow_fbo = fbo
            self._shadow_tex = tex
            self.shader_ok   = True
            print(f"[renderer] Shadow FBO created ({_SHADOW_SIZE}x{_SHADOW_SIZE}).")
        except Exception:
            traceback.print_exc()
            print("[renderer] Shader/FBO init failed — using fixed-function fallback.")
            self.shader_ok = False

    @staticmethod
    def _create_shadow_fbo(size):
        """Create depth-only FBO + depth texture with hardware PCF."""
        tex = glGenTextures(1)
        glBindTexture(GL_TEXTURE_2D, tex)
        glTexImage2D(GL_TEXTURE_2D, 0, GL_DEPTH_COMPONENT24,
                     size, size, 0, GL_DEPTH_COMPONENT, GL_FLOAT, None)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE)
        # Hardware PCF: compare mode so shadow2D() returns 0/1
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_COMPARE_MODE,
                        GL_COMPARE_R_TO_TEXTURE)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_COMPARE_FUNC, GL_LEQUAL)
        glBindTexture(GL_TEXTURE_2D, 0)

        fbo = glGenFramebuffers(1)
        glBindFramebuffer(GL_FRAMEBUFFER, fbo)
        glFramebufferTexture2D(GL_FRAMEBUFFER, GL_DEPTH_ATTACHMENT,
                               GL_TEXTURE_2D, tex, 0)
        glDrawBuffer(GL_NONE)
        glReadBuffer(GL_NONE)

        status = glCheckFramebufferStatus(GL_FRAMEBUFFER)
        glBindFramebuffer(GL_FRAMEBUFFER, 0)

        if status != GL_FRAMEBUFFER_COMPLETE:
            print(f"[renderer] FBO incomplete (status={status}).")
            glDeleteTextures([tex])
            glDeleteFramebuffers(1, [fbo])
            return 0, 0

        return fbo, tex

    def resize(self, width, height):
        if height == 0:
            height = 1
        self.width  = width
        self.height = height
        glViewport(0, 0, width, height)
        glMatrixMode(GL_PROJECTION)
        glLoadIdentity()
        gluPerspective(60.0, width / height, 0.5, 600.0)
        glMatrixMode(GL_MODELVIEW)
        glLoadIdentity()

    # ==================================================================
    # Scene compilation
    # ==================================================================

    def set_display_lists(self, display_list_ids):
        self.display_lists = display_list_ids
        print(f"Renderer: {len(self.display_lists)} display lists registered.")

    # ==================================================================
    # Per-frame rendering
    # ==================================================================

    def render_frame(self, camera, lighting, animations, texture_manager):
        if self.shader_ok:
            self._render_modern(camera, lighting, animations, texture_manager)
        else:
            self._render_fixed(camera, lighting, animations, texture_manager)

    # ------------------------------------------------------------------
    # Modern path (shader + shadow map)
    # ------------------------------------------------------------------

    def _render_modern(self, camera, lighting, animations, texture_manager):
        sm = self._shaders

        # ── Pass 1: shadow map ────────────────────────────────────────
        light_view = lighting.get_light_view_matrix()
        light_proj = lighting.get_light_projection()
        light_vp   = light_proj @ light_view

        glBindFramebuffer(GL_FRAMEBUFFER, self._shadow_fbo)
        glViewport(0, 0, _SHADOW_SIZE, _SHADOW_SIZE)
        glClear(GL_DEPTH_BUFFER_BIT)

        # Disable colour writes and face culling quirks for shadow pass
        glColorMask(GL_FALSE, GL_FALSE, GL_FALSE, GL_FALSE)
        glDisable(GL_BLEND)

        # Set matrices via fixed-function (ftransform() reads them)
        glMatrixMode(GL_PROJECTION)
        glPushMatrix()
        glLoadMatrixf(light_proj.T.astype(np.float32))

        glMatrixMode(GL_MODELVIEW)
        glPushMatrix()
        glLoadMatrixf(light_view.T.astype(np.float32))

        sm.use_depth()

        # Draw all lit geometry into the shadow map
        for (lid, label) in self.display_lists:
            if label in _UNLIT_LABELS or label == 'chandelier_frame':
                continue
            glCallList(lid)

        sm.use_none()

        # Restore matrices
        glMatrixMode(GL_PROJECTION)
        glPopMatrix()
        glMatrixMode(GL_MODELVIEW)
        glPopMatrix()

        glColorMask(GL_TRUE, GL_TRUE, GL_TRUE, GL_TRUE)
        glEnable(GL_BLEND)
        glBindFramebuffer(GL_FRAMEBUFFER, 0)

        # ── Pass 2: main scene with shader ────────────────────────────
        sc = lighting.sky_color
        sky_r = min(1.0, 0.08 + sc[0] * 0.92)
        sky_g = min(1.0, 0.08 + sc[1] * 0.92)
        sky_b = min(1.0, 0.08 + sc[2] * 0.92)
        glClearColor(sky_r, sky_g, sky_b, 1.0)

        glViewport(0, 0, self.width, self.height)
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)

        # Camera view matrix
        glMatrixMode(GL_MODELVIEW)
        glLoadIdentity()
        pos    = camera.position
        target = pos + camera.front
        gluLookAt(pos[0], pos[1], pos[2],
                  target[0], target[1], target[2],
                  0.0, 1.0, 0.0)

        # Fixed-function lighting still applied (needed by glFrontMaterial
        # in the shader to read material properties via compatibility)
        glEnable(GL_LIGHTING)
        glEnable(GL_NORMALIZE)

        # Compute inverse camera view matrix for world-space recovery
        cam_view = np.zeros((4, 4), dtype=np.float32)
        glGetFloatv(GL_MODELVIEW_MATRIX, cam_view)
        cam_view = cam_view.T  # GL stores column-major
        try:
            inv_view = np.linalg.inv(cam_view).astype(np.float32)
        except np.linalg.LinAlgError:
            inv_view = np.identity(4, dtype=np.float32)

        # Bias matrix: maps [-1,1] clip coords to [0,1] texcoords
        bias = np.array([
            [0.5, 0.0, 0.0, 0.5],
            [0.0, 0.5, 0.0, 0.5],
            [0.0, 0.0, 0.5, 0.5],
            [0.0, 0.0, 0.0, 1.0],
        ], dtype=np.float32)
        shadow_matrix = (bias @ light_vp).astype(np.float32)

        # Activate main shader and upload uniforms
        sm.use_main()

        # Matrices
        sm.set_mat4('u_shadow_matrix', shadow_matrix.flatten('C'))
        sm.set_mat4('u_inv_view', inv_view.flatten('C'))

        # Shadow texture on unit 1
        glActiveTexture(GL_TEXTURE1)
        glBindTexture(GL_TEXTURE_2D, self._shadow_tex)
        sm.set_int('u_shadow_map', 1)

        # Scene texture on unit 0
        glActiveTexture(GL_TEXTURE0)
        sm.set_int('u_texture', 0)
        sm.set_int('u_use_texture', 1)

        # Sun
        sd = lighting.get_sun_direction()
        sc_sun = lighting.get_sun_color()
        sa = lighting.get_sun_ambient()
        sm.set_vec3('u_sun_dir',     sd[0], sd[1], sd[2])
        sm.set_vec3('u_sun_color',   sc_sun[0], sc_sun[1], sc_sun[2])
        sm.set_vec3('u_sun_ambient', sa[0], sa[1], sa[2])

        # Camera position
        sm.set_vec3('u_view_pos', pos[0], pos[1], pos[2])

        # Point lights
        lights = lighting.get_interior_lights()
        sm.set_int('u_num_lights', len(lights))
        for i, lt in enumerate(lights):
            pfx = f'u_lights[{i}]'
            p = lt['position']
            c = lt['color']
            sm.set_vec3(pfx + '.position',      p[0], p[1], p[2])
            sm.set_vec3(pfx + '.color',          c[0], c[1], c[2])
            sm.set_float(pfx + '.constant_att',  lt['constant'])
            sm.set_float(pfx + '.linear_att',    lt['linear'])
            sm.set_float(pfx + '.quadratic_att', lt['quadratic'])

        # Fog
        sm.set_int('u_use_fog', 1 if lighting.fog_enabled else 0)
        sm.set_float('u_fog_density', 0.004)
        fc = lighting.fog_color
        sm.set_vec3('u_fog_color', fc[0], fc[1], fc[2])

        # Draw lit geometry
        glEnable(GL_TEXTURE_2D)
        glColor4f(1.0, 1.0, 1.0, 1.0)
        for (lid, label) in self.display_lists:
            if label in _UNLIT_LABELS or label == 'chandelier_frame':
                continue
            glCallList(lid)

        sm.use_none()  # back to fixed-function for unlit stuff

        # ── Chandelier (with model transform) ─────────────────────────
        cpos = animations.chandelier.get_position()
        glPushMatrix()
        glTranslatef(cpos[0], cpos[1], cpos[2])
        for (lid, label) in self.display_lists:
            if label == 'chandelier_frame':
                glCallList(lid)
                break
        glPopMatrix()
        lighting.update_chandelier_position([cpos[0], cpos[1], cpos[2]])

        # ── Unlit display lists (trees, etc.) ─────────────────────────
        for (lid, label) in self.display_lists:
            if label in _UNLIT_LABELS:
                glCallList(lid)

        # ── Particles ─────────────────────────────────────────────────
        self._draw_particles(animations.particles)

        # ── Light shafts ──────────────────────────────────────────────
        if lighting.sun_angle > 10 and lighting.sun_angle < 170:
            self._draw_light_shafts(lighting)

        # ── Stars (night) ─────────────────────────────────────────────
        if lighting.sun_angle < 10 or lighting.sun_angle > 170:
            self._draw_stars(animations.day_night)

        glDisable(GL_LIGHTING)
        glDisable(GL_TEXTURE_2D)
        # Ensure texture unit 0 is active for HUD
        glActiveTexture(GL_TEXTURE0)

    # ------------------------------------------------------------------
    # Fixed-function fallback (unchanged from original)
    # ------------------------------------------------------------------

    def _render_fixed(self, camera, lighting, animations, texture_manager):
        sc = lighting.sky_color
        sky_r = min(1.0, 0.08 + sc[0] * 0.92)
        sky_g = min(1.0, 0.08 + sc[1] * 0.92)
        sky_b = min(1.0, 0.08 + sc[2] * 0.92)
        glClearColor(sky_r, sky_g, sky_b, 1.0)
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)

        glMatrixMode(GL_MODELVIEW)
        glLoadIdentity()
        pos    = camera.position
        target = pos + camera.front
        gluLookAt(pos[0], pos[1], pos[2],
                  target[0], target[1], target[2],
                  0.0, 1.0, 0.0)

        glEnable(GL_LIGHTING)
        glEnable(GL_NORMALIZE)

        glEnable(GL_TEXTURE_2D)
        glColor4f(1.0, 1.0, 1.0, 1.0)
        for (lid, label) in self.display_lists:
            if label == 'chandelier_frame':
                continue
            glCallList(lid)

        cpos = animations.chandelier.get_position()
        glPushMatrix()
        glTranslatef(cpos[0], cpos[1], cpos[2])
        for (lid, label) in self.display_lists:
            if label == 'chandelier_frame':
                glCallList(lid)
                break
        glPopMatrix()
        lighting.update_chandelier_position([cpos[0], cpos[1], cpos[2]])

        self._draw_particles(animations.particles)

        if lighting.sun_angle > 10 and lighting.sun_angle < 170:
            self._draw_light_shafts(lighting)

        if lighting.sun_angle < 10 or lighting.sun_angle > 170:
            self._draw_stars(animations.day_night)

        glDisable(GL_LIGHTING)
        glDisable(GL_TEXTURE_2D)

    # ==================================================================
    # Shared helpers (used by both paths)
    # ==================================================================

    def _draw_particles(self, particle_system):
        glDisable(GL_LIGHTING)
        glDisable(GL_TEXTURE_2D)
        glPointSize(2.5)
        particles = particle_system.get_particles()
        glBegin(GL_POINTS)
        for p in particles:
            life  = p['life']
            alpha = min(0.7, (1.0 - (life % 1.0) * 0.4))
            glColor4f(0.98, 0.94, 0.85, alpha * 0.5)
            glVertex3f(*p['pos'])
        glEnd()
        glPointSize(3.0)
        glColor4f(1, 1, 1, 1)
        glEnable(GL_LIGHTING)

    def _draw_light_shafts(self, lighting):
        from utils import DOME_RADIUS, DRUM_BASE, DRUM_HEIGHT, DRUM_WINDOWS, FLOOR_Y

        glDisable(GL_LIGHTING)
        glDisable(GL_TEXTURE_2D)
        glDepthMask(GL_FALSE)
        glBlendFunc(GL_SRC_ALPHA, GL_ONE)

        n  = DRUM_WINDOWS
        r  = DOME_RADIUS
        yb = DRUM_BASE + DRUM_HEIGHT * 0.5
        yf = FLOOR_Y + 0.5

        sun_rad = math.radians(lighting.sun_angle)
        sun_dir = (math.cos(sun_rad), 0.0, math.sin(sun_rad))

        for i in range(n):
            theta = 2 * math.pi * i / n
            wx = r * math.cos(theta)
            wz = r * math.sin(theta)
            dot = wx * sun_dir[0] + wz * sun_dir[2]
            if dot < 0.3:
                continue
            tx = -math.sin(theta) * 0.8
            tz =  math.cos(theta) * 0.8
            alpha = 0.05 * min(1.0, dot)
            glBegin(GL_QUADS)
            glColor4f(1.0, 0.96, 0.80, alpha)
            glVertex3f(wx - tx, yb, wz - tz)
            glVertex3f(wx + tx, yb, wz + tz)
            glVertex3f(wx * 0.3 + tx, yf, wz * 0.3 + tz)
            glVertex3f(wx * 0.3 - tx, yf, wz * 0.3 - tz)
            glEnd()

        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
        glDepthMask(GL_TRUE)
        glColor4f(1, 1, 1, 1)
        glEnable(GL_LIGHTING)

    def _draw_stars(self, day_night):
        glDisable(GL_LIGHTING)
        glDisable(GL_TEXTURE_2D)
        glPointSize(2.0)
        stars = day_night.get_stars()
        glBegin(GL_POINTS)
        for sx, sy, sz, brightness in stars:
            glColor4f(brightness, brightness, brightness * 0.95, 1.0)
            glVertex3f(sx, sy, sz)
        glEnd()

        moon_pos, moon_brightness = day_night.get_moon()
        if moon_brightness > 0.1:
            mx, my, mz = moon_pos
            glPointSize(max(4.0, 8.0 * moon_brightness))
            glBegin(GL_POINTS)
            glColor4f(0.95, 0.95, 0.88, moon_brightness)
            glVertex3f(mx, my, mz)
            glEnd()

        glPointSize(3.0)
        glColor4f(1, 1, 1, 1)
        glEnable(GL_LIGHTING)

    # ==================================================================
    # Cleanup
    # ==================================================================

    def cleanup(self):
        for (lid, _) in self.display_lists:
            glDeleteLists(lid, 1)
        self.display_lists.clear()
        if self._shadow_fbo:
            glDeleteFramebuffers(1, [self._shadow_fbo])
        if self._shadow_tex:
            glDeleteTextures([self._shadow_tex])
