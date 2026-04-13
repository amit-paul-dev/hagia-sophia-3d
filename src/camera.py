"""
camera.py — Multi-Mode Camera System

Modes:
  WALK      Locked to floor height 1.7 m; AABB collision with outer walls.
  FLY       Unrestricted 6-DOF movement.
  ORBIT     Circles a fixed point (exterior view). Mouse drag to orbit.

All modes:
  WASD      Move
  Mouse     Look (yaw/pitch)
  V         Toggle Walk ↔ Fly
  O         Toggle Orbit mode on/off
  Scroll    Speed adjust

Interaction with other modules:
  - main.py creates Camera and calls process_keyboard / process_mouse each frame
  - renderer.py calls gluLookAt with camera.position and camera.front
  - animation.py / GuidedTour calls set_position_and_target for auto-pilot
"""

import math
import numpy as np
from utils import (
    look_at_matrix, normalize, vec3,
    CAMERA_START_POS, CAMERA_SPEED, MOUSE_SENSITIVITY,
    NAVE_WIDTH, NAVE_LENGTH, WALL_THICKNESS, WALL_HEIGHT,
    NARTHEX_DEPTH, EXONARTHEX_DEPTH, NARTHEX_H,
)

WALK  = 'walk'
FLY   = 'fly'
ORBIT = 'orbit'


class Camera:
    """
    FPS-style camera with Walk, Fly, and Orbit modes.

    Coordinate system:
      +X = North, +Y = Up, +Z = East
    """

    def __init__(self, position=None, yaw=90.0, pitch=-5.0):
        if position is not None:
            self.position = np.array(position, dtype=np.float32)
        else:
            self.position = np.array(CAMERA_START_POS, dtype=np.float32)

        self.yaw   = yaw
        self.pitch = pitch
        self.speed = CAMERA_SPEED
        self.sensitivity = MOUSE_SENSITIVITY

        self.mode       = FLY
        self.walk_height = 1.7   # Eye height above floor in walk mode

        # Orbit mode state
        self.orbit_target  = np.array([0.0, 15.0, 0.0], dtype=np.float32)
        self.orbit_radius  = 90.0
        self.orbit_theta   = 90.0   # azimuth (degrees)
        self.orbit_phi     = 20.0   # elevation (degrees)

        # Direction vectors
        self.front    = np.array([0.0, 0.0, 1.0], dtype=np.float32)
        self.right    = np.array([1.0, 0.0, 0.0], dtype=np.float32)
        self.up       = np.array([0.0, 1.0, 0.0], dtype=np.float32)
        self.world_up = np.array([0.0, 1.0, 0.0], dtype=np.float32)

        self._update_vectors()

    # ------------------------------------------------------------------
    # Per-frame update
    # ------------------------------------------------------------------

    def process_keyboard(self, keys, dt):
        """
        Move camera based on currently pressed keys.
        dt: seconds since last frame.
        """
        import pygame
        vel = self.speed * dt

        if self.mode == ORBIT:
            # Orbit: WASD adjusts orbit angles and radius
            if keys[pygame.K_w]: self.orbit_phi = min(85.0, self.orbit_phi + 30.0 * dt)
            if keys[pygame.K_s]: self.orbit_phi = max(-10.0, self.orbit_phi - 30.0 * dt)
            if keys[pygame.K_a]: self.orbit_theta -= 40.0 * dt
            if keys[pygame.K_d]: self.orbit_theta += 40.0 * dt
            if keys[pygame.K_SPACE]:     self.orbit_radius = max(10.0, self.orbit_radius - vel * 2)
            if keys[pygame.K_LSHIFT]:    self.orbit_radius = min(300.0, self.orbit_radius + vel * 2)
            self._update_orbit_position()
            return

        if self.mode == WALK:
            move_dir = normalize(np.array([self.front[0], 0.0, self.front[2]], dtype=np.float32))
        else:
            move_dir = self.front

        if keys[pygame.K_w]: self.position += move_dir * vel
        if keys[pygame.K_s]: self.position -= move_dir * vel
        if keys[pygame.K_a]: self.position -= self.right * vel
        if keys[pygame.K_d]: self.position += self.right * vel

        if self.mode == FLY:
            if keys[pygame.K_SPACE]:  self.position += self.world_up * vel
            if keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT]:
                self.position -= self.world_up * vel

        # Walk: clamp to floor height
        if self.mode == WALK:
            self.position[1] = self.walk_height
            self._apply_wall_collision()

        # Hard floor
        self.position[1] = max(0.3, self.position[1])

    def process_mouse(self, dx, dy):
        """
        Rotate camera based on mouse delta.
        In ORBIT mode, adjusts orbit angles.
        """
        if self.mode == ORBIT:
            self.orbit_theta += dx * self.sensitivity
            self.orbit_phi   = max(-10.0, min(85.0, self.orbit_phi - dy * self.sensitivity))
            self._update_orbit_position()
        else:
            self.yaw   += dx * self.sensitivity
            self.pitch  = max(-89.0, min(89.0, self.pitch - dy * self.sensitivity))
            self._update_vectors()

    def adjust_speed(self, delta):
        """Scroll-wheel speed adjustment."""
        self.speed = max(2.0, min(120.0, self.speed + delta * 2.0))

    # ------------------------------------------------------------------
    # Mode management
    # ------------------------------------------------------------------

    def toggle_fly_mode(self):
        """Cycle Walk → Fly → Walk."""
        if self.mode == WALK:
            self.mode = FLY
        else:
            self.mode = WALK
            self.position[1] = self.walk_height

    def toggle_orbit_mode(self):
        """Toggle orbit mode on/off, preserving position otherwise."""
        if self.mode == ORBIT:
            self.mode = FLY
        else:
            self.mode = ORBIT
            # Compute orbit parameters from current position
            dp = self.position - self.orbit_target
            self.orbit_radius = float(np.linalg.norm(dp))
            self.orbit_phi    = math.degrees(math.asin(dp[1] / max(0.1, self.orbit_radius)))
            self.orbit_theta  = math.degrees(math.atan2(dp[2], dp[0]))
            self._update_orbit_position()

    @property
    def fly_mode(self):
        """Legacy attribute used by main.py."""
        return self.mode == FLY

    # ------------------------------------------------------------------
    # Position / view matrix
    # ------------------------------------------------------------------

    def get_view_matrix(self):
        """Return the 4×4 view matrix (used by HUD and old-style code)."""
        eye    = self.position
        center = self.position + self.front
        return look_at_matrix(eye, center, self.world_up)

    def get_position(self):
        return self.position.copy()

    def set_position_and_target(self, pos, target):
        """
        Teleport camera to pos looking at target.
        Used by GuidedTour and preset viewpoints.
        """
        self.position = np.array(pos, dtype=np.float32)
        direction     = normalize(np.array(target, dtype=np.float32) - self.position)
        self.pitch    = math.degrees(math.asin(float(np.clip(direction[1], -1.0, 1.0))))
        self.yaw      = math.degrees(math.atan2(float(direction[2]), float(direction[0])))
        self._update_vectors()

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _apply_wall_collision(self):
        """
        AABB collision with the building's outer walls.
        The building footprint has two connected zones:
          Main nave:  X in [-hw, +hw], Z in [-hl, +hl]
          Narthex:    X in [-hw, +hw], Z in [narthex_z, -hl]
        Walls are WALL_THICKNESS thick.
        Entrance door is centred at X=0 on the western narthex face.
        """
        px = float(self.position[0])
        pz = float(self.position[2])
        hw = NAVE_WIDTH / 2.0
        hl = NAVE_LENGTH / 2.0
        wt = WALL_THICKNESS
        m  = 0.4
        nz = -hl - NARTHEX_DEPTH - EXONARTHEX_DEPTH
        door_hw = 3.5

        inner_n =  hw - wt - m   # inner face of N wall
        inner_s = -hw + wt + m   # inner face of S wall
        inner_e =  hl - wt - m   # inner face of E wall
        outer_w =  nz + wt + m   # inner face of W narthex wall

        in_main    = (inner_s < px < inner_n) and (-hl + wt + m < pz < inner_e)
        in_narthex = (inner_s < px < inner_n) and (outer_w < pz < -hl + wt + m)
        inside = in_main or in_narthex

        if inside:
            if px > inner_n: self.position[0] = inner_n
            if px < inner_s: self.position[0] = inner_s
            if in_main:
                if pz > inner_e: self.position[2] = inner_e
            if in_narthex:
                if pz < outer_w:
                    if abs(px) < door_hw:
                        pass  # door — allow exit
                    else:
                        self.position[2] = outer_w
        else:
            # Push camera out of wall volume if it clips inside
            in_wall_x = (-hw - m < px < -hw + wt + m) or (hw - wt - m < px < hw + m)
            in_wall_z_main = (-hl - m < pz < hl + m)
            in_wall_z_nrth = (nz - m < pz < -hl + wt + m)

            # N wall
            if px > hw - wt - m and px < hw + m and -hl < pz < hl:
                self.position[0] = hw + m
            # S wall
            if px < -hw + wt + m and px > -hw - m and -hl < pz < hl:
                self.position[0] = -hw - m
            # E wall
            if pz > hl - wt - m and pz < hl + m and -hw < px < hw:
                self.position[2] = hl + m
            # W narthex wall (door exception)
            if nz - m < pz < nz + wt + m and -hw < px < hw:
                if abs(px) >= door_hw:
                    self.position[2] = nz - m

    def _update_vectors(self):
        """Recompute front/right/up from yaw and pitch."""
        yaw_r   = math.radians(self.yaw)
        pitch_r = math.radians(self.pitch)

        self.front = normalize(np.array([
            math.cos(yaw_r) * math.cos(pitch_r),
            math.sin(pitch_r),
            math.sin(yaw_r) * math.cos(pitch_r),
        ], dtype=np.float32))

        self.right = normalize(np.cross(self.front, self.world_up))
        self.up    = normalize(np.cross(self.right, self.front))

    def _update_orbit_position(self):
        """Recalculate position from orbit (theta, phi, radius, target)."""
        phi_r   = math.radians(self.orbit_phi)
        theta_r = math.radians(self.orbit_theta)
        r       = self.orbit_radius

        dx = r * math.cos(phi_r) * math.cos(theta_r)
        dy = r * math.sin(phi_r)
        dz = r * math.cos(phi_r) * math.sin(theta_r)

        self.position = self.orbit_target + np.array([dx, dy, dz], dtype=np.float32)

        # Camera always looks at orbit_target
        direction  = normalize(self.orbit_target - self.position)
        self.pitch = math.degrees(math.asin(float(np.clip(direction[1], -1.0, 1.0))))
        self.yaw   = math.degrees(math.atan2(float(direction[2]), float(direction[0])))
        self._update_vectors()
