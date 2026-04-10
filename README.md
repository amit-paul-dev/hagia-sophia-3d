# Hagia Sophia 3D Walkthrough

An interactive 3D model of Istanbul's iconic Hagia Sophia, built entirely with **Python + PyOpenGL + Pygame**. Explore the building like a tourist with first-person camera controls.

## Features

### Core Architecture
- **Procedural 3D model** — dome, semi-domes, minarets, walls, columns, arches
- **FPS camera** — WASD movement + mouse look with fly/walk modes
- **Multiple textures** — all generated from scratch (marble, brick, stone, gold mosaic)
- **Multi-point lighting** — sun, interior ambient, chandelier, fill lights

### Course Topics Demonstrated
| Topic | Implementation |
|-------|---------------|
| **Curves** | Bezier arches between columns, B-spline dome profiles |
| **Textures** | 10 procedural textures (marble, brick, gold mosaic, etc.) |
| **Viewing** | FPS camera with `gluLookAt`, perspective projection |
| **Lighting** | 4 OpenGL lights (directional sun + 3 point lights) |
| **Fractals** | L-system trees, Sierpinski triangle, Koch snowflake |

### Dynamic Features
- **Day/night cycle** — animated sun orbit with color shifts
- **Chandelier animation** — pendulum swing with figure-8 pattern
- **Particle effects** — floating dust motes + fountain water spray
- **Guided tour** — auto-pilot camera through key viewpoints
- **Atmospheric fog** — distance-based depth effect

## Controls

| Key | Action |
|-----|--------|
| `WASD` | Move forward/back/strafe |
| `Mouse` | Look around |
| `Space` | Fly up |
| `Shift` | Fly down |
| `V` | Toggle fly/walk mode |
| `Scroll` | Adjust movement speed |
| `T` | Start guided tour |
| `G` | Toggle fog |
| `P` | Pause animations |
| `F` | Toggle fullscreen |
| `H` | Toggle help overlay |
| `1-7` | Preset viewpoints |
| `ESC` | Quit |

## Installation

### Prerequisites
- Python 3.9+
- pip

### Native (Windows/Linux/macOS)

```bash
# Install dependencies
pip install -r requirements.txt

# Run the application
python src/main.py
```

### Docker

#### Windows (requires VcXsrv)

1. Install [VcXsrv](https://sourceforge.net/projects/vcxsrv/)
2. Launch **XLaunch** with these settings:
   - Display: "Multiple windows"
   - Client startup: "Start no client"
   - Extra settings: Check **"Disable access control"** and **"Native OpenGL"**
3. Allow VcXsrv through Windows Firewall if prompted
4. Run:
   ```bash
   docker-compose up --build
   ```

#### Linux

```bash
xhost +local:docker
docker-compose up --build
```

#### macOS (requires XQuartz)

1. Install [XQuartz](https://www.xquartz.org/)
2. In XQuartz Preferences → Security → Check "Allow connections from network clients"
3. Restart XQuartz
4. Run:
   ```bash
   xhost +localhost
   docker-compose up --build
   ```

## Project Structure

```
hagia-sophia-3d/
├── src/
│   ├── main.py           # Entry point, game loop
│   ├── camera.py         # FPS camera system
│   ├── hagia_sophia.py   # Building geometry
│   ├── renderer.py       # OpenGL rendering pipeline
│   ├── textures.py       # Procedural texture generation
│   ├── lighting.py       # Multi-light setup
│   ├── animation.py      # Dynamic motion controllers
│   ├── curves.py         # Bezier/B-spline curves
│   ├── fractals.py       # L-system trees, Sierpinski, Koch
│   ├── hud.py            # 2D text overlay
│   └── utils.py          # Constants, Mesh class, math helpers
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
└── README.md
```

## Architecture Notes

**Hybrid approach:** The project uses OpenGL's fixed-function pipeline for rendering, but data is stored in array format (vertices/normals/texcoords as Python lists). This means:
- All course topics (Curves, Lighting, Viewing, Textures) are clearly visible in the code
- The rendering can be converted to modern GL (VBOs + GLSL shaders) by modifying only `renderer.py`
- All geometry generation code remains unchanged

## Built With

- [PyOpenGL](https://pyopengl.sourceforge.net/) — OpenGL bindings for Python
- [Pygame](https://www.pygame.org/) — Window management, input handling
- [NumPy](https://numpy.org/) — Vector math and array operations
- [Pillow](https://pillow.readthedocs.io/) — Procedural texture generation
- [Docker](https://www.docker.com/) — Containerization
