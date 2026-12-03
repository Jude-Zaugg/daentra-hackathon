/* San Francisco by zip code: type a zip, glide down into Google's photorealistic 3D city,
   with a glowing border around that zip code.

   Smoothness: before every flight, the destination is loaded out of sight (a second, invisible
   camera already "looking" at it), so the glide never waits on downloads.
   3D city: Google Photorealistic 3D Tiles via Cesium ion (asset 2275207), streamed live.
   Zip shapes: US Census Bureau 2020 ZIP Code Tabulation Areas (zips.json). */
import * as THREE from 'three';
import { DRACOLoader } from 'three/addons/loaders/DRACOLoader.js';
import { TilesRenderer, GlobeControls, WGS84_ELLIPSOID } from '3d-tiles-renderer/three';
import { CesiumIonAuthPlugin, GLTFExtensionsPlugin, TilesFadePlugin, TileCompressionPlugin } from '3d-tiles-renderer/three/plugins';

const $ = (id) => document.getElementById(id);
const rad = THREE.MathUtils.degToRad;
const ease = (t) => (t < 0.5 ? 4 * t * t * t : 1 - (-2 * t + 2) ** 3 / 2);   // gentle start and stop
const lerp = (a, b, t) => a + (b - a) * t;
const lerpAngle = (a, b, t) => a + (((b - a + 540) % 360) - 180) * t;      // the short way round

const CITY = { lat: 37.758, lng: -122.444, dist: 15500, heading: 15, pitch: 52 };   // the whole-city view
const FLIGHT_MS = 5200;
const BORDER = 0x3ee6ff;

// ------------------------------------------------------------------ scene
const renderer = new THREE.WebGLRenderer({ antialias: true });
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.setSize(innerWidth, innerHeight);
renderer.setClearColor(0x9cc0ee);
document.body.prepend(renderer.domElement);

const scene = new THREE.Scene();
scene.add(new THREE.AmbientLight(0xffffff, 1.2));
const camera = new THREE.PerspectiveCamera(45, innerWidth / innerHeight, 10, 2e6);
const scout = camera.clone();   // invisible camera that loads the destination ahead of time

let tiles, controls;
let view = { ...CITY, alt: 0 };   // where the camera is, as "looking at a point from a distance"
let flight = null;                // the glide in progress
let orbiting = true;              // slow turn around the current place until you grab the map
let border = null;                // the glowing wall around the current zip
let current = null;               // the zip being shown
let zips = new Map();

// ------------------------------------------------------------------ camera
// Place the camera looking at (lat, lng) from `dist` metres away, facing `heading`
// (degrees clockwise from north), tilted `pitch` degrees from straight down.
function aim(cam, v) {
  const enu = WGS84_ELLIPSOID.getEastNorthUpFrame(rad(v.lat), rad(v.lng), v.alt || 0, new THREE.Matrix4())
    .premultiply(tiles.group.matrixWorld);
  const p = rad(v.pitch), h = rad(v.heading);
  const horiz = v.dist * Math.sin(p), up = v.dist * Math.cos(p);
  cam.position.set(-Math.sin(h) * horiz, -Math.cos(h) * horiz, up).applyMatrix4(enu);
  cam.up.set(0, 0, 1).transformDirection(enu);
  cam.lookAt(new THREE.Vector3().setFromMatrixPosition(enu));
  cam.near = Math.max(5, v.dist * 0.01);
  cam.far = v.dist * 40 + 2e5;
  cam.updateProjectionMatrix();
  cam.updateMatrixWorld();
}

// ------------------------------------------------------------------ zips
function zipInfo(f) {
  const ring = f.geometry.type === 'Polygon' ? f.geometry.coordinates[0]
    : f.geometry.coordinates.reduce((a, p) => (p[0].length > a.length ? p[0] : a), []);
  // Centre: average of the outline points, weighted by edge length (steady for odd shapes).
  let sx = 0, sy = 0, sw = 0;
  for (let i = 1; i < ring.length; i++) {
    const [x0, y0] = ring[i - 1], [x1, y1] = ring[i];
    const w = Math.hypot(x1 - x0, y1 - y0);
    sx += (x0 + x1) / 2 * w; sy += (y0 + y1) / 2 * w; sw += w;
  }
  const lng = sx / sw, lat = sy / sw;
  const mx = 111320 * Math.cos(rad(lat)), my = 110540;
  let radius = 0;
  for (const [x, y] of ring) radius = Math.max(radius, Math.hypot((x - lng) * mx, (y - lat) * my));
  return { ...f.properties, ring, lat, lng, radius };
}

// The view that frames a zip nicely: far enough to see all of it, tilted for depth.
function viewFor(z) {
  const fit = z.radius / Math.tan(rad(camera.fov / 2)) / Math.min(1, camera.aspect * 0.9);
  return { lat: z.lat, lng: z.lng, alt: 0, dist: Math.max(900, fit * 1.05), heading: view.heading + 25, pitch: 50 };
}

// ------------------------------------------------------------------ border
// A glowing wall that follows the ground along the zip's outline, rising when you arrive.
const wallMaterial = new THREE.ShaderMaterial({
  uniforms: { uColor: { value: new THREE.Color(BORDER) }, uGrow: { value: 0 }, uTime: { value: 0 } },
  vertexShader: /* glsl */`
    attribute float vUp; attribute float vAlong;
    varying float fUp; varying float fAlong;
    void main() { fUp = vUp; fAlong = vAlong; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`,
  fragmentShader: /* glsl */`
    uniform vec3 uColor; uniform float uGrow; uniform float uTime;
    varying float fUp; varying float fAlong;
    void main() {
      float h = fUp / max(uGrow, 0.001);
      if (h > 1.0) discard;                                    // the wall rises as uGrow goes 0 -> 1
      float fade = pow(1.0 - h, 1.6);                          // bright at the ground, fading upward
      float base = smoothstep(0.08, 0.0, h) * 0.9;             // extra-bright line where it meets the ground
      float shimmer = 0.85 + 0.15 * sin(fAlong * 0.02 - uTime * 2.0);
      gl_FragColor = vec4(uColor, (fade * 0.8 + base * 1.3) * shimmer);
    }`,
  transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending,
});

const raycaster = new THREE.Raycaster();
raycaster.firstHitOnly = true;

// Height of the 3D city's surface (roofs, hills, ground) right under a point, by looking straight down.
function groundAt(lat, lng, fallback) {
  const g = tiles.group.matrixWorld;
  const top = WGS84_ELLIPSOID.getCartographicToPosition(rad(lat), rad(lng), 1500, new THREE.Vector3()).applyMatrix4(g);
  const low = WGS84_ELLIPSOID.getCartographicToPosition(rad(lat), rad(lng), -200, new THREE.Vector3()).applyMatrix4(g);
  raycaster.set(top, low.sub(top).normalize());
  raycaster.far = 1800;
  const hit = raycaster.intersectObject(tiles.group, true)[0];
  if (!hit) return fallback;
  return WGS84_ELLIPSOID.getPositionToCartographic(hit.point.clone().applyMatrix4(g.clone().invert()), {}).height;
}

function buildBorder(z) {
  if (border) { scene.remove(border); border.geometry.dispose(); border = null; }
  // Even spacing (~25 m) so the wall hugs hills instead of cutting through them.
  const pts = [];
  const mx = 111320 * Math.cos(rad(z.lat)), my = 110540;
  for (let i = 1; i < z.ring.length; i++) {
    const [x0, y0] = z.ring[i - 1], [x1, y1] = z.ring[i];
    const n = Math.max(1, Math.ceil(Math.hypot((x1 - x0) * mx, (y1 - y0) * my) / 25));
    for (let k = 0; k < n; k++) pts.push([lerp(x0, x1, k / n), lerp(y0, y1, k / n)]);
  }
  pts.push(pts[0]);
  // Ground height along the outline. Points over water or not yet loaded borrow their neighbour's.
  let last = 0;
  const heights = pts.map(([x, y]) => (last = groundAt(y, x, last)));
  // Skip roof-top spikes: use the lower of each point and its neighbours, so the wall sits on the street.
  const ground = heights.map((h, i) => Math.min(h, heights[Math.max(0, i - 1)], heights[Math.min(heights.length - 1, i + 1)]));

  const wallHeight = Math.min(260, Math.max(90, z.radius * 0.09));
  const g = tiles.group.matrixWorld;
  const origin = WGS84_ELLIPSOID.getCartographicToPosition(rad(z.lat), rad(z.lng), 0, new THREE.Vector3()).applyMatrix4(g);
  const pos = [], up = [], along = [], index = [];
  let dist = 0;
  pts.forEach(([x, y], i) => {
    if (i) dist += Math.hypot((x - pts[i - 1][0]) * mx, (y - pts[i - 1][1]) * my);
    for (const [h, u] of [[ground[i] - 8, 0], [ground[i] + wallHeight, 1]]) {
      const p = WGS84_ELLIPSOID.getCartographicToPosition(rad(y), rad(x), h, new THREE.Vector3()).applyMatrix4(g).sub(origin);
      pos.push(p.x, p.y, p.z); up.push(u); along.push(dist);
    }
    if (i) { const a = (i - 1) * 2; index.push(a, a + 1, a + 2, a + 1, a + 3, a + 2); }
  });
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));   // relative to the zip centre: no jitter
  geo.setAttribute('vUp', new THREE.Float32BufferAttribute(up, 1));
  geo.setAttribute('vAlong', new THREE.Float32BufferAttribute(along, 1));
  geo.setIndex(index);
  border = new THREE.Mesh(geo, wallMaterial);
  border.position.copy(origin);
  border.frustumCulled = false;
  border.renderOrder = 10;
  scene.add(border);
  wallMaterial.uniforms.uGrow.value = 0;
}

// ------------------------------------------------------------------ preloading
// Load everything the camera will see at `v` before going there.
function preload(v, onProgress) {
  aim(scout, v);
  tiles.setCamera(scout);
  tiles.setResolutionFromRenderer(scout, renderer);
  return new Promise((done) => {
    const started = performance.now();
    let calm = 0;
    (function check() {
      const p = tiles.loadProgress;
      onProgress?.(p);
      calm = p >= 1 ? calm + 1 : 0;
      // Finished (and stayed finished for a moment), or waited long enough: go anyway.
      if (calm > 8 || performance.now() - started > 9000) return done();
      setTimeout(check, 120);
    })();
  });
}
const stopScouting = () => tiles.deleteCamera(scout);

// ------------------------------------------------------------------ flights
function fly(to, ms = FLIGHT_MS) {
  return new Promise((done) => {
    const from = { ...view };
    // Gain a little height mid-way when travelling across town, like a real camera move.
    const apart = Math.hypot((to.lng - from.lng) * 88000, (to.lat - from.lat) * 111000);
    const hop = Math.min(1.2, apart / (from.dist + to.dist));
    flight = { from, to, start: performance.now(), ms, hop, done };
    orbiting = false;
    controls.enabled = false;
  });
}

function stepFlight(now) {
  const f = flight;
  const t = Math.min(1, (now - f.start) / f.ms), e = ease(t);
  view = {
    lat: lerp(f.from.lat, f.to.lat, e), lng: lerp(f.from.lng, f.to.lng, e), alt: lerp(f.from.alt || 0, f.to.alt || 0, e),
    dist: Math.exp(lerp(Math.log(f.from.dist), Math.log(f.to.dist), e)) * (1 + f.hop * Math.sin(Math.PI * e)),
    heading: lerpAngle(f.from.heading, f.to.heading, e),
    pitch: lerp(f.from.pitch, f.to.pitch, e) - 12 * f.hop * Math.sin(Math.PI * e),
  };
  if (t >= 1) { flight = null; f.done(); }
}

let busyToken = 0;
async function showZip(code) {
  const z = zips.get(code);
  if (!z) return false;
  const my = ++busyToken;
  $('zip').value = code;
  $('card').classList.add('out');
  $('go').disabled = true;
  if (border) wallMaterial.uniforms.uGrow.value = 0;
  const target = viewFor(z);
  $('busy').hidden = false;
  await preload(target, (p) => { $('busy').textContent = `Loading ${code}… ${Math.round(p * 100)}%`; });
  if (my !== busyToken) return true;
  $('busy').hidden = true;
  current = z;
  buildBorder(z);
  history.replaceState(null, '', '#' + code);
  await fly(target);
  if (my !== busyToken) return true;
  stopScouting();
  $('cardZip').textContent = z.zip;
  $('cardName').textContent = z.name;
  $('cardMeta').textContent = `${z.landKm2.toFixed(1)} km² of land · San Francisco, CA`;
  $('card').classList.remove('out');
  $('go').disabled = false;
  growBorder();
  orbiting = true;
  return true;
}

function growBorder() {
  const start = performance.now();
  (function rise(now) {
    const t = Math.min(1, (now - start) / 1400);
    wallMaterial.uniforms.uGrow.value = ease(t);
    if (t < 1) requestAnimationFrame(rise);
  })(start);
}

async function showCity() {
  const my = ++busyToken;
  $('card').classList.add('out');
  wallMaterial.uniforms.uGrow.value = 0;
  current = null;
  $('zip').value = '';
  history.replaceState(null, '', location.pathname);
  await fly({ ...CITY, alt: 0, heading: view.heading - 20 }, 4200);
  if (my === busyToken) { orbiting = true; $('go').disabled = false; }
}

// ------------------------------------------------------------------ loop
let last = performance.now();
function frame(now) {
  const dt = Math.min(0.1, (now - last) / 1000); last = now;
  if (flight) stepFlight(now);
  else if (orbiting) view.heading = (view.heading + dt * (current ? 2.2 : 1.2)) % 360;   // slow turn
  if (flight || orbiting) aim(camera, view);
  else controls.update();
  camera.updateMatrixWorld();
  wallMaterial.uniforms.uTime.value = now / 1000;
  tiles.setCamera(camera);
  tiles.setResolutionFromRenderer(camera, renderer);
  tiles.update();
  renderer.render(scene, camera);
  showCredits();
}

// Grabbing the map stops the slow turn and lets you look around freely.
renderer.domElement.addEventListener('pointerdown', () => {
  if (flight) return;
  orbiting = false;
  controls.enabled = true;
});
renderer.domElement.addEventListener('wheel', () => {
  if (flight) return;
  orbiting = false;
  controls.enabled = true;
}, { passive: true });

let lastCredits = '';
function showCredits() {
  const parts = [];
  for (const a of tiles.getAttributions()) {
    if (a.type === 'string') parts.push(a.value);
    else if (a.type === 'html') parts.push(new DOMParser().parseFromString(a.value, 'text/html').body.textContent);
  }
  const text = [...new Set(parts.map((s) => s.trim()).filter(Boolean))].join(' · ');
  if (text !== lastCredits) { lastCredits = text; $('credits').textContent = text; }
}

addEventListener('resize', () => {
  camera.aspect = innerWidth / innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(innerWidth, innerHeight);
});

// ------------------------------------------------------------------ search box
function flash(text) {
  $('msg').textContent = text;
  $('msg').hidden = false;
  $('search').classList.remove('shake'); void $('search').offsetWidth; $('search').classList.add('shake');
  clearTimeout(flash.t); flash.t = setTimeout(() => { $('msg').hidden = true; }, 3500);
}
$('search').addEventListener('submit', (e) => {
  e.preventDefault();
  const code = $('zip').value.trim();
  if (!/^\d{5}$/.test(code)) return flash('Enter a 5-digit zip code.');
  if (!zips.has(code)) return flash(`${code} isn't a San Francisco residential zip code.`);
  $('msg').hidden = true;
  $('zip').blur();
  showZip(code);
});
$('zip').addEventListener('input', () => { $('zip').value = $('zip').value.replace(/\D/g, '').slice(0, 5); });
$('overview').addEventListener('click', showCity);
addEventListener('keydown', (e) => { if (e.key === 'Escape' && current && !flight) showCity(); });
// Links like …/#94110 go straight to that zip (also when only the # part changes).
addEventListener('hashchange', () => { const z = location.hash.slice(1); if (tiles && zips.has(z) && z !== current?.zip) showZip(z); });

// ------------------------------------------------------------------ start
async function start() {
  const [{ token }, geo] = await Promise.all([
    fetch('/api/token').then((r) => r.json()).catch(() => ({})),
    fetch('./zips.json').then((r) => r.json()),
  ]);
  for (const f of geo.features) zips.set(f.properties.zip, zipInfo(f));
  for (const [code, z] of zips) {
    const o = document.createElement('option');
    o.value = code; o.label = z.name;
    $('zips').appendChild(o);
  }
  if (!token) { $('loadText').textContent = 'No Cesium token: add CESIUM_ION_TOKEN to zipmap/.env and restart.'; return; }

  tiles = new TilesRenderer();
  tiles.registerPlugin(new CesiumIonAuthPlugin({ apiToken: token, assetId: '2275207', autoRefreshToken: true }));
  tiles.registerPlugin(new GLTFExtensionsPlugin({ dracoLoader: new DRACOLoader().setDecoderPath('./vendor/three-addons/libs/draco/gltf/') }));
  tiles.registerPlugin(new TileCompressionPlugin());
  tiles.registerPlugin(new TilesFadePlugin());
  tiles.errorTarget = 14;
  tiles.group.rotation.x = -Math.PI / 2;   // the globe's "up" is Z; three.js uses Y
  tiles.group.updateMatrixWorld(true);
  scene.add(tiles.group);
  tiles.addEventListener('load-error', (e) => {
    if (!$('loading').classList.contains('done')) {
      const msg = String(e?.error?.message || e?.error || '');
      $('loadText').textContent = /40[13]/.test(msg) ? 'Cesium turned the token down. Check zipmap/.env.'
        : /429/.test(msg) ? 'Too many loads in the last minute. Wait a minute and reload.'
        : "Couldn't reach the 3D city. Check the internet connection and reload.";
    }
  });

  controls = new GlobeControls(scene, camera, renderer.domElement);
  controls.setEllipsoid(tiles.ellipsoid, tiles.group);
  controls.enableDamping = true;
  controls.enabled = false;

  // Open on the whole city, fully loaded before the curtain lifts.
  aim(camera, view);
  renderer.setAnimationLoop(frame);
  await preload(view, (p) => { $('loadBar').style.width = Math.round(p * 100) + '%'; });
  stopScouting();
  $('loading').classList.add('done');

  const fromLink = location.hash.slice(1);
  if (zips.has(fromLink)) setTimeout(() => showZip(fromLink), 900);
  else $('zip').focus();
}
start();

// For teammates wiring in the model: window.zipmap.show('94110'), window.zipmap.city(), window.zipmap.zips
window.zipmap = { show: showZip, city: showCity, get zips() { return [...zips.values()]; } };

