# ============================================================
# Hagia Sophia 3D Walkthrough — Docker Image
# ============================================================
# This Dockerfile builds a Linux container with all dependencies
# needed to run the PyOpenGL + Pygame application.
#
# OpenGL rendering requires X11 forwarding from the host:
#   - Linux: Mount /tmp/.X11-unix and set DISPLAY
#   - Windows: Install VcXsrv and use host.docker.internal:0.0
#   - macOS: Install XQuartz and use host.docker.internal:0
#
# Build:  docker build -t hagia-sophia .
# Run:    docker-compose up  (or see README for manual run)
# ============================================================

FROM python:3.11-slim

# ── Install system dependencies for OpenGL + Pygame ──────────
# These packages provide:
#   libgl1-mesa-glx  — OpenGL runtime (Mesa software renderer)
#   libgl1-mesa-dri  — DRI drivers for hardware acceleration
#   libglu1-mesa     — GLU library (gluLookAt, gluPerspective)
#   libsdl2-*        — SDL2 libraries (Pygame's backend)
#   x11-apps         — Basic X11 test apps (xeyes, xclock)
#   mesa-utils       — glxgears, glxinfo for testing GL
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1-mesa-glx \
    libgl1-mesa-dri \
    libglu1-mesa \
    libx11-6 \
    libxext6 \
    libxrender1 \
    libsdl2-2.0-0 \
    libsdl2-image-2.0-0 \
    libsdl2-mixer-2.0-0 \
    libsdl2-ttf-2.0-0 \
    mesa-utils \
    x11-apps \
    fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

# ── Set up working directory ─────────────────────────────────
WORKDIR /app

# ── Install Python dependencies ──────────────────────────────
# Copy requirements first for Docker layer caching
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# ── Copy application source ──────────────────────────────────
COPY . .

# ── Set environment variables ────────────────────────────────
# SDL_VIDEODRIVER=x11 ensures Pygame uses X11 (needed in container)
ENV SDL_VIDEODRIVER=x11
ENV PYTHONUNBUFFERED=1

# ── Default command ──────────────────────────────────────────
CMD ["python", "src/main.py"]
