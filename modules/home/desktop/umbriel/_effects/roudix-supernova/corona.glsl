// corona.glsl — border of the focused window: a white-hot rim, small flames
// licking outwards and one flare orbiting the window. Original work.
// PAD must equal `padding` in effect.toml (windows are 9 px apart here).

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

const float PAD = 7.0;

vec4 border(vec2 uv) {
    vec2 size = umbriel_border_hole.zw * umbriel_size;
    vec2 q = (uv - umbriel_border_hole.xy) * umbriel_size - 0.5 * size;
    vec2 e = abs(q) - 0.5 * size;
    float d = umbriel_border_distance(uv);
    float bw = max(0.5 * (umbriel_size.y - size.y) - PAD, 1.0);
    float t = umbriel_time;

    // 2-D noise drifting outwards: seamless all around, no perimeter seam.
    vec2 dir = q / max(length(q), 1.0);
    vec2 np = (q - dir * t * 22.0) / 13.0;
    float n = 0.65 * noise(np) + 0.35 * noise(np * 2.3 + vec2(t * 0.9, -t * 0.7));

    float reach = bw + PAD * smoothstep(0.30, 0.85, n);
    float flame = 1.0 - smoothstep(bw * 0.4, max(reach, bw * 0.5), d);
    float core = 1.0 - smoothstep(0.6, 1.8, abs(d - bw * 0.5));

    // Orbiting flare: angle measured in the window's own aspect ratio.
    float ang = atan(q.y / size.y, q.x / size.x + 0.00001);
    float da = mod(ang - t * 0.9 + 3.14159265, 6.28318531) - 3.14159265;
    float flare = exp(-da * da * 7.0);

    vec3 col = mix(colA(), colB(), 0.5 + 0.5 * sin(ang * 2.0 + t * 0.6));
    col = mix(col, vec3(1.0, 0.96, 0.90), clamp(core * (0.35 + 0.65 * flare) + 0.25 * flare, 0.0, 1.0));

    float a = max(core, flame * (0.30 + 0.45 * n + 0.45 * flare));
    a *= 1.0 - smoothstep(bw + PAD - 1.5, bw + PAD, max(e.x, e.y));
    a = clamp(a, 0.0, 1.0);
    return vec4(col * a, a);
}
