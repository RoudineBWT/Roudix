// workspace-glide.glsl — workspaces (used by the "roudix-full" setups). The
// whole workspace "steps back" (tiny zoom-out + dip, like workspace.glsl),
// a soft Peach/Maroon band of light travels along the switch axis in the
// direction of the move, the edges of the screen breathe a faint accent glow
// and the image splits very slightly (chromatic fringe) at the peak. It only
// post-processes the native slide, so both endpoints return the input
// unchanged (everything is scaled by sin(pi * p)). Original work for Roudix.
//
// Colours: palette 0 (Peach) → palette 1/4 (Maroon), same as logo.glsl and
// aurora.glsl, so it follows [colors] (fixed Mocha in "roudix-full", Noctalia
// in "roudix-full-noctalia"). Fallbacks to the same Peach/Maroon without a
// palette.
//
// Tuning (GLSL constants):
//   VERTICAL    true when the output's workspace_axis is "vertical" (default
//               in Umbriel, see _layout.nix) → the band runs top↔bottom;
//               false for a horizontal axis.
//   ZOOM_OUT    step-back, fraction (0.03 = 3 %).   DIP  dimming, 0..1.
//   SPLIT_PX    chromatic split at the peak, logical px (0 = off).
//   BAND_WIDTH  band thickness (fraction of the screen); BAND_GLOW its light.
//   SPARK       white-peach core of the band.   EDGE_GLOW  edge breathing.
//   Timing: duration_ms of [animation.workspaces] (~300 ms, easeout).
// Cost: three texture samples per pixel (two only for the fringe), no loops.

const float PI         = 3.14159265359;
const bool  VERTICAL   = true;
const float ZOOM_OUT   = 0.03;
const float DIP        = 0.10;
const float SPLIT_PX   = 2.5;
const float BAND_WIDTH = 0.085;
const float BAND_GLOW  = 0.20;
const float SPARK      = 0.10;
const float EDGE_GLOW  = 0.07;

vec4 animation(vec2 uv) {
    float p = umbriel_clamped_progress;
    float bump = sin(PI * p);                 // 0 → 1 → 0

    // Step back around the centre.
    float s = 1.0 - ZOOM_OUT * bump;
    vec2 suv = (uv - 0.5) / s + 0.5;

    // Chromatic fringe along the switch axis.
    vec2 axis = VERTICAL ? vec2(0.0, 1.0) : vec2(1.0, 0.0);
    vec2 split = axis * (SPLIT_PX * bump) / umbriel_size;
    vec4 c  = umbriel_sample(suv);
    vec4 cr = umbriel_sample(suv + split);
    vec4 cb = umbriel_sample(suv - split);
    vec3 rgb = vec3(cr.r, c.g, cb.b);

    // Palette (Peach, Maroon) with Roudix fallbacks.
    vec3 peach  = vec3(1.000, 0.549, 0.259);
    vec3 maroon = vec3(0.949, 0.690, 0.369);
    if (umbriel_palette_count > 0) {
        peach  = umbriel_palette_at(0.0).rgb;
        maroon = umbriel_palette_at(0.25).rgb;
    }

    // Band of light travelling with the move: from one side of the screen to
    // the other, oriented by umbriel_direction.
    float along  = VERTICAL ? uv.y : uv.x;
    float across = VERTICAL ? uv.x : uv.y;
    if (umbriel_direction < 0.0) along = 1.0 - along;

    float centre = mix(-0.20, 1.20, p);
    float d = (along - centre) / BAND_WIDTH;
    float band  = exp(-d * d);
    float trail = exp(-pow((along - centre + 0.07) / (BAND_WIDTH * 2.2), 2.0));
    float core  = exp(-pow(d * 2.6, 2.0));

    vec3 tint = mix(peach, maroon, smoothstep(0.0, 1.0, across));
    vec3 light = tint * (band * BAND_GLOW + trail * BAND_GLOW * 0.35)
               + vec3(1.0, 0.93, 0.86) * (core * SPARK);

    // Faint accent glow breathing on the screen edges.
    vec2 e = (uv - 0.5) * 2.0;
    float edge = pow(clamp(dot(e, e) * 0.5, 0.0, 1.0), 2.5);
    light += peach * (edge * EDGE_GLOW);

    rgb += light * c.a * bump;
    rgb *= 1.0 - DIP * bump;
    return vec4(rgb, c.a);
}
