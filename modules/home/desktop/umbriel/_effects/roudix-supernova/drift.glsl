// drift.glsl — windows_move. Red/blue split growing towards the edges while a
// window re-tiles; identical to the input at both ends. Original work.

vec4 animation(vec2 uv) {
    float bump = sin(3.14159265 * umbriel_clamped_progress);
    vec2 off = (uv - 0.5) * (7.0 * bump) / umbriel_size;
    vec4 c = umbriel_sample(uv);
    float red = umbriel_sample(uv - off).r;
    float blue = umbriel_sample(uv + off).b;
    return vec4(min(red, c.a), c.g, min(blue, c.a), c.a);
}
