// pulse.glsl — border event (focus change). The ring only: it flashes
// white-hot while two fronts sweep down from the top. Original work.

vec3 colA() { return umbriel_palette_count > 0 ? umbriel_palette_at(0.0).rgb  : vec3(1.000, 0.549, 0.259); }
vec3 colB() { return umbriel_palette_count > 0 ? umbriel_palette_at(0.25).rgb : vec3(0.949, 0.690, 0.369); }

vec4 animation(vec2 uv) {
    float p = umbriel_clamped_progress;
    float bump = sin(3.14159265 * p);
    vec4 ring = umbriel_sample(uv);

    float along = length((uv - vec2(0.5, 0.0)) * vec2(1.0, 0.67));
    float d = (along - p * 0.85) / 0.09;
    float front = exp(-d * d) * bump;

    vec3 hot = mix(colA(), vec3(1.0), 0.75);
    ring.rgb = mix(ring.rgb, hot * ring.a, clamp(front * 1.3 + 0.25 * bump, 0.0, 1.0));
    return ring;
}
