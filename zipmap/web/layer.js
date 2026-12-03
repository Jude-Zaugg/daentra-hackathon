/* The diabetes heat map inside a zip code: colour painted onto the 3D city, hover details and "what if" controls.

   Where the numbers come from (everything shown is an ESTIMATE, not a count of patients):
   - data/<zip>.json is built by scripts/build_zip_layer.py. Each cell holds the mix of adults living there
     (Census) and the places nearby. It also carries the model: the chance of diabetes, and of undiagnosed
     diabetes, for every combination of age, sex, race/ethnicity, income, education, insurance, work and
     food stamps, learned from the CDC NHANES blood-test survey (scripts/train_person_model.py).
   - This file mixes the two: a cell's rate = the model's answer averaged over the people who live there.
     Because that is quick arithmetic, the sliders update the whole map instantly.
   - data/dynamic.json is the snapshot of current local signals written by scripts/fetch_dynamic.py. */
import * as THREE from 'three';
import { WGS84_ELLIPSOID } from '3d-tiles-renderer/three';

const $ = (id) => document.getElementById(id);
const rad = THREE.MathUtils.degToRad;
const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
const pct = (v, d = 1) => (v * 100).toFixed(d) + '%';
const num = (v) => Math.round(v).toLocaleString('en-US');

// The classic heat-map colours, blue (few people) through green and yellow to red (many). This is Google's
// "Turbo" scale, a rainbow designed so that equal steps in the data look like equal steps in colour.
function turbo(t) {
  const x = 0.1 + 0.82 * Math.min(1, Math.max(0, t));       // skip the near-black ends
  const r = 0.13572138 + x * (4.61539260 + x * (-42.66032258 + x * (132.13108234 + x * (-152.94239396 + x * 59.28637943))));
  const g = 0.09140261 + x * (2.19418839 + x * (4.84296658 + x * (-14.18503333 + x * (4.27729857 + x * 2.82956604))));
  const b = 0.10667330 + x * (12.64194608 + x * (-60.58204836 + x * (110.36276771 + x * (-89.90310912 + x * 27.34824973))));
  return [r, g, b].map((v) => Math.round(255 * Math.min(1, Math.max(0, v))));
}
const LUT = Array.from({ length: 256 }, (_, i) => turbo(i / 255));
const GROUPS = [
  { key: 'agesex', label: 'Age and sex' }, { key: 'race', label: 'Race and ethnicity' },
  { key: 'pov', label: 'Income' }, { key: 'edu', label: 'Education' },
  { key: 'ins', label: 'Health insurance' }, { key: 'emp', label: 'Employment' }, { key: 'snap', label: 'Food stamps' },
];
const KIND_LABEL = { fast_food: 'Fast food', gym: 'Gyms', supermarket: 'Supermarkets', convenience: 'Convenience stores',
  pharmacy: 'Pharmacies', clinic: 'Clinics and doctors' };
const WORKING_AGE = 5;   // the first five age bands (20 to 69) are the ones job and insurance changes touch

export function createLayer({ scene, camera, renderer, getTiles, groundAt, onHoverChange, lookAt }) {
  let data = null, dynamic = null, zip = null, shown = false;
  let metric = 'diabetes';                 // or 'undiagnosed'
  let adjust = { unemp: 1, unins: 1, snap: 1 };   // multipliers on the census baseline (1 = unchanged)
  let base = null, now = null;             // results at census baseline and with the current settings
  let hover = -1, selected = -1;
  const mouse = new THREE.Vector2(), picker = new THREE.Raycaster();

  // ---------------------------------------------------------------- the model, applied to a population mix
  // Index into the model table: age(7) sex(2) race(5) income(3) education(4) insured(2) working(2) food stamps(2).
  function evaluate(mix, target) {
    const P = data.model[target];
    let total = 0;
    for (let a = 0; a < 7; a++) for (let s = 0; s < 2; s++) {
      const was = mix.agesex[a * 2 + s];
      if (!was) continue;
      const ins = mix.ins[a], emp = mix.emp[a];
      let inner = 0;
      for (let r = 0; r < 5; r++) { const wr = mix.race[r]; if (!wr) continue;
        for (let p = 0; p < 3; p++) { const wp = wr * mix.pov[p]; if (!wp) continue;
          for (let e = 0; e < 4; e++) {
            const w = wp * mix.edu[e]; if (!w) continue;
            const at = ((((a * 2 + s) * 5 + r) * 3 + p) * 4 + e) * 8;
            inner += w * (
              (1 - ins) * ((1 - emp) * ((1 - mix.snap) * P[at] + mix.snap * P[at + 1]) + emp * ((1 - mix.snap) * P[at + 2] + mix.snap * P[at + 3])) +
              ins * ((1 - emp) * ((1 - mix.snap) * P[at + 4] + mix.snap * P[at + 5]) + emp * ((1 - mix.snap) * P[at + 6] + mix.snap * P[at + 7])));
          } } }
      total += was * inner;
    }
    return total;
  }

  // A cell's mix under the current "what if" settings.
  function mixOf(c, adj) {
    const u0 = c.unemp, u1 = clamp(u0 * adj.unemp, 0, 0.6);
    return {
      agesex: c.agesex, race: c.race, pov: c.pov, edu: c.edu,
      ins: c.unins.map((u, a) => 1 - clamp(a < WORKING_AGE ? u * adj.unins : u, 0, 1)),
      emp: c.emp.map((e, a) => clamp(a < WORKING_AGE ? e * (1 - u1) / (1 - u0) : e, 0, 1)),
      snap: clamp(c.snap * adj.snap, 0, 1),
    };
  }

  function run(adj) {
    const cells = data.cells, n = cells.length;
    const out = { mix: new Array(n), dm: new Float64Array(n), un: new Float64Array(n), adults: 0, dmN: 0, unN: 0 };
    const ref = { agesex: new Array(14).fill(0), race: new Array(5).fill(0), pov: new Array(3).fill(0), edu: new Array(4).fill(0),
      ins: new Array(7).fill(0), emp: new Array(7).fill(0), snap: 0 };
    const ageW = new Array(7).fill(0);
    cells.forEach((c, i) => {
      const m = out.mix[i] = mixOf(c, adj);
      out.dm[i] = evaluate(m, 'diabetes');
      out.un[i] = Math.min(evaluate(m, 'undiagnosed'), out.dm[i]);
      out.adults += c.adults; out.dmN += c.adults * out.dm[i]; out.unN += c.adults * out.un[i];
      for (const k of ['agesex', 'race', 'pov', 'edu']) m[k].forEach((v, j) => { ref[k][j] += v * c.adults; });
      ref.snap += m.snap * c.adults;
      for (let a = 0; a < 7; a++) {           // insurance and work are "of people that age", so weight by them
        const w = c.adults * (m.agesex[a * 2] + m.agesex[a * 2 + 1]);
        ref.ins[a] += m.ins[a] * w; ref.emp[a] += m.emp[a] * w; ageW[a] += w;
      }
    });
    for (const k of ['agesex', 'race', 'pov', 'edu']) ref[k] = ref[k].map((v) => v / out.adults);
    ref.snap /= out.adults;
    ref.ins = ref.ins.map((v, a) => v / ageW[a]); ref.emp = ref.emp.map((v, a) => v / ageW[a]);
    out.ref = ref;
    return out;
  }

  // Why does this cell differ from the zip as a whole? Swap in the cell's mix one group at a time, in every
  // possible order, and average the effect of each group (Shapley values). The parts add up to the difference.
  const FACT = [1, 1, 2, 6, 24, 120, 720, 5040];
  function explain(i, target) {
    const cell = now.mix[i], ref = now.ref, n = GROUPS.length, v = new Float64Array(1 << n);
    for (let mask = 0; mask < (1 << n); mask++) {
      const m = {};
      GROUPS.forEach((g, k) => { m[g.key] = (mask >> k) & 1 ? cell[g.key] : ref[g.key]; });
      v[mask] = evaluate(m, target);
    }
    const bits = (x) => { let c = 0; while (x) { c += x & 1; x >>= 1; } return c; };
    return GROUPS.map((g, k) => {
      let phi = 0;
      for (let mask = 0; mask < (1 << n); mask++) {
        if ((mask >> k) & 1) continue;
        const s = bits(mask);
        phi += FACT[s] * FACT[n - s - 1] / FACT[n] * (v[mask | (1 << k)] - v[mask]);
      }
      return { label: g.label, value: phi };
    }).concat([{ label: '_ref', value: v[0] }]);
  }

  // ---------------------------------------------------------------- painting the 3D city
  // Instead of putting objects on top of the city, the estimate is painted onto it: every roof, wall and
  // street takes the colour of the cell it stands in. A picture of the cells (the "heat texture") is drawn
  // on a hidden canvas, and a few lines added to the city's own shader look up each point's colour in it.
  const heat = {
    uHeatTex: { value: null }, uHeatMat: { value: new THREE.Matrix4() }, uHeatBox: { value: new THREE.Vector4(0, 0, 1, 1) },
    uHeatOn: { value: 0 }, uHeatHover: { value: new THREE.Vector3(0, 0, 0) }, uHeatSel: { value: new THREE.Vector3(0, 0, 0) },
    uSites: { value: [new THREE.Vector3(), new THREE.Vector3(), new THREE.Vector3()] },   // suggested screening sites: x, y, walking radius (0 = off)   // hover: x, y in metres, z = cell radius (0 = none)
  };
  function patch(root) {
    root.traverse((o) => {
      const mat = o.material;
      if (!mat || mat.userData.heat) return;
      mat.userData.heat = true;
      mat.onBeforeCompile = (sh) => {
        Object.assign(sh.uniforms, heat);
        sh.vertexShader = 'uniform mat4 uHeatMat;\nvarying vec2 vHeat;\n' + sh.vertexShader.replace('#include <project_vertex>',
          '#include <project_vertex>\n  vHeat = (uHeatMat * modelMatrix * vec4(transformed, 1.0)).xy;');
        sh.fragmentShader = 'uniform sampler2D uHeatTex; uniform vec4 uHeatBox; uniform float uHeatOn; uniform vec3 uHeatHover; uniform vec3 uHeatSel; uniform vec3 uSites[3];\nvarying vec2 vHeat;\n' +
          sh.fragmentShader.replace('#include <dithering_fragment>', `#include <dithering_fragment>
  if (uHeatOn > 0.0) {
    vec2 huv = (vHeat - uHeatBox.xy) / uHeatBox.zw;
    if (huv.x > 0.0 && huv.x < 1.0 && huv.y > 0.0 && huv.y < 1.0) {
      vec4 h = texture2D(uHeatTex, huv);
      float lum = dot(gl_FragColor.rgb, vec3(0.3, 0.59, 0.11));
      gl_FragColor.rgb = mix(gl_FragColor.rgb, h.rgb * (0.5 + 0.75 * lum), h.a * uHeatOn);   // a blanket of colour that keeps the city's own light and shade
    }
    if (uHeatHover.z > 0.0) {
      float d = distance(vHeat, uHeatHover.xy) / uHeatHover.z;
      gl_FragColor.rgb += vec3(0.45) * smoothstep(0.16, 0.0, abs(d - 0.92)) + vec3(0.08) * step(d, 0.92);   // faint ring under the pointer
    }
    for (int k = 0; k < 3; k++) {
      if (uSites[k].z > 0.0) {
        float d = distance(vHeat, uSites[k].xy) / uSites[k].z;
        gl_FragColor.rgb = mix(gl_FragColor.rgb, vec3(1.0), 0.95 * smoothstep(0.035, 0.0, abs(d - 1.0)) + 0.12 * step(d, 1.0));   // walking-distance circle
      }
    }
    if (uHeatSel.z > 0.0) {
      float d = distance(vHeat, uHeatSel.xy) / uHeatSel.z;
      gl_FragColor.rgb = mix(gl_FragColor.rgb, vec3(1.0), smoothstep(0.14, 0.0, abs(d - 1.0)));           // solid white ring round the selected spot
    }
  }`);
      };
      mat.customProgramCacheKey = () => 'heat3';
      mat.needsUpdate = true;
    });
  }
  let attached = false;
  function attach() {
    if (attached) return;
    attached = true;
    const tiles = getTiles();
    tiles.addEventListener('load-model', (e) => patch(e.scene));
    tiles.forEachLoadedModel((s) => patch(s));
  }

  // Where each cell sits, in metres east and north of the zip centre (the same frame the shader uses).
  let local = null, box = null, outline = null, frame = null;
  function place(ring) {
    const tiles = getTiles(), g = tiles.group.matrixWorld, [lat0, lng0] = data.center, v = new THREE.Vector3();
    frame = WGS84_ELLIPSOID.getEastNorthUpFrame(rad(lat0), rad(lng0), 0, new THREE.Matrix4()).premultiply(g);
    heat.uHeatMat.value.copy(frame).invert();
    local = data.cells.map((c) => {
      WGS84_ELLIPSOID.getCartographicToPosition(rad(c.lat), rad(c.lng), 0, v).applyMatrix4(g).applyMatrix4(heat.uHeatMat.value);
      return [v.x, v.y];
    });
    outline = ring.map(([lng, lat]) => {
      WGS84_ELLIPSOID.getCartographicToPosition(rad(lat), rad(lng), 0, v).applyMatrix4(g).applyMatrix4(heat.uHeatMat.value);
      return [v.x, v.y];
    });
    const pad = 60, xs = outline.map((p) => p[0]), ys = outline.map((p) => p[1]);
    box = [Math.min(...xs) - pad, Math.min(...ys) - pad, Math.max(...xs) - Math.min(...xs) + 2 * pad, Math.max(...ys) - Math.min(...ys) + 2 * pad];
    heat.uHeatBox.value.set(...box);
  }

  // The heat map: each cell spreads its estimated people into a soft blob about 250 m wide and the blobs add up,
  // so the colour at any point is "how many people with diabetes live around here". Places where nobody lives
  // (factories, parks) come out blue. The picture is cut to the zip's outline, then draped over the city.
  const KERNEL_M = 250, PX_M = 8;                 // blob radius, and metres per canvas pixel
  const canvas = document.createElement('canvas'), field = document.createElement('canvas');
  let scale = null;                               // the red end of the scale, fixed at the census baseline
  function density(rates) {
    const w = field.width = Math.ceil(box[2] / PX_M), h = field.height = Math.ceil(box[3] / PX_M);
    const acc = new Float32Array(w * h), kr = KERNEL_M / PX_M, n = Math.ceil(kr);
    const kern = [];
    for (let dy = -n; dy <= n; dy++) for (let dx = -n; dx <= n; dx++) {
      const d = Math.hypot(dx, dy) / kr;
      if (d < 1) kern.push([dx, dy, (1 - d * d) ** 2]);
    }
    const ksum = kern.reduce((t, k) => t + k[2], 0) * PX_M * PX_M / 1e6;      // so values are people per square km
    data.cells.forEach((c, i) => {
      const px = Math.round((local[i][0] - box[0]) / PX_M), py = Math.round((box[1] + box[3] - local[i][1]) / PX_M), v = c.adults * rates[i] / ksum;
      for (const [dx, dy, k] of kern) {
        const x = px + dx, y = py + dy;
        if (x >= 0 && x < w && y >= 0 && y < h) acc[y * w + x] += v * k;
      }
    });
    return acc;
  }
  function setScale() {
    const top = (rates) => { const a = Array.from(density(rates)).filter((v) => v > 0).sort((x, y) => x - y); return a[Math.floor(0.985 * (a.length - 1))]; };
    scale = { diabetes: top(base.dm), undiagnosed: top(base.un) };
  }
  function paint() {
    if (!local) return;
    if (!scale) setScale();
    const acc = density(metric === 'diabetes' ? now.dm : now.un), w = field.width, h = field.height, max = scale[metric];
    const fctx = field.getContext('2d'), img = fctx.createImageData(w, h), px = img.data;
    for (let i = 0; i < acc.length; i++) {
      const c = LUT[Math.min(255, Math.round(255 * Math.sqrt(acc[i] / max)))];     // square root: more colour steps at the low end
      px[i * 4] = c[0]; px[i * 4 + 1] = c[1]; px[i * 4 + 2] = c[2]; px[i * 4 + 3] = 255;
    }
    fctx.putImageData(img, 0, 0);
    // Scale up smoothly and keep only what is inside the zip outline.
    const S = 3, ctx = canvas.getContext('2d');
    canvas.width = w * S; canvas.height = h * S;
    ctx.beginPath();
    outline.forEach(([x, y], i) => ctx[i ? 'lineTo' : 'moveTo']((x - box[0]) / PX_M * S, (box[1] + box[3] - y) / PX_M * S));
    ctx.closePath(); ctx.clip();
    ctx.imageSmoothingQuality = 'high';
    ctx.globalAlpha = 0.8;
    ctx.drawImage(field, 0, 0, w * S, h * S);
    heat.uHeatTex.value?.dispose();
    heat.uHeatTex.value = new THREE.CanvasTexture(canvas);
    heat.uHeatTex.value.anisotropy = 4;
  }

  // ---------------------------------------------------------------- panels
  function renderCard() {
    const d = now.dmN - base.dmN, du = now.unN - base.unN, changed = Math.abs(d) >= 0.5 || Math.abs(du) >= 0.5;
    const sign = (v) => (Math.round(v) >= 0 ? '+' : '−') + num(Math.abs(v));
    $('stats').innerHTML = `
      <div class="stat"><b>${num(now.dmN)}</b><span>adults estimated to have diabetes (${pct(now.dmN / now.adults)})</span></div>
      <div class="stat"><b>${num(now.unN)}</b><span>of them likely don't know it yet</span></div>
      <div class="delta" ${changed ? '' : 'hidden'}>With your settings: ${sign(d)} with diabetes, ${sign(du)} undiagnosed.</div>`;
    $('legendHi').textContent = `${(Math.round(scale[metric] / 100) * 100).toLocaleString('en-US')}+ per km²`;
    $('legendMid').textContent = metric === 'diabetes' ? 'estimated people with diabetes' : 'estimated undiagnosed people';
  }

  // The information panel for the spot you clicked. Sections stay open or closed as you click around.
  const openGroups = new Set(['life']);
  function renderArea() {
    const el = $('area'), i = selected;
    el.hidden = i < 0;
    if (i < 0) return;
    const c = data.cells[i], m = now.mix[i], ref = now.ref, zipDm = now.dmN / now.adults, zipUn = now.unN / now.adults;
    const parts = explain(i, metric); parts.pop();
    parts.sort((a, b) => Math.abs(b.value) - Math.abs(a.value));
    const span = Math.max(0.002, ...parts.map((p) => Math.abs(p.value)));
    const rows = parts.map((p) => {
      const w = Math.abs(p.value) / span * 50, pts = p.value * 100;
      return `<div class="why"><span>${p.label}</span><i><u class="${p.value >= 0 ? 'up' : 'down'}" style="width:${w.toFixed(1)}%;${p.value >= 0 ? 'left:50%' : 'right:50%'}"></u></i><em>${Math.abs(pts) < 0.05 ? '' : pts > 0 ? '+' : '−'}${Math.abs(pts).toFixed(1)}</em></div>`;
    }).join('');
    // A few plain facts about who lives here, next to the zip as a whole.
    const over60 = (x) => x.agesex.slice(8).reduce((t, v) => t + v, 0);
    const unins = (x) => { let w = 0, u = 0; for (let k = 0; k < WORKING_AGE; k++) { const sh = x.agesex[k * 2] + x.agesex[k * 2 + 1]; w += sh; u += sh * (1 - x.ins[k]); } return u / w; };
    const races = data.model.factors.find((f) => f.key === 'race').labels, top = m.race.indexOf(Math.max(...m.race));
    const facts = [
      ['Aged 60 or older', over60(m), over60(ref)], ['No high school diploma', m.edu[0], ref.edu[0]],
      ['Income under twice the poverty line', m.pov[0] + m.pov[1], ref.pov[0] + ref.pov[1]], ['Uninsured (under 70)', unins(m), unins(ref)],
      ['On food stamps', m.snap, ref.snap],
    ].map(([label, v, z]) => `<tr><td>${label}</td><td>${pct(v, 0)}</td><td>${pct(z, 0)}</td></tr>`).join('');
    // The tracked neighbourhood features: this spot next to the zip as a whole. Context only, not model inputs.
    const t = c.track || {}, ctx = data.context, zipAvg = (k) => {
      let sum = 0, w = 0;
      data.cells.forEach((x) => { const v = x.track && x.track[k]; if (v != null) { sum += v * x.adults; w += x.adults; } });
      return w ? sum / w : null;
    };
    const show = (v, f) => (v == null ? 'n/a' : f(v));
    const share = (label, k) => `<tr><td>${label}</td><td>${show(t[k], (v) => pct(v, 0))}</td><td>${show(zipAvg(k), (v) => pct(v, 0))}</td></tr>`;
    const count = (label, pair, total) => `<tr><td>${label}</td><td>${pair ? pair[0] : 'n/a'}</td><td>${total ?? ''}</td></tr>`;
    const km = (m) => (m == null ? 'none found' : m < 1000 ? `${Math.round(m / 10) * 10} m` : `${(m / 1000).toFixed(1)} km`);
    const head = (a, b) => `<tr><th></th><th>${a}</th><th>${b}</th></tr>`;
    const groups = [
      ['who', 'Who lives here', `<table class="facts">${head('Here', 'Zip')}${facts}
        <tr><td>Largest group</td><td colspan="2">${races[top]} (${pct(m.race[top], 0)})</td></tr></table>`, 'US Census, ACS 2020–24'],
      ['life', 'Sleep, loneliness, checkups, obesity', `<table class="facts">${head('Here', 'Zip')}
        ${share('Sleep under 7 hours', 'sleep')}${share('Feel lonely', 'lonely')}${share('Lack reliable transport', 'transport')}
        ${share('Routine checkup in the past year', 'checkup')}${share('Uninsured, ages 18–64', 'uninsured')}${share('Obesity', 'obesity')}</table>`,
        'CDC PLACES. These are CDC estimates for the census tract, not counts.'],
      ['barriers', 'Barriers to getting tested', `<table class="facts">${head('Here', 'Zip')}
        ${share('Households with no car', 'nocar')}${share('Households with limited English', 'lep')}${share('Households with no internet', 'nonet')}</table>`,
        'US Census, ACS 2020–24, block group'],
      ['care', 'Doctors and low-cost care', ctx ? `<table class="facts">${head('', '')}
        <tr><td>Nearest health center site</td><td colspan="2">${km(t.health_center && t.health_center[1])}</td></tr>
        <tr><td>Health center sites in the zip</td><td colspan="2">${ctx.health_centers.length}</td></tr>
        <tr><td>Primary-care doctors in the zip</td><td colspan="2">${ctx.clinicians.primary_care}</td></tr>
        <tr><td>Diabetes specialists in the zip</td><td colspan="2">${ctx.clinicians.endocrinology}</td></tr>
        <tr><td>Primary-care shortage designation</td><td colspan="2">${ctx.shortage_areas.length ? ctx.shortage_areas.length + ' in or near the zip' : 'none'}</td></tr></table>` : 'Not loaded.',
        'HRSA (health centers, shortage areas); CMS NPI Registry (doctors with a practice address in the zip)'],
      ['food', 'Food and exercise nearby', `<table class="facts">${head(`${data.nearM} m`, 'Zip')}
        ${count('Fast-food outlets', c.near.fast_food)}${count('Gyms', c.near.gym)}
        ${count('Convenience stores', t.convenience, ctx && ctx.food_stores.convenience)}${count('Dollar stores', t.dollar, ctx && ctx.food_stores.dollar)}
        ${count('Supermarkets', t.supermarket, ctx && ctx.food_stores.supermarket)}</table>`,
        'Stores: USDA food-stamp retailer list. Fast food and gyms: OpenStreetMap (volunteer-made, may miss some).'],
      ['air', 'Air pollution', `<table class="facts">${head('Here', 'Zip')}
        <tr><td>Fine particles (PM2.5), yearly average</td><td>${show(t.pm25, (v) => v.toFixed(1))}</td><td>${show(zipAvg('pm25'), (v) => v.toFixed(1))}</td></tr></table>`,
        'CDC tracking network, µg/m³, 2022. The US annual standard is 9.'],
    ];
    el.innerHTML = `
      <button type="button" class="close" id="areaClose" aria-label="Close">×</button>
      <h2>Selected area</h2>
      <div class="lead">About ${num(c.adults)} adults live in this spot (${num(c.pop)} residents)</div>
      <div class="pair">
        <div><b>${pct(now.dm[i])}</b><span>estimated to have diabetes<br>≈ ${num(c.adults * now.dm[i])} people · zip ${pct(zipDm)}</span></div>
        <div><b>${pct(now.un[i])}</b><span>likely undiagnosed<br>≈ ${num(c.adults * now.un[i])} people · zip ${pct(zipUn)}</span></div>
      </div>
      <h3>Why ${metric === 'diabetes' ? 'diabetes' : 'undiagnosed diabetes'} is ${now[metric === 'diabetes' ? 'dm' : 'un'][i] >= (metric === 'diabetes' ? zipDm : zipUn) ? 'higher' : 'lower'} here than in the rest of the zip</h3>
      <div class="sMeta">Percentage points each factor adds or removes</div>${rows}
      <h3>What we track here</h3>
      ${groups.map(([key, title, body, src]) => `<details class="grp" data-key="${key}" ${openGroups.has(key) ? 'open' : ''}><summary>${title}</summary>${body}<div class="sMeta">${src}</div></details>`).join('')}
      <div class="stamp">The estimate comes from the model. The tracked features are shown for context; the model does not use them.</div>`;
    el.querySelectorAll('details.grp').forEach((d) => d.addEventListener('toggle', () => { openGroups[d.open ? 'add' : 'delete'](d.dataset.key); }));
    $('areaClose').addEventListener('click', () => select(-1));
  }
  function select(i) {
    selected = i;
    if (i >= 0) heat.uHeatSel.value.set(local[i][0], local[i][1], data.hexRadiusM * 1.15); else heat.uHeatSel.value.z = 0;
    renderArea();
  }

  // The zip-wide level of each adjustable input at the census baseline, so sliders can show real units.
  function zipLevels() {
    let a = 0, un = 0, ui = 0, wa = 0, sn = 0;
    data.cells.forEach((c) => {
      let w = 0, u = 0;
      for (let k = 0; k < WORKING_AGE; k++) { const s = c.agesex[k * 2] + c.agesex[k * 2 + 1]; w += s; u += s * c.unins[k]; }
      a += c.adults; wa += c.adults * w; ui += c.adults * u; un += c.adults * w * c.unemp; sn += c.adults * c.snap;
    });
    return { unemp: un / wa, unins: ui / wa, snap: sn / a };
  }

  const SHORT = { unemp: 'Unemployment', unins: 'Uninsured', snap: 'On food stamps' };
  function renderSignals() {
    const levels = zipLevels(), box = $('signalList'), more = $('signalMore');
    box.innerHTML = ''; more.innerHTML = '';
    for (const s of dynamic.signals) {
      const row = document.createElement('div');
      row.className = 'signal';
      const src = `<a href="${s.url}" target="_blank" rel="noopener" title="${s.geography} · ${s.note}">${s.publisher}</a>`;
      if (!s.input) {
        row.innerHTML = `<div class="sHead"><b>${s.label}</b><span class="sVal">${s.display}</span></div><div class="sMeta">${s.period} · ${src}</div>`;
        more.appendChild(row);
        continue;
      }
      const lvl = levels[s.input], cur = lvl * s.ratio, max = Math.max(cur, lvl) * 3 + 0.02;
      row.innerHTML = `<div class="sHead"><label><input type="checkbox"><b>${SHORT[s.input]}</b></label><span class="sVal">${s.display}</span></div>
        <div class="sMeta">${s.period} · ${src}</div>
        <div class="sSlide" hidden><input type="range" min="0" max="${max.toFixed(4)}" step="0.001" value="${cur.toFixed(4)}" title="${s.effect}"><output></output></div>`;
      const cb = row.querySelector('input[type=checkbox]'), range = row.querySelector('input[type=range]'), out = row.querySelector('output');
      const apply = () => {
        // Untouched slider = exactly the latest official ratio (avoids rounding from the slider's steps).
        adjust[s.input] = !cb.checked ? 1 : Math.abs(range.value - cur) < 0.0006 ? s.ratio : range.value / lvl;
        out.textContent = `${pct(+range.value)} in this zip (was ${pct(lvl)} in the 2020–24 census)`;
        row.querySelector('.sSlide').hidden = !cb.checked;
        refresh();
      };
      cb.addEventListener('change', apply); range.addEventListener('input', apply);
      box.appendChild(row);
    }
    $('signalStamp').textContent = `Official figures, fetched ${dynamic.fetched.slice(0, 10)}.`;
  }

  function renderModelNote() {
    const m = data.model.metrics, t = m.targets;
    // Cross-check: our diagnosed share (all diabetes minus undiagnosed) next to the CDC's own estimate for the same tracts.
    let cdc = 0, w = 0;
    data.cells.forEach((c) => { if (c.track && c.track.dx != null) { cdc += c.track.dx * c.adults; w += c.adults; } });
    const check = w ? `<p><b>Cross-check.</b> Our estimate of <i>diagnosed</i> diabetes in this zip is ${pct((base.dmN - base.unN) / base.adults)} of adults 20+.
      The CDC's separate estimate (PLACES, adults 18+) is ${pct(cdc / w)}. The two use different methods and should be near each other, not identical.</p>` : '';
    $('modelNote').innerHTML = `
      <p>These are estimates, not patient counts. A model learned from ${num(m.n_adults)} adults in the CDC's NHANES survey, who had blood drawn,
      how diabetes varies with age, sex, race/ethnicity, income, education, insurance, work and food stamps. We apply it to the Census description of who lives in each spot.</p>
      <p>Tested on people it never saw (0.5 = coin flip, 1.0 = perfect): diabetes <b>${t.diabetes.model.auc}</b> vs ${t.diabetes.baseline_age_sex.auc} for age and sex alone;
      undiagnosed <b>${t.undiagnosed.model.auc}</b> vs ${t.undiagnosed.baseline_age_sex.auc}.</p>
      <p>Nobody publishes undiagnosed diabetes by neighbourhood, so the map cannot be checked locally. Nearby places are context only.
      The sliders show what the model expects for a neighbourhood with that profile, not what a layoff would cause.</p>${check}`;
  }

  // ---------------------------------------------------------------- where should we screen?
  // Pick three sites so that as many likely-undiagnosed adults as possible live within a 10-minute walk (800 m)
  // of one of them. Method: take the spot that reaches the most people, set those people aside, repeat.
  const WALK_M = 800;
  let sitesOn = false, sites = [];
  function pickSites() {
    const n = local.length, left = data.cells.map((c, i) => c.adults * now.un[i]), out = [];
    for (let k = 0; k < 3; k++) {
      let best = -1, bestSum = 0;
      for (let i = 0; i < n; i++) {
        let sum = 0;
        for (let j = 0; j < n; j++) if (left[j] && (local[i][0] - local[j][0]) ** 2 + (local[i][1] - local[j][1]) ** 2 <= WALK_M * WALK_M) sum += left[j];
        if (sum > bestSum) { bestSum = sum; best = i; }
      }
      if (best < 0) break;
      let all = 0;
      for (let j = 0; j < n; j++) if ((local[best][0] - local[j][0]) ** 2 + (local[best][1] - local[j][1]) ** 2 <= WALK_M * WALK_M) { all += data.cells[j].adults * now.dm[j]; left[j] = 0; }
      out.push({ cell: best, undiagnosed: bestSum, diabetes: all, z: groundAt(data.cells[best].lat, data.cells[best].lng, 0) });
    }
    return out;
  }
  function renderSites() {
    const el = $('sites');
    el.hidden = !sitesOn;
    $('screenBtn').textContent = sitesOn ? 'Hide screening sites' : 'Where should we screen?';
    $('pins').innerHTML = '';
    heat.uSites.value.forEach((v) => { v.z = 0; });
    if (!sitesOn || !local) return;
    sites = pickSites();
    sites.forEach((s, k) => {
      heat.uSites.value[k].set(local[s.cell][0], local[s.cell][1], WALK_M);
      const pin = document.createElement('div');
      pin.className = 'pin'; pin.textContent = k + 1;
      $('pins').appendChild(pin); s.pin = pin;
    });
    const reached = sites.reduce((t, s) => t + s.undiagnosed, 0);
    const km = (m) => (m == null ? 'none nearby' : m < 1000 ? `${Math.round(m / 10) * 10} m` : `${(m / 1000).toFixed(1)} km`);
    el.innerHTML = `
      <h2>Three places to screen</h2>
      <div class="lead">Together they are a 10-minute walk from about <b>${num(reached)}</b> of the ${num(now.unN)} adults likely to have undiagnosed diabetes (${pct(reached / now.unN, 0)}).</div>
      ${sites.map((s, k) => { const t = data.cells[s.cell].track || {}; return `
        <button type="button" class="site" data-k="${k}"><span class="num">${k + 1}</span>
          <span><b>≈ ${num(s.undiagnosed)} undiagnosed</b> within a 10-minute walk<br>
          <small>${num(s.diabetes)} with diabetes in all · nearest health center ${km(t.health_center && t.health_center[1])}${t.nocar != null ? ` · ${pct(t.nocar, 0)} of households have no car` : ''}</small></span></button>`; }).join('')}
      <div class="stamp">Circles on the map show the walking distance. Sites are chosen from the estimates, so treat them as places to look first, not as a final answer.</div>`;
    el.querySelectorAll('.site').forEach((b) => b.addEventListener('click', () => {
      const s = sites[+b.dataset.k], c = data.cells[s.cell];
      select(s.cell); lookAt?.(c.lat, c.lng);
    }));
  }
  // Keep the numbered pins over their sites as the camera moves.
  const pinPos = new THREE.Vector3();
  (function trackPins() {
    requestAnimationFrame(trackPins);
    if (!sitesOn || !local) return;
    for (const s of sites) {
      if (!s.pin) continue;
      pinPos.set(local[s.cell][0], local[s.cell][1], s.z + 60).applyMatrix4(frame).project(camera);
      const vis = pinPos.z < 1 && Math.abs(pinPos.x) < 1.1 && Math.abs(pinPos.y) < 1.1;
      s.pin.style.display = vis ? '' : 'none';
      if (vis) s.pin.style.transform = `translate(${((pinPos.x + 1) / 2 * innerWidth).toFixed(1)}px, ${((1 - pinPos.y) / 2 * innerHeight).toFixed(1)}px)`;
    }
  })();
  $('screenBtn').addEventListener('click', () => { sitesOn = !sitesOn; renderSites(); });

  function refresh() {
    now = run(adjust);
    paint(); renderCard(); renderSites();
    renderArea();
  }

  // ---------------------------------------------------------------- hover: which cell is under the pointer?
  let queued = null;
  picker.firstHitOnly = true;
  function pick(e) {
    if (!local || heat.uHeatOn.value < 0.99) return -1;
    mouse.set(e.clientX / innerWidth * 2 - 1, -(e.clientY / innerHeight) * 2 + 1);
    picker.setFromCamera(mouse, camera);
    picker.far = 1e6;
    const hit = picker.intersectObject(getTiles().group, true)[0];
    if (!hit) return -1;
    const p = hit.point.applyMatrix4(heat.uHeatMat.value);
    let best = -1, bd = (data.hexRadiusM * 1.05) ** 2;
    local.forEach(([x, y], i) => { const d = (x - p.x) ** 2 + (y - p.y) ** 2; if (d < bd) { bd = d; best = i; } });
    return best;
  }
  function setHover(i) {
    if (i === hover) return;
    hover = i; onHoverChange?.(i >= 0);
    renderer.domElement.style.cursor = i >= 0 ? 'pointer' : '';
    if (i >= 0) heat.uHeatHover.value.set(local[i][0], local[i][1], data.hexRadiusM); else heat.uHeatHover.value.z = 0;
  }
  renderer.domElement.addEventListener('pointermove', (e) => {
    if (e.buttons !== 0 || queued) { if (queued) queued = e; return; }
    queued = e;
    requestAnimationFrame(() => { const ev = queued; queued = null; setHover(pick(ev)); });   // at most once per frame
  });
  renderer.domElement.addEventListener('pointerleave', () => setHover(-1));
  // A click (press and release without dragging) opens the panel for that spot; clicking empty ground closes it.
  let down = null;
  renderer.domElement.addEventListener('pointerdown', (e) => { down = [e.clientX, e.clientY]; });
  renderer.domElement.addEventListener('pointerup', (e) => {
    if (down && e.button === 0 && Math.hypot(e.clientX - down[0], e.clientY - down[1]) < 5 && local) select(pick(e));
    down = null;
  });

  const choose = (group, attr, set) => {
    for (const b of document.querySelectorAll(`#${group} button`)) b.addEventListener('click', () => {
      set(b.dataset[attr]);
      document.querySelectorAll(`#${group} button`).forEach((x) => x.classList.toggle('on', x === b));
      paint(); renderCard();
      renderArea();
    });
  };
  choose('metric', 'metric', (v) => { metric = v; });

  // ---------------------------------------------------------------- public
  return {
    /** Fetch a zip's layer ahead of the flight. Returns false if this zip has none. */
    async load(code) {
      if (zip === code && data) return true;
      const [d, dyn] = await Promise.all([
        fetch(`./data/${code}.json`).then((r) => (r.ok ? r.json() : null)).catch(() => null),
        fetch('./data/dynamic.json').then((r) => (r.ok ? r.json() : null)).catch(() => null),
      ]);
      if (!d) return false;
      data = d; dynamic = dyn || { signals: [], fetched: '' }; zip = code;
      adjust = { unemp: 1, unins: 1, snap: 1 };
      base = run(adjust); now = base; scale = null;
      return true;
    },
    /** Fade the colours in (call once the camera has arrived). `ring` is the zip outline as [lng, lat] points. */
    show(ring) {
      attach(); place(ring); paint(); renderCard(); renderSignals(); renderModelNote(); renderSites();
      document.body.classList.add('hasLayer');
      const start = performance.now();
      shown = true;
      (function fade(t) {
        const k = Math.min(1, (t - start) / 1400);
        heat.uHeatOn.value = 1 - (1 - k) ** 3;
        if (k < 1 && shown) requestAnimationFrame(fade);
      })(start);
    },
    hide() {
      shown = false; hover = -1; selected = -1; local = null;
      heat.uHeatOn.value = 0; heat.uHeatHover.value.z = 0; heat.uHeatSel.value.z = 0;
      sitesOn = false; renderSites();
      $('area').hidden = true; document.body.classList.remove('hasLayer');
    },
    get results() { return now && { adults: now.adults, diabetes: now.dmN, undiagnosed: now.unN }; },
  };
}
