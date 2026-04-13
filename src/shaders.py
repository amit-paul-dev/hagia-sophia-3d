"""
shaders.py — GLSL 1.20 Compatibility-Profile Shaders

Two shader programs:
  ShadowDepthProgram  — depth-only pass for shadow map generation
  MainLightingProgram — per-pixel Blinn-Phong + shadow map lookup

Both use compatibility-profile built-in attributes (gl_Vertex, gl_Normal,
gl_MultiTexCoord0, gl_FrontMaterial) so existing glBegin/glEnd display
lists work without modification.

If compilation fails the module exposes shader_ok = False and the
renderer falls back to the legacy fixed-function pipeline.
"""

import traceback
from OpenGL.GL import *
from OpenGL.GL import shaders as _shaders

# ====================================================================
# Shadow-depth shaders (pass 1)
# ====================================================================

_DEPTH_VS = """
#version 120
void main() {
    gl_Position = ftransform();
}
"""

_DEPTH_FS = """
#version 120
void main() {
    // depth is written automatically
}
"""

# ====================================================================
# Main lighting shaders (pass 2)
# ====================================================================

_MAIN_VS = """
#version 120

varying vec3  v_world_pos;
varying vec3  v_normal;
varying vec2  v_texcoord;
varying vec4  v_shadow_coord;
varying float v_fog_dist;
varying vec3  v_emission;
varying vec4  v_color;

uniform mat4  u_shadow_matrix;
uniform mat4  u_inv_view;

void main() {
    gl_Position = ftransform();

    vec4 eye_pos = gl_ModelViewMatrix * gl_Vertex;
    v_fog_dist   = length(eye_pos.xyz);

    vec4 world_pos = u_inv_view * eye_pos;
    v_world_pos    = world_pos.xyz;

    v_normal = (u_inv_view * vec4(gl_NormalMatrix * gl_Normal, 0.0)).xyz;

    v_texcoord = gl_MultiTexCoord0.xy;
    v_color    = gl_Color;

    v_shadow_coord = u_shadow_matrix * world_pos;
    v_emission     = gl_FrontMaterial.emission.rgb;
}
"""

_MAIN_FS = """
#version 120

varying vec3  v_world_pos;
varying vec3  v_normal;
varying vec2  v_texcoord;
varying vec4  v_shadow_coord;
varying float v_fog_dist;
varying vec3  v_emission;
varying vec4  v_color;

uniform sampler2D       u_texture;
uniform int             u_use_texture;
uniform sampler2DShadow u_shadow_map;

uniform vec3 u_sun_dir;
uniform vec3 u_sun_color;
uniform vec3 u_sun_ambient;
uniform vec3 u_view_pos;

struct PointLight {
    vec3  position;
    vec3  color;
    float constant_att;
    float linear_att;
    float quadratic_att;
};
uniform PointLight u_lights[7];
uniform int        u_num_lights;

uniform int   u_use_fog;
uniform float u_fog_density;
uniform vec3  u_fog_color;

float shadow_factor() {
    vec3 proj = v_shadow_coord.xyz / v_shadow_coord.w;
    if (proj.x < 0.0 || proj.x > 1.0 ||
        proj.y < 0.0 || proj.y > 1.0 ||
        proj.z < 0.0 || proj.z > 1.0)
        return 1.0;

    float bias = 0.002;
    float texel = 1.0 / 2048.0;
    float lit = 0.0;
    for (int x = -1; x <= 1; x++) {
        for (int y = -1; y <= 1; y++) {
            vec3 coord = vec3(proj.xy + vec2(float(x), float(y)) * texel,
                              proj.z - bias);
            lit += shadow2D(u_shadow_map, coord).r;
        }
    }
    return lit / 9.0;
}

void main() {
    vec3 N = normalize(v_normal);
    vec3 V = normalize(u_view_pos - v_world_pos);

    if (dot(N, V) < 0.0) N = -N;

    vec3 mat_diffuse  = gl_FrontMaterial.diffuse.rgb;
    vec3 mat_specular = gl_FrontMaterial.specular.rgb;
    float mat_shine   = gl_FrontMaterial.shininess;

    // Texture colour modulated by material (like GL_MODULATE)
    vec3 tex_color = texture2D(u_texture, v_texcoord).rgb;
    vec3 base = mat_diffuse * tex_color;

    // If vertex color differs from white, geometry is using glColor
    // for colouring (untextured elements). Use vertex color directly.
    float vc_max = max(v_color.r, max(v_color.g, v_color.b));
    float vc_min = min(v_color.r, min(v_color.g, v_color.b));
    if (vc_max < 0.98 || vc_min < 0.98) {
        base = v_color.rgb;
    }

    // Directional sun
    float shadow = shadow_factor();
    float NdotL  = max(dot(N, u_sun_dir), 0.0);
    vec3 H       = normalize(u_sun_dir + V);
    float NdotH  = max(dot(N, H), 0.0);
    float spec   = pow(NdotH, mat_shine);

    vec3 sun_contrib = u_sun_ambient * base
                     + shadow * u_sun_color * NdotL * base
                     + shadow * u_sun_color * spec * mat_specular;

    // Point lights
    vec3 point_contrib = vec3(0.0);
    for (int i = 0; i < u_num_lights; i++) {
        vec3  L_vec = u_lights[i].position - v_world_pos;
        float dist  = length(L_vec);
        vec3  L     = L_vec / dist;

        float att = 1.0 / (u_lights[i].constant_att
                         + u_lights[i].linear_att * dist
                         + u_lights[i].quadratic_att * dist * dist);

        float d = max(dot(N, L), 0.0);
        vec3 Hp = normalize(L + V);
        float s = pow(max(dot(N, Hp), 0.0), mat_shine);

        point_contrib += att * u_lights[i].color * (d * base + s * mat_specular);
    }

    vec3 result = sun_contrib + point_contrib + v_emission;

    // Fog (EXP2)
    if (u_use_fog == 1) {
        float f = exp(-u_fog_density * u_fog_density * v_fog_dist * v_fog_dist);
        f = clamp(f, 0.0, 1.0);
        result = mix(u_fog_color, result, f);
    }

    gl_FragColor = vec4(result, 1.0);
}
"""


# ====================================================================
# Compilation helpers
# ====================================================================

def _compile_program(vs_src, fs_src, label="shader"):
    """Compile and link a GLSL program. Returns program ID or None."""
    try:
        vs = _shaders.compileShader(vs_src, GL_VERTEX_SHADER)
        fs = _shaders.compileShader(fs_src, GL_FRAGMENT_SHADER)
        prog = _shaders.compileProgram(vs, fs)
        return prog
    except Exception:
        print(f"[shaders] WARNING: {label} compilation failed:")
        traceback.print_exc()
        return None


class ShaderManager:
    """
    Compiles and holds references to both shader programs.

    Attributes:
        ok              bool — True if both programs compiled
        depth_program   GLuint — shadow-depth program
        main_program    GLuint — per-pixel lighting program
    """

    def __init__(self):
        self.ok = False
        self.depth_program = None
        self.main_program  = None
        self._uniform_cache = {}

    def init(self):
        """Compile shaders. Call once after GL context exists."""
        self.depth_program = _compile_program(_DEPTH_VS, _DEPTH_FS, "shadow-depth")
        self.main_program  = _compile_program(_MAIN_VS,  _MAIN_FS,  "main-lighting")

        if self.depth_program and self.main_program:
            self.ok = True
            print("[shaders] Both programs compiled OK.")
        else:
            self.ok = False
            print("[shaders] Shader compilation failed — falling back to fixed-function.")

    # ------------------------------------------------------------------
    # Uniform helpers
    # ------------------------------------------------------------------

    def _loc(self, program, name):
        key = (program, name)
        if key not in self._uniform_cache:
            self._uniform_cache[key] = glGetUniformLocation(program, name)
        return self._uniform_cache[key]

    def use_depth(self):
        glUseProgram(self.depth_program)

    def use_main(self):
        glUseProgram(self.main_program)

    def use_none(self):
        glUseProgram(0)

    def set_int(self, name, value):
        glUniform1i(self._loc(self.main_program, name), int(value))

    def set_float(self, name, value):
        glUniform1f(self._loc(self.main_program, name), float(value))

    def set_vec3(self, name, x, y, z):
        glUniform3f(self._loc(self.main_program, name), x, y, z)

    def set_mat4(self, name, matrix):
        glUniformMatrix4fv(self._loc(self.main_program, name),
                           1, GL_FALSE, matrix)
