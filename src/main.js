import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { RGBELoader } from 'three/addons/loaders/RGBELoader.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';

// ---------- boot log (DOM owner is the inline script in index.html) ----------
const boot = (msg, err) => (window.__bootlog ? window.__bootlog(msg, err) : console.log(msg));
const showErr = (msg) => boot(msg, 'err');

// ---------- device tier ----------
const IS_MOBILE = Math.min(innerWidth, innerHeight) < 700 || /iPhone|iPad|iPod/i.test(navigator.userAgent);
const qs = new URLSearchParams(location.search);
const FORCE_LITE = qs.has('lite');
// Full (bloom) version by default on every device. The HalfFloat composer RT is an
// iOS framebuffer risk, so a one-time post-load check samples the rendered frame and
// drops permanently to the lite path if bloom ever returns black. ?lite=1 opts out.
const USE_COMPOSER = !FORCE_LITE;
boot(`three r${THREE.REVISION} · ${IS_MOBILE ? 'mobile' : 'desktop'} → ${USE_COMPOSER ? 'composer (full)' : 'lite'} · ${innerWidth}×${innerHeight} dpr${(window.devicePixelRatio || 1).toFixed(1)}`);
if (qs.has('nolog')) { const bl = document.getElementById('bootlog'); if (bl) bl.style.display = 'none'; }

// ---------- renderer / scene / camera ----------
const app = document.getElementById('app');
const renderer = new THREE.WebGLRenderer({ antialias: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, IS_MOBILE ? 1.5 : 2));
renderer.setSize(innerWidth, innerHeight);
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.0;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
app.appendChild(renderer.domElement);
renderer.domElement.addEventListener('webglcontextlost', () => showErr('WebGL context lost — reload the page'));

const scene = new THREE.Scene();
scene.background = new THREE.Color(0x060a12);
scene.fog = new THREE.Fog(0x060a12, 12, 34);

const camera = new THREE.PerspectiveCamera(45, innerWidth / innerHeight, 0.1, 100);
camera.position.set(5.5, 4.2, 8.5);

// ---------- environment: night HDRI (Poly Haven, CC0) through PMREM ----------
// glTF carries no world lighting — the env map IS the ambient + reflection source.
const pmrem = new THREE.PMREMGenerator(renderer);
boot('hdri: fetching…');
const hdriWatch = setTimeout(() => boot('hdri: still waiting after 8s…', 'err'), 8000);
new RGBELoader().load(
  'textures/night.hdr',
  (tex) => {
    clearTimeout(hdriWatch);
    boot('hdri: ok');
    tex.mapping = THREE.EquirectangularReflectionMapping;
    scene.environment = pmrem.fromEquirectangular(tex).texture;
    scene.environmentIntensity = 0.75;
    tex.dispose();
    pmrem.dispose();
  },
  undefined,
  () => {
    clearTimeout(hdriWatch);
    // HDRI unreachable — procedural studio env so PBR materials are never env-less
    scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
    scene.environmentIntensity = 0.5;
    pmrem.dispose();
    boot('hdri: FAILED — fallback environment active', 'err');
  }
);

// ---------- light rig: warm key + cool moon rim + practical glows ----------
const key = new THREE.DirectionalLight(0xffd2a0, 1.2); // warm "window light"
key.position.set(-3.5, 6.5, 5.5);
key.castShadow = true;
key.shadow.mapSize.set(IS_MOBILE ? 1024 : 2048, IS_MOBILE ? 1024 : 2048);
key.shadow.camera.left = key.shadow.camera.bottom = -8;
key.shadow.camera.right = key.shadow.camera.top = 8;
key.shadow.normalBias = 0.03;   // prevents acne on the curved snow/tiers
key.shadow.bias = -0.0002;
scene.add(key);

// cool moon SPOT: localized cone on the tree = edge separation without flooding the snow
const rim = new THREE.SpotLight(0x7fa8ff, 800, 24, 0.5, 0.6, 2);
rim.position.set(-4.9, 5.5, -7.6); // opposite the camera => cool crescent on the left silhouette
rim.target.position.set(0, 2.5, 0);
scene.add(rim);
scene.add(rim.target);

const fireGlow = new THREE.PointLight(0xffb46b, 16, 6.5, 2); // low warm campfire pool, front-left
fireGlow.position.set(-1.4, 0.8, 1.6);
scene.add(fireGlow);

const starGlow = new THREE.PointLight(0xffd9a0, 3, 3.5, 2); // shimmer under the star
starGlow.position.set(0, 4.75, 0.25);
scene.add(starGlow);

// ---------- controls ----------
const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.dampingFactor = 0.06;
controls.target.set(0, 2.1, 0);
controls.minDistance = 3.0;
controls.maxDistance = 20;
controls.maxPolarAngle = Math.PI / 2 - 0.02;
controls.autoRotate = true;
controls.autoRotateSpeed = 0.8;

document.getElementById('spin').addEventListener('click', (e) => {
  controls.autoRotate = !controls.autoRotate;
  e.currentTarget.innerHTML = `auto-spin: <b>${controls.autoRotate ? 'on' : 'off'}</b>`;
});

// ---------- post-processing: HDR threshold bloom (desktop; phones via ?bloom=1) ----------
// HalfFloat RT keeps emissive > 1 intact until bloom sees it (8-bit buffers clamp it).
// Threshold 1.0 => only true emitters (bulbs, star) glow; lit surfaces never bloom.
// MSAA samples are desktop-only: half-float + multisample RTs are an iOS framebuffer risk.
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
    0.35, // strength
    0.3,  // radius — tight halo keeps the star's shape readable
    1.0   // threshold: HDR emitters only
  );
  composer.addPass(bloom);
  composer.addPass(new OutputPass());
}

// ---------- load the Blender asset ----------
const selectables = [];
const selectedLabel = document.getElementById('selected');

function finishLoading() {
  const el = document.getElementById('loading');
  el.style.opacity = '0';
  setTimeout(() => el.remove(), 450);
}

function registerSelectable(root, name) {
  root.traverse((o) => {
    if (o.isMesh) {
      o.userData.rootName = name || o.name || 'object';
      o.castShadow = !/fairy/i.test(o.name);   // tiny bulbs would speckle the shadow map
      selectables.push(o);
    }
  });
}

boot('glb: fetching…');
const glbWatch = setTimeout(() => boot('glb: still waiting after 15s — network?', 'err'), 15000);
let glbPct = -1;
let glbReady = false;
new GLTFLoader().load(
  'models/scene.glb',
  (gltf) => {
    clearTimeout(glbWatch);
    scene.add(gltf.scene);
    gltf.scene.traverse((o) => {
      if (o.isMesh) o.receiveShadow = true; // real shadows land on the snow itself
    });
    registerSelectable(gltf.scene);
    boot(`glb: ok — ${selectables.length} objects`);
    glbReady = true;
    finishLoading();
  },
  (ev) => {
    if (!ev.total) return;
    const p = Math.round((ev.loaded / ev.total) * 100);
    const el = document.getElementById('loading');
    if (el) el.textContent = `loading scene… ${p}%`;
    if (p - glbPct >= 25) { glbPct = p; boot(`glb: ${p}%`); }
  },
  () => {
    clearTimeout(glbWatch);
    boot('glb: FAILED — placeholder shown', 'err');
    // no GLB — placeholder so the page still works before Blender exports
    const hero = new THREE.Mesh(
      new THREE.TorusKnotGeometry(1, 0.32, 220, 36),
      new THREE.MeshStandardMaterial({ color: 0x7dd3fc, metalness: 0.55, roughness: 0.25 })
    );
    hero.position.y = 1.6;
    scene.add(hero);
    registerSelectable(hero, 'placeholder (export a GLB from Blender!)');
    finishLoading();
  }
);

// ---------- click / tap interaction ----------
const raycaster = new THREE.Raycaster();
const pointer = new THREE.Vector2();
let downAt = null;

renderer.domElement.addEventListener('pointerdown', (e) => { downAt = [e.clientX, e.clientY]; });
renderer.domElement.addEventListener('pointerup', (e) => {
  if (!downAt || Math.hypot(e.clientX - downAt[0], e.clientY - downAt[1]) > 6) return; // was a drag
  pointer.set((e.clientX / innerWidth) * 2 - 1, -(e.clientY / innerHeight) * 2 + 1);
  raycaster.setFromCamera(pointer, camera);
  const hit = raycaster.intersectObjects(selectables, false)[0];
  selectedLabel.innerHTML = hit
    ? `selected: <b>${hit.object.userData.rootName}</b>`
    : 'selected: <b>—</b>';
  if (hit) {
    hit.object.material = hit.object.material.clone();
    hit.object.material.emissive = new THREE.Color(0x2266aa);
    hit.object.material.emissiveIntensity = 0.6;
  }
});

// ---------- dev/test hook (used by automated checks; harmless otherwise) ----------
window.__demo = { scene, camera, renderer, controls, selectables, composer, bloom, isMobile: IS_MOBILE, useComposer: USE_COMPOSER };

// ---------- loop ----------
// iOS Safari resync pattern (proven in xmas-tree-demo b3): toolbar collapse / pinch can
// change the VISUAL viewport without firing window.resize — listen to all signals,
// short-circuit same-size calls to avoid churn.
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
  controls.update();
  if (composer) composer.render();
  else renderer.render(scene, camera);
  if (!firstFrame) { firstFrame = true; boot('first frame rendered'); }
  // one-time safety net: once the scene has content, confirm the bloom
  // composer isn't returning a black frame (iOS half-float failure mode).
  // If it is, drop permanently to the lite path.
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
      if (!lit) { boot('bloom returned a black frame — falling back to lite', 'err'); composer = null; }
      else boot('bloom verified ✓');
    } catch (e) { boot('bloom check failed — lite path: ' + e.message, 'err'); composer = null; }
  }
});
setTimeout(() => { if (!firstFrame) boot('no first frame after 6s — render/shader stall?', 'err'); }, 6000);