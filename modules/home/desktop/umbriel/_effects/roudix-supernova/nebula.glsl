// nebula.glsl — backdrop, drawn BEHIND a translucent window (Ghostty): the
// frosted desktop, darkened, with a slow nebula and rising embers. The text is
// composited on top by the app, so it stays sharp. Original work.

vec3 colA() { return umbriel_palette_count > 0 ? umbriel_palette_at(0.0).rgb  : vec3(1.000, 0.549, 0.259); }
vec3 colB() { return umbriel_palette_count > 0 ? umbriel_palette_at(0.25).rgb : vec3(0.949, 0.690, 0.369); }
float hash21(vec2 p) {
    vec3 q = fract(vec3(p.xyx) * 0.1031);
    q += dot(q, q.yzx + 33.33);
    return fract((q.x + q.y) * q.z);
}
float noise(vec2 p) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    return mix(mix(hash21(i), hash21(i + vec2(1.0, 0.0)), f.x),
               mix(hash21(i + vec2(0.0, 1.0)), hash21(i + 1.0), f.x), f.y);
}

const float DIM    = 0.55;  // how much the desktop behind is darkened, 0..1
const float NEBULA = 0.55;  // strength of the coloured clouds
const float EMBERS = 1.00;  // strength of the rising embers (0 = none)

vec4 backdrop(vec2 uv) {
    vec4 back = umbriel_sample_blurred(uv);
    vec2 p = uv * umbriel_size;
    float t = umbriel_time;

    vec2 q = p / 260.0;
    float warp = noise(q * 1.3 + vec2(t * 0.025, -t * 0.018));
    float n = 0.65 * noise(q + warp * 1.6 + vec2(0.0, t * 0.035))
            + 0.35 * noise(q * 2.4 - warp + vec2(t * 0.030, 0.0));
    float cloud = smoothstep(0.45, 0.85, n);
    vec3 c = back.rgb * (1.0 - DIM);
    c += mix(colA(), colB(), warp) * cloud * NEBULA;

    // Stronger glow along the bottom edge, like a horizon.
    c += colA() * pow(uv.y, 4.0) * 0.30;

    // One ember per cell at most, drifting upwards.
    vec2 g = vec2(p.x, p.y + t * 16.0) / 46.0;
    vec2 cell = floor(g);
    float seed = hash21(cell);
    vec2 pos = 0.2 + 0.6 * vec2(hash21(cell + 7.0), hash21(cell + 13.0));
    float dist = length((fract(g) - pos) * 46.0);
    float twinkle = 0.55 + 0.45 * sin(t * 1.7 + seed * 40.0);
    float ember = step(0.84, seed) * exp(-dist / 2.4) * twinkle;
    c += mix(colB(), vec3(1.0), 0.35) * ember * EMBERS;

    return vec4(min(c, 1.0), 1.0);
}
