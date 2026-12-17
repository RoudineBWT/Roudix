// roudix-cursor — comet trail
// Original work for Roudix. Cursor effect: reads umbriel_pointer_path.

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

vec4 cursor(vec2 uv) {
  return trailLayer(uv, umbriel_sample(uv));
}
