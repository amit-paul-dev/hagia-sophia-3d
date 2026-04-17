"""
main.py — Hagia Sophia 3D Walkthrough — Entry Point

Startup sequence:
  1. Pygame + OpenGL context
  2. Renderer.init_gl()          — sets up fixed-function state
  3. TextureManager.init_textures() — procedural textures → GPU
  4. Lighting.setup()            — 8 GL light units
  5. HagiaSophia.build()         — exterior + interior display lists
  6. InteriorDecorations.build() — furnishings display lists
  7. Renderer.set_display_lists()— registers all display lists
  8. AnimationManager / Camera / HUD

Main loop:
  Events → Camera update → Animation update → Lighting sync → Render → HUD → Swap
"""

import sys
import os

# Force UTF-8 output on Windows
if sys.stdout.encoding and sys.stdout.encoding.lower() != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    except AttributeError:
        pass

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import pygame
from pygame.locals import *
from OpenGL.GL import glFinish

from camera             import Camera, WALK, FLY, ORBIT
from textures           import TextureManager
from hagia_sophia       import HagiaSophia
from interior_decorations import InteriorDecorations
from renderer           import Renderer
from lighting           import Lighting
from animation          import AnimationManager, GuidedTour
from hud                import HUD
from utils              import CAMERA_START_POS


# ============================================================
# Configuration
# ============================================================

WINDOW_WIDTH  = 1280
WINDOW_HEIGHT = 720
WINDOW_TITLE  = "Hagia Sophia 3D — Istanbul 537 CE"
TARGET_FPS    = 60

VIEWPOINTS = GuidedTour.VIEWPOINTS


# ============================================================
# Main
# ============================================================

def main():
    print("=" * 56)
    print("  Hagia Sophia 3D Walkthrough")
    print("  Istanbul, 537 CE — Fixed-Function OpenGL 2.1")
    print("=" * 56)
    print()

    # ── 1. Pygame + OpenGL window ─────────────────────────────
    pygame.init()
    pygame.display.set_caption(WINDOW_TITLE)

    pygame.display.gl_set_attribute(pygame.GL_CONTEXT_MAJOR_VERSION, 2)
    pygame.display.gl_set_attribute(pygame.GL_CONTEXT_MINOR_VERSION, 1)
    pygame.display.gl_set_attribute(pygame.GL_DOUBLEBUFFER, 1)
    pygame.display.gl_set_attribute(pygame.GL_DEPTH_SIZE, 24)

    screen = pygame.display.set_mode(
        (WINDOW_WIDTH, WINDOW_HEIGHT),
        DOUBLEBUF | OPENGL | RESIZABLE,
    )
    pygame.mouse.set_visible(False)
    pygame.event.set_grab(True)

    # ── 2. Renderer (initialises GL state) ───────────────────
    renderer = Renderer()
    renderer.init_gl(WINDOW_WIDTH, WINDOW_HEIGHT)

    # ── 3. Textures ───────────────────────────────────────────
    texture_manager = TextureManager()
    texture_manager.init_textures()

    # ── 4. Lighting ───────────────────────────────────────────
    lighting = Lighting()
    lighting.setup()

    # ── 5. Building geometry ──────────────────────────────────
    building = HagiaSophia(texture_manager)
    building_lists = building.build()

    decorations = InteriorDecorations(texture_manager)
    decoration_lists = decorations.build()

    all_lists = building_lists + decoration_lists
    renderer.set_display_lists(all_lists)

    # ── 6. Camera / Animations / HUD ─────────────────────────
    camera     = Camera(position=CAMERA_START_POS, yaw=90.0, pitch=-2.0)
    animations = AnimationManager()
    hud        = HUD(WINDOW_WIDTH, WINDOW_HEIGHT)

    print()
    print("Ready!  WASD = move  |  Mouse = look  |  H = help  |  ESC = quit")
    print()

    # ── 7. Main loop ──────────────────────────────────────────
    clock    = pygame.time.Clock()
    running  = True
    fullscreen = False
    fps = 60.0

    while running:
        dt  = min(clock.tick(TARGET_FPS) / 1000.0, 0.1)
        fps = clock.get_fps()

        # ── Events ────────────────────────────────────────────
        for event in pygame.event.get():
            if event.type == QUIT:
                running = False

            elif event.type == KEYDOWN:
                if event.key == K_ESCAPE:
                    running = False
                else:
                    running = _handle_key(
                        event, camera, lighting, animations, hud,
                        fullscreen, renderer, screen,
                    )
                if event.key == K_f:
                    fullscreen = not fullscreen
                    _toggle_fullscreen(fullscreen, renderer, hud)

            elif event.type == MOUSEMOTION:
                if not animations.guided_tour.active:
                    camera.process_mouse(event.rel[0], event.rel[1])

            elif event.type == MOUSEWHEEL:
                camera.adjust_speed(event.y * 3)

            elif event.type == VIDEORESIZE:
                renderer.resize(event.w, event.h)
                hud.resize(event.w, event.h)

        # ── Update ────────────────────────────────────────────
        if not animations.guided_tour.active:
            keys = pygame.key.get_pressed()
            camera.process_keyboard(keys, dt)

        animations.update(dt)
        animations.update_tour(dt, camera)
        animations.sync_lighting(lighting)
        lighting.apply()

        # ── Render ────────────────────────────────────────────
        renderer.render_frame(camera, lighting, animations, texture_manager)
        hud.render(fps, camera, animations, lighting)

        pygame.display.flip()

    # ── Cleanup ───────────────────────────────────────────────
    print("Shutting down…")
    renderer.cleanup()
    texture_manager.cleanup()
    pygame.quit()
    print("Goodbye!")


# ============================================================
# Key handler
# ============================================================

def _handle_key(event, camera, lighting, animations, hud,
                fullscreen, renderer, screen):
    """Process a single key-down event. Returns False to quit."""
    key = event.key

    if key == K_v:
        camera.toggle_fly_mode()
        print(f"Camera mode: {camera.mode.upper()}")

    elif key == K_o:
        camera.toggle_orbit_mode()
        print(f"Camera mode: {camera.mode.upper()}")

    elif key == K_h:
        hud.toggle_help()

    elif key == K_m:
        hud.toggle_minimap()

    elif key == K_t:
        animations.guided_tour.toggle()
        state = "started" if animations.guided_tour.active else "stopped"
        print(f"Guided tour {state}")

    elif key == K_SPACE:
        if animations.guided_tour.active:
            animations.guided_tour.advance()

    elif key == K_l:
        on = lighting.toggle_artificial_lights()
        state = "ON" if on else "OFF"
        print(f"Interior artificial lights: {state}")

    elif key == K_g:
        lighting.toggle_fog()
        print("Fog toggled")

    elif key == K_p:
        animations.toggle()
        state = "resumed" if animations.enabled else "paused"
        print(f"Animations {state}")

    # Preset viewpoints 1-7
    elif key in (K_1, K_2, K_3, K_4, K_5, K_6, K_7):
        idx = key - K_1
        if idx < len(VIEWPOINTS):
            pos, tgt, label, _ = VIEWPOINTS[idx]
            camera.set_position_and_target(pos, tgt)
            print(f"Viewpoint {idx + 1}: {label}")

    return True


def _toggle_fullscreen(fullscreen, renderer, hud):
    """Switch between windowed and fullscreen mode."""
    if fullscreen:
        info = pygame.display.Info()
        pygame.display.set_mode(
            (info.current_w, info.current_h),
            DOUBLEBUF | OPENGL | FULLSCREEN,
        )
        renderer.resize(info.current_w, info.current_h)
        hud.resize(info.current_w, info.current_h)
    else:
        pygame.display.set_mode(
            (WINDOW_WIDTH, WINDOW_HEIGHT),
            DOUBLEBUF | OPENGL | RESIZABLE,
        )
        renderer.resize(WINDOW_WIDTH, WINDOW_HEIGHT)
        hud.resize(WINDOW_WIDTH, WINDOW_HEIGHT)


# ============================================================
# Entry
# ============================================================

if __name__ == '__main__':
    main()
