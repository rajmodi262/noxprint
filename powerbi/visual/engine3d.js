// The 3D visual of the report: plain WebGL2, no library. dashboard.py puts MODELS and GUID in front of this text.
// Each scene turns the rows from Power BI into a list of things. The visual moves every thing from where it is to where it should be.
"use strict";
const rgb = (h) => [1, 3, 5].map((i) => (parseInt(h.slice(i, i + 2), 16) / 255) ** 2.2);
const mix = (a, b, t) => a.map((v, i) => v + (b[i] - v) * t);
const ease = (t) => 1 - (1 - Math.min(1, Math.max(0, t))) ** 3;

// ---- small matrices, column by column, z is up ----
const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const unit = (a) => { const l = Math.hypot(...a) || 1; return a.map((v) => v / l); };
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const times = (a, b) => { const o = new Float32Array(16); for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) for (let k = 0; k < 4; k++) o[c * 4 + r] += a[k * 4 + r] * b[c * 4 + k]; return o; };
const view = (eye, at) => { const z = unit(sub(eye, at)), x = unit(cross([0, 0, 1], z)), y = cross(z, x); return new Float32Array([x[0], y[0], z[0], 0, x[1], y[1], z[1], 0, x[2], y[2], z[2], 0, -dot(x, eye), -dot(y, eye), -dot(z, eye), 1]); };
const lens = (f, aspect, side, rise, n = 1, r = 90) => new Float32Array([f / aspect, 0, 0, 0, 0, f, 0, 0, -side, -rise, (r + n) / (n - r), -1, 0, 0, (2 * r * n) / (n - r), 0]);
const flat = (s, n, f) => new Float32Array([1 / s, 0, 0, 0, 0, 1 / s, 0, 0, 0, 0, -2 / (f - n), 0, 0, 0, -(f + n) / (f - n), 1]);

// ---- how a surface looks: 16 materials (the list M in film/inside_parts.py) in a dark studio with three lamps ----
const STUFF = [
  [[0.085, 0.08, 0.09], 0, 0.42], [[0.6, 0.63, 0.67], 1, 0.22], [[0.035, 0.04, 0.05], 0.3, 0.4], [[0.02, 0.02, 0.023], 0, 0.75],
  [[0.03, 0.07, 0.1], 0, 0.06], [[1, 0.8, 0.42], 0, 0.5], [[0.7, 0.035, 0.02], 0, 0.3], [[0.46, 0.19, 0.09], 1, 0.36],
  [[0.9, 0.52, 0.08], 1, 0.24], [[0.3, 0.33, 0.37], 0.7, 0.45], [[0.9, 0.4, 0.2], 1, 0.25], [[0.62, 0.11, 0.035], 0, 0.5],
  [[0.62, 0.5, 0.33], 0, 0.8], [[0.72, 0.75, 0.8], 0, 0.35], [[0.07, 0.27, 0.8], 0, 0.3], [[0.07, 0.065, 0.06], 0, 0.9],
];
const VERTEX = `#version 300 es
layout(location=0) in vec3 p; layout(location=1) in vec3 n; layout(location=2) in float sky; layout(location=3) in float stuff;
uniform mat4 eye, sun; uniform vec3 low, at, big, hub; uniform float size, angle;
out vec3 P, N; out vec4 Q; out float A; flat out int K;
vec3 turned(vec3 v){ float c = cos(angle), s = sin(angle); return vec3(v.x, v.y * c - v.z * s, v.y * s + v.z * c); }
void main(){ P = turned((low + p * size) * big - hub) + hub + at; N = turned(n / big); A = sky; K = int(stuff + .5); Q = sun * vec4(P, 1.); gl_Position = eye * vec4(P, 1.); }`;
const PIXEL = `#version 300 es
precision highp float; precision highp sampler2DShadow;
in vec3 P, N; in vec4 Q; in float A; flat in int K; out vec4 o;
uniform sampler2DShadow dark; uniform vec3 cam, tint, air, colour[16]; uniform vec2 feel[16]; uniform float gloss, glow, seen, rim, soft, fade; uniform int kind, id, own;
float lit(float wide){ vec3 q = Q.xyz / Q.w * .5 + .5; if (q.x < 0. || q.y < 0. || q.x > 1. || q.y > 1.) return 1.;
  float s = 0., a = fract(sin(dot(gl_FragCoord.xy, vec2(12.9898, 78.233))) * 43758.5453) * 6.283;
  for (int i = 0; i < 12; i++) { float r = sqrt((float(i) + .5) / 12.) * wide, t = float(i) * 2.39996 + a; s += texture(dark, vec3(q.xy + r * vec2(cos(t), sin(t)), q.z - .0012)); }
  return s / 12.; }
float lamp(vec3 r, vec3 d, float edge, float k){ return smoothstep(edge - k, edge + k, dot(r, normalize(d))); }
vec3 studio(vec3 r, float k){ // what a surface mirrors: grey room, a large lamp above, a cool one on the right, a warm one on the left, one behind
  float s = .03 + k * .75;
  return mix(vec3(.10, .12, .16), vec3(.26, .31, .39), smoothstep(-.5, .7, r.z)) + lamp(r, vec3(-.3, -.5, .8), .84 - k * .2, s) * vec3(1.9, 1.85, 1.75) * (1. - .55 * k)
    + lamp(r, vec3(.9, -.45, .18), .88 - k * .2, s) * vec3(.75, 1.0, 1.35) * (1. - .55 * k) + lamp(r, vec3(-.85, -.55, .05), .9 - k * .2, s) * vec3(1.2, .95, .7) * (1. - .55 * k) + lamp(r, vec3(.2, .9, .45), .8 - k * .2, s) * vec3(.7, .85, 1.1); }
void main(){
  if (kind == 2) { o = vec4(float(id & 255) / 255., float(id >> 8) / 255., 0., 1.); return; }
  vec3 n = normalize(N), v = normalize(cam - P), l = normalize(vec3(-7., -8., 11.));
  if (kind == 1) { // the floor: a pool of light, fine lines and the shadows
    float far = length(P.xy - air.xy) / air.z, pool = smoothstep(1., .15, far), s = (1. - lit(.012)) * .5 + (1. - lit(.045)) * .25; vec2 g = abs(fract(P.xy + .5) - .5) / fwidth(P.xy);
    float line = (1. - min(min(g.x, g.y), 1.)) * .07 * pool; o = vec4(vec3(.62, .74, .95) * (line + .05 * pool), line + .05 * pool); float a = s * pool; o = vec4(o.rgb * (1. - a), a + o.a * (1. - a)); return; }
  if (dot(n, v) < 0.) n = -n;
  float nv = max(dot(n, v), 0.);
  if (soft > 0.) { float a = seen * pow(nv, soft); o = vec4(tint * (1. + glow) * a, rim > 0. ? 0. : a); return; } // smoke, or with rim > 0 a flame that only adds light
  vec3 c = colour[K]; float metal = feel[K].x, k = feel[K].y;
  if (own == 1 || (own == 2 && K == 0)) { c = tint; if (own == 1) { metal = gloss > .8 ? .6 : 0.; k = 1. - gloss * .85; } }
  float sky = mix(.2, 1., pow(clamp(A * 1.45, 0., 1.), 1.15)), s = lit(.005) * max(dot(n, l), 0.);
  vec3 f0 = mix(vec3(.045), c, metal), f = f0 + (max(vec3(1. - k), f0) - f0) * pow(1. - nv, 5.), h = normalize(l + v); float p = exp2(10. * (1. - k) + 1.5);
  vec3 shine = studio(reflect(-v, n), k) * f * sky + f * pow(max(dot(n, h), 0.), p) * (p + 8.) * .045 * s;
  vec3 e = c * (1. - metal) * (studio(n, 1.) * .95 * sky + vec3(1.6, 1.5, 1.35) * s) + shine + (own == 0 ? vec3(1.) : tint) * glow + (K == 5 && own != 1 ? c * 1.1 : vec3(0.));
  e = mix(e, air * 1.3, fade);
  e = clamp(e * (2.51 * e + .03) / (e * (2.43 * e + .59) + .14), 0., 1.);
  float a = seen >= 1. ? 1. : min(1., seen + rim * pow(1. - nv, 2.5) + dot(shine, vec3(.16))); o = vec4(pow(e, vec3(1. / 2.2)) * a, a); }`;

// ---- simple shapes: balls, pillars with a soft edge, a sheet ----
function round(outline, steps = 56) { // a line of [radius, height] turned around the z axis
  const v = [], t = [], m = outline.length;
  for (let i = 0; i <= steps; i++) for (let j = 0; j < m; j++) {
    const [r, z] = outline[j], a = outline[Math.max(0, j - 1)], b = outline[Math.min(m - 1, j + 1)], w = (i / steps) * 2 * Math.PI, n = unit([b[1] - a[1], a[0] - b[0], 0]);
    v.push(r * Math.cos(w), r * Math.sin(w), z, n[0] * Math.cos(w), n[0] * Math.sin(w), n[1], 1);
  }
  for (let i = 0; i < steps; i++) for (let j = 0; j < m - 1; j++) { const a = i * m + j, b = a + m; t.push(a, b, b + 1, a, b + 1, a + 1); }
  return [v, t];
}
const arc = (r, n, f) => Array.from({ length: n + 1 }, (_, i) => f((i / n) * Math.PI * r));
const SHAPES = {
  ball: round(arc(1, 28, (a) => [Math.sin(a), -Math.cos(a)])),
  pillar: round([[0.001, 0], [1, 0], [1, 0.001], [1, 0.97], ...arc(0.5, 6, (a) => [0.94 + 0.06 * Math.cos(a), 0.97 + 0.03 * Math.sin(a)]), [0.001, 1]]),
  sheet: [[-1, -1, 0, 0, 0, 1, 1, 1, -1, 0, 0, 0, 1, 1, 1, 1, 0, 0, 0, 1, 1, -1, 1, 0, 0, 0, 1, 1], [0, 1, 2, 0, 2, 3]],
};
SHAPES.brick = [[], []]; // a block from -1 to 1
for (const a of [0, 1, 2]) for (const s of [-1, 1]) {
  const k = SHAPES.brick[0].length / 7;
  for (const [u, v] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) { const p = [0, 0, 0], n = [0, 0, 0]; p[a] = n[a] = s; p[(a + 1) % 3] = u; p[(a + 2) % 3] = v; SHAPES.brick[0].push(...p, ...n, 1); }
  SHAPES.brick[1].push(k, k + 1, k + 2, k, k + 2, k + 3);
}

// ---- the eight scenes: rows of the data, the chosen thing and the chosen view -> things, labels and the camera ----
const BY = 2 * Math.PI, TURNS = 0.55; // turns of the crankshaft in a second: slow enough to follow
const CRANK = 1.22, THROW = 0.25, ROD = 0.86, PIN = CRANK + THROW + ROD, THROWS = [0, 240, 120, 120, 240, 0].map((a) => (a * Math.PI) / 180), FIRING = [1, 5, 3, 6, 2, 4]; // same sizes as film/ship_engine.py
const CYL = (n) => -1.85 + 0.74 * (n - 1);
const HOT = "#FF6A2B", GOOD = "#2FD6A6";
const deg = (g) => (g > 0 ? "+" : g < 0 ? "\u2212" : "") + Math.abs(Math.round(g)) + "\u00b0";
const heat = (g) => mix(rgb("#E9E2D2"), rgb(g > 0 ? "#FF4A0A" : "#2C7DFF"), Math.min(1, Math.abs(g) / 22));
const count = (n) => Math.round(n).toLocaleString("en-US");
const loop = (v) => ((v % 1) + 1) % 1;
const bump = (v, a, b) => (v <= a || v >= b ? 0 : Math.sin(((v - a) / (b - a)) * Math.PI) ** 2);
const chance = (i) => loop(Math.sin(i * 127.1 + 3.7) * 43758.5453); // the same "random" number each time
const part = (model, name, o) => ({ key: name, model, part: name, at: [0, 0, 0], big: [1, 1, 1], gloss: 0.5, glow: 0, ...o });
const parts = (model, o = {}) => Object.keys(MODELS[model].parts).filter((k) => o[k] !== null).map((k) => part(model, k, o[k]));
const glassy = (tint, seen = 0.1, rim = 0.55) => ({ glass: true, seen, rim, tint: rgb(tint), dye: 1, gloss: 0.9 });
const ball = (key, tint, o) => ({ key, shape: "ball", at: [0, 0, 0], big: [0.01, 0.01, 0.01], tint: typeof tint == "string" ? rgb(tint) : tint, gloss: 0.6, glow: 0.35, ...o });
const puff = (key, tint, o) => ball(key, tint, { seen: 0.01, smoke: true, soft: 1.6, ...o }); // soft smoke
const fire = (key, tint, o) => puff(key, tint, { fire: 1, soft: 1.3, glow: 0.8, ...o }); // only adds light
const word = (key, label, at, o) => ({ key, shape: "ball", at, big: [0.001, 0.001, 0.001], tint: [1, 1, 1], gloss: 0, glow: 0, label, above: 0, note: true, ...o });
const along = (line, q) => { // a place on a line of points, q from 0 to 1
  const long = line.slice(1).map((p, i) => Math.hypot(...sub(p, line[i]))), all = long.reduce((a, b) => a + b);
  let d = q * all, i = 0;
  while (i < long.length - 1 && d > long[i]) d -= long[i++];
  return mix(line[i], line[i + 1], Math.min(1, d / long[i]));
};
const SCENES = {
  Ship(rows, { mode, chosen }) { // one row per cylinder that the filters leave
    const things = [], gaps = {}, inside = mode == 0, apart = mode == 2, spin = (t) => -t * TURNS * BY, on = /\d$/.test(chosen) ? +chosen.slice(-1) : 0;
    const out = (x, y, z) => (apart ? { at: [x, y, z] } : {}), tip = "<b>Main engine of a ship</b>The drawing is an illustration, the data is real";
    rows.forEach((r, row) => { if (r.Gap != null) gaps[r.no] = { row, g: r.Gap }; });
    const each = /^(head|piston|rod|valve|rocker|pushrod|springs|cam$|nozzle|liner)/;
    things.push(...parts("ship", {
      body: { tip }, case: { tip, ...(mode == 1 ? {} : glassy("#4FB3A6", 0.07)) }, exhaust: { ...out(0, 1.5, 1.2), ...(inside ? glassy("#FF9A5A", 0.1, 0.5) : {}) }, fuel: out(0, -1.5, 0.2),
      filter: out(-1.5, -1.5, 1.1), turbine: out(-1.2, 0, 1.3), cooler: out(-1.5, -0.2, 0), pump: out(-0.8, -1.5, -0.4), flywheel: { move: (t) => ({ angle: spin(t) }) }, crank: { move: (t) => ({ angle: spin(t) }) },
    }).filter((t) => !each.test(t.key)));
    for (let n = 1; n < 7; n++) {
      const c = gaps[n], tint = c ? heat(c.g) : rgb("#56657F"), x = CYL(n), start = FIRING.indexOf(n) * 120, wait = 0.06 * n;
      const turn = (t) => loop((t * TURNS * 360 - start) / 720) * 720; // 0: this cylinder fires
      const pin = (t) => { const a = THROWS[n - 1] - spin(t), y = THROW * Math.sin(a); return { at: [0, 0, CRANK + THROW * Math.cos(a) + Math.sqrt(ROD * ROD - y * y) - PIN], lean: Math.asin(y / ROD) }; };
      const say = c && { row: c.row, pair: n, tip: `<b>Cylinder ${n}</b>${deg(c.g)} against the other five<br>Click to look inside and filter the page` };
      const one = (name, o) => things.push(part("ship", name, { key: name + n, at: [x, 0, 0], wait, quietly: /valve|springs|rocker|nozzle/.test(name), quiet: inside && on && on != n, ...o }));
      things.push(part("ship", "head" + n, { tint, dye: mode == 1 ? 2 : 1, gloss: 0.75, wait, at: [0, 0, apart ? 2.5 : 0], ...say, ...(inside ? { glass: true, seen: 0.3, rim: 0.6 } : {}), label: c && (!on || on == n) && deg(c.g), large: true, above: n % 2 ? 0.95 : 1.4 }));
      if (mode == 1) continue;
      const up = apart ? 1.35 : 0, intake = (t) => bump(turn(t), 350, 580), exhaust = (t) => bump(turn(t), 140, 375);
      one("piston", { at: [x, 0, 0], tint: mix(tint, [1, 1, 1], 0.15), dye: 1, gloss: 0.82, ...say, move: (t) => ({ at: pin(t).at }) });
      one("rod", { at: [x, 0, 0], move: (t) => { const m = pin(t); return { at: m.at, angle: m.lean }; } });
      one("liner", { at: [x, 0, apart ? 0.35 : 0], ...(apart ? {} : glassy("#C8D6EA", 0.05, 0.35)) });
      one("cam", { at: [x, apart ? -0.9 : 0, 0], move: (t) => ({ angle: Math.PI / 2 + ((turn(t) - 460) / 360) * Math.PI }) });
      one("nozzle", { at: [x, 0, up * 1.2] }); one("springs", { at: [x, 0, up] });
      for (const [side, lift] of [["in", intake], ["out", exhaust]]) {
        one("valve_" + side, { at: [x, 0, up], move: (t) => ({ at: [0, 0, -0.1 * lift(t)] }) });
        one("rocker_" + side, { at: [x, 0, up * 1.12], move: (t) => ({ angle: -0.22 * lift(t) }) });
        one("pushrod_" + side, { at: [x, apart ? -0.9 : 0, 0], move: (t) => ({ at: [0, 0, 0.08 * lift(t)] }) });
      }
      things.push(fire("flame" + n, mix(tint, rgb("#FFB03A"), 0.45), { glow: 2.4, at: [x, 0, 2.56], move: (t) => { const p = turn(t), h = 0.07 + 0.17 * Math.min(1, p / 130); return { at: [0, 0, -h], big: [0.27, 0.27, h + 0.04], seen: p < 190 ? Math.min(1, p / 12) * Math.exp(-p / 85) : 0 }; } }));
      const way = [[x + 0.15, 0.3, 2.95], [x + 0.15, 0.68, 3.03], [x + 0.05, 0.86, 3.34], [-2.2, 0.86, 3.5], [-2.98, 0.34, 3.56]];
      if (inside) for (let i = 0; i < 3; i++) things.push(fire(`gas${n}_${i}`, mix(tint, rgb("#FF8A3A"), 0.5), { glow: 0.1, soft: 2, move: (t) => { const q = loop((t * TURNS * 360 - start - 170) / 720 - i * 0.05); return { at: along(way, q ** 0.8), big: 0.13, seen: 0.75 * bump(q, -0.12, 1.02) }; } }));
    }
    for (let i = 0; i < 9; i++) things.push(puff("smoke" + i, "#9AA8C0", { move: (t) => { const q = loop(t / 4.4 + i / 9); return { at: [(apart ? -1.2 : 0) - 3.04 - 0.8 * q * q + 0.1 * Math.sin(i * 2.4 + q * 5), (apart ? 1.5 : 0) + 1.02, (apart ? 1.2 : 0) + 5.2 + 1.5 * q], big: 0.14 + 0.3 * q, seen: 0.3 * Math.min(1, q * 8) * (1 - q) }; } }));
    const look = on && inside ? { at: [CYL(on) + 0.1, 0, 2.35], far: 7.2, turn: -0.42, up: 0.16 } : mode == 1 ? { at: [-0.1, 0, 2.2], far: 14.6, turn: -0.5, up: 0.2, spin: 0.16 } : apart ? { at: [-0.7, 0, 3.45], far: 18.5, turn: -0.5, up: 0.17 } : { at: [-0.35, 0, 2.5], far: 11.6, turn: -0.36, up: 0.17 };
    if (on && inside) things.push(word("n1", "Valves and springs", [CYL(on) - 0.62, -0.3, 3.35]), word("n2", "Piston", [CYL(on) + 0.5, -0.3, 2.3]), word("n3", "Camshaft", [CYL(on) - 0.5, -0.7, 1.5]), word("n4", "Crankshaft", [CYL(on) + 0.62, -0.3, 0.95]));
    if (apart) things.push(word("n1", "Turbocharger", [-4.3, 0, 5.75]), word("n2", "Air filter", [-4.6, -2.3, 3.75]), word("n3", "Valves", [2.9, 0, 4.4]), word("n4", "Pistons and liners", [3.1, 0, 2.9]), word("n5", "Air cooler", [-4.8, -0.6, 1.45]));
    return { things, ...look, views: ["See inside", "Whole engine", "Pulled apart"], hint: "Drag to turn, wheel to zoom. Click a cylinder to look inside." };
  },

  Injector(rows, { mode, pick }) { // holes that are blocked do not spray
    const shut = /^One/.test(pick) ? [0] : /^Two/.test(pick) ? [0, 7] : [], apart = mode == 2, r = rows[0] || {}, things = [];
    const step = (t) => loop(t / 2.6), open = (t) => Math.min(1, 1.6 * bump(step(t), 0.28, 0.66)), burn = (t) => bump(step(t), 0.36, 0.95), down = (t) => -0.95 * (0.5 - 0.5 * Math.cos(BY * (step(t) - 0.4)));
    const o = (x, z, name, above) => (apart ? { at: [x, 0, z], label: name, above, note: true } : {});
    things.push(...parts("injector", {
      piston: mode == 0 ? { move: (t) => ({ at: [0, 0, down(t)] }) } : null, nozzle: o(-3.3, 0.6, "Nozzle", 1.5), nut: o(-3.3, 1.3, "", 0), body: o(-0.1, 0, "Body", 1.75), plug: o(-0.1, 0.75, "", 0), inlet: o(0.5, 0, "Fuel in", -0.95), fuel: apart ? null : { move: (t) => ({ glow: 0.1 + 0.7 * open(t) }) },
      needle: { ...o(-1.75, 0.6, "Needle", 2.5), move: (t) => ({ at: [0, 0, 0.17 * open(t)] }) }, spring: o(2.0, -2.1, "Spring", 0.95), core: o(3.3, -1.1, "Magnet coil", 0.85), coil: { ...o(3.3, -1.1, "", 0), tint: rgb("#FF8A3A"), dye: 0, move: (t) => ({ glow: 0.75 * open(t) }) },
      ...Object.fromEntries([...Array(8)].map((_, i) => ["spray" + (i + 1), apart || shut.includes(i) ? null : { tint: rgb("#FFC04D"), seen: 0.5, smoke: true, fire: 1, soft: 0.9, glow: 0.5, move: (t) => { const s = open(t); return { big: 0.12 + 0.9 * s, seen: 0.85 * s }; } }])),
    }));
    const hole = (i, d) => { const a = (BY * (i + 0.5)) / 8; return [Math.sin(a) * d, -Math.cos(a) * d, 0.12 - 0.42 * d]; };
    if (!apart) for (const i of shut) things.push(ball("shut" + i, "#FF2E1F", { at: hole(i, 0.2), glow: 1.2, label: i == shut[0] && (shut.length > 1 ? "Two holes blocked" : "One hole blocked"), above: mode ? 0.3 : 0.55, bad: true, move: (t) => ({ big: 0.055 + 0.012 * Math.sin(t * 6) }) }));
    if (mode == 0) for (let i = 0; i < 8; i++) if (!shut.includes(i)) things.push(fire("burn" + i, "#FF7A1E", { glow: 0.5, soft: 2.6, move: (t) => { const s = burn(t); return { at: [hole(i, 1.25)[0], hole(i, 1.25)[1], -0.55 + down(t) * 0.35], big: 0.35 + 0.65 * s, seen: 0.3 * s }; } }));
    const way = [[1.6, 0, 3.95], [0.95, -0.02, 3.95], [0.41, -0.2, 3.92], [0.3, -0.2, 3.5], [0.3, -0.2, 2.2], [0.2, -0.12, 1.1], [0.02, -0.16, 0.4]];
    if (!apart) for (let i = 0; i < 16; i++) things.push(ball("drop" + i, "#FFC650", { glow: 0.9, quietly: true, move: (t) => ({ at: along(way, loop((Math.floor(t / 2.6) + Math.min(1, Math.max(0, (step(t) - 0.2) / 0.5))) * 0.375 + i / 16)), big: 0.055 }) }));
    if (mode == 1) things.push(word("n1", "Magnet coil", [-1.5, 0, 5.0]), word("n2", "Spring", [-1.35, 0, 3.3]), word("n3", "Needle", [-1.1, 0, 1.6]), word("n4", "Fuel", [1.75, 0, 4.35]));
    if (mode == 0 && r.Pressure != null) things.push(word("news", `Peak pressure ${r.Pressure > 0 ? "+" : r.Pressure < 0 ? "\u2212" : ""}${Math.abs(r.Pressure).toFixed(1)}%`, [0, -2.3, -0.55], { note: false, large: true, bad: r.Pressure < -3 }));
    const look = [{ at: [0, 0, -0.25], far: 12.6, turn: -0.2, up: 0.2 }, { at: [0, 0, 2.7], far: 13.2, turn: -0.15, up: 0.1 }, { at: [0, 0, 3.0], far: 18.5, turn: -0.2, up: 0.1 }][mode];
    return { things, ...look, floor: -4.2, views: ["Spray", "Needle and coil", "Pulled apart"], hint: "Illustration: the number of holes in the real nozzle is not known." };
  },

  Exhaust(rows, { mode, pick }) { // 100 parts of NOx come from the engine; a good catalyst lets 5 of them past
    const lost = +(/loses (\d+)/.exec(pick)?.[1] || 0), drift = +(/drifts (\d+)/.exec(pick)?.[1] || 0), stuck = /stuck/.test(pick), past = 5 + lost, z = 1.7, things = [];
    const worn = lost && { tint: mix(rgb("#C9AE84"), rgb("#5B1E12"), Math.min(1, 0.35 + lost / 14)), dye: 1, gloss: 0.1 }, sick = drift || stuck;
    things.push(...parts("exhaust", {
      catalyst1: worn || {}, catalyst2: { ...worn, label: lost ? `Catalyst lost ${lost} points` : mode == 2 ? "Catalyst" : "", above: 1.35, bad: !!lost, note: !lost }, filter: { label: mode == 0 ? "Soot filter" : "", above: 1.35, note: true }, spray: null,
      sensor_out: { ...(sick ? { tint: rgb("#FF3B1E"), dye: 1, gloss: 0.6 } : {}), label: stuck ? "Sensor is stuck" : drift ? `Sensor drifts ${drift} ppm an hour` : mode == 3 || mode == 0 ? "NOx sensor" : "", above: 0.95, bad: !!sick, note: !sick, move: (t) => ({ glow: sick ? 0.25 + 0.25 * Math.sin(t * 5) : 0 }) },
      doser: { label: mode == 1 ? "Urea doser" : "", above: 0.95, note: true }, mixer: { label: mode == 1 ? "Mixer" : "", above: -0.75, note: true }, sensor_in: { label: mode == 1 ? "NOx sensor" : "", above: 0.85, note: true },
    }));
    const line = [[-7.1, 0, z + 1.45], [-6.6, 0, z + 1.2], [-6.2, 0, z + 0.4], [-5.5, 0, z], [5.0, 0, z], [5.6, 0, z + 0.1], [6.1, 0, z + 0.5], [6.28, 0, z + 1.2], [6.3, 0, z + 3.2]];
    const room = (x) => { const can = (a, b) => 0.2 + 0.68 * Math.max(0, Math.min(1, (x - a) / 0.4, (b - x) / 0.4)); return Math.max(can(-4.9, -1.8), can(1.2, 4.5)); }; // how wide the gas flows
    for (let i = 0; i < 100; i++) { // the cut side of the cans is open between the front and the top, so the balls fly there
      const a = chance(i) * 1.45 + 0.05, r = 0.25 + 0.75 * Math.sqrt(chance(i + 200)), stays = (i * 37) % 100 < past, swap = 1.6 + 2.3 * chance(i + 400), red = rgb("#FF4A1C"), clean = rgb(GOOD);
      things.push(ball("nox" + i, red, { quietly: true, glow: 0.6, tip: `<b>${past} of 100</b>parts of NOx get past the catalyst (illustration)`, move: (t) => {
        const q = loop(t / 13 + i / 100 + 0.004 * chance(i + 90)), p = along(line, q), wide = r * room(p[0]), on = !stays && p[0] > swap, v = Math.min(1, q * 20, (1 - q) * 12);
        return { at: [p[0], p[1] - wide * Math.cos(a), p[2] + wide * Math.sin(a)], big: (on ? 0.055 : 0.09) * v, tint: on ? clean : red };
      } }));
    }
    for (let i = 0; i < 26; i++) things.push(ball("urea" + i, "#BFE0FF", { quietly: true, glow: 0.5, move: (t) => { const q = loop(t / 1.1 + i / 26), w = i * 2.4; return { at: [-0.72 + 0.75 * q + 0.16 * q * Math.cos(w), -0.22 * q * Math.abs(Math.sin(w)) - 0.03, z + 0.4 - 0.62 * q + 0.1 * q * Math.sin(w)], big: 0.032 * (1 - 0.5 * q) }; } }));
    if (sick) things.push(fire("alarm", "#FF4A1C", { at: [5.15, 0, z + 0.75], glow: 0.6, move: (t) => ({ big: 0.3 + 0.75 * loop(t / 1.2), seen: 0.5 * (1 - loop(t / 1.2)) }) }));
    const look = [{ at: [0.1, 0, 2.1], far: 19.5, turn: -0.42, up: 0.34 }, { at: [-0.5, 0, 2.0], far: 8.2, turn: -0.35, up: 0.3 }, { at: [2.8, 0, 1.8], far: 9.2, turn: -0.5, up: 0.34 }, { at: [5.0, 0, 2.3], far: 8.4, turn: -0.25, up: 0.2 }][mode];
    return { things, ...look, views: ["Whole line", "Urea spray", "Catalyst", "NOx sensor"], hint: "Illustration. Red: NOx. Green: turned into nitrogen and water." };
  },

  Faults(rows, { mode, chosen }) { // the four parts that were really damaged on the test engine, each cut open
    const WHERE = { "Turbine worn": ["turbine", [-2.2, 0, 3.85]], "Air cooler dirty": ["cooler", [2.1, 0, 3.85]], "Water pump fault": ["pump", [-2.2, 0, 0.75]], "Air filter blocked": ["filter", [2.1, 0, 0.75]] }, bad = mode == 0, things = [];
    const one = rows.length == 1 ? WHERE[rows[0].fault][0] : (chosen || "").split(" ")[0];
    let look = { at: [0, 0, 2.5], far: 15.2, turn: -0.42, up: 0.14 };
    rows.forEach((r, row) => {
      const [name, at] = WHERE[r.fault], on = !one || one == name, say = { row, pair: name, quiet: !on, tip: `<b>${r.fault}</b>alarm in ${r.Found} of ${r.Runs} runs<br>Click to look closer and filter the page` };
      const add = (p, o) => things.push(part("faults", p, { key: `${name} ${p}`, at, wait: 0.12 * row, from: { at: [at[0] * 2.4, 0, at[2]] }, ...say, ...o }));
      if (one == name) look = { at: [at[0], 0, at[2]], far: 8.6, turn: -0.5, up: 0.2 };
      const title = { label: `${{ turbine: "Turbine", cooler: "Air cooler", pump: "Water pump", filter: "Air filter" }[name]}: ${r.Found} of ${r.Runs} found`, above: { turbine: 1.2, cooler: 1.0, pump: 1.2, filter: 1.15 }[name], large: true, bad: r.Found < r.Runs };
      if (name == "turbine") {
        const turn = (t) => ({ angle: t * (bad ? 5 : 9), at: bad ? [0, 0.022 * Math.sin(t * 31), 0.022 * Math.cos(t * 31)] : [0, 0, 0] });
        add("turbo_case", title); add("turbo_wheel", { move: turn }); add(bad ? "turbine_worn" : "turbine_good", { move: turn, glow: bad ? 0.1 : 0 });
        for (let i = 0; i < 22; i++) things.push(fire("gas" + i, "#FF7A2A", { glow: 0.3, at, move: (t) => { const q = loop(t / 1.9 + i / 22), a = i * 2.4 + q * 7, r1 = 1.0 - 0.75 * Math.min(1, q * 1.5); return { at: [-0.62 - 1.5 * Math.max(0, q - 0.45), -r1 * Math.abs(Math.cos(a)), r1 * Math.sin(a)], big: 0.1, seen: on ? 0.55 * bump(q, -0.05, 1.05) : 0 }; } }));
      } else if (name == "cooler") {
        add("cooler_case", title); add("cooler_tubes"); add("cooler_fins", glassy("#AFC4E0", 0.12, 0.2)); if (bad) add("cooler_dirt");
        for (let i = 0; i < (bad ? 14 : 40); i++) things.push(fire("air" + i, "#FF7A2A", { glow: 0.2, at, move: (t) => { const q = loop(t / (bad ? 4.5 : 2.4) + chance(i)); return { at: [-1.7 + 3.4 * q, -0.75 + 0.5 * chance(i + 9), -0.55 + 1.1 * chance(i + 50)], big: 0.085, tint: mix(rgb("#FF6A22"), rgb(bad ? "#FFA050" : "#3D9BFF"), q), seen: on ? 0.75 * bump(q, -0.1, 1.1) : 0 }; } }));
      } else if (name == "pump") {
        add("pump_case", title); add("pump_wheel", { move: (t) => ({ angle: t * 5 }) });
        for (let i = 0; i < 34; i++) things.push(ball("water" + i, "#3D9BFF", { quietly: true, glow: 0.25, at, move: (t) => { const q = loop(t / 2.2 + i / 34), a = chance(i) * BY + t * 2.5 + q * 2, r1 = 0.25 + 0.75 * Math.max(0, q * 1.6 - 0.6); return { at: [Math.min(-0.2, -1.5 + 2.2 * q), r1 * Math.cos(a), r1 * Math.sin(a)], big: on ? 0.05 * bump(q, -0.1, 1.1) : 0 }; } }));
        if (bad) for (let i = 0; i < 40; i++) things.push(puff("bubble" + i, "#EAF6FF", { soft: 0.5, glow: 0.3, at, move: (t) => { const q = loop(t / 0.8 + chance(i)), a = chance(i + 70) * BY + t * 5, r1 = 0.2 + 0.4 * chance(i + 30); return { at: [-0.3 - 0.15 * chance(i + 12), r1 * Math.cos(a), r1 * Math.sin(a)], big: 0.02 + 0.09 * q, seen: on ? 0.8 * (1 - q) : 0 }; } }));
      } else {
        add("filter_case", title); add("filter_folds", bad ? { tint: rgb("#6E5A40"), dye: 1, gloss: 0 } : {}); if (bad) add("filter_dirt");
        for (let i = 0; i < 46; i++) { const stop = bad && i % 4; things.push(ball("dust" + i, stop ? "#B07A45" : "#8FD0FF", { quietly: true, glow: 0.3, at, move: (t) => { const q = loop(t / 2.8 + chance(i)), a = 1.5 + 4.3 * chance(i + 20), x = -0.8 + 1.6 * chance(i + 40), k = stop ? Math.min(q * 2.2, 0.36) : q, r1 = 1.45 - 1.4 * Math.min(1, k * 1.5), away = Math.max(0, k - 0.6) * 4.5; return { at: [x * (1 - Math.min(1, away)) - away, -r1 * Math.cos(a), r1 * Math.sin(a)], big: on ? 0.04 * Math.min(1, q * 9, (1 - q) * 6) : 0 }; } })); }
      }
    });
    return { things, ...look, floor: -0.75, views: ["Damaged", "As new"], hint: "Illustration. Click a part to look closer." };
  },

  Workshop(rows, { mode }) { // 100 lorries in the order of the score, each one stands for 1% of the fleet
    const things = [], home = (i) => [(4.5 - Math.floor(i / 10)) * 2.5, ((i % 10) - 4.5) * 1.5, 0]; // Picked: how many of its trucks belong to the first ones of the chosen fleet
    let last = -1;
    for (const r of rows) if (r.Picked > 0) last = Math.max(last, r.hundredth - 1);
    const gate = home(Math.max(0, last))[0] - 1.25 + (last < 0 ? 2.5 : 0);
    for (const r of rows) {
      const i = r.hundredth - 1, out = r.Picked > 0, col = i % 10, line = Math.floor(i / 10), at = home(i), n = r.Repairs || 0;
      things.push(part("lorry", "lorry", { key: "lorry" + i, big: [0.58, 0.58, 0.58], at: [at[0] + (out ? 3.6 : 0), at[1], 0], from: { at: [at[0] - 26, at[1], 0] }, wait: 0.04 * line + 0.02 * col, slow: 1.6, tint: n ? mix(rgb("#FFB48A"), rgb("#FF3A06"), Math.min(1, n / 4)) : rgb(out ? "#DCE5F2" : "#4C5E7E"), dye: 2, glow: out ? 0.05 : 0, tip: `<b>Place ${i + 1} of 100 in the queue</b>${n} of these trucks needed the repair<br>${out ? "Checked" : "Not checked"}` }));
    }
    things.push(part("gate", "gate", { at: [gate + 2.1, 0, 0], big: [1, 1, 0.8], slow: 1.4, label: "Workshop gate", above: 1.9, note: true }));
    const look = [{ at: [3.0, -0.3, 0.2], far: 43, turn: 0.62, up: 0.62 }, { at: [12.5, -2, 0.8], far: 19, turn: 0.95, up: 0.3 }, { at: [2.6, 0, 0], far: 44, turn: 0.02, up: 1.25 }][mode];
    return { things, ...look, wide: 17, pool: 24, views: ["The queue", "First trucks", "From above"], hint: "Each truck: 1% of the fleet. More orange: more repairs." };
  },

  mtu(rows, { mode, extra }) { // the engine builds itself with as many cylinders as the model name says
    const shape = (r) => { const m = /^(\d+)\s*([VR])/.exec(r.model); return { n: +m[1], vee: m[2] == "V" }; }, name = (s) => (s.vee ? "V" + s.n : s.n + " in line"), all = ["6 in line", "V8", "V12", "V16", "V20"];
    const here = new Set(rows.map((r) => name(shape(r)))), kind = here.size == 1 ? [...here][0] : here.has(extra) ? extra : here.has("V20") ? "V20" : [...here][0], mine = rows.filter((r) => name(shape(r)) == kind), { n, vee } = shape(mine[0]);
    const slots = vee ? n / 2 : n, inside = mode == 0, things = [], x0 = -(slots - 1) / 2, mid = 1.5, spin = (t) => -t * TURNS * BY, shell = inside ? glassy("#5FA8D8", 0.08, 0.5) : { tint: rgb("#2D5C8C"), dye: 2 };
    for (let i = 0; i < slots; i++) {
      const x = x0 + i, crank = ((i * 2) % slots) * (BY / slots), put = (p, o) => things.push(part("vee", p, { key: p + i, at: [x, 0, 0], from: { at: [x + (x < 0 ? -9 : 9), 0, 0] }, wait: 0.05 * Math.abs(x), ...o }));
      put(vee ? "case_v" : "case_i", shell); put(vee ? "valley" : "side"); if (vee) put("rails"); put("crank", { move: (t) => ({ angle: spin(t) + crank }) });
      for (const b of vee ? ["l", "r"] : ["i"]) {
        const lean = { l: 1, r: -1, i: 0 }[b] * (Math.PI / 4), off = { l: 0.09, r: -0.09, i: 0 }[b], mate = b == "l" ? 1 : 0;
        put("liner_" + b, shell); put("head_" + b, inside ? glassy("#8FD0FF", 0.12, 0.6) : shell);
        if (!inside) continue;
        const pin = (t) => { const w = spin(t) + crank, a = w - lean, d = THROW * Math.cos(a) + Math.sqrt(ROD * ROD - (THROW * Math.sin(a)) ** 2); return { at: [off, -Math.sin(lean) * d, mid + Math.cos(lean) * d - PIN], w }; };
        const bang = (t) => loop((spin(t) + crank - lean) / -(2 * BY) + (mate + i) * 0.5); // 0: fires
        things.push(part("ship", "piston", { key: `piston${b}${i}`, at: [x, 0, 0], tint: rgb("#E6ECF5"), dye: 1, gloss: 0.85, wait: 0.5, move: (t) => ({ at: pin(t).at, angle: lean }) }), part("ship", "rod", { key: `rod${b}${i}`, at: [x, 0, 0], wait: 0.5, move: (t) => { const p = pin(t); return { at: p.at, angle: -Math.asin((THROW * Math.sin(p.w)) / ROD) }; } }));
        things.push(fire(`bang${b}${i}`, "#FF9A2E", { at: [x + off, 0, 0], glow: 1.6, move: (t) => { const q = bang(t) * 720, d = 1.36; return { at: [0, -Math.sin(lean) * d, mid + Math.cos(lean) * d], big: 0.28, seen: q < 180 ? Math.min(1, q / 12) * Math.exp(-q / 80) : 0 }; } }));
      }
    }
    const a = -slots / 2, b = slots / 2;
    things.push(part("vee", "front", { at: [a, 0, 0], from: { at: [a - 9, 0, 0] } }), part("vee", "rear", { at: [b, 0, 0], from: { at: [b + 9, 0, 0] } }), part("vee", "flywheel", { at: [b, 0, 0], from: { at: [b + 9, 0, 0] }, move: (t) => ({ angle: spin(t) }) }));
    for (const y of vee ? [-0.48, 0.48] : [0.5]) things.push(part("vee", "turbo", { key: "turbo" + y, at: [b - 0.1, y, vee ? 0.1 : -0.2], from: { at: [b, y, 5] }, wait: 0.5 }));
    const low = Math.min(...mine.map((r) => r.g_per_kg)), high = Math.max(...mine.map((r) => r.g_per_kg)), level = low.toFixed(2) == high.toFixed(2) ? low.toFixed(2) : `${low.toFixed(2)} to ${high.toFixed(2)}`, one = new Set(mine.map((r) => r.model)).size == 1;
    things.push(word("name", `${one ? mine[0].model : kind}: ${level} g NOx per kg CO2`, [0, 0, 4.15], { note: false, large: true }));
    for (let i = 0; i < Math.round(high * 4); i++) things.push(puff("out" + i, HOT, { soft: 1, glow: 0.2, move: (t) => { const q = loop(t / 3.4 + chance(i)); return { at: [b + 0.9 + 2.6 * q, (chance(i + 5) - 0.5) * (0.5 + 1.5 * q), 3.6 + 1.5 * q * chance(i + 9)], big: 0.05 + 0.09 * q, seen: 0.85 * bump(q, -0.05, 1) }; } }));
    const extras = { names: all.filter((k) => here.has(k)), on: kind, rows: (k) => rows.map((r, i) => (name(shape(r)) == k ? i : -1)).filter((i) => i >= 0) };
    return { things, at: [0.1, 0, 2.15], far: 9.5 + slots * 1.15, turn: -0.62, up: 0.24, wide: 9, views: ["See inside", "Whole engine"], spin: mode == 1 ? 0.16 : 0, extras, hint: "Illustration. Only the number and layout of the cylinders follow the model name." };
  },

  SQL(rows, { mode }) { // the rows of one data set run through the cleaning
    const r = rows.length == 1 ? rows[0] : rows.find((x) => /main engine/.test(x.data)) || rows[0], lost = r.rows_less / r.rows_in, drop = /^Dropped/.test(r.what), things = [], n = 66;
    things.push(...parts("plant", { drum: { move: (t) => ({ angle: t * 1.1 }) }, stamp: { move: (t) => ({ at: [0, 0, -0.62 * bump(loop(t * 1.4), 0.1, 0.6)] }) } }));
    const path = (q, falls) => { // q 0: in the funnel, 1: on the screen
      if (q < 0.1) return [-5.4, 0, 4.3 - 2.95 * (q / 0.1) ** 2];
      if (q < 0.34) return [-5.4 + 2.9 * ((q - 0.1) / 0.24), 0, 1.32];
      const u = (q - 0.34) / 0.2, w = (q - 0.54) / 0.46, end = (w - 0.86) / 0.14;
      if (u < 1) return [-2.5 + 2.8 * u, 0.22 * Math.sin(u * 14), falls && u > 0.35 ? Math.max(0.32, 1.2 - 5 * (u - 0.35) ** 1.6) : 1.2 + 0.28 * Math.abs(Math.sin(u * 9))];
      return w < 0.86 ? [0.3 + 4.9 * (w / 0.86), 0, 1.32] : [5.2 + 1.15 * end, 0, 1.32 + 1.3 * Math.sin(end * 1.57)];
    };
    for (let i = 0; i < n; i++) {
      const bad = chance(i + 3) < lost || (lost > 0 && i == 5), side = (chance(i + 60) - 0.5) * 0.5, tint = rgb(bad ? (drop ? "#FF4426" : "#FFB23E") : ["#F2F5FA", "#9CC8FF", "#CFE4FF"][i % 3]), good = rgb(GOOD);
      things.push({ key: "row" + i, shape: "brick", at: [0, 0, 0], big: [0.17, 0.11, 0.035], tint, dye: 1, gloss: 0.6, glow: 0.12, quietly: i % 2, move: (t) => {
        const q = loop(t / 17 + i / n), p = path(q, bad && drop), joined = q > 0.755, gone = bad && drop && q > 0.54;
        return { at: [p[0], p[1] + side * (joined ? 0.4 : 1), p[2]], big: gone || q < 0.01 || q > 0.99 ? 0 : joined ? [0.2, 0.3, 0.05] : [0.17, 0.11, 0.035], tint: joined ? good : tint };
      } });
    }
    for (let i = 0; i < 7; i++) things.push({ key: "bar" + i, shape: "brick", at: [6.38, -1.35 + i * 0.45, 1.75], big: [0.03, 0.15, 0.5], tint: rgb(i == 2 ? HOT : "#58B4FF"), dye: 1, gloss: 0.2, glow: 0.7, quietly: true, move: (t) => { const h = 0.22 + 0.45 * (0.5 + 0.5 * Math.sin(i * 1.9 + (Math.floor(t / 3) + ease(loop(t / 3))) * 1.3)); return { big: [0.03, 0.15, h], at: [0, 0, h] }; } });
    const say = (key, label, at, o) => things.push(word(key, label, at, { note: false, large: true, ...o }));
    say("in", `${count(r.rows_in)} raw rows`, [-5.4, -0.2, 4.35]);
    say("less", r.rows_less ? `${count(r.rows_less)} ${drop ? "dropped" : /^Joined/.test(r.what) ? "joined to others" : /^Flagged/.test(r.what) ? "flagged, not dropped" : "without a NOx level"}` : "Nothing dropped", [-1.1, -1.1, 0.15], { bad: r.rows_less > 0 });
    say("out", `${count(r.rows_out)} rows`, [1.1, -0.6, 2.0]); say("view", "33 views", [2.6, 0, 3.95]); say("bi", "Power BI", [6.5, 0, 3.95]);
    const look = [{ at: [0.4, 0, 1.9], far: 21, turn: -0.42, up: 0.2 }, { at: [-5.0, 0, 2.5], far: 9.5, turn: -0.35, up: 0.22 }, { at: [-1.1, 0, 1.6], far: 8.5, turn: -0.3, up: 0.3 }, { at: [2.7, 0, 2.2], far: 8.5, turn: -0.45, up: 0.25 }, { at: [6.0, 0, 2.2], far: 9.5, turn: -0.95, up: 0.16 }][mode];
    return { things, ...look, shift: [0, 0.26], views: ["Whole line", "Raw files", "Cleaning", "Views", "Power BI"], hint: "" };
  },

  Proof(rows, { mode }) { // one piston for each rule: it runs if the rule was passed, it stands still if not
    const lines = ["Ship", "Test engines", "Trucks"], things = [], seat = {};
    rows.map((r, row) => ({ ...r, row })).sort((a, b) => b.passed - a.passed).forEach((r) => {
      const y = lines.indexOf(r.about), i = (seat[y] = (seat[y] ?? -1) + 1), at = [-4.6 + i * 0.8, 0, 2.9 - y * 2.75], ok = r.passed == 1, mute = mode == 1 && ok, beat = i * 0.9 + y * 2;
      const say = { row: r.row, pair: r.rule, quiet: mute, tip: `<b>${ok ? "Passed" : "Failed"}: ${r.what || "rule " + r.rule}</b>${r.result || "Written before the test"}` };
      things.push(part("ship", "piston", { key: "piston" + r.rule, at: [at[0], at[1], at[2] - 1.35], wait: 0.03 * i, from: { at: [at[0], at[1], 5] }, tint: rgb(ok ? GOOD : "#FF4A26"), dye: 1, gloss: 0.8, glow: ok ? 0.04 : 0.25, ...say, move: (t) => ({ at: [0, 0, ok && !mute ? 0.36 + 0.3 * Math.sin(t * 3.4 + beat) : 0.02] }) }));
      things.push(part("ship", "liner", { key: "liner" + r.rule, at: [at[0], at[1], at[2] - 1.35], wait: 0.03 * i, ...glassy("#C8D6EA", mute ? 0.02 : 0.06, mute ? 0.12 : 0.4) }));
      if (ok && !mute) things.push(fire("flame" + r.rule, GOOD, { at: [at[0], at[1], at[2] + 1.25], glow: 0.6, move: (t) => ({ big: 0.22, seen: 0.55 * Math.max(0, Math.sin(t * 3.4 + beat - 1.2)) ** 2 }) }));
    });
    lines.forEach((a, y) => { if (seat[y] != null) things.push(word("line" + y, `${a}: ${rows.filter((r) => r.about == a && r.passed == 1).length} of ${seat[y] + 1}`, [-3.4, 0, 4.8 - y * 2.75], { note: false, large: true })); });
    return { things, at: [-0.9, 0, 0.9], far: 21, turn: -0.12, up: 0.16, floor: -3, views: ["All my rules", "Only the failed ones"], hint: "One piston for each rule. Those that failed stand still." };
  },
};

class Scene {
  constructor(options) {
    this.still = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches; this.host = options.host; this.choice = options.host.createSelectionManager?.(); this.ids = [];
    const box = (this.box = options.element), add = (tag, cls) => { const e = document.createElement(tag); e.className = cls; box.appendChild(e); return e; };
    const style = document.createElement("style");
    style.textContent = `.e3,.e3w{position:absolute;inset:0;width:100%;height:100%}.e3{touch-action:none;cursor:grab;outline:none}.e3w{pointer-events:none;overflow:hidden}.e3:active{cursor:grabbing}
.e3g{position:absolute;left:0;right:0;top:0;height:170px;pointer-events:none}
.e3l{position:absolute;left:0;top:0;font:600 15px Bahnschrift,'Segoe UI';white-space:nowrap;will-change:transform;padding:3px 10px 4px;border-radius:7px;background:rgba(12,11,13,.88);color:#fff}
.e3l.large{font-size:20px;padding:3px 11px 5px;color:#F3BF4C}.e3l.bad{background:#E5401F;color:#fff}.e3l.note{font-weight:400;color:#D6D2DA}
.e3t{position:absolute;left:0;top:0;min-width:120px;padding:10px 14px 11px;border-radius:10px;background:#fff;color:#2C2830;font:16px/1.4 Bahnschrift,'Segoe UI';pointer-events:none;opacity:0;transition:opacity .12s;max-width:340px}.e3t b{display:block;font-size:18px}
.e3m{position:absolute;display:flex;gap:6px;flex-wrap:wrap}.e3m button{font:600 15px Bahnschrift,'Segoe UI';color:#E6EDF8;background:#2C2830;box-shadow:inset 0 0 0 1px #4B4650;border:0;border-radius:8px;padding:8px 14px 9px;cursor:pointer;transition:background .15s}.e3m button:hover{background:#3C3741}.e3m button.on{background:#F3BF4C;color:#2C2830}.e3m button:focus-visible{outline:2px solid #fff;outline-offset:2px}
.e3h{position:absolute;font:14px Bahnschrift,'Segoe UI';pointer-events:none;color:#C3CEE0;background:rgba(12,11,13,.8);padding:3px 9px 4px;border-radius:6px}.e3h:empty{display:none}`;
    box.style.cssText += "overflow:hidden;position:relative";
    box.appendChild(style);
    const c = (this.canvas = add("canvas", "e3"));
    this.head = add("div", "e3g"); this.words = add("div", "e3w"); this.hint = add("div", "e3h"); this.bars = [add("div", "e3m"), add("div", "e3m")]; this.tip = add("div", "e3t");
    this.now = new Map(); this.cam = null; this.spin = [0, 0]; this.start = 0; this.awake = 0; this.fly = null; this.over = null; this.mode = 0; this.extra = ""; this.sharp = 0; this.slow = 0;
    const g = (this.g = c.getContext("webgl2", { antialias: true, premultipliedAlpha: true, powerPreference: "high-performance" }));
    if (!g) { this.hint.textContent = "This computer cannot show 3D (WebGL 2 is missing)."; return; }
    const shader = (type, text) => { const s = g.createShader(type); g.shaderSource(s, text); g.compileShader(s); if (!g.getShaderParameter(s, g.COMPILE_STATUS)) throw Error(g.getShaderInfoLog(s)); return s; };
    const p = (this.program = g.createProgram());
    g.attachShader(p, shader(g.VERTEX_SHADER, VERTEX)); g.attachShader(p, shader(g.FRAGMENT_SHADER, PIXEL)); g.linkProgram(p); g.useProgram(p);
    this.u = new Proxy({}, { get: (o, k) => (k in o ? o[k] : (o[k] = g.getUniformLocation(p, k))) });
    g.uniform3fv(this.u.colour, STUFF.flatMap((s) => s[0])); g.uniform2fv(this.u.feel, STUFF.flatMap((s) => [s[1], s[2]]));
    this.shadow = g.createTexture();
    g.bindTexture(g.TEXTURE_2D, this.shadow); g.texStorage2D(g.TEXTURE_2D, 1, g.DEPTH_COMPONENT24, 2048, 2048);
    for (const [k, v] of [[g.TEXTURE_MIN_FILTER, g.LINEAR], [g.TEXTURE_MAG_FILTER, g.LINEAR], [g.TEXTURE_WRAP_S, g.CLAMP_TO_EDGE], [g.TEXTURE_WRAP_T, g.CLAMP_TO_EDGE], [g.TEXTURE_COMPARE_MODE, g.COMPARE_REF_TO_TEXTURE]]) g.texParameteri(g.TEXTURE_2D, k, v);
    this.night = g.createFramebuffer(); g.bindFramebuffer(g.FRAMEBUFFER, this.night); g.framebufferTexture2D(g.FRAMEBUFFER, g.DEPTH_ATTACHMENT, g.TEXTURE_2D, this.shadow, 0); g.drawBuffers([g.NONE]);
    this.touch = g.createFramebuffer(); g.bindFramebuffer(g.FRAMEBUFFER, this.touch); // one pixel: what is under the mouse
    for (const [spot, kind] of [[g.COLOR_ATTACHMENT0, g.RGBA8], [g.DEPTH_ATTACHMENT, g.DEPTH_COMPONENT16]]) { const r = g.createRenderbuffer(); g.bindRenderbuffer(g.RENDERBUFFER, r); g.renderbufferStorage(g.RENDERBUFFER, kind, 1, 1); g.framebufferRenderbuffer(g.FRAMEBUFFER, spot, g.RENDERBUFFER, r); }
    this.mesh = {};
    for (const [k, [v, t]] of Object.entries(SHAPES)) this.mesh[k] = this.load(new Float32Array(v), new Uint32Array(t), 28, [[3, g.FLOAT, false, 0], [3, g.FLOAT, false, 12], [1, g.FLOAT, false, 24]], [0, 0, 0], 1);
    this.listen();
  }

  load(v, t, stride, parts, low, size) {
    const g = this.g, vao = g.createVertexArray();
    g.bindVertexArray(vao);
    g.bindBuffer(g.ARRAY_BUFFER, g.createBuffer()); g.bufferData(g.ARRAY_BUFFER, v, g.STATIC_DRAW);
    g.bindBuffer(g.ELEMENT_ARRAY_BUFFER, g.createBuffer()); g.bufferData(g.ELEMENT_ARRAY_BUFFER, t, g.STATIC_DRAW);
    parts.forEach(([n, type, whole, at], i) => { g.enableVertexAttribArray(i); g.vertexAttribPointer(i, n, type, whole, stride, at); });
    return { vao, low, size, count: t.length };
  }

  async engine(name) {
    if (this.mesh[name]) return;
    const m = MODELS[name], g = this.g;
    const open = async (s) => new Response(new Blob([Uint8Array.from(atob(s), (c) => c.charCodeAt(0))]).stream().pipeThrough(new DecompressionStream("gzip"))).arrayBuffer();
    const [v, t] = await Promise.all([open(m.corners), open(m.triangles)]);
    this.mesh[name] = this.load(new Uint8Array(v), new Uint32Array(t), 12, [[3, g.UNSIGNED_SHORT, true, 0], [3, g.BYTE, true, 8], [1, g.UNSIGNED_SHORT, true, 6], [1, g.BYTE, false, 11]], m.low, m.size);
  }

  size() {
    const w = Math.round(this.wide * this.sharp), h = Math.round(this.high * this.sharp);
    if (this.canvas.width != w || this.canvas.height != h) { this.canvas.width = w; this.canvas.height = h; }
  }

  async update(options) {
    const say = this.host.eventService;
    say?.renderingStarted?.(options);
    try {
      const { width, height } = options.viewport;
      this.wide = width; this.high = height; this.sharp ||= Math.min(2, Math.max(1.35, window.devicePixelRatio || 1)); this.size();
      const data = options.dataViews?.[0], table = data?.table, set = data?.metadata?.objects?.scene;
      if (table?.rows?.length && set && this.g) {
        const names = table.columns.map((c) => Object.keys(c.roles || {}).includes("pick") ? "pick" : c.displayName), rows = table.rows.map((r) => Object.fromEntries(r.map((v, i) => [names[i], v])));
        const make = () => SCENES[set.page](rows, { pick: String(rows[0].pick ?? ""), chosen: this.fly || "", mode: this.mode, extra: this.extra });
        this.make = make; this.page = set.page;
        const look = make();
        for (const m of new Set(look.things.map((t) => t.model).filter(Boolean))) await this.engine(m);
        this.ids = this.host.createSelectionIdBuilder ? table.rows.map((_, i) => this.host.createSelectionIdBuilder().withTable(table, i).createSelectionId()) : [];
        this.air = rgb(set.ground); this.box.style.background = `radial-gradient(58% 70% at ${50 + 50 * (look.shift || SHIFT)[0]}% 46%, color-mix(in srgb, ${set.ground}, #F3BF4C 6%), ${set.ground} 72%)`; this.head.style.background = `linear-gradient(${set.ground} 58%, transparent)`;
        const low = look.shift ? 400 : 600; // the view buttons stand under the title, the hint above the numbers
        this.bars[0].style.cssText = `left:24px;top:${look.shift ? 96 : 106}px`; this.bars[1].style.cssText = "left:24px;top:150px"; this.hint.style.cssText = `left:26px;top:${low - 26}px`;
        this.show(look);
      }
      this.wake(600);
      say?.renderingFinished?.(options);
    } catch (e) { this.hint.textContent = "3D scene: " + e.message; say?.renderingFailed?.(options, e.message); }
  }

  bar(box, names, on, click) {
    if (box.dataset.names != names.join()) {
      box.dataset.names = names.join(); box.textContent = "";
      names.forEach((name, i) => { const b = document.createElement("button"); b.textContent = name; b.onclick = (e) => { e.stopPropagation(); click(name, i); }; box.appendChild(b); });
    }
    [...box.children].forEach((b) => { const yes = b.textContent == on; b.classList.toggle("on", yes); b.setAttribute("aria-pressed", yes); });
  }

  show(look) {
    const time = performance.now(), first = !this.cam, old = this.now, WHITE = [1, 1, 1], from0 = this.goal;
    this.look = look; this.start = time; this.now = new Map();
    for (const t of look.things) {
      t.tint ||= WHITE; t.big ||= WHITE;
      const was = old.get(t.key), from = was ? { at: was.at, big: was.full, tint: was.tint, glow: was.glow } : { at: t.at, big: t.big, tint: t.tint, glow: t.glow, ...t.from };
      this.now.set(t.key, { thing: t, from, at: from.at, full: from.big, big: from.big, tint: from.tint, glow: from.glow, wait: t.wait || 0 });
    }
    this.words.textContent = "";
    for (const o of this.now.values()) if (o.thing.label) { const t = o.thing; o.word = document.createElement("div"); o.word.className = `e3l ${t.large ? "large" : ""} ${t.bad ? "bad" : ""} ${t.note ? "note" : ""}`; o.word.textContent = t.label; this.words.appendChild(o.word); }
    this.hint.textContent = look.hint;
    this.bar(this.bars[0], look.views, look.views[this.mode], (_, i) => { this.mode = i; this.show(this.make()); });
    if (look.extras) this.bar(this.bars[1], look.extras.names, look.extras.on, (k) => { // the same button again: the whole page
      const again = this.extra == k && this.picked;
      this.extra = k; this.picked = !again;
      if (again) this.choice?.clear(); else this.choice?.select(look.extras.rows(k).map((i) => this.ids[i]));
      this.show(this.make());
    });
    const shot = [look.at, look.far, look.turn, look.up].join(); // a new place for the camera, or the one that the user turned it to
    if (first) this.cam = { at: look.at, far: look.far * 1.15, turn: look.turn - 0.6, up: look.up + 0.12 };
    if (first || shot != this.shot) { this.goal = { at: look.at, far: look.far, turn: look.turn, up: look.up }; this.orbit = 0; if (from0) this.cam.turn -= Math.round((this.cam.turn - look.turn) / BY) * BY; }
    this.shot = shot;
    this.wake(300000); // a running engine: five minutes after the last touch it rests
  }

  wake(ms) { this.awake = Math.max(this.awake, performance.now() + ms); if (!this.busy) { this.busy = true; this.last = performance.now(); requestAnimationFrame(() => this.frame()); } }

  frame() {
    const time = performance.now(), gap = time - this.last, dt = Math.min(0.05, gap / 1000);
    if (gap < 15 && !this.drag) { requestAnimationFrame(() => this.frame()); return; } // 60 pictures a second are enough
    this.last = time;
    this.slow += ((gap > 26 && gap < 400 ? 1 : 0) - this.slow) * 0.04; // a slow computer gets fewer points instead of a jerky engine
    if (this.slow > 0.6 && this.sharp > 0.8) { this.sharp *= 0.8; this.slow = 0; this.size(); }
    if (this.look && this.canvas.isConnected) {
      const c = this.cam, g = this.goal, k = 1 - Math.exp(-dt * 3.6);
      if (!this.drag) { g.turn += this.spin[0]; g.up += this.spin[1]; this.spin = this.spin.map((s) => s * Math.exp(-dt * 5)); if (this.look.spin && !this.still) g.turn += this.look.spin * dt; }
      g.up = Math.min(1.35, Math.max(0.02, g.up));
      const sec = this.still ? 0 : time / 1000;
      c.sway = this.still || this.look.spin ? 0 : 0.2 * Math.sin((time - this.start) / 5200); c.at = mix(c.at, g.at, k); for (const n of ["far", "turn", "up"]) c[n] += (g[n] - c[n]) * (this.drag ? 0.45 : k);
      for (const o of this.now.values()) {
        const t = o.thing, q = ease(((time - this.start) / 1000 - o.wait) / (t.slow || 1.1));
        o.at = mix(o.from.at, t.at, q); o.full = mix(o.from.big, t.big, q); o.tint = mix(o.from.tint, t.tint, q); o.glow = o.from.glow + (t.glow - o.from.glow) * q;
        const m = t.move?.(sec) || {};
        o.angle = m.angle || 0; o.seen = m.seen ?? t.seen; o.go = m.at ? o.at.map((v, i) => v + m.at[i]) : o.at; o.big = m.big == null ? o.full : m.big.length ? m.big : [m.big, m.big, m.big]; o.ink = m.tint || o.tint; o.shine = (m.glow ?? o.glow) + (this.over && (this.over == o || (t.pair && t.pair == this.over.thing.pair)) ? 0.12 : 0);
      }
      this.paint();
    }
    if (time < this.awake) requestAnimationFrame(() => this.frame()); else this.busy = false;
  }

  lenses() {
    const c = this.cam, w = c.turn + (c.sway || 0), eye = [c.at[0] + c.far * Math.sin(w) * Math.cos(c.up), c.at[1] - c.far * Math.cos(w) * Math.cos(c.up), c.at[2] + c.far * Math.sin(c.up)], [side, rise] = this.look.shift || SHIFT;
    return [times(lens(3.0, this.wide / this.high, side, rise), view(eye, c.at)), eye];
  }

  draw(o, kind) {
    const g = this.g, u = this.u, t = o.thing, m = this.mesh[t.model || t.shape], [a, n] = t.model ? MODELS[t.model].parts[t.part] : [0, m.count];
    if (o.big[2] < 0.002 || (t.seen && o.seen < 0.004)) return;
    const at = o.go || o.at, hub = (t.model && o.angle && MODELS[t.model].hub?.[t.part]) || [0, 0, 0];
    if (this.bound != m) { this.bound = m; g.bindVertexArray(m.vao); g.uniform3fv(u.low, m.low); g.uniform1f(u.size, m.size); }
    g.uniform3fv(u.at, at); g.uniform3fv(u.hub, hub); g.uniform1f(u.angle, o.angle || 0); g.uniform3fv(u.big, o.big);
    if (kind == 0) { g.uniform3fv(u.tint, o.ink || o.tint); g.uniform1i(u.own, t.dye ?? (t.model ? 0 : 1)); g.uniform1f(u.gloss, t.gloss); g.uniform1f(u.glow, o.shine); g.uniform1f(u.seen, t.seen ? Math.min(0.99, o.seen) : 1); g.uniform1f(u.rim, t.smoke ? t.fire || 0 : t.rim || 0); g.uniform1f(u.soft, t.smoke ? t.soft : 0); g.uniform1f(u.fade, t.quiet ? 0.8 : 0); }
    g.drawElements(g.TRIANGLES, n, g.UNSIGNED_INT, a * 4);
  }

  paint() {
    const g = this.g, u = this.u, all = [...this.now.values()], [eye, from] = this.lenses(), w = this.canvas.width, h = this.canvas.height, L = this.look, wide = L.wide || 8;
    const sun = times(flat(wide, 1, 60), view([-13, -15, 22], [0, 0, 2]));
    this.bound = null;
    g.useProgram(this.program); g.enable(g.DEPTH_TEST); g.disable(g.BLEND); g.uniformMatrix4fv(u.sun, false, sun); g.uniform3fv(u.cam, from); g.uniform3fv(u.air, this.air); g.uniform3f(u.pool, 0, 0, L.pool || 13); g.uniform1i(u.dark, 0);
    g.bindTexture(g.TEXTURE_2D, null); // the shadows
    g.bindFramebuffer(g.FRAMEBUFFER, this.night); g.viewport(0, 0, 2048, 2048); g.clear(g.DEPTH_BUFFER_BIT); g.uniformMatrix4fv(u.eye, false, sun); g.uniform1i(u.kind, 2); g.enable(g.POLYGON_OFFSET_FILL); g.polygonOffset(2, 4);
    for (const o of all) if (!o.thing.smoke && !o.thing.quietly && !o.thing.glass) this.draw(o, 2);
    g.disable(g.POLYGON_OFFSET_FILL); g.bindTexture(g.TEXTURE_2D, this.shadow);
    g.bindFramebuffer(g.FRAMEBUFFER, null); g.viewport(0, 0, w, h); g.clearColor(0, 0, 0, 0); g.clear(g.COLOR_BUFFER_BIT | g.DEPTH_BUFFER_BIT); g.uniformMatrix4fv(u.eye, false, eye); g.uniform1i(u.kind, 0);
    for (const o of all) if (!o.thing.seen) this.draw(o, 0);
    g.enable(g.BLEND); g.blendFunc(g.ONE, g.ONE_MINUS_SRC_ALPHA); g.uniform1i(u.kind, 1); // the floor: shadows, light and fine lines
    const big = L.pool || 13;
    this.draw({ thing: { shape: "sheet" }, at: [0, 0, L.floor || 0], big: [big, big, 1] }, 1);
    g.uniform1i(u.kind, 0);
    const clear = all.filter((o) => o.thing.seen), glass = clear.filter((o) => o.thing.glass);
    g.depthMask(false); for (const o of clear) if (!o.thing.glass) this.draw(o, 0); g.depthMask(true); // smoke and fire, then the glass around them
    g.colorMask(false, false, false, false); for (const o of glass) this.draw(o, 0); g.colorMask(true, true, true, true); // only the front of the glass shows
    g.depthFunc(g.LEQUAL); for (const o of glass) this.draw(o, 0); g.depthFunc(g.LESS);
    const q = Math.min(1, Math.max(0, (performance.now() - this.start - 500) / 400));
    for (const o of all) if (o.word) {
      const t = o.thing, m = t.model ? MODELS[t.model].middle[t.part] : [0, 0, 0], [x, y] = this.place(eye, [m[0] * t.big[0] + o.at[0], m[1] * t.big[1] + o.at[1], m[2] * t.big[2] + o.at[2] + t.above]);
      const half = o.word.offsetWidth / 2, left = Math.max(x, half + 10), top = Math.max(y, L.extras ? 222 : L.shift ? 174 : 180), hide = !L.shift && x > 630; // never under the buttons or the charts
      o.word.style.transform = `translate(${left.toFixed(1)}px,${top.toFixed(1)}px) translate(-50%,-100%)`; o.word.style.opacity = hide ? 0 : q;
    }
  }

  place(m, p) { const f = (r) => m[r] * p[0] + m[4 + r] * p[1] + m[8 + r] * p[2] + m[12 + r], w = f(3); return [((f(0) / w + 1) / 2) * this.wide, ((1 - f(1) / w) / 2) * this.high]; }

  under(x, y) { // draws the scene into one pixel and reads which thing is there
    const g = this.g, u = this.u, all = [...this.now.values()], [eye] = this.lenses(), one = new Uint8Array(4);
    const zoom = new Float32Array([this.wide, 0, 0, 0, 0, this.high, 0, 0, 0, 0, 1, 0, this.wide - 2 * x, 2 * y - this.high, 0, 1]);
    this.bound = null;
    g.useProgram(this.program); g.bindTexture(g.TEXTURE_2D, this.shadow); g.disable(g.BLEND); g.bindFramebuffer(g.FRAMEBUFFER, this.touch); g.viewport(0, 0, 1, 1); g.clearColor(1, 1, 1, 1); g.clear(g.COLOR_BUFFER_BIT | g.DEPTH_BUFFER_BIT);
    g.uniformMatrix4fv(u.eye, false, times(zoom, eye)); g.uniform1i(u.kind, 2);
    all.forEach((o, i) => { if (o.thing.smoke || (o.thing.glass && o.thing.row == null)) return; g.uniform1i(u.id, i); this.draw(o, 2); });
    g.readPixels(0, 0, 1, 1, g.RGBA, g.UNSIGNED_BYTE, one); g.bindFramebuffer(g.FRAMEBUFFER, null);
    return all[one[0] + one[1] * 256] || null;
  }

  listen() {
    const c = this.canvas, spot = (e) => { const b = c.getBoundingClientRect(); return [((e.clientX - b.left) / b.width) * this.wide, ((e.clientY - b.top) / b.height) * this.high]; };
    c.addEventListener("pointerdown", (e) => { this.drag = [...spot(e), 0]; c.setPointerCapture(e.pointerId); });
    c.addEventListener("pointermove", (e) => {
      if (!this.look) return;
      const [x, y] = spot(e);
      this.wake(8000);
      if (!e.buttons) this.drag = null; // Power BI can keep the release of the button for itself
      if (this.drag) {
        const dx = x - this.drag[0], dy = y - this.drag[1];
        this.drag = [x, y, this.drag[2] + Math.abs(dx) + Math.abs(dy)];
        this.spin = [-dx * 0.006, dy * 0.004]; this.goal.turn += this.spin[0]; this.goal.up += this.spin[1];
        this.tip.style.opacity = 0;
        return;
      }
      const o = (this.over = this.under(x, y)), tip = o?.thing.tip;
      c.style.cursor = o?.thing.row != null ? "pointer" : "";
      if (tip) { if (this.tip.innerHTML != tip) this.tip.innerHTML = tip; const b = this.tip; b.style.transform = `translate(${Math.min(this.wide - b.offsetWidth - 12, x + 18)}px,${Math.max(8, Math.min(this.high - b.offsetHeight - 8, y - b.offsetHeight - 14))}px)`; }
      this.tip.style.opacity = tip ? 1 : 0;
    });
    c.addEventListener("pointerup", (e) => {
      const still = this.drag?.[2] < 5;
      this.drag = null;
      if (!still || !this.look) return;
      const o = this.under(...spot(e)), t = o?.thing, old = this.now.get(this.fly)?.thing, like = (a, b) => a && b && (a.key == b.key || (a.pair && a.pair == b.pair));
      if (t?.row != null && !like(old, t)) { this.fly = t.key; this.choice?.select(this.ids[t.row]); } else if (this.fly) { this.fly = null; this.choice?.clear(); } else return;
      this.show(this.make());
    });
    c.addEventListener("pointerleave", () => { this.tip.style.opacity = 0; this.over = null; });
    c.addEventListener("wheel", (e) => { if (!this.goal) return; e.preventDefault(); this.goal.far = Math.min(60, Math.max(3.5, this.goal.far * Math.exp(e.deltaY * 0.001))); this.wake(4000); }, { passive: false });
  }

  destroy() { this.awake = 0; this.g?.getExtension("WEBGL_lose_context")?.loseContext(); }
}
const SHIFT = [-0.41, -0.02]; // the scene stands left of the charts and above the key numbers
const plugin = { name: GUID, displayName: "Engine in 3D", class: "Scene", apiVersion: "5.1.0", create: (options) => new Scene(options), custom: true };
window[GUID] = { default: plugin };
(((window.powerbi ??= {}).visuals ??= {}).plugins ??= {})[GUID] = plugin;
