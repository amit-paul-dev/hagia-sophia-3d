"""
camera.py — First-Person-Style Camera System

This module implements an FPS camera for exploring the Hagia Sophia.
It handles:
  - WASD keyboard movement (forward/back/strafe)
  - Mouse-look (yaw and pitch rotation)
  - Fly mode (free 3D movement) and Walk mode (locked to ground)
  - Speed adjustment via scroll wheel

How it works:
  1. The camera stores a position (x, y, z) and two angles (yaw, pitch)
  2. Each frame, _update_vectors() computes front/right/up direction
     vectors from yaw and pitch using trigonometry
  3. Keyboard input moves the position along these direction vectors
  4. Mouse input adjusts yaw (left/right) and pitch (up/down)
  5. apply() calls gluLookAt to set the OpenGL view matrix

The camera is designed so all vector math is in pure Python/numpy
(no OpenGL dependency for the math). Only apply() touches OpenGL,
making future conversion to a matrix-based approach straightforward.

Interaction with other modules:
  - main.py creates a Camera and calls process_keyboard/process_mouse
    each frame, then calls apply() before rendering
  - hud.py reads camera.position for the coordinate display
  - animation.py can set camera position for guided tours
"""

import math
import numpy as np
from OpenGL.GL import *
from OpenGL.GLU import *

from utils import CAMERA_START_POS, CAMERA_SPEED, MOUSE_SENSITIVITY, normalize


class Camera:
    """
    FPS-style camera with position, yaw, pitch.

    Coordinate system:
      +X = right (North)
      +Y = up
      +Z = forward when yaw=90 (East)
    
    Default yaw=90 means camera initially looks toward +Z.
    """

    def __init__(self, position=None, yaw=90.0, pitch=0.0):
        """
        Initialize camera.

        Args:
            position: Starting [x, y, z] or None for default
            yaw:      Initial horizontal angle in degrees
            pitch:    Initial vertical angle in degrees
        """
        if position is not None:
            self.position = np.array(position, dtype=np.float32)
        else:
            self.position = np.array(CAMERA_START_POS, dtype=np.float32)

        self.yaw = yaw
        self.pitch = pitch
        self.speed = CAMERA_SPEED
        self.sensitivity = MOUSE_SENSITIVITY

        # Fly mode: True = free 3D movement, False = locked to walk_height
        self.fly_mode = True
        self.walk_height = 6.0  # Eye height above ground in walk mode

        # Direction vectors (computed from yaw/pitch)
        self.front = np.array([0.0, 0.0, 1.0], dtype=np.float32)
        self.right = np.array([1.0, 0.0, 0.0], dtype=np.float32)
        self.up    = np.array([0.0, 1.0, 0.0], dtype=np.float32)
        self.world_up = np.array([0.0, 1.0, 0.0], dtype=np.float32)

        self._update_vectors()

    def _update_vectors(self):
        """
        Recalculate front/right/up vectors from yaw and pitch.

        This is the core of the camera system. The math:
          front.x = cos(yaw) * cos(pitch)
          front.y = sin(pitch)
          front.z = sin(yaw) * cos(pitch)

        Then right = cross(front, world_up), up = cross(right, front).
        """
        yaw_rad = math.radians(self.yaw)
        pitch_rad = math.radians(self.pitch)

        self.front = normalize(np.array([
            math.cos(yaw_rad) * math.cos(pitch_rad),
            math.sin(pitch_rad),
            math.sin(yaw_rad) * math.cos(pitch_rad),
        ], dtype=np.float32))

        self.right = normalize(np.cross(self.front, self.world_up))
        self.up = normalize(np.cross(self.right, self.front))

    def process_keyboard(self, keys, delta_time):
        """
        Move the camera based on currently pressed keys.

        In fly mode, movement follows the camera's front vector.
        In walk mode, vertical component is removed so you stay on ground.

        Args:
            keys: pygame.key.get_pressed() result
            delta_time: Seconds since last frame (for frame-rate independence)
        """
        import pygame

        velocity = self.speed * delta_time

        # In walk mode, project movement onto XZ plane
        if self.fly_mode:
            move_dir = self.front
        else:
            move_dir = normalize(np.array(
                [self.front[0], 0.0, self.front[2]], dtype=np.float32
            ))

        if keys[pygame.K_w]:
            self.position += move_dir * velocity
        if keys[pygame.K_s]:
            self.position -= move_dir * velocity
        if keys[pygame.K_a]:
            self.position -= self.right * velocity
        if keys[pygame.K_d]:
            self.position += self.right * velocity
        if keys[pygame.K_SPACE]:
            if self.fly_mode:
                self.position += self.world_up * velocity
        if keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT]:
            if self.fly_mode:
                self.position -= self.world_up * velocity

        # Lock height in walk mode
        if not self.fly_mode:
            self.position[1] = self.walk_height

        # Hard floor — never let the camera sink underground in any mode
        # 0.3 units gives a natural "feet on ground" feel
        self.position[1] = max(0.3, self.position[1])

    def process_mouse(self, dx, dy):
        """
        Rotate the camera view based on mouse movement.

        dx moves yaw (horizontal), dy moves pitch (vertical).
        Pitch is clamped to [-89, 89] to prevent gimbal flip.

        Args:
            dx: Horizontal mouse delta (pixels)
            dy: Vertical mouse delta (pixels)
        """
        self.yaw += dx * self.sensitivity
        self.pitch -= dy * self.sensitivity  # Invert Y for natural feel
        self.pitch = max(-89.0, min(89.0, self.pitch))
        self._update_vectors()

    def apply(self):
        """
        Apply the camera transform to the OpenGL modelview matrix.

        Uses gluLookAt which sets up the view matrix from:
          - eye:    camera position
          - center: position + front (what we're looking at)
          - up:     camera's up vector
        """
        eye = self.position
        center = self.position + self.front

        glMatrixMode(GL_MODELVIEW)
        glLoadIdentity()
        gluLookAt(
            eye[0], eye[1], eye[2],
            center[0], center[1], center[2],
            self.up[0], self.up[1], self.up[2],
        )

    def get_position(self):
        """Return a copy of the current position."""
        return self.position.copy()

    def toggle_fly_mode(self):
        """Toggle between fly mode and walk mode."""
        self.fly_mode = not self.fly_mode
        if not self.fly_mode:
            self.position[1] = self.walk_height

    def adjust_speed(self, delta):
        """Adjust movement speed (clamped to [2, 100])."""
        self.speed = max(2.0, min(100.0, self.speed + delta))

    def set_position_and_target(self, pos, target):
        """
        Teleport camera to a position looking at a target point.
        Used for preset viewpoints and guided tours.
        """
        self.position = np.array(pos, dtype=np.float32)
        direction = normalize(np.array(target, dtype=np.float32) - self.position)
        self.pitch = math.degrees(math.asin(direction[1]))
        self.yaw = math.degrees(math.atan2(direction[2], direction[0]))
        self._update_vectors()
