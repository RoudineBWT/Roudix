// warp.glsl — workspaces, style = "reveal". A supernova shockwave leaves the
// centre of the screen: the next workspace appears inside it, the old one is
// bent by the pressure wave outside. Radial, so it works on both axes and
// follows touchpad swipes (progress-driven, no clock). Original work.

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

vec4 animation(vec2 uv) {
    float p = umbriel_clamped_progress;
    if (p <= 0.0) return umbriel_sample(uv);
    if (p >= 1.0) return umbriel_sample_incoming(uv);

    vec2 q = (uv - 0.5) * umbriel_size;
    float r = length(q);
    vec2 dir = q / max(r, 1.0);
    float maxR = 0.5 * length(umbriel_size);
    float bump = sin(3.14159265 * p);

    float n = noise(dir * 5.0 + umbriel_random_seed.xy * 23.0);
    float front = mix(-60.0, maxR + 160.0, p);
    float d = r - front + (n - 0.5) * 70.0 * bump;

    vec2 bend = dir * (42.0 * bump * exp(-abs(d) / 70.0)) / umbriel_size;
    float inside = 1.0 - smoothstep(-3.0, 3.0, d);

    vec4 oldC = umbriel_sample(clamp(uv - bend, 0.0, 1.0));
    oldC.rgb *= 1.0 - 0.45 * smoothstep(0.0, 0.6, p);
    vec2 zoomed = (uv - 0.5) * (1.0 - 0.07 * (1.0 - p)) + 0.5;
    vec4 newC = umbriel_sample_incoming(clamp(zoomed + bend, 0.0, 1.0));
    vec4 col = mix(oldC, newC, inside);

    float ring = exp(-abs(d) / 5.0);
    float glow = exp(-abs(d) / (d < 0.0 ? 90.0 : 34.0));
    vec3 light = vec3(1.0, 0.95, 0.88) * ring * 0.8
               + mix(colA(), colB(), n) * glow * 0.50;

    // Embers flung just behind the front (polar cells).
    float ang = atan(q.y, q.x + 0.001) / 6.28318531 + 0.5;
    vec2 cell = vec2(floor(ang * 140.0), floor((r - front * 0.82) / 34.0));
    vec2 local = vec2(fract(ang * 140.0) - 0.5, fract((r - front * 0.82) / 34.0) - 0.5);
    float spark = step(0.90, hash21(cell + 4.0)) * exp(-length(local * vec2(3.0, 1.6)) * 4.0);
    light += colB() * spark * 2.0 * exp(-abs(d + 80.0) / 90.0);

    col.rgb += light * bump * col.a;
    return col;
}
