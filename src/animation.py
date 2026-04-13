"""
animation.py — Dynamic scene animations.

Provides:
  DayNightCycle   Full 24-hour sky cycle compressed to 4 real minutes.
                  Drives sky colour, sun/moon position, star visibility,
                  interior light boost at night.
  ChandelierSwing Slow Lissajous sway of the chandelier ring.
  ParticleSystem  500 floating dust motes inside the building.
  GuidedTour      Spline-interpolated camera tour through 12 viewpoints.
  AnimationManager Orchestrates all the above.
"""

import math
import random
import numpy as np
from utils import (
    DOME_RADIUS, DRUM_BASE, FLOOR_Y, NAVE_WIDTH, NAVE_LENGTH,
    CAMERA_START_POS,
)


# ============================================================
# Day / Night Cycle
# ============================================================

class DayNightCycle:
    """
    Full 24-hour sky/lighting cycle compressed to cycle_duration seconds.

    public attributes consumed by Lighting and Renderer:
      sun_angle   degrees (0 = just below E horizon, 90 = noon, 180 = just below W horizon)
      sky_color   (r, g, b, 1) — background clear colour
      night_boost float — multiplier for interior chandelier lights (1 day, 3 night)
    """

    # Sky colour keyframes: (hour_0_24, r, g, b)
    SKY_KEYS = [
        (0,  0.02, 0.02, 0.10),
        (5,  0.10, 0.08, 0.25),
        (6,  0.90, 0.50, 0.30),
        (9,  0.45, 0.65, 0.90),
        (12, 0.30, 0.55, 0.85),
        (18, 0.95, 0.70, 0.35),
        (19, 0.80, 0.30, 0.15),
        (20, 0.25, 0.10, 0.30),
        (21, 0.02, 0.02, 0.10),
        (24, 0.02, 0.02, 0.10),
    ]

    def __init__(self, cycle_duration=240.0):
        """
        Args:
            cycle_duration: real-time seconds for one full day (default 4 min).
        """
        self.cycle_duration = cycle_duration
        self.time_of_day    = 9.0   # Start at 9 AM (morning)
        self.speed          = 24.0 / cycle_duration   # hours per second

        self.sun_angle   = 60.0
        self.sky_color   = (0.45, 0.65, 0.90, 1.0)
        self.night_boost = 1.0

        # Pre-compute 800 stars (positions and brightness)
        rng = random.Random(42)
        self._stars = []
        for _ in range(800):
            theta = rng.uniform(0, 2 * math.pi)
            phi   = rng.uniform(0, math.pi * 0.5)
            r     = 450.0
            x = r * math.sin(phi) * math.cos(theta)
            y = r * math.cos(phi)
            z = r * math.sin(phi) * math.sin(theta)
            brightness = rng.uniform(0.5, 1.0)
            self._stars.append((x, y, z, brightness))

    def update(self, dt):
        """Advance time and update derived values."""
        self.time_of_day = (self.time_of_day + self.speed * dt) % 24.0
        tod = self.time_of_day

        # Sun orbit: rises at E (theta=0) at 6 AM, peaks at noon, sets at 6 PM
        # Map 0..24 hours to sun_angle (degrees)
        # 6AM = 0°, noon = 90°, 6PM = 180°, midnight = 270° (below horizon)
        hour_to_angle = (tod - 6.0) / 24.0 * 360.0
        self.sun_angle = hour_to_angle % 360.0

        # Sky colour: interpolate SKY_KEYS
        self.sky_color = self._interp_sky(tod)

        # Night boost for interior lights
        if 6.5 < tod < 18.5:
            self.night_boost = 1.0
        elif tod < 6.0 or tod > 19.5:
            self.night_boost = 3.0
        else:
            # Twilight ramp
            if tod < 7.0:
                t = (tod - 6.0) / 1.0
            else:
                t = 1.0 - (tod - 18.5) / 1.0
            self.night_boost = 3.0 - 2.0 * max(0.0, min(1.0, t))

        # Fog colour follows sky
        sc = self.sky_color

    def _interp_sky(self, tod):
        """Linearly interpolate sky colour from SKY_KEYS for time-of-day."""
        keys = self.SKY_KEYS
        for i in range(len(keys) - 1):
            h0, r0, g0, b0 = keys[i]
            h1, r1, g1, b1 = keys[i + 1]
            if h0 <= tod <= h1:
                t = (tod - h0) / (h1 - h0)
                return (r0 + (r1 - r0) * t,
                        g0 + (g1 - g0) * t,
                        b0 + (b1 - b0) * t,
                        1.0)
        return keys[-1][1:][:3] + (1.0,)

    def get_sun_angle(self):
        """Return the current sun angle in degrees (for Lighting)."""
        return self.sun_angle

    def get_stars(self):
        """
        Return list of (x,y,z, brightness) for star rendering.
        Brightness is modulated for twinkling.
        """
        result = []
        t = self.time_of_day
        # Twinkle using time
        for i, (x, y, z, b) in enumerate(self._stars):
            twinkle = 0.85 + 0.15 * math.sin(t * 3.7 + i * 1.3)
            result.append((x, y, z, b * twinkle))
        return result

    def get_moon(self):
        """Return (pos_xyz, brightness) for the moon disc."""
        tod = self.time_of_day
        # Moon rises at 6 PM, peaks at midnight, sets at 6 AM
        moon_angle = ((tod + 6.0) % 24.0 - 6.0) / 24.0 * 360.0
        ang_rad = math.radians(moon_angle)
        r = 450.0
        mx = r * math.cos(ang_rad) * 0.8
        my = r * math.sin(ang_rad) * 0.6 + 50.0
        mz = r * math.sin(ang_rad) * 0.5

        # Visible when sun is below horizon
        sun_rad = math.radians(self.sun_angle)
        sun_elev = math.sin(sun_rad)
        if sun_elev < -0.1:
            brightness = min(1.0, (-sun_elev - 0.1) / 0.4)
        else:
            brightness = 0.0
        return (mx, my, mz), brightness


# ============================================================
# Chandelier Swing
# ============================================================

class ChandelierSwing:
    """
    Lissajous sway of the interior chandelier ring.
    The ring hangs at y=15 by default and sways ±0.5 m in XZ.
    """

    def __init__(self):
        self.time      = 0.0
        self.base_y    = 15.0    # hang height
        self.amplitude = 0.5    # sway amplitude in metres
        self.period_x  = 90.0   # seconds
        self.period_z  = 77.0   # different period = Lissajous pattern

    def update(self, dt):
        self.time += dt

    def get_position(self):
        """Return (x, y, z) offset to apply to chandelier display list."""
        ox = self.amplitude * math.sin(2 * math.pi * self.time / self.period_x)
        oz = self.amplitude * math.sin(2 * math.pi * self.time / self.period_z)
        return (ox, self.base_y, oz)

    def get_flicker_factor(self, lamp_id):
        """Per-lamp flicker for emission colour variation."""
        return 0.9 + 0.1 * math.sin(self.time * 7.3 + lamp_id * 1.7)


# ============================================================
# Particle System (Dust Motes)
# ============================================================

class ParticleSystem:
    """
    500 translucent dust particles drifting slowly inside the building.
    They drift toward dome light shafts when the sun is up.
    """

    def __init__(self, count=500):
        rng = random.Random(7)
        hw  = NAVE_WIDTH  / 2.0 * 0.8
        hl  = NAVE_LENGTH / 2.0 * 0.8

        self._particles = []
        for _ in range(count):
            x = rng.uniform(-hw, hw)
            y = rng.uniform(FLOOR_Y + 1.0, DRUM_BASE - 5.0)
            z = rng.uniform(-hl, hl)
            life = rng.uniform(0, 10.0)
            vx = rng.uniform(-0.02, 0.02)
            vy = rng.uniform(-0.005, 0.01)
            vz = rng.uniform(-0.02, 0.02)
            self._particles.append({
                'pos': [x, y, z],
                'vel': [vx, vy, vz],
                'life': life,
                'max_life': rng.uniform(8.0, 20.0),
            })
        self._rng = random.Random(8)

    def update(self, dt):
        rng = self._rng
        hw  = NAVE_WIDTH  / 2.0 * 0.75
        hl  = NAVE_LENGTH / 2.0 * 0.75

        for p in self._particles:
            p['life'] += dt
            pos = p['pos']
            vel = p['vel']

            # Brownian micro-drift
            vel[0] += rng.uniform(-0.004, 0.004) * dt
            vel[1] += rng.uniform(-0.002, 0.003) * dt
            vel[2] += rng.uniform(-0.004, 0.004) * dt

            # Clamp velocity
            for k in range(3):
                vel[k] = max(-0.06, min(0.06, vel[k]))

            pos[0] += vel[0]
            pos[1] += vel[1]
            pos[2] += vel[2]

            # Soft bounce off building bounds
            if abs(pos[0]) > hw: vel[0] *= -0.5
            if abs(pos[2]) > hl: vel[2] *= -0.5
            if pos[1] < FLOOR_Y + 0.3:  vel[1] = abs(vel[1]) * 0.5
            if pos[1] > DRUM_BASE - 3:  vel[1] = -abs(vel[1]) * 0.5

            # Reset aged-out particles
            if p['life'] > p['max_life']:
                pos[0] = rng.uniform(-hw, hw)
                pos[1] = rng.uniform(FLOOR_Y + 2.0, DRUM_BASE * 0.7)
                pos[2] = rng.uniform(-hl, hl)
                p['life'] = 0.0

    def get_particles(self):
        return self._particles


# ============================================================
# Guided Tour
# ============================================================

class GuidedTour:
    """
    Spline-interpolated camera tour through 12 named viewpoints.
    Press T to toggle, SPACE to advance to next viewpoint.
    """

    VIEWPOINTS = [
        # (camera_pos, look_at_target, label, info_text)
        (
            [0.0, 4.0, -90.0],
            [0.0, 8.0, -80.0],
            "Approach",
            "The western facade of Hagia Sophia,\nbuilt 532-537 CE under Emperor Justinian I."
        ),
        (
            [0.0, 2.0, -68.0],
            [0.0, 6.0, -55.0],
            "Courtyard (Atrium)",
            "The large forecourt with the Ottoman şadırvan\n(ablution fountain) at its centre."
        ),
        (
            [0.0, 2.0, -48.0],
            [0.0, 6.0, -40.0],
            "Imperial Gate",
            "The Imperial Gate, principal entrance\nof the church. A 9th-century mosaic of\nChrist Pantocrator once crowned the lunette."
        ),
        (
            [0.0, 2.5, -32.0],
            [0.0, 18.0, 0.0],
            "First View — Nave",
            "The nave interior: one of the largest enclosed\nspaces in the ancient world, 31 m wide."
        ),
        (
            [0.0, 1.7, 0.0],
            [0.0, 60.0, 0.0],
            "Omphalion (looking up)",
            "Standing on the Omphalion — the imperial\ncoronation disc of red porphyry and green\nserpentine marble at the nave's centre."
        ),
        (
            [20.0, 2.0, 0.0],
            [5.0, 5.0, 0.0],
            "North Colonnade",
            "Eight monolithic Egyptian porphyry columns\nline the north arcade. The purple-red marble\nwas quarried in Egypt's Eastern Desert."
        ),
        (
            [-34.0, 2.0, 2.0],
            [-32.0, 5.0, 2.0],
            "Mihrab",
            "The Ottoman mihrab (prayer niche) indicates\nthe direction of Mecca (qibla), lined with\nexquisite Iznik tiles from the 16th century."
        ),
        (
            [-32.0, 2.0, 8.0],
            [-28.0, 6.0, 8.0],
            "Minbar",
            "The white marble minbar (pulpit) was added\nby Sultan Murad III after the 1573 restoration.\n12 steps lead to the preacher's platform."
        ),
        (
            [30.0, 16.0, 0.0],
            [0.0, 20.0, 0.0],
            "Gallery — South View",
            "From the south gallery, the full glory of\nthe nave is visible. The galleries were used\nby the Empress and her court."
        ),
        (
            [-25.0, 16.0, 12.0],
            [-20.0, 16.0, 12.0],
            "Deësis Mosaic",
            "The Deësis mosaic (c.1261 CE): Christ\nPantocrator flanked by the Virgin Mary and\nJohn the Baptist — one of the finest Byzantine\nmosaics in existence."
        ),
        (
            [0.0, 8.0, 0.0],
            [0.0, 65.0, 0.0],
            "Dome Interior",
            "The main dome, 55.6 m above the floor.\n40 windows ring its base, flooding the\ninterior with light — Procopius wrote it\nseemed 'suspended from heaven by a golden chain'."
        ),
        (
            [0.0, 5.0, -95.0],
            [0.0, 30.0, 0.0],
            "Night View — Exterior",
            "Hagia Sophia by night. The four Ottoman\nminarets (added 1453-1574) rise around the\nByzantine dome, illuminated by floodlights."
        ),
    ]

    def __init__(self):
        self.active    = False
        self.index     = 0      # current viewpoint index
        self.t         = 0.0   # interpolation parameter 0→1
        self.duration  = 5.0   # seconds to travel between points
        self.hold_time = 3.0   # seconds to pause at each point
        self.hold_t    = 0.0   # time held at current point
        self.holding   = True  # True = paused at point, False = travelling

    def toggle(self):
        self.active  = not self.active
        self.index   = 0
        self.t       = 0.0
        self.hold_t  = 0.0
        self.holding = True

    def advance(self):
        """Skip to next viewpoint immediately."""
        self.index   = (self.index + 1) % len(self.VIEWPOINTS)
        self.t       = 0.0
        self.hold_t  = 0.0
        self.holding = True

    def update(self, dt, camera):
        """Advance tour and move camera along spline."""
        if not self.active:
            return

        vp = self.VIEWPOINTS

        if self.holding:
            self.hold_t += dt
            pos, tgt, _, _ = vp[self.index]
            camera.set_position_and_target(pos, tgt)
            if self.hold_t >= self.hold_time:
                self.holding = False
                self.hold_t  = 0.0
                self.t       = 0.0
        else:
            self.t += dt / self.duration
            if self.t >= 1.0:
                self.t       = 1.0
                self.holding = True
                self.index   = (self.index + 1) % len(vp)
                return

            # Cubic ease-in/out
            t = self.t
            t_ease = t * t * (3 - 2 * t)

            idx0 = self.index
            idx1 = (self.index + 1) % len(vp)

            pos0, tgt0, _, _ = vp[idx0]
            pos1, tgt1, _, _ = vp[idx1]

            def lerp3(a, b, t):
                return [a[k] + (b[k] - a[k]) * t for k in range(3)]

            new_pos = lerp3(pos0, pos1, t_ease)
            new_tgt = lerp3(tgt0, tgt1, t_ease)
            camera.set_position_and_target(new_pos, new_tgt)

    def get_current_info(self):
        """Return (label, info_text) for the current viewpoint."""
        if not self.active:
            return None, None
        vp = self.VIEWPOINTS
        _, _, label, info = vp[self.index]
        return label, info


# ============================================================
# Animation Manager
# ============================================================

class AnimationManager:
    """
    Top-level animation controller.
    Created once in main.py; update() called each frame.
    """

    def __init__(self):
        self.day_night    = DayNightCycle(cycle_duration=240.0)
        self.chandelier   = ChandelierSwing()
        self.particles    = ParticleSystem(count=500)
        self.guided_tour  = GuidedTour()
        self.enabled      = True

    def update(self, dt):
        """Advance all animations by dt seconds."""
        if not self.enabled:
            return
        self.day_night.update(dt)
        self.chandelier.update(dt)
        self.particles.update(dt)

    def update_tour(self, dt, camera):
        """Update guided tour (separate call so tour can be paused without stopping day cycle)."""
        self.guided_tour.update(dt, camera)

    def toggle(self):
        """Pause/resume all animations."""
        self.enabled = not self.enabled

    def sync_lighting(self, lighting):
        """Push current sky and night state into lighting object."""
        lighting.sun_angle   = self.day_night.sun_angle
        lighting.sky_color   = self.day_night.sky_color
        lighting.night_boost = self.day_night.night_boost

        # Fog colour follows sky
        sc = self.day_night.sky_color
        lighting.fog_color = [
            max(0.3, sc[0] * 0.8),
            max(0.35, sc[1] * 0.8),
            max(0.40, sc[2] * 0.85),
            1.0,
        ]
