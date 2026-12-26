// supernova.glsl — windows_in / windows_out (direction-aware). Original work.
// Open : a star ignites at the centre, then a ragged shock front blasts
//        outwards and leaves the window behind it.
// Close: the window swirls inward, burns into embers and ends in one spark.
// Both endpoints are exact (untouched window / fully transparent).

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

// Premultiplied star: hot core, halo and four thin spikes.
vec4 star(vec2 d, float size, float power) {
    float r = length(d);
    float core = exp(-r / (size * 0.16));
    float halo = 0.45 * exp(-r / (size * 0.70));
    float spikes = 0.8 * (exp(-abs(d.y) / 1.5 - abs(d.x) / (size * 1.6))
                        + exp(-abs(d.x) / 1.5 - abs(d.y) / (size * 1.0)));
    float a = clamp((core + halo + spikes) * power, 0.0, 1.0);
    vec3 c = mix(colA(), vec3(1.0), clamp(core * 1.3, 0.0, 1.0));
    return vec4(c * a, a);
}

vec4 opening(vec2 uv, float o) {
    vec2 p = (uv - 0.5) * umbriel_size;
    float r = length(p);
    vec2 dir = p / max(r, 1.0);
    float maxR = 0.5 * length(umbriel_size);

    float blast = clamp((o - 0.14) / 0.82, 0.0, 1.0);
    blast = 1.0 - pow(1.0 - blast, 3.0);
    // Ragged front that smooths out as it reaches the corners.
    float n = noise(dir * 4.0 + umbriel_random_seed.xy * 17.0)
            + 0.5 * noise(dir * 11.0 + umbriel_random_seed.zw * 9.0);
    float front = blast * (maxR + 90.0);
    float dist = r + (n - 0.75) * min(maxR * 0.22, 110.0) * (1.0 - blast) - front;

    float inside = 1.0 - smoothstep(-2.0, 2.0, dist);
    float heat = exp(min(dist, 0.0) / 45.0) * (1.0 - blast);
    vec2 push = dir * (22.0 * exp(-abs(dist) / 35.0) * (1.0 - blast)) / umbriel_size;
    vec4 win = umbriel_sample(uv - push) * inside;
    win.rgb = mix(win.rgb, mix(colB(), vec3(1.0), 0.45) * win.a, clamp(heat, 0.0, 1.0));

    float rimA = exp(-abs(dist) / 7.0) * (1.0 - blast) * step(0.001, blast);
    vec3 rimC = mix(colA(), vec3(1.0), exp(-abs(dist) / 2.5));
    vec4 col = vec4(rimC * rimA, rimA) + win * (1.0 - rimA);

    float flash = smoothstep(0.0, 0.10, o) * (1.0 - smoothstep(0.16, 0.52, o));
    float size = 40.0 + 90.0 * smoothstep(0.0, 0.3, o);
    vec4 s = star(p, size, flash);
    col = s + col * (1.0 - s.a);
    // Settle exactly on the untouched window.
    return mix(col, umbriel_sample(uv), smoothstep(0.93, 1.0, o));
}

vec4 closing(vec2 uv, float q) {
    vec2 p = (uv - 0.5) * umbriel_size;
    float r = length(p);
    float rn = r / max(0.5 * length(umbriel_size), 1.0);

    float k = q * q;
    float a = 2.2 * k * (1.0 - rn);
    float ca = cos(a);
    float sa = sin(a);
    vec2 sp = vec2(ca * p.x - sa * p.y, sa * p.x + ca * p.y) / max(1.0 - 0.6 * k, 0.05);
    vec2 suv = sp / umbriel_size + 0.5;
    vec4 win = umbriel_sample(suv);

    // Outer pixels burn first.
    float n = 0.65 * noise(sp / 26.0 + umbriel_random_seed.xy * 31.0)
            + 0.35 * noise(sp / 7.0);
    float m = n * 0.6 + (1.0 - rn) * 0.4;
    float burn = smoothstep(0.08, 0.92, q) * 1.05;
    float keep = smoothstep(burn - 0.02, burn + 0.02, m);
    float ember = (1.0 - smoothstep(0.0, 0.10, m - burn)) * keep * smoothstep(0.02, 0.15, q);
    vec3 fire = mix(colA(), vec3(1.0, 0.95, 0.85), smoothstep(0.5, 1.0, ember));
    win.rgb = mix(win.rgb, fire * win.a, clamp(ember * 1.4, 0.0, 1.0));
    vec4 col = win * keep;

    float flash = smoothstep(0.55, 0.80, q) * (1.0 - smoothstep(0.82, 1.0, q));
    vec4 s = star(p, 55.0, flash);
    return s + col * (1.0 - s.a);
}

vec4 animation(vec2 uv) {
    float t = umbriel_linear_progress;
    if (umbriel_direction > 0.0) {
        if (t >= 1.0) return umbriel_sample(uv);
        if (t <= 0.0) return vec4(0.0);
        return opening(uv, t);
    }
    if (t >= 1.0) return vec4(0.0);
    if (t <= 0.0) return umbriel_sample(uv);
    return closing(uv, t);
}
