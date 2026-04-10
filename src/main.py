"""
main.py — Entry Point and Game Loop

This is the application's entry point. It orchestrates all modules:

  ┌─────────────────────────────────────────────────────┐
  │                    STARTUP                           │
  │  1. Initialize Pygame + OpenGL window               │
  │  2. Create TextureManager → generate textures       │
  │  3. Create HagiaSophia → build geometry             │
  │  4. Create Renderer → compile display lists          │
  │  5. Create Camera, Lighting, Animations, HUD        │
  └─────────────┬───────────────────────────────────────┘
                │
  ┌─────────────▼───────────────────────────────────────┐
  │               MAIN LOOP (60 FPS)                     │
  │                                                      │
  │  ┌──────────────┐                                   │
  │  │ Handle Events │ ← Keyboard, Mouse, Window        │
  │  └──────┬───────┘                                   │
  │         │                                            │
  │  ┌──────▼───────┐                                   │
  │  │ Update State  │ ← Camera, Animations              │
  │  └──────┬───────┘                                   │
  │         │                                            │
  │  ┌──────▼───────┐                                   │
  │  │ Render Frame  │ ← GL draw calls                   │
  │  │  1. Camera    │                                   │
  │  │  2. Lighting  │                                   │
  │  │  3. Geometry  │                                   │
  │  │  4. Particles │                                   │
  │  │  5. HUD       │                                   │
  │  └──────┬───────┘                                   │
  │         │                                            │
  │  ┌──────▼───────┐                                   │
  │  │ Swap Buffers  │ ← Display the frame               │
  │  └──────────────┘                                   │
  └─────────────────────────────────────────────────────┘

Module interactions:
  - textures.py  → Generates procedural textures at startup
  - hagia_sophia.py → Builds all 3D geometry at startup
  - renderer.py  → Compiles geometry, draws each frame
  - camera.py    → Processes input, applies view transform
  - lighting.py  → Sets up and updates light sources
  - animation.py → Updates day/night, particles, chandelier
  - hud.py       → Draws 2D text overlay
"""

import sys
import os

# Force UTF-8 output encoding on Windows (avoids UnicodeEncodeError)
if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    except AttributeError:
        pass  # Python < 3.7 doesn't have reconfigure

# Add src directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import pygame
from pygame.locals import *
from OpenGL.GL import *
from OpenGL.GLU import *

from camera import Camera
from textures import TextureManager
from hagia_sophia import HagiaSophia
from renderer import Renderer
from lighting import Lighting
from animation import AnimationManager, GuidedTour
from hud import HUD
from utils import CAMERA_START_POS


# ============================================================
# Configuration
# ============================================================

WINDOW_WIDTH  = 1280
WINDOW_HEIGHT = 720
WINDOW_TITLE  = "Hagia Sophia 3D Walkthrough — Computer Graphics Project"
TARGET_FPS    = 60


# ============================================================
# Preset Viewpoints (press 1-7 to teleport)
# ============================================================

VIEWPOINTS = GuidedTour.VIEWPOINTS


# ============================================================
# Main Application
# ============================================================

def main():
    """
    Main function: initializes everything and runs the game loop.

    This is the top-level orchestrator. All other modules are
    created, configured, and called from here.
    """

    # ── Step 1: Initialize Pygame and OpenGL ──────────────────
    print("=" * 50)
    print("  Hagia Sophia 3D Walkthrough")
    print("  Computer Graphics Project")
    print("=" * 50)
    print()

    pygame.init()
    pygame.display.set_caption(WINDOW_TITLE)

    # Request OpenGL context with double buffering and depth buffer
    display_flags = DOUBLEBUF | OPENGL | RESIZABLE
    screen = pygame.display.set_mode(
        (WINDOW_WIDTH, WINDOW_HEIGHT), display_flags
    )

    # Lock mouse to window for FPS camera control
    pygame.mouse.set_visible(False)
    pygame.event.set_grab(True)

    # ── Step 2: Create Renderer and configure OpenGL ──────────
    renderer = Renderer()
    renderer.init_gl(WINDOW_WIDTH, WINDOW_HEIGHT)

    # ── Step 3: Generate Textures ─────────────────────────────
    texture_manager = TextureManager()
    texture_manager.init_textures()

    # ── Step 4: Build Hagia Sophia Geometry ───────────────────
    model = HagiaSophia()
    meshes, trees, fractal_data = model.build()

    # ── Step 5: Compile Geometry into Display Lists ───────────
    renderer.compile_scene(meshes, trees, fractal_data, texture_manager)

    # ── Step 6: Create Camera, Lighting, Animations, HUD ─────
    camera = Camera(position=CAMERA_START_POS)
    lighting = Lighting()
    lighting.setup()
    animations = AnimationManager()
    hud = HUD(WINDOW_WIDTH, WINDOW_HEIGHT)

    print()
    print("Ready! Use WASD to move, mouse to look around.")
    print("Press H for controls help, ESC to quit.")
    print()

    # ── Step 7: Main Game Loop ────────────────────────────────
    clock = pygame.time.Clock()
    running = True
    fullscreen = False
    fps = 0.0

    while running:
        # Calculate delta time (seconds since last frame)
        delta_time = clock.tick(TARGET_FPS) / 1000.0
        delta_time = min(delta_time, 0.1)  # Cap to prevent huge jumps

        fps = clock.get_fps()

        # ── Handle Events ─────────────────────────────────────
        for event in pygame.event.get():
            if event.type == QUIT:
                running = False

            elif event.type == KEYDOWN:
                running = handle_keydown(
                    event, camera, lighting, animations, hud,
                    fullscreen, renderer,
                )
                if event.key == K_f:
                    fullscreen = not fullscreen
                    toggle_fullscreen(fullscreen, renderer, hud)
                if event.key == K_ESCAPE:
                    running = False

            elif event.type == MOUSEMOTION:
                # Only process mouse if not in guided tour
                if not animations.guided_tour.active:
                    dx, dy = event.rel
                    camera.process_mouse(dx, dy)

            elif event.type == MOUSEWHEEL:
                camera.adjust_speed(event.y * 3)

            elif event.type == VIDEORESIZE:
                renderer.resize(event.w, event.h)
                hud.resize(event.w, event.h)

        # ── Update State ──────────────────────────────────────
        # Keyboard movement (only if not in guided tour)
        if not animations.guided_tour.active:
            keys = pygame.key.get_pressed()
            camera.process_keyboard(keys, delta_time)

        # Update animations
        animations.update(delta_time)
        animations.guided_tour.update(delta_time, camera)

        # Sync sun angle to lighting
        lighting.sun_angle = animations.day_night.get_sun_angle()

        # ── Render Frame ──────────────────────────────────────
        # 1. Apply camera view transform
        camera.apply()

        # 2. Update lighting (positions relative to camera)
        lighting.apply()

        # 3. Draw all geometry, particles, fractals
        renderer.render_frame(animations)

        # 4. Draw HUD overlay (2D text)
        hud.render(fps, camera, animations)

        # 5. Swap buffers (show the rendered frame)
        pygame.display.flip()

    # ── Cleanup ───────────────────────────────────────────────
    print("Shutting down...")
    renderer.cleanup()
    texture_manager.cleanup()
    pygame.quit()
    print("Goodbye!")


# ============================================================
# Event Handlers
# ============================================================

def handle_keydown(event, camera, lighting, animations, hud,
                   fullscreen, renderer):
    """
    Handle a single keypress event.

    Returns False if the application should quit, True otherwise.
    """
    key = event.key

    if key == K_v:
        camera.toggle_fly_mode()
        mode = "FLY" if camera.fly_mode else "WALK"
        print(f"Camera mode: {mode}")

    elif key == K_h:
        hud.toggle_help()

    elif key == K_t:
        animations.guided_tour.toggle()
        state = "started" if animations.guided_tour.active else "stopped"
        print(f"Guided tour {state}")

    elif key == K_g:
        lighting.toggle_fog()
        print("Fog toggled")

    elif key == K_p:
        animations.toggle()
        state = "resumed" if animations.enabled else "paused"
        print(f"Animations {state}")

    # Preset viewpoints (number keys 1-7)
    elif key in (K_1, K_2, K_3, K_4, K_5, K_6, K_7):
        idx = key - K_1
        if idx < len(VIEWPOINTS):
            pos, target, label = VIEWPOINTS[idx]
            camera.set_position_and_target(pos, target)
            print(f"Viewpoint: {label}")

    return True  # Keep running


def toggle_fullscreen(fullscreen, renderer, hud):
    """Toggle between windowed and fullscreen mode."""
    if fullscreen:
        info = pygame.display.Info()
        screen = pygame.display.set_mode(
            (info.current_w, info.current_h),
            DOUBLEBUF | OPENGL | FULLSCREEN,
        )
        renderer.resize(info.current_w, info.current_h)
        hud.resize(info.current_w, info.current_h)
    else:
        screen = pygame.display.set_mode(
            (WINDOW_WIDTH, WINDOW_HEIGHT),
            DOUBLEBUF | OPENGL | RESIZABLE,
        )
        renderer.resize(WINDOW_WIDTH, WINDOW_HEIGHT)
        hud.resize(WINDOW_WIDTH, WINDOW_HEIGHT)


# ============================================================
# Entry Point
# ============================================================

if __name__ == '__main__':
    main()
