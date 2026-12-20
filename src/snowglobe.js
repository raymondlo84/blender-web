import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { RGBELoader } from 'three/addons/loaders/RGBELoader.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';

// ---------- boot log (DOM owner: inline script in snowglobe.html) ----------
const boot = (msg, err) => (window.__bootlog ? window.__bootlog(msg, err) : console.log(msg));

// ---------- device tier ----------
const IS_MOBILE = Math.min(innerWidth, innerHeight) < 700 || /iPhone|iPad|iPod/i.test(navigator.userAgent);
const qs = new URLSearchParams(location.search);
const FORCE_LITE = qs.has('lite');
const USE_COMPOSER = !FORCE_LITE; // full (bloom) version by default on every device; ?lite=1 opts out
boot(`three r${THREE.REVISION} · ${IS_MOBILE ? 'mobile' : 'desktop'} → ${USE_COMPOSER ? 'composer (full)' : 'lite'} · ${innerWidth}×${innerHeight}`);
if (qs.has('nolog')) { const bl = document.getElementById('bootlog'); if (bl) bl.style.display = 'none'; }

// ---------- renderer / scene / camera ----------
const app = document.getElementById('app');
const renderer = new THREE.WebGLRenderer({ antialias: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, IS_MOBILE ? 1.5 : 2));
renderer.setSize(innerWidth, innerHeight);
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.05;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
app.appendChild(renderer.domElement);
renderer.domElement.addEventListener('webglcontextlost', () => boot('WebGL context lost — reload the page', true));

const scene = new THREE.Scene();
scene.background = new THREE.Color(0x07060c);
scene.fog = new THREE.Fog(0x07060c, 11, 30);

const camera = new THREE.PerspectiveCamera(40, innerWidth / innerHeight, 0.1, 100);
camera.position.set(-0.8, 3.8, -9.6); // scene "front" (plaque/fence/stream) is blender +Y = three -Z

// ---------- environment: night HDRI ----------
const pmrem = new THREE.PMREMGenerator(renderer);
boot('hdri: fetching…');
const hdriWatch = setTimeout(() => boot('hdri: still waiting after 8s…', true), 8000);
new RGBELoader().load(
  'textures/night.hdr',
  (tex) => {
    clearTimeout(hdriWatch);
    boot('hdri: ok');
    tex.mapping = THREE.EquirectangularReflectionMapping;
    scene.environment = pmrem.fromEquirectangular(tex).texture;
    scene.environmentIntensity = 0.4;
    tex.dispose();
    pmrem.dispose();
  },
  undefined,
  () => {
    clearTimeout(hdriWatch);
    scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
    scene.environmentIntensity = 0.5;
    pmrem.dispose();
    boot('hdri: FAILED — fallback environment active', true);
  }
);

// ---------- light rig ----------
const key = new THREE.DirectionalLight(0xffd2a0, 1.6); // warm key
key.position.set(-4, 7, -5); // front-left of the new camera side
key.castShadow = true;
key.shadow.mapSize.set(IS_MOBILE ? 1024 : 2048, IS_MOBILE ? 1024 : 2048);
key.shadow.camera.left = key.shadow.camera.bottom = -6;
key.shadow.camera.right = key.shadow.camera.top = 6;
key.shadow.normalBias = 0.03;
key.shadow.bias = -0.0002;
scene.add(key);

const rim = new THREE.SpotLight(0x7fa8ff, 260, 26, 0.5, 0.6, 2); // cool rim, opposite camera
rim.position.set(4.5, 9.0, 5.5); // raised: top-down edge on the dome, not a rake across the snow
rim.target.position.set(0, 2.5, 0.3);
scene.add(rim);
scene.add(rim.target);

// interior glows — toggled by the lights switch (the product's "light up" feature)
const innerA = new THREE.PointLight(0xffb066, 2.2, 3.2, 2); // village heart
innerA.position.set(0, 2.5, 0.35);
scene.add(innerA);
const innerB = new THREE.PointLight(0xffc27a, 1.4, 2.6, 2); // church on the hill
innerB.position.set(0, 2.9, 1.15);
scene.add(innerB);

// ---------- controls ----------
const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.dampingFactor = 0.06;
controls.target.set(0, 2.3, -0.2);
controls.minDistance = 4.5;
controls.maxDistance = 18;
controls.maxPolarAngle = Math.PI / 2 - 0.03;
controls.autoRotate = true;
controls.autoRotateSpeed = 0.7;

document.getElementById('spin').addEventListener('click', (e) => {
  controls.autoRotate = !controls.autoRotate;
  e.currentTarget.innerHTML = `auto-spin: <b>${controls.autoRotate ? 'on' : 'off'}</b>`;
});

// ---------- composer (desktop; phones via ?bloom=1) ----------
let composer = null;
let bloom = null;
if (USE_COMPOSER) {
  const rt = new THREE.WebGLRenderTarget(innerWidth, innerHeight, {
    type: THREE.HalfFloatType,
    samples: IS_MOBILE ? 0 : 4,
  });
  composer = new EffectComposer(renderer, rt);
  composer.setPixelRatio(renderer.getPixelRatio());
  composer.setSize(innerWidth, innerHeight);
  composer.addPass(new RenderPass(scene, camera));
  bloom = new UnrealBloomPass(
    new THREE.Vector2(innerWidth * (IS_MOBILE ? 0.5 : 1), innerHeight * (IS_MOBILE ? 0.5 : 1)),
    0.28, 0.3, 1.0
  );
  composer.addPass(bloom);
  composer.addPass(new OutputPass());
}

// ---------- snow swirl shader (per-flake, seeded by COLOR_0) ----------
let snowMat = null;
function setupSnowSwirl(mesh) {
  if (!mesh.geometry.attributes.color) {
    boot('snow: no COLOR_0 attribute — flakes static', true);
    return;
  }
  const m = mesh.material;
  m.vertexColors = true;
  m.onBeforeCompile = (shader) => {
    shader.uniforms.uTime = { value: 0 };
    shader.uniforms.uAgit = { value: 0.12 };
    shader.vertexShader = 'uniform float uTime;\nuniform float uAgit;\n' + shader.vertexShader;
    // Blender encoded per-flake seed/phase in a narrow near-white color band
    shader.vertexShader = shader.vertexShader.replace(
      '#include <begin_vertex>',
      `#include <begin_vertex>
       float seed = clamp((color.r - 0.86) / 0.14, 0.0, 1.0);
       float ph = clamp((color.g - 0.88) / 0.12, 0.0, 1.0) * 6.2831853;
       float spin = uAgit * uTime * (0.35 + seed * 0.75);
       vec2 c = vec2(0.0, 0.55);            // globe axis in world xz
       vec2 rel = position.xz - c;
       float cs = cos(spin), sn = sin(spin);
       vec2 sw = vec2(cs * rel.x - sn * rel.y, sn * rel.x + cs * rel.y) + c;
       float blend = clamp(uAgit * 1.4, 0.0, 1.0);
       transformed.xz = mix(position.xz, sw, blend);
       transformed.y += uAgit * (0.30 * sin(uTime * (0.7 + seed * 1.6) + ph)
                               + 0.06 * sin(uTime * 2.1 + ph * 2.0));`
    );
    m.userData.shader = shader;
  };
  m.customProgramCacheKey = () => 'globe-snow-swirl';
  snowMat = m;
}

// ---------- load the globe ----------
const clock = new THREE.Clock();
const selectables = [];
const selectedLabel = document.getElementById('selected');
const trainGroups = {};
const wobbleParts = [];
const glowMats = new Set();

function finishLoading() {
  const el = document.getElementById('loading');
  el.style.opacity = '0';
  setTimeout(() => el.remove(), 450);
}

boot('glb: fetching…');
const glbWatch = setTimeout(() => boot('glb: still waiting after 15s — network?', true), 15000);
let glbPct = -1;
let glbReady = false;
new GLTFLoader().load(
  'models/snow-globe.glb',
  (gltf) => {
    clearTimeout(glbWatch);
    scene.add(gltf.scene);
    let n = 0;
    gltf.scene.traverse((o) => {
      if (/^Train_(Locomotive|Tender|Car_[12])$/.test(o.name)) { trainGroups[o.name] = o; o.scale.setScalar(1.15); }
      if (!o.isMesh) return;
      n++;
      const nm = o.name;
      const isGlass = /glass/i.test(nm);
      o.castShadow = !isGlass;      // glass must not cast an opaque shadow
      o.receiveShadow = !isGlass;
      if (/window|string.?light/i.test(nm) && o.material && o.material.emissive) glowMats.add(o.material);
      if (/globe.?snow/i.test(nm)) setupSnowSwirl(o);
      if (/^(Glass_Globe|Star_Topper|Topper_Finial)$/.test(nm)) wobbleParts.push({ o, base: o.position.clone() });
      o.userData.rootName = nm;
      if (!isGlass) selectables.push(o);  // the dome is transparent — don't let it block taps to the village inside
    });
    boot(`glb: ok — ${n} meshes · trains ${Object.keys(trainGroups).length}/4 · glow mats ${glowMats.size} · snow ${snowMat ? 'animated' : 'static'}`);
    glbReady = true;
    finishLoading();
  },
  (ev) => {
    if (!ev.total) return;
    const p = Math.round((ev.loaded / ev.total) * 100);
    const el = document.getElementById('loading');
    if (el) el.textContent = `loading snow globe… ${p}%`;
    if (p - glbPct >= 25) { glbPct = p; boot(`glb: ${p}%`); }
  },
  () => {
    clearTimeout(glbWatch);
    boot('glb: FAILED', true);
    finishLoading();
  }
);

// ---------- train path: the track ellipse, arc-length parameterized ----------
// Blender track (cx=0, cy=0.15, rx=2.85, rz=1.95) → three: z = -0.15 - 1.95·sinθ
const RX = 2.85, RZ = 1.95, CZ = -0.15, Y_TRACK = 0.655;
const pathPoint = (t) => new THREE.Vector3(RX * Math.cos(t), Y_TRACK, CZ - RZ * Math.sin(t));
const NS = 512;
const arcT = [];
const arcS = [0];
{
  let prev = pathPoint(0);
  for (let i = 1; i <= NS; i++) {
    const t = (i / NS) * 2 * Math.PI;
    const p = pathPoint(t);
    arcS.push(arcS[i - 1] + p.distanceTo(prev));
    arcT.push(t);
    prev = p;
  }
}
const ARC_TOTAL = arcS[NS];
function thetaAtArc(a) {
  a = ((a % ARC_TOTAL) + ARC_TOTAL) % ARC_TOTAL;
  let lo = 0, hi = NS;
  while (lo < hi) { const mid = (lo + hi) >> 1; if (arcS[mid] < a) lo = mid + 1; else hi = mid; }
  const i = Math.max(1, lo);
  const f = arcS[i] > arcS[i - 1] ? (a - arcS[i - 1]) / (arcS[i] - arcS[i - 1]) : 0;
  return arcT[i - 1] + f * (arcT[i] - arcT[i - 1]);
}
const TRAIN_ORDER = ['Train_Locomotive', 'Train_Tender', 'Train_Car_1', 'Train_Car_2']; // glTF keeps underscores
const TRAIN_OFFSETS = [0, 0.36, 0.68, 1.02]; // arc-length behind the loco (cars are centred in their groups; spacing rides the curve)
let locArc = 2.0;
function updateTrains(dt) {
  locArc = (locArc + dt * 0.68) % ARC_TOTAL; // ~22s per lap
  for (let k = 0; k < TRAIN_ORDER.length; k++) {
    const g = trainGroups[TRAIN_ORDER[k]];
    if (!g) continue;
    const th = thetaAtArc(locArc - TRAIN_OFFSETS[k]);
    g.position.copy(pathPoint(th));
    const tx = -RX * Math.sin(th), tz = -RZ * Math.cos(th);
    g.rotation.y = Math.atan2(-tz, tx); // model faces +X in Blender
  }
}

// ---------- shake + lights UI ----------
let shakeStart = -99;
function shake() { shakeStart = clock.elapsedTime; }
document.getElementById('shake').addEventListener('click', shake);

let lightsOn = true;
document.getElementById('lights').addEventListener('click', (e) => {
  lightsOn = !lightsOn;
  for (const m of glowMats) {
    if (m.userData.baseEmissive === undefined) m.userData.baseEmissive = m.emissiveIntensity;
    m.emissiveIntensity = lightsOn ? m.userData.baseEmissive : 0.02;
  }
  innerA.intensity = lightsOn ? 5 : 0;
  innerB.intensity = lightsOn ? 3 : 0;
  e.currentTarget.innerHTML = `lights: <b>${lightsOn ? 'on' : 'off'}</b>`;
});

// ---------- tap: select object; double-tap: shake ----------
const raycaster = new THREE.Raycaster();
const pointer = new THREE.Vector2();
let downAt = null;
let lastTap = null;

renderer.domElement.addEventListener('pointerdown', (e) => { downAt = [e.clientX, e.clientY]; });
renderer.domElement.addEventListener('pointerup', (e) => {
  if (!downAt || Math.hypot(e.clientX - downAt[0], e.clientY - downAt[1]) > 6) return; // drag
  const now = performance.now();
  if (lastTap && now - lastTap.t < 350 && Math.hypot(e.clientX - lastTap.x, e.clientY - lastTap.y) < 40) {
    shake();
    lastTap = null;
    return;
  }
  lastTap = { t: now, x: e.clientX, y: e.clientY };
  pointer.set((e.clientX / innerWidth) * 2 - 1, -(e.clientY / innerHeight) * 2 + 1);
  raycaster.setFromCamera(pointer, camera);
  const hit = raycaster.intersectObjects(selectables, false)[0];
  selectedLabel.innerHTML = hit ? `selected: <b>${hit.object.userData.rootName}</b>` : 'selected: <b>—</b>';
  if (hit) {
    hit.object.material = hit.object.material.clone();
    hit.object.material.emissive = new THREE.Color(0x2266aa);
    hit.object.material.emissiveIntensity = 0.6;
  }
});

// ---------- dev/test hook ----------
window.__demo = { scene, camera, renderer, controls, selectables, composer, bloom, trainGroups, isMobile: IS_MOBILE, useComposer: USE_COMPOSER };

// ---------- loop ----------
const _size = new THREE.Vector2();
function onResize() {
  const w = Math.round(innerWidth), h = Math.round(innerHeight);
  renderer.getSize(_size);
  if (Math.round(_size.x) === w && Math.round(_size.y) === h) return;
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
  renderer.setSize(w, h);
  if (composer) composer.setSize(w, h);
}
addEventListener('resize', onResize);
addEventListener('orientationchange', () => setTimeout(onResize, 250));
if (window.visualViewport) window.visualViewport.addEventListener('resize', onResize);
new ResizeObserver(onResize).observe(app);

let firstFrame = false;
let composerChecked = false;
renderer.setAnimationLoop(() => {
  const dt = Math.min(clock.getDelta(), 0.1);
  const t = clock.elapsedTime;
  controls.update();
  updateTrains(dt);

  // agitation: gentle pump swirl by default, spike on shake, decay back
  const ds = t - shakeStart;
  let agit = 0.12;
  if (ds >= 0 && ds < 1.1) agit = 0.12 + 0.88 * Math.min(1, ds / 0.3);
  else if (ds >= 1.1 && ds < 3.3) agit = 1 - 0.88 * ((ds - 1.1) / 2.2);
  if (snowMat && snowMat.userData.shader) {
    snowMat.userData.shader.uniforms.uTime.value = t;
    snowMat.userData.shader.uniforms.uAgit.value = agit;
  }
  // glass/topper wobble while agitated
  for (const w of wobbleParts) {
    w.o.position.x = w.base.x + Math.sin(t * 23) * 0.012 * agit;
    w.o.position.z = w.base.z + Math.cos(t * 19) * 0.012 * agit;
  }

  if (composer) composer.render();
  else renderer.render(scene, camera);
  if (!firstFrame) { firstFrame = true; boot('first frame rendered'); }
  // one-time safety net: once the scene has content, confirm the bloom
  // composer isn't returning a black frame (iOS half-float framebuffer
  // failure mode). If it is, drop permanently to the lite path.
  if (composer && glbReady && !composerChecked) {
    composerChecked = true;
    try {
      const gl = renderer.getContext();
      gl.bindFramebuffer(gl.FRAMEBUFFER, null);
      const px = new Uint8Array(4);
      const w = gl.drawingBufferWidth, h = gl.drawingBufferHeight;
      let lit = false;
      for (const [fx, fy] of [[0.5, 0.5], [0.5, 0.42], [0.45, 0.53], [0.55, 0.53], [0.5, 0.6]]) {
        gl.readPixels((w * fx) | 0, (h * fy) | 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px);
        if (px[0] + px[1] + px[2] > 60) { lit = true; break; }
      }
      if (!lit) { boot('bloom returned a black frame — falling back to lite', true); composer = null; }
      else boot('bloom verified ✓');
    } catch (e) { boot('bloom check failed — lite path: ' + e.message, true); composer = null; }
  }
});
setTimeout(() => { if (!firstFrame) boot('no first frame after 6s — render/shader stall?', true); }, 6000);