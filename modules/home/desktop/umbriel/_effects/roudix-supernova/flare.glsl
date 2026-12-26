// flare.glsl — layers (panels, notifications, launcher). Quick zoom-fade with
// one diagonal glint. Drawn only where the surface is opaque enough, so
// transparent margins stay clean. Original work.

vec3 colA() { return umbriel_palette_count > 0 ? umbriel_palette_at(0.0).rgb  : vec3(1.000, 0.549, 0.259); }
vec3 colB() { return umbriel_palette_count > 0 ? umbriel_palette_at(0.25).rgb : vec3(0.949, 0.690, 0.369); }

vec4 animation(vec2 uv) {
    float o = umbriel_direction > 0.0 ? umbriel_clamped_progress : 1.0 - umbriel_clamped_progress;
    if (o >= 1.0) return umbriel_sample(uv);

    float s = mix(0.94, 1.0, o);
    vec4 col = umbriel_sample((uv - 0.5) / s + 0.5) * o;

    float line = (uv.x + uv.y) * 0.5 - mix(-0.2, 1.2, o);
    float glint = exp(-line * line / 0.004) * sin(3.14159265 * o);
    col.rgb += mix(colA(), vec3(1.0), 0.35) * glint * 0.55 * col.a;
    return col;
}
