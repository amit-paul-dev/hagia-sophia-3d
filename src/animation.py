"""
animation.py — Dynamic Motion and Animation Controllers

This module manages all animated elements in the scene:
  - DayNightCycle: Sun orbit creating dynamic lighting changes
  - ChandelierSwing: Pendulum swaying of the interior chandelier
  - ParticleSystem: Floating dust motes in dome light beams
  - FountainParticles: Water spray from courtyard fountain
  - GuidedTour: Auto-pilot camera through key viewpoints

Each animation class follows the same pattern:
  1. __init__() sets up initial state
  2. update(delta_time) advances the animation
  3. get_*() methods return current state for rendering

Interaction with other modules:
  - main.py creates AnimationManager and calls update() each frame
  - lighting.py reads sun_angle from DayNightCycle
  - renderer.py reads particle positions for rendering
  - camera.py is controlled by GuidedTour when active
"""

import math
import random
import numpy as np
from utils import DOME_BASE_HEIGHT, DOME_RADIUS


class AnimationManager:
    """
    Central manager for all animations.
    Delegates update() calls to individual animation controllers.
    """

    def __init__(self):
        self.day_night = DayNightCycle()
        self.chandelier = ChandelierSwing()
        self.particles = ParticleSystem()
        self.fountain = FountainParticles()
        self.guided_tour = GuidedTour()
        self.enabled = True

    def update(self, delta_time):
        """Advance all animations by delta_time seconds."""
        if not self.enabled:
            return
        self.day_night.update(delta_time)
        self.chandelier.update(delta_time)
        self.particles.update(delta_time)
        self.fountain.update(delta_time)

    def toggle(self):
        """Pause/resume all animations."""
        self.enabled = not self.enabled


class DayNightCycle:
    """
    Simulates sun movement across the sky.

    The sun_angle rotates from 0° to 360° over the cycle_duration.
    This angle is read by lighting.py to set GL_LIGHT0's position
    and color, creating dynamic lighting that shifts from dawn
    through noon to dusk and night.

    Time mapping:
      0°-90°:   Dawn → Morning
      90°-180°: Noon → Afternoon
      180°-270°: Sunset → Dusk
      270°-360°: Night → Pre-dawn
    """

    def __init__(self, cycle_duration=120.0):
        """
        Args:
            cycle_duration: Seconds for one full day cycle
        """
        self.angle = 45.0  # Start mid-morning
        self.cycle_duration = cycle_duration
        self.speed = 360.0 / cycle_duration  # degrees per second

    def update(self, delta_time):
        """Advance the sun position."""
        self.angle = (self.angle + self.speed * delta_time) % 360.0

    def get_sun_angle(self):
        """Return current sun angle in degrees."""
        return self.angle


class ChandelierSwing:
    """
    Pendulum-style swaying animation for the dome chandelier.

    Uses a simple harmonic oscillator: angle = A * sin(ω*t + φ)
    The chandelier swings on two axes (X and Z) with slightly
    different frequencies to create a natural figure-8 pattern.
    """

    def __init__(self):
        self.time = 0.0
        self.amplitude = 3.0      # Max swing angle in degrees
        self.freq_x = 0.5         # Hz (oscillations per second)
        self.freq_z = 0.4         # Slightly different for X vs Z
        self.damping = 0.0        # No damping for continuous swing
        # Chandelier position (center of dome, hanging down)
        self.base_pos = np.array([0.0, DOME_BASE_HEIGHT - 5.0, 0.0])

    def update(self, delta_time):
        """Advance the swing animation."""
        self.time += delta_time

    def get_offset(self):
        """
        Return the (dx, dy, dz) offset from the chandelier's rest position.
        These offsets are applied as translation in the renderer.
        """
        angle_x = self.amplitude * math.sin(2 * math.pi * self.freq_x * self.time)
        angle_z = self.amplitude * math.sin(2 * math.pi * self.freq_z * self.time)

        # Convert pendulum angle to linear offset (small angle approximation)
        rope_length = 5.0
        dx = rope_length * math.sin(math.radians(angle_x))
        dz = rope_length * math.sin(math.radians(angle_z))
        # Slight vertical bob from pendulum geometry
        dy = -rope_length * (1 - math.cos(math.radians(max(abs(angle_x), abs(angle_z)))))

        return np.array([dx, dy, dz])

    def get_position(self):
        """Return current chandelier world position."""
        return self.base_pos + self.get_offset()


class ParticleSystem:
    """
    Floating dust motes in the dome light beams.

    Particles drift slowly downward with slight random motion,
    simulating dust illuminated by sunlight streaming through
    the dome windows.

    Each particle is a simple point with position and velocity.
    When a particle falls below the floor, it's recycled to the top.
    """

    MAX_PARTICLES = 60

    def __init__(self):
        self.particles = []
        self._init_particles()

    def _init_particles(self):
        """Create initial particles scattered through the dome space."""
        for _ in range(self.MAX_PARTICLES):
            self.particles.append({
                'pos': np.array([
                    random.uniform(-12, 12),
                    random.uniform(5, DOME_BASE_HEIGHT + DOME_RADIUS - 5),
                    random.uniform(-12, 12),
                ], dtype=np.float32),
                'vel': np.array([
                    random.uniform(-0.2, 0.2),
                    random.uniform(-0.5, -0.1),  # Slow downward drift
                    random.uniform(-0.2, 0.2),
                ], dtype=np.float32),
                'life': random.uniform(0, 1),  # For fade effect
                'size': random.uniform(0.1, 0.3),
            })

    def update(self, delta_time):
        """
        Move particles and recycle those that fall below floor.
        Also adds slight random perturbation for organic movement.
        """
        for p in self.particles:
            # Random wind perturbation
            p['vel'][0] += random.uniform(-0.1, 0.1) * delta_time
            p['vel'][2] += random.uniform(-0.1, 0.1) * delta_time

            p['pos'] += p['vel'] * delta_time
            p['life'] += delta_time * 0.1

            # Recycle fallen particles
            if p['pos'][1] < 1.0:
                p['pos'][1] = DOME_BASE_HEIGHT + random.uniform(-5, 10)
                p['pos'][0] = random.uniform(-12, 12)
                p['pos'][2] = random.uniform(-12, 12)
                p['vel'][1] = random.uniform(-0.5, -0.1)
                p['life'] = 0.0

    def get_particles(self):
        """Return list of particle dicts for rendering."""
        return self.particles


class FountainParticles:
    """
    Water spray particles from the courtyard fountain.

    Particles launch upward from the fountain center, arc under
    gravity, and are recycled when they fall below water level.
    Uses simple projectile physics: y' = vy, vy' = -gravity.
    """

    MAX_PARTICLES = 40

    def __init__(self):
        self.particles = []
        self.fountain_pos = np.array([0.0, 2.5, -65.0])  # Fountain top
        self._init_particles()

    def _init_particles(self):
        """Create water particles with random velocities."""
        for _ in range(self.MAX_PARTICLES):
            self.particles.append(self._new_particle())

    def _new_particle(self):
        """Create a fresh particle launching from the fountain."""
        return {
            'pos': self.fountain_pos.copy() + np.array([
                random.uniform(-0.3, 0.3), 0,
                random.uniform(-0.3, 0.3)
            ]),
            'vel': np.array([
                random.uniform(-1.5, 1.5),
                random.uniform(3.0, 6.0),  # Upward launch
                random.uniform(-1.5, 1.5),
            ], dtype=np.float32),
            'life': 0.0,
        }

    def update(self, delta_time):
        """Apply gravity and recycle fallen particles."""
        gravity = 9.8
        for p in self.particles:
            p['vel'][1] -= gravity * delta_time  # Gravity
            p['pos'] += p['vel'] * delta_time
            p['life'] += delta_time

            # Recycle when below fountain base
            if p['pos'][1] < 0.3 or p['life'] > 3.0:
                new_p = self._new_particle()
                p['pos'] = new_p['pos']
                p['vel'] = new_p['vel']
                p['life'] = 0.0

    def get_particles(self):
        """Return list of particle dicts for rendering."""
        return self.particles


class GuidedTour:
    """
    Auto-pilot camera that visits key viewpoints.

    When activated (press T), the camera smoothly moves between
    predefined viewpoints:
      1. Exterior approach from the west
      2. Entrance close-up
      3. Interior nave view
      4. Under the dome looking up
      5. Gallery level view
      6. Exterior wide shot from the east

    Uses linear interpolation for smooth transitions.
    """

    VIEWPOINTS = [
        # (position, look_target, label)
        ([0, 6, -70], [0, 15, 0], "Approaching from West"),
        ([0, 8, -48], [0, 15, -37], "Entrance View"),
        ([0, 6, -20], [0, 25, 0], "Interior Nave"),
        ([0, 6, 0], [0, 45, 0], "Under the Dome"),
        ([25, 14, 0], [0, 25, 0], "Gallery Level"),
        ([0, 20, 70], [0, 30, 0], "Eastern Exterior"),
        ([40, 8, -50], [0, 30, 0], "Northeast Corner"),
    ]

    def __init__(self):
        self.active = False
        self.current_idx = 0
        self.transition_time = 0.0
        self.transition_duration = 4.0  # Seconds per transition
        self.pause_time = 0.0
        self.pause_duration = 2.0  # Seconds at each viewpoint

    def toggle(self):
        """Activate/deactivate the guided tour."""
        self.active = not self.active
        if self.active:
            self.current_idx = 0
            self.transition_time = 0.0
            self.pause_time = 0.0

    def update(self, delta_time, camera):
        """
        Update guided tour and control the camera.

        Returns True if tour is active and controlling the camera.
        """
        if not self.active:
            return False

        n = len(self.VIEWPOINTS)
        if self.current_idx >= n - 1:
            self.active = False
            return False

        # Pause at viewpoint
        if self.pause_time < self.pause_duration:
            self.pause_time += delta_time
            pos, target, _ = self.VIEWPOINTS[self.current_idx]
            camera.set_position_and_target(pos, target)
            return True

        # Transition between viewpoints
        self.transition_time += delta_time
        t = min(1.0, self.transition_time / self.transition_duration)
        # Smooth ease-in-out
        t = t * t * (3 - 2 * t)

        pos_a, target_a, _ = self.VIEWPOINTS[self.current_idx]
        pos_b, target_b, _ = self.VIEWPOINTS[self.current_idx + 1]

        lerp_pos = [a + (b - a) * t for a, b in zip(pos_a, pos_b)]
        lerp_target = [a + (b - a) * t for a, b in zip(target_a, target_b)]

        camera.set_position_and_target(lerp_pos, lerp_target)

        if t >= 1.0:
            self.current_idx += 1
            self.transition_time = 0.0
            self.pause_time = 0.0

        return True

    def get_current_label(self):
        """Return the label for the current viewpoint."""
        if not self.active:
            return ""
        idx = min(self.current_idx, len(self.VIEWPOINTS) - 1)
        return self.VIEWPOINTS[idx][2]
