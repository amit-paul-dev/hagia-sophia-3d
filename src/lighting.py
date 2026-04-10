"""
lighting.py — OpenGL Lighting Configuration

Sets up multiple light sources to illuminate the Hagia Sophia model:
  - GL_LIGHT0: Sunlight (directional) — day/night cycle animated
  - GL_LIGHT1: Interior ambient (warm golden glow from dome)
  - GL_LIGHT2: Chandelier light (point light at center)
  - GL_LIGHT3: Secondary interior fill light

How OpenGL fixed-function lighting works:
  1. glEnable(GL_LIGHTING) turns on the lighting pipeline
  2. Each light (GL_LIGHT0..7) has ambient, diffuse, specular, position
  3. Materials (glMaterial) define how surfaces reflect light
  4. The lighting equation: color = emission + ambient + diffuse + specular
  5. Position w=0 means directional (sun), w=1 means positional (lamp)

Day/Night Cycle:
  - The sun (GL_LIGHT0) rotates around the Y axis over time
  - Its color shifts from warm white (day) to dim blue (night)
  - Controlled by animation.py's DayNightCycle class

Interaction with other modules:
  - main.py creates Lighting and calls apply() each frame
  - animation.py updates the sun_angle for day/night cycle
  - renderer.py sets per-mesh materials before drawing
"""

import math
from OpenGL.GL import *


class Lighting:
    """
    Manages all OpenGL light sources for the scene.

    The apply() method is called once per frame, after the camera
    transform but before any geometry rendering.
    """

    def __init__(self):
        # Sun position angle (0-360, animated by DayNightCycle)
        self.sun_angle = 45.0  # Start at mid-morning
        self.fog_enabled = True

    def setup(self):
        """
        One-time OpenGL lighting setup.
        Called during initialization after the GL context is created.
        """
        glEnable(GL_LIGHTING)
        glEnable(GL_COLOR_MATERIAL)
        glColorMaterial(GL_FRONT_AND_BACK, GL_AMBIENT_AND_DIFFUSE)

        # Global ambient light (very dim, always present)
        glLightModelfv(GL_LIGHT_MODEL_AMBIENT, [0.15, 0.12, 0.1, 1.0])

        # Enable all 4 lights
        glEnable(GL_LIGHT0)  # Sun
        glEnable(GL_LIGHT1)  # Interior ambient
        glEnable(GL_LIGHT2)  # Chandelier
        glEnable(GL_LIGHT3)  # Fill

        # --- GL_LIGHT1: Interior golden ambient ---
        glLightfv(GL_LIGHT1, GL_AMBIENT,  [0.15, 0.12, 0.06, 1.0])
        glLightfv(GL_LIGHT1, GL_DIFFUSE,  [0.4, 0.35, 0.2, 1.0])
        glLightfv(GL_LIGHT1, GL_SPECULAR, [0.2, 0.18, 0.1, 1.0])
        glLightfv(GL_LIGHT1, GL_POSITION, [0.0, 40.0, 0.0, 1.0])  # w=1: point
        # Attenuation for point light
        glLightf(GL_LIGHT1, GL_CONSTANT_ATTENUATION, 1.0)
        glLightf(GL_LIGHT1, GL_LINEAR_ATTENUATION, 0.005)
        glLightf(GL_LIGHT1, GL_QUADRATIC_ATTENUATION, 0.0001)

        # --- GL_LIGHT2: Chandelier (center, warm) ---
        glLightfv(GL_LIGHT2, GL_AMBIENT,  [0.1, 0.08, 0.04, 1.0])
        glLightfv(GL_LIGHT2, GL_DIFFUSE,  [0.6, 0.5, 0.3, 1.0])
        glLightfv(GL_LIGHT2, GL_SPECULAR, [0.3, 0.25, 0.15, 1.0])
        glLightfv(GL_LIGHT2, GL_POSITION, [0.0, 25.0, 0.0, 1.0])
        glLightf(GL_LIGHT2, GL_CONSTANT_ATTENUATION, 1.0)
        glLightf(GL_LIGHT2, GL_LINEAR_ATTENUATION, 0.008)
        glLightf(GL_LIGHT2, GL_QUADRATIC_ATTENUATION, 0.0002)

        # --- GL_LIGHT3: Fill light (secondary) ---
        glLightfv(GL_LIGHT3, GL_AMBIENT,  [0.05, 0.05, 0.05, 1.0])
        glLightfv(GL_LIGHT3, GL_DIFFUSE,  [0.3, 0.3, 0.35, 1.0])
        glLightfv(GL_LIGHT3, GL_SPECULAR, [0.1, 0.1, 0.1, 1.0])
        glLightfv(GL_LIGHT3, GL_POSITION, [0.0, 15.0, -30.0, 1.0])

        # Fog for atmospheric depth
        if self.fog_enabled:
            self._setup_fog()

    def _setup_fog(self):
        """
        Set up distance fog for atmospheric perspective.

        Fog makes distant objects fade toward the fog color,
        creating a sense of depth and atmosphere.
        """
        glEnable(GL_FOG)
        glFogi(GL_FOG_MODE, GL_LINEAR)
        glFogfv(GL_FOG_COLOR, [0.7, 0.75, 0.85, 1.0])  # Light blue-gray
        glFogf(GL_FOG_START, 80.0)   # Fog starts at 80 units
        glFogf(GL_FOG_END, 250.0)    # Full fog at 250 units
        glHint(GL_FOG_HINT, GL_NICEST)

    def apply(self):
        """
        Update light positions/colors each frame.
        Called after camera.apply() in the render loop.

        The sun (GL_LIGHT0) position and color are computed from
        self.sun_angle, which is updated by the DayNightCycle animation.
        """
        # Calculate sun position (orbiting around Y axis)
        angle_rad = math.radians(self.sun_angle)
        sun_x = math.cos(angle_rad) * 100.0
        sun_y = math.sin(angle_rad) * 80.0 + 20.0  # Keep above horizon
        sun_z = math.sin(angle_rad) * 60.0

        # Sun color depends on elevation
        elevation = max(0.0, math.sin(angle_rad))
        sun_r = 0.3 + elevation * 0.7
        sun_g = 0.3 + elevation * 0.6
        sun_b = 0.35 + elevation * 0.4

        glLightfv(GL_LIGHT0, GL_POSITION, [sun_x, sun_y, sun_z, 0.0])  # w=0: directional
        glLightfv(GL_LIGHT0, GL_AMBIENT,  [sun_r * 0.2, sun_g * 0.2, sun_b * 0.2, 1.0])
        glLightfv(GL_LIGHT0, GL_DIFFUSE,  [sun_r, sun_g, sun_b, 1.0])
        glLightfv(GL_LIGHT0, GL_SPECULAR, [sun_r * 0.8, sun_g * 0.8, sun_b * 0.8, 1.0])

        # Update fog color based on time of day
        fog_r = 0.5 + elevation * 0.2
        fog_g = 0.55 + elevation * 0.2
        fog_b = 0.65 + elevation * 0.2
        glFogfv(GL_FOG_COLOR, [fog_r, fog_g, fog_b, 1.0])

    def toggle_fog(self):
        """Toggle fog on/off."""
        self.fog_enabled = not self.fog_enabled
        if self.fog_enabled:
            glEnable(GL_FOG)
        else:
            glDisable(GL_FOG)
