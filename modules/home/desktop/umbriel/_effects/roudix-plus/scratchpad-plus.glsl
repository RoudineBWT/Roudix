// scratchpad-plus.glsl — scratchpad show/hide (used by the "roudix-full"
// setups). Shared, direction-aware shader (umbriel_direction), like
// scratchpad.glsl, but with more body:
//   • the window rises from the bottom while it grows from SCALE_FROM to 1
//     (pivot at the bottom-centre, so it feels like it is pulled up from the
//     edge of the screen),
//   • a Peach/Maroon band of light sweeps across it in the direction of the
//     motion,
//   • a thin accent rim lights the window outline at the peak,
//   • closing is shorter and tighter than opening (less travel, no sweep
//     overshoot) so it never feels sluggish.
// Opening ends on the untouched input; closing ends fully transparent.
// Timing comes from [animation.scratchpad] (duration_ms ≈ 260, easeout):
// umbriel_clamped_progress is already eased, so there is no extra curve here.
// Original work for Roudix.
//
// Colours: palette 0 (Peach) → palette 1/4 (Maroon), with the same fallbacks
// as logo.glsl. Needs `palette = true` on the preset.
//
// Tuning (GLSL constants):
//   SLIDE_IN / SLIDE_OUT   travel, fraction of the window height
//   SCALE_FROM / SCALE_OUT starting scale when opening / ending scale on close
//   BAND_GLOW  light of the sweep (0 = off)   RIM_PX / RIM_GLOW  outline pulse
// Cost: one texture sample per pixel, no loops.

const float PI         = 3.14159265359;
const float SLIDE_IN   = 0.12;
const float SLIDE_OUT  = 0.07;
const float SCALE_FROM = 0.94;
const float SCALE_OUT  = 0.97;
const float BAND_GLOW  = 0.16;
const float RIM_PX     = 2.0;
const float RIM_GLOW   = 0.30;

vec4 animation(vec2 uv) {
    bool opening = umbriel_direction > 0.0;
    float v = opening ? umbriel_clamped_progress : 1.0 - umbriel_clamped_progress;

    vec4 plain = umbriel_sample(uv);
    if (v >= 0.999) return plain;
    if (v <= 0.0)   return vec4(0.0);

    // Slide + scale around the bottom-centre.
    float slide = opening ? SLIDE_IN : SLIDE_OUT;
    float startScale = opening ? SCALE_FROM : SCALE_OUT;
    float scale = mix(startScale, 1.0, v);
    vec2 pivot = vec2(0.5, 1.0);
    vec2 suv = ((uv - vec2(0.0, slide * (1.0 - v))) - pivot) / scale + pivot;
    vec4 src = umbriel_sample(suv);

    // Content shows up a bit before the motion ends.
    float fade = smoothstep(0.0, 0.85, v);

    // Palette.
    vec3 peach  = vec3(1.000, 0.549, 0.259);
    vec3 maroon = vec3(0.949, 0.690, 0.369);
    if (umbriel_palette_count > 0) {
        peach  = umbriel_palette_at(0.0).rgb;
        maroon = umbriel_palette_at(0.25).rgb;
    }
    float env = sin(PI * v);                               // 0 at both ends

    // Band of light: bottom → top while opening, top → bottom while closing.
    float centre = 1.10 - 1.20 * v;
    float d = (suv.y - centre) / 0.10;
    float band = exp(-d * d) * (opening ? 1.0 : 0.6);
    vec3 tint = mix(peach, maroon, smoothstep(0.0, 1.0, suv.x));

    // Accent rim just inside the window outline (follows the scaled window).
    vec2 q = abs((suv - 0.5) * umbriel_size) - 0.5 * umbriel_size;
    float sd = length(max(q, 0.0)) + min(max(q.x, q.y), 0.0);   // px, <0 inside
    float rim = (1.0 - smoothstep(0.0, RIM_PX, abs(sd + 0.5 * RIM_PX)))
              * smoothstep(0.01, 0.12, src.a);

    vec3 light = tint * (band * BAND_GLOW) + mix(peach, vec3(1.0), 0.4) * (rim * RIM_GLOW);
    vec3 rgb = src.rgb * fade + light * src.a * env * fade;
    return vec4(rgb, src.a * fade);
}
