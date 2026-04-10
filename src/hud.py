"""
hud.py — Heads-Up Display (2D Text Overlay)

Renders informational text over the 3D scene:
  - FPS counter
  - Camera position coordinates
  - Current mode (fly/walk)
  - Controls help panel (toggle with H)
  - Building info labels
  - Tour label (when guided tour is active)

How 2D text rendering works in OpenGL + Pygame:
  1. Use pygame.font to render text to a Surface (2D image)
  2. Convert the Surface to an OpenGL texture
  3. Switch to orthographic projection (2D mode)
  4. Draw a textured quad at the screen position
  5. Switch back to perspective projection (3D mode)

This technique is called "texture-based text rendering" and is
the standard approach for the fixed-function pipeline.

Interaction with other modules:
  - main.py creates HUD and calls render() each frame
  - camera.py provides position for coordinate display
  - animation.py provides tour labels
"""

import pygame
from OpenGL.GL import *
from OpenGL.GLU import *


class HUD:
    """
    Manages all 2D overlay text rendering.

    Lifecycle:
      1. __init__()  → Initialize fonts
      2. render()    → Draw all HUD elements (called each frame)
    """

    def __init__(self, width, height):
        """
        Args:
            width, height: Window dimensions for positioning
        """
        self.width = width
        self.height = height
        self.show_help = True  # Show controls help panel
        self.show_hud = True   # Master HUD toggle

        # Initialize pygame font system
        pygame.font.init()
        self.font_large = pygame.font.SysFont('Arial', 22, bold=True)
        self.font_small = pygame.font.SysFont('Arial', 16)
        self.font_title = pygame.font.SysFont('Arial', 28, bold=True)

    def resize(self, width, height):
        """Update dimensions when window resizes."""
        self.width = width
        self.height = height

    def render(self, fps, camera, animations, time_of_day=""):
        """
        Draw all HUD elements.

        Temporarily switches to orthographic (2D) projection,
        draws text quads, then restores perspective projection.

        Args:
            fps:        Current frames per second
            camera:     Camera object (for position display)
            animations: AnimationManager (for tour label)
            time_of_day: String description of current lighting
        """
        if not self.show_hud:
            return

        # Switch to 2D orthographic projection
        self._begin_2d()

        # FPS counter (top-right)
        self._draw_text(
            f"FPS: {fps:.0f}",
            self.width - 120, 10,
            self.font_small,
            (200, 255, 200),
        )

        # Camera position (top-right below FPS)
        pos = camera.get_position()
        self._draw_text(
            f"Pos: ({pos[0]:.1f}, {pos[1]:.1f}, {pos[2]:.1f})",
            self.width - 280, 35,
            self.font_small,
            (200, 200, 255),
        )

        # Mode indicator
        mode = "FLY" if camera.fly_mode else "WALK"
        speed = f"Speed: {camera.speed:.0f}"
        self._draw_text(
            f"Mode: {mode}  |  {speed}",
            self.width - 250, 60,
            self.font_small,
            (255, 220, 150),
        )

        # Title
        self._draw_text(
            "Hagia Sophia 3D Walkthrough",
            10, 10,
            self.font_title,
            (255, 255, 255),
        )

        # Tour label (if active)
        tour_label = animations.guided_tour.get_current_label()
        if tour_label:
            self._draw_text(
                f">> {tour_label}",
                self.width // 2 - 100, self.height - 50,
                self.font_large,
                (255, 255, 100),
            )

        # Controls help panel
        if self.show_help:
            self._draw_help_panel()

        # Restore 3D projection
        self._end_2d()

    def _draw_help_panel(self):
        """Draw the controls reference panel at the bottom-left."""
        lines = [
            "═══ Controls ═══",
            "WASD  — Move",
            "Mouse — Look around",
            "Space — Fly up",
            "Shift — Fly down",
            "V     — Toggle Fly/Walk",
            "Scroll— Adjust speed",
            "T     — Guided Tour",
            "G     — Toggle Fog",
            "P     — Pause Animations",
            "F     — Toggle Fullscreen",
            "H     — Toggle this help",
            "1-7   — Preset viewpoints",
            "ESC   — Quit",
        ]

        x = 10
        y = self.height - len(lines) * 22 - 10

        # Semi-transparent background
        self._draw_rect(x - 5, y - 5, 210, len(lines) * 22 + 10,
                        (0, 0, 0, 160))

        for i, line in enumerate(lines):
            color = (255, 220, 100) if i == 0 else (200, 200, 200)
            self._draw_text(line, x, y + i * 22, self.font_small, color)

    def toggle_help(self):
        """Toggle the controls help panel."""
        self.show_help = not self.show_help

    def toggle_hud(self):
        """Toggle the entire HUD on/off."""
        self.show_hud = not self.show_hud

    # ============================================================
    # Low-Level Drawing Helpers
    # ============================================================

    def _begin_2d(self):
        """Switch OpenGL to 2D orthographic projection for HUD."""
        glMatrixMode(GL_PROJECTION)
        glPushMatrix()
        glLoadIdentity()
        glOrtho(0, self.width, self.height, 0, -1, 1)

        glMatrixMode(GL_MODELVIEW)
        glPushMatrix()
        glLoadIdentity()

        glDisable(GL_DEPTH_TEST)
        glDisable(GL_LIGHTING)

    def _end_2d(self):
        """Restore 3D perspective projection after HUD drawing."""
        glEnable(GL_DEPTH_TEST)
        glEnable(GL_LIGHTING)

        glMatrixMode(GL_PROJECTION)
        glPopMatrix()

        glMatrixMode(GL_MODELVIEW)
        glPopMatrix()

    def _draw_text(self, text, x, y, font, color=(255, 255, 255)):
        """
        Render a text string at screen position (x, y).

        Process:
          1. pygame.font renders text to a Surface
          2. Surface is converted to an OpenGL texture
          3. A textured quad is drawn at (x, y)
          4. The temporary texture is deleted
        """
        try:
            surface = font.render(text, True, color)
        except Exception:
            return

        text_data = pygame.image.tostring(surface, "RGBA", True)
        tw, th = surface.get_size()

        if tw == 0 or th == 0:
            return

        # Create temporary texture
        tex_id = glGenTextures(1)
        glBindTexture(GL_TEXTURE_2D, tex_id)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR)
        glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, tw, th, 0,
                     GL_RGBA, GL_UNSIGNED_BYTE, text_data)

        # Draw textured quad
        glEnable(GL_TEXTURE_2D)
        glEnable(GL_BLEND)
        glColor4f(1, 1, 1, 1)

        glBegin(GL_QUADS)
        glTexCoord2f(0, 1); glVertex2f(x, y)
        glTexCoord2f(1, 1); glVertex2f(x + tw, y)
        glTexCoord2f(1, 0); glVertex2f(x + tw, y + th)
        glTexCoord2f(0, 0); glVertex2f(x, y + th)
        glEnd()

        glDisable(GL_TEXTURE_2D)

        # Delete temporary texture
        glDeleteTextures([tex_id])

    def _draw_rect(self, x, y, w, h, color):
        """Draw a semi-transparent rectangle (for background panels)."""
        glDisable(GL_TEXTURE_2D)
        glColor4f(color[0] / 255, color[1] / 255, color[2] / 255,
                  color[3] / 255 if len(color) > 3 else 1.0)

        glBegin(GL_QUADS)
        glVertex2f(x, y)
        glVertex2f(x + w, y)
        glVertex2f(x + w, y + h)
        glVertex2f(x, y + h)
        glEnd()
