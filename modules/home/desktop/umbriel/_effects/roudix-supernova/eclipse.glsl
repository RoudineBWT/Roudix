// eclipse.glsl — scratchpad show/hide. An iris of light rises from the bottom
// edge and uncovers the scratchpad (with its dim/blur backdrop); hiding plays
// it backwards. Original work.

vec3 colA() { return umbriel_palette_count > 0 ? umbriel_palette_at(0.0).rgb  : vec3(1.000, 0.549, 0.259); }
vec3 colB() { return umbriel_palette_count > 0 ? umbriel_palette_at(0.25).rgb : vec3(0.949, 0.690, 0.369); }

vec4 animation(vec2 uv) {
    float o = umbriel_direction > 0.0 ? umbriel_clamped_progress : 1.0 - umbriel_clamped_progress;
    if (o >= 1.0) return umbriel_sample(uv);
    if (o <= 0.0) return vec4(0.0);

    vec2 q = (uv - vec2(0.5, 1.15)) * umbriel_size;
    float maxR = length(vec2(0.5, 1.15) * umbriel_size);
    float d = length(q) - o * (maxR + 30.0);
    float inside = 1.0 - smoothstep(-24.0, 0.0, d);

    vec2 rise = vec2(0.0, 0.05 * (1.0 - o) * (1.0 - o));
    vec4 col = umbriel_sample(uv - rise) * inside;

    float rim = exp(-abs(d) / 6.0) * (1.0 - o) * smoothstep(0.0, 0.15, o);
    float halo = exp(-abs(d) / 40.0) * 0.35 * sin(3.14159265 * o);
    float a = clamp(rim + halo, 0.0, 1.0);
    vec3 c = mix(colA(), vec3(1.0, 0.95, 0.85), rim);
    return vec4(c * a, a) + col * (1.0 - a);
}
