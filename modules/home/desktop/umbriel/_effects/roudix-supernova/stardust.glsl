// stardust.glsl — cursor. Moving the pointer leaves a thin glowing wake and
// sparks that fall and twinkle out. Reads only the pointer history, so nothing
// is redrawn once the pointer has been still for two seconds. Original work.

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

const float LIFE = 0.70;   // seconds, below 2.0

vec4 cursor(vec2 uv) {
    vec4 base = umbriel_sample(uv);
    vec2 here = uv * umbriel_size;
    float wake = 0.0;
    float spark = 0.0;
    float tint = 0.0;

    for (int i = 0; i < 63; i++) {
        if (i + 1 >= umbriel_pointer_count) break;
        vec4 s0 = umbriel_pointer_path[i];
        vec4 s1 = umbriel_pointer_path[i + 1];
        if (s0.z >= LIFE) continue;

        vec2 a = s0.xy * umbriel_size;
        vec2 b = s1.xy * umbriel_size;
        vec2 ab = b - a;
        float len = length(ab);
        if (len < 0.5) continue;

        float h = clamp(dot(here - a, ab) / (len * len), 0.0, 1.0);
        float age = mix(s0.z, s1.z, h);
        float life = clamp(1.0 - age / LIFE, 0.0, 1.0);
        float dist = length(here - a - ab * h);
        wake = max(wake, exp(-dist / (1.0 + 3.0 * life)) * life * life);

        // One spark per sample, seeded by its stable birth phase.
        vec2 seed = vec2(s0.w * 61.0, s0.w * 17.0);
        vec2 jitter = vec2(hash21(seed) - 0.5, hash21(seed + 3.1) - 0.5);
        float old = s0.z;
        vec2 pos = a + jitter * (8.0 + 46.0 * old) + vec2(0.0, 55.0 * old * old);
        vec2 v = here - pos;
        float fade = clamp(1.0 - old / LIFE, 0.0, 1.0) * clamp(len / 12.0, 0.0, 1.0);
        float twinkle = 0.6 + 0.4 * sin(old * 28.0 + jitter.x * 40.0);
        float glint = exp(-length(v) / 1.7)
                    + 0.6 * exp(-abs(v.x) / 0.7 - abs(v.y) / 4.5)
                    + 0.6 * exp(-abs(v.y) / 0.7 - abs(v.x) / 4.5);
        float g = glint * fade * twinkle;
        if (g > spark) {
            spark = g;
            tint = hash21(seed + 9.0);
        }
    }

    wake = clamp(wake * 0.75, 0.0, 1.0);
    spark = clamp(spark, 0.0, 1.0);
    vec3 c = base.rgb;
    c = mix(c, colA(), wake);
    c = mix(c, mix(colB(), vec3(1.0), tint * 0.8), spark);
    return vec4(c, max(base.a, max(wake, spark)));
}
