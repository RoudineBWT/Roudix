// roudix-cursor — comet trail + Shake Grow
// Trail: original work for Roudix. Shake Grow: SPDX-License-Identifier: MIT,
// Copyright (c) 2026 Barrulus (community-umbriel-shaders, cursor/shake-grow),
// copied with two changes: its cursor() entry point became
// shakeGrowLayer(uv, source) so it can draw over the trail, and the arrow
// the arrow is the Material-Roudix pointer shape in the theme's primary colour
// (fxPrimary) instead of the original fixed cyan arrow. See LICENSE-Barrulus-MIT.txt.
// Colours: Roudix primary / secondary as the fallback; with `palette = true`
// the preset follows the active Umbriel [colors] (Noctalia, or the values
// _animation.nix sets for the fixed-palette setups).
vec3 fxPrimary() {
  return umbriel_palette_count > 0 ? umbriel_palette_at(0.0).rgb : vec3(1.000, 0.549, 0.259);
}
vec3 fxSecondary() {
  return umbriel_palette_count > 0 ? umbriel_palette_at(0.25).rgb : vec3(0.949, 0.690, 0.369);
}

// ── Comet trail ─────────────────────────────────────────────────────────
// Reads the two-second pointer path. A smooth ribbon (quadratic curve through
// the midpoints of the samples) tapers from a bright, thick head to a thin,
// faded tail; the colour slides from the secondary to the primary accent.
const float T_LIFE = 0.9;  // seconds before a sample has faded completely
const float T_HEAD = 5.0;  // half-width at the head, logical px
const float T_TAIL = 0.6;  // half-width at the tail, logical px

// acc: x = glow, y = core, z = "life" (0 tail .. 1 head) of the strongest piece
void trailTriple(vec2 here, vec4 a, vec4 b, vec4 c, inout vec4 acc) {
  vec2 pa = a.xy * umbriel_size;
  vec2 pb = b.xy * umbriel_size;
  vec2 pc = c.xy * umbriel_size;
  float reach = length(pa - pb) + length(pc - pb) + 4.0 * T_HEAD;
  if (distance(here, pb) > reach) {
    return;
  }
  vec2 m0 = 0.5 * (pa + pb);
  vec2 m1 = 0.5 * (pb + pc);
  float age0 = 0.5 * (a.z + b.z);
  float age1 = 0.5 * (b.z + c.z);
  vec2 previous = m0;
  for (int j = 1; j <= 3; ++j) {
    float s = float(j) / 3.0;
    vec2 point = mix(mix(m0, pb, s), mix(pb, m1, s), s);
    vec2 piece = point - previous;
    vec2 rel = here - previous;
    float u = clamp(dot(rel, piece) / max(dot(piece, piece), 0.0001), 0.0, 1.0);
    float along = (float(j) - 1.0 + u) / 3.0;
    float life = clamp(1.0 - mix(age0, age1, along) / T_LIFE, 0.0, 1.0);
    float width = mix(T_TAIL, T_HEAD, life);
    vec2 off = rel - piece * u;
    float d2 = dot(off, off);
    float glow = exp(-d2 / (2.2 * width * width)) * life;
    float core = exp(-d2 / (0.12 * width * width)) * life * life;
    if (glow > acc.x) {
      acc.x = glow;
      acc.z = life;
    }
    acc.y = max(acc.y, core);
    previous = point;
  }
}

vec4 trailLayer(vec2 uv, vec4 bg) {
  vec2 here = uv * umbriel_size;
  // Cheap cull: far from the whole path there is nothing to draw. Matters when
  // the preset radius is large (trail-shake), so the big rectangle stays cheap.
  vec2 lo = vec2(1.0e6);
  vec2 hi = vec2(-1.0e6);
  for (int k = 0; k < 64; ++k) {
    if (k < umbriel_pointer_count) {
      vec2 q = umbriel_pointer_path[k].xy * umbriel_size;
      lo = min(lo, q);
      hi = max(hi, q);
    }
  }
  float margin = 4.0 * T_HEAD;
  if (here.x < lo.x - margin || here.y < lo.y - margin
      || here.x > hi.x + margin || here.y > hi.y + margin) {
    return bg;
  }
  vec4 acc = vec4(0.0);
  vec4 p0 = vec4(0.0);
  vec4 p1 = vec4(0.0);
  vec4 p2 = vec4(0.0);
  for (int k = 0; k < 64; ++k) {
    if (k < umbriel_pointer_count) {
      vec4 next = umbriel_pointer_path[k];
      if (k == 0) {
        p1 = next;
        p2 = next;
      }
      p0 = p1;
      p1 = p2;
      p2 = next;
      if (k >= 2) {
        trailTriple(here, p0, p1, p2, acc);
      }
    }
  }
  if (umbriel_pointer_count >= 2) {
    trailTriple(here, p1, p2, p2, acc);
  }
  if (acc.x <= 0.002 && acc.y <= 0.002) {
    return bg;
  }
  vec3 tint = mix(fxSecondary(), fxPrimary(), acc.z);
  vec3 col = tint * (acc.x * 0.85) + vec3(1.0, 0.96, 0.90) * (acc.y * 0.6);
  float a = clamp(acc.x * 0.85 + acc.y * 0.6, 0.0, 1.0);
  return vec4(col + bg.rgb * (1.0 - a), a + bg.a * (1.0 - a));
}

// ── Shake Grow (Barrulus, MIT) ─────────────────────────────────────────
// Growing arrow UNDER the real pointer; not cursor-image scaling.
const float kMinStep = 3.0;
const float kMinSpeed = 180.0;
const float kMinLeg = 24.0;
const float kMaxTurnGap = 0.32;
const float kTurnDot = -0.4;
const float kHold = 0.35;
const float kFade = 0.80;
const float kStartScale = 1.45;
const float kGrowthPerTurn = 1.50;
const float kMaxScale = 18.0;

vec2 shakeGrowth() {
    vec4 previous = vec4(0.0);
    vec2 direction = vec2(0.0);
    float leg = 0.0;
    float lastTurnAge = 10.0;
    float strength = 0.0;
    float shakes = 0.0;
    // Two substantial, fast reversals close together are a shake. A single
    // fast sweep, small jitter, and smooth circular travel do not qualify.
    for (int i = 0; i < 64; ++i) {
        if (i < umbriel_pointer_count) {
            vec4 point = umbriel_pointer_path[i];
            if (i > 0) {
                vec2 delta = (point.xy - previous.xy) * umbriel_size;
                float distance = length(delta);
                float dt = max(previous.z - point.z, 0.001);
                if (dt > 0.12) {
                    direction = vec2(0.0);
                    leg = 0.0;
                    lastTurnAge = 10.0;
                }
                if (distance >= kMinStep && distance / dt >= kMinSpeed) {
                    vec2 nextDirection = delta / distance;
                    if (dot(direction, nextDirection) < kTurnDot) {
                        if (leg >= kMinLeg) {
                            if (lastTurnAge - point.z < kMaxTurnGap) {
                                float attack = smoothstep(0.0, 0.045, point.z);
                                float decay = 1.0 - smoothstep(kHold, kFade, point.z);
                                strength = max(strength, attack * decay);
                                // Count recent shakes, easing each new size increment.
                                // Taper old events before the two-second path expires.
                                shakes += smoothstep(0.0, 0.09, point.z)
                                    * (1.0 - smoothstep(1.45, 1.80, point.z));
                            }
                            lastTurnAge = point.z;
                        } else {
                            lastTurnAge = 10.0;
                        }
                        leg = 0.0;
                    }
                    leg += distance;
                    direction = nextDirection;
                }
            }
            previous = point;
        }
    }
    return vec2(strength, shakes);
}

// Pointer shape = the Material-Roudix "default" cursor (material-cursors
// default_24.svg, rendered at size 24): a triangle with rounded corners. Inner
// triangle A/B/C in cursor px (hotspot = (1,1) of the image), dilated by the
// corner radius. Distance < 0 inside the fill, ~1.0 = outer edge of its outline.
const vec2 kArrowA = vec2(2.44, 2.44);
const vec2 kArrowB = vec2(2.44, 11.59);
const vec2 kArrowC = vec2(10.52, 7.00);
const float kArrowRadius = 1.43;

float triangleDistance(vec2 p, vec2 a, vec2 b, vec2 c) {
    vec2 e0 = b - a;
    vec2 e1 = c - b;
    vec2 e2 = a - c;
    vec2 v0 = p - a;
    vec2 v1 = p - b;
    vec2 v2 = p - c;
    vec2 q0 = v0 - e0 * clamp(dot(v0, e0) / dot(e0, e0), 0.0, 1.0);
    vec2 q1 = v1 - e1 * clamp(dot(v1, e1) / dot(e1, e1), 0.0, 1.0);
    vec2 q2 = v2 - e2 * clamp(dot(v2, e2) / dot(e2, e2), 0.0, 1.0);
    float s = sign(e0.x * e2.y - e0.y * e2.x);
    vec2 d = min(min(vec2(dot(q0, q0), s * (v0.x * e0.y - v0.y * e0.x)),
                     vec2(dot(q1, q1), s * (v1.x * e1.y - v1.y * e1.x))),
                 vec2(dot(q2, q2), s * (v2.x * e2.y - v2.y * e2.x)));
    return -sqrt(d.x) * sign(d.y);
}

float arrowDistance(vec2 p) {
    // The tip (hotspot) stays on the pointer as the arrow grows down and right.
    return triangleDistance(p + vec2(1.0), kArrowA, kArrowB, kArrowC) - kArrowRadius;
}

vec4 shakeGrowLayer(vec2 uv, vec4 source) {
    vec2 offset = (uv - umbriel_pointer) * umbriel_size;
    // Early rejection keeps the 64-sample scan local even after long travel.
    if (offset.x < -3.0 * kMaxScale || offset.y < -3.0 * kMaxScale
        || offset.x > 23.0 * kMaxScale || offset.y > 33.0 * kMaxScale) {
        return source;
    }
    vec2 growth = shakeGrowth();
    float visibility = growth.x;
    if (visibility <= 0.0) {
        return source;
    }
    float grownScale = min(kMaxScale, kStartScale + kGrowthPerTurn * growth.y);
    float scale = mix(1.0, grownScale, visibility);
    vec2 local = offset / scale;
    float distance = arrowDistance(local);
    float aa = max(0.08, 1.0 / (umbriel_scale * scale));
    float outline = 1.0 - smoothstep(1.0, 1.0 + aa, distance);
    float fill = 1.0 - smoothstep(-aa, aa, distance);
    vec3 colour = fxPrimary();
    float inkAlpha = outline * visibility;
    vec4 shaded = source * (1.0 - inkAlpha) + vec4(vec3(0.025) * inkAlpha, inkAlpha);
    float fillAlpha = fill * visibility;
    return shaded * (1.0 - fillAlpha) + vec4(colour * fillAlpha, fillAlpha);
}

vec4 cursor(vec2 uv) {
  return shakeGrowLayer(uv, trailLayer(uv, umbriel_sample(uv)));
}
