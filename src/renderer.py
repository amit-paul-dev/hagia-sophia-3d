"""
renderer.py — OpenGL Rendering Pipeline

This is the ONLY module that makes OpenGL draw calls.
All other modules prepare data; this module sends it to the GPU.

The hybrid approach:
  1. Mesh objects store vertex data in Python lists (from utils.py)
  2. This renderer compiles them into OpenGL display lists
  3. Each frame, display lists are replayed with glCallList()
  4. For future modern-GL conversion, replace this file:
     - Display lists → VBOs/VAOs
     - glLight/glMaterial → GLSL shaders
     - gluLookAt → matrix uniform

Pipeline per frame:
  1. glClear (clear color and depth buffers)
  2. Set projection matrix (perspective)
  3. Camera applies view matrix (gluLookAt)
  4. Lighting applies light positions
  5. For each display list: set material → glCallList()
  6. Draw particles (GL_POINTS)
  7. Draw fractal trees (GL_LINES)
  8. Draw fractal patterns (GL_LINES/GL_TRIANGLES)
  9. HUD draws 2D overlay

Interaction with other modules:
  - main.py creates Renderer and calls compile_scene() once,
    then render_frame() every frame
  - textures.py provides TextureManager for binding textures
  - hagia_sophia.py provides Mesh objects to compile
  - animation.py provides particle/chandelier data to render
  - lighting.py provides light state (applied before rendering)
"""

import math
from OpenGL.GL import *
from OpenGL.GLU import *
from utils import DOME_BASE_HEIGHT


class Renderer:
    """
    Manages OpenGL display lists and draws the complete scene.

    Lifecycle:
      1. init_gl()        → Configure OpenGL state
      2. compile_scene()  → Convert meshes to display lists
      3. render_frame()   → Draw everything (called each frame)
      4. cleanup()        → Delete display lists on exit
    """

    def __init__(self):
        self.display_lists = []   # [(display_list_id, mesh_name), ...]
        self.chandelier_dl = None  # Separate for animation
        self.tree_data = []       # Line segments for fractal trees
        self.fractal_data = {}    # Sierpinski + Koch data

    def init_gl(self, width, height):
        """
        Configure OpenGL state machine.

        This sets up:
          - Depth testing (objects occlude correctly)
          - Smooth shading (per-vertex color interpolation)
          - Clear color (sky background)
          - Blending (for transparent particles)
          - Viewport and projection
        """
        glEnable(GL_DEPTH_TEST)
        glDepthFunc(GL_LEQUAL)

        glShadeModel(GL_SMOOTH)

        glEnable(GL_NORMALIZE)  # Auto-normalize normals after scaling

        glClearColor(0.55, 0.65, 0.8, 1.0)  # Sky blue background

        # Blending for particles
        glEnable(GL_BLEND)
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)

        # Point size for particles
        glPointSize(3.0)
        glEnable(GL_POINT_SMOOTH)

        # Line width for tree branches
        glLineWidth(1.5)

        self.resize(width, height)

    def resize(self, width, height):
        """
        Update viewport and projection matrix when window resizes.

        Uses perspective projection with:
          - 60° field of view (natural human vision range)
          - Near plane at 0.5 (close objects still visible)
          - Far plane at 500 (distant objects still rendered)
        """
        if height == 0:
            height = 1

        glViewport(0, 0, width, height)

        glMatrixMode(GL_PROJECTION)
        glLoadIdentity()
        gluPerspective(60.0, width / height, 0.5, 500.0)

        glMatrixMode(GL_MODELVIEW)

    def compile_scene(self, meshes, tree_data, fractal_data, texture_manager):
        """
        Compile all mesh geometry into OpenGL display lists.

        A display list is a pre-compiled batch of GL commands.
        It's like recording a macro: you record once, then "play"
        it each frame for fast rendering.

        For each mesh:
          1. Begin recording (glNewList)
          2. Bind texture
          3. Set material properties
          4. Draw all triangles (glBegin/glVertex3f/glEnd)
          5. End recording (glEndList)

        This is the step that would change for modern GL:
        instead of display lists, you'd create VBO/VAO pairs.

        Args:
            meshes: List of Mesh objects from hagia_sophia.py
            tree_data: List of tree line-segment lists from fractals.py
            fractal_data: Dict with sierpinski/koch data
            texture_manager: TextureManager for texture binding
        """
        print("Compiling display lists...")
        self.display_lists = []

        for mesh in meshes:
            dl = glGenLists(1)
            glNewList(dl, GL_COMPILE)

            # Set material for this mesh
            self._set_material_for_texture(mesh.texture_name)

            # Bind texture
            texture_manager.bind(mesh.texture_name)

            # Draw all triangles
            glBegin(GL_TRIANGLES)
            for i0, i1, i2 in mesh.indices:
                for idx in (i0, i1, i2):
                    if idx < len(mesh.normals):
                        glNormal3f(*mesh.normals[idx])
                    if idx < len(mesh.texcoords):
                        glTexCoord2f(*mesh.texcoords[idx])
                    if idx < len(mesh.vertices):
                        glVertex3f(*mesh.vertices[idx])
            glEnd()

            glEndList()
            self.display_lists.append((dl, mesh.name))

        self.tree_data = tree_data
        self.fractal_data = fractal_data

        print(f"  Compiled {len(self.display_lists)} display lists.")

    def _set_material_for_texture(self, texture_name):
        """
        Set OpenGL material properties based on texture type.

        Different surfaces have different reflectance properties:
          - Marble: shiny, high specular
          - Stone: rough, low specular
          - Gold: warm color, medium specular
          - Dark stone: very rough, minimal specular
        """
        if 'marble' in texture_name:
            glMaterialfv(GL_FRONT_AND_BACK, GL_AMBIENT,   [0.3, 0.3, 0.3, 1.0])
            glMaterialfv(GL_FRONT_AND_BACK, GL_DIFFUSE,   [0.9, 0.88, 0.85, 1.0])
            glMaterialfv(GL_FRONT_AND_BACK, GL_SPECULAR,  [0.6, 0.6, 0.55, 1.0])
            glMaterialf(GL_FRONT_AND_BACK,  GL_SHININESS, 60.0)
        elif 'gold' in texture_name or 'dome' in texture_name:
            glMaterialfv(GL_FRONT_AND_BACK, GL_AMBIENT,   [0.3, 0.25, 0.1, 1.0])
            glMaterialfv(GL_FRONT_AND_BACK, GL_DIFFUSE,   [0.8, 0.7, 0.3, 1.0])
            glMaterialfv(GL_FRONT_AND_BACK, GL_SPECULAR,  [0.5, 0.45, 0.2, 1.0])
            glMaterialf(GL_FRONT_AND_BACK,  GL_SHININESS, 40.0)
        elif 'dark' in texture_name:
            glMaterialfv(GL_FRONT_AND_BACK, GL_AMBIENT,   [0.15, 0.15, 0.15, 1.0])
            glMaterialfv(GL_FRONT_AND_BACK, GL_DIFFUSE,   [0.5, 0.48, 0.45, 1.0])
            glMaterialfv(GL_FRONT_AND_BACK, GL_SPECULAR,  [0.1, 0.1, 0.1, 1.0])
            glMaterialf(GL_FRONT_AND_BACK,  GL_SHININESS, 10.0)
        elif 'grass' in texture_name:
            glMaterialfv(GL_FRONT_AND_BACK, GL_AMBIENT,   [0.1, 0.2, 0.05, 1.0])
            glMaterialfv(GL_FRONT_AND_BACK, GL_DIFFUSE,   [0.3, 0.55, 0.2, 1.0])
            glMaterialfv(GL_FRONT_AND_BACK, GL_SPECULAR,  [0.05, 0.05, 0.05, 1.0])
            glMaterialf(GL_FRONT_AND_BACK,  GL_SHININESS, 5.0)
        else:
            # Default stone
            glMaterialfv(GL_FRONT_AND_BACK, GL_AMBIENT,   [0.2, 0.18, 0.15, 1.0])
            glMaterialfv(GL_FRONT_AND_BACK, GL_DIFFUSE,   [0.7, 0.65, 0.6, 1.0])
            glMaterialfv(GL_FRONT_AND_BACK, GL_SPECULAR,  [0.2, 0.2, 0.18, 1.0])
            glMaterialf(GL_FRONT_AND_BACK,  GL_SHININESS, 20.0)

    def render_frame(self, animations):
        """
        Render one complete frame.

        Args:
            animations: AnimationManager (for particles, chandelier)
        """
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)

        # Draw all static building geometry
        for dl, name in self.display_lists:
            glCallList(dl)

        # Draw chandelier at animated position
        self._render_chandelier(animations.chandelier)

        # Draw particles
        self._render_particles(animations.particles)
        self._render_fountain(animations.fountain)

        # Draw fractal trees
        self._render_trees()

        # Draw fractal patterns
        self._render_fractals()

    def _render_chandelier(self, chandelier):
        """
        Draw a simple chandelier at the animated position.

        The chandelier is rendered as a circle of small cubes
        connected by lines to a central point, offset by the
        pendulum animation.
        """
        pos = chandelier.get_position()

        glDisable(GL_TEXTURE_2D)
        glDisable(GL_LIGHTING)

        glPushMatrix()
        glTranslatef(pos[0], pos[1], pos[2])

        # Chandelier ring
        glColor4f(0.85, 0.75, 0.3, 1.0)  # Gold color
        glLineWidth(2.0)
        glBegin(GL_LINE_LOOP)
        for i in range(16):
            angle = 2 * math.pi * i / 16
            glVertex3f(3.0 * math.cos(angle), 0, 3.0 * math.sin(angle))
        glEnd()

        # Spokes
        glBegin(GL_LINES)
        for i in range(8):
            angle = 2 * math.pi * i / 8
            glVertex3f(0, 0, 0)
            glVertex3f(3.0 * math.cos(angle), 0, 3.0 * math.sin(angle))
        glEnd()

        # Candle lights (small points)
        glPointSize(6.0)
        glColor4f(1.0, 0.95, 0.6, 1.0)  # Warm light
        glBegin(GL_POINTS)
        for i in range(16):
            angle = 2 * math.pi * i / 16
            glVertex3f(3.0 * math.cos(angle), -0.2, 3.0 * math.sin(angle))
        glEnd()

        # Hanging chain to ceiling
        glColor4f(0.5, 0.45, 0.2, 1.0)
        glBegin(GL_LINES)
        glVertex3f(0, 0, 0)
        glVertex3f(-pos[0], DOME_BASE_HEIGHT - pos[1] + 2, -pos[2])
        glEnd()

        glPopMatrix()

        glLineWidth(1.5)
        glPointSize(3.0)
        glEnable(GL_LIGHTING)

    def _render_particles(self, particle_system):
        """
        Draw dust particles as semi-transparent points.
        Particles are rendered with lighting disabled so they
        appear as self-illuminated specks.
        """
        glDisable(GL_TEXTURE_2D)
        glDisable(GL_LIGHTING)

        particles = particle_system.get_particles()

        glBegin(GL_POINTS)
        for p in particles:
            # Fade based on life
            alpha = max(0.1, 1.0 - (p['life'] % 1.0) * 0.5)
            glColor4f(1.0, 0.95, 0.8, alpha * 0.6)
            glVertex3f(*p['pos'])
        glEnd()

        glEnable(GL_LIGHTING)

    def _render_fountain(self, fountain):
        """
        Draw water particles as blue-ish semi-transparent points.
        """
        glDisable(GL_TEXTURE_2D)
        glDisable(GL_LIGHTING)

        particles = fountain.get_particles()

        glPointSize(4.0)
        glBegin(GL_POINTS)
        for p in particles:
            alpha = max(0.1, 1.0 - p['life'] / 3.0)
            glColor4f(0.5, 0.7, 0.95, alpha * 0.7)
            glVertex3f(*p['pos'])
        glEnd()

        glPointSize(3.0)
        glEnable(GL_LIGHTING)

    def _render_trees(self):
        """
        Draw fractal trees as colored line segments.

        Branch color fades from brown (trunk) to green (tips)
        based on the branching depth.
        """
        glDisable(GL_TEXTURE_2D)
        glDisable(GL_LIGHTING)
        glLineWidth(1.0)

        for tree_segments in self.tree_data:
            max_depth = max(seg[2] for seg in tree_segments) if tree_segments else 1

            glBegin(GL_LINES)
            for start, end, depth in tree_segments:
                # Interpolate color: brown trunk → green leaves
                t = depth / max(max_depth, 1)
                r = 0.4 * (1 - t) + 0.1 * t
                g = 0.25 * (1 - t) + 0.6 * t
                b = 0.1 * (1 - t) + 0.15 * t

                glColor4f(r, g, b, 1.0)
                glVertex3f(*start)
                glVertex3f(*end)
            glEnd()

        glLineWidth(1.5)
        glEnable(GL_LIGHTING)

    def _render_fractals(self):
        """
        Draw Sierpinski triangle and Koch snowflake patterns.
        These are decorative ground patterns near the entrance.
        """
        glDisable(GL_TEXTURE_2D)
        glDisable(GL_LIGHTING)

        # Sierpinski triangle
        sierpinski = self.fractal_data.get('sierpinski', [])
        if sierpinski:
            glColor4f(0.6, 0.5, 0.35, 0.8)  # Sandstone color
            glBegin(GL_TRIANGLES)
            for p1, p2, p3 in sierpinski:
                glVertex3f(*p1)
                glVertex3f(*p2)
                glVertex3f(*p3)
            glEnd()

        # Koch snowflake
        koch = self.fractal_data.get('koch', [])
        if koch:
            glColor4f(0.5, 0.55, 0.6, 0.8)  # Gray stone color
            glLineWidth(2.0)
            glBegin(GL_LINE_LOOP)
            for pt in koch:
                glVertex3f(*pt)
            glEnd()
            glLineWidth(1.5)

        glEnable(GL_LIGHTING)

    def cleanup(self):
        """Delete all display lists to free GPU memory."""
        for dl, _ in self.display_lists:
            glDeleteLists(dl, 1)
        self.display_lists.clear()
