import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';

const boot = (msg, err) => (window.__bootlog ? window.__bootlog(msg, err) : console.log(msg));

const IS_MOBILE = Math.min(innerWidth, innerHeight) < 700 || /iPhone|iPad|iPod/i.test(navigator.userAgent);
const qs = new URLSearchParams(location.search);
boot(`three r${THREE.REVISION} · ${IS_MOBILE ? 'mobile' : 'desktop'} · ${innerWidth}×${innerHeight}`);
if (qs.has('nolog')) { const bl = document.getElementById('bootlog'); if (bl) bl.style.display = 'none'; }

// ---------- renderer / scene / camera ----------
const app = document.getElementById('app');
const renderer = new THREE.WebGLRenderer({ antialias: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, IS_MOBILE ? 1.5 : 2));
renderer.setSize(innerWidth, innerHeight);
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.05;
app.appendChild(renderer.domElement);
renderer.domElement.addEventListener('webglcontextlost', () => boot('WebGL context lost — reload the page', true));

const scene = new THREE.Scene();
scene.background = new THREE.Color(0x0a0c12);

const camera = new THREE.PerspectiveCamera(38, innerWidth / innerHeight, 0.1, 200);
// glTF is Y-up: blender (x,y,z) → three (x,z,−y). Banner faces blender −Y → three +Z.
// Low-front angle: the band sits LOW now (glTF y 1.3-2.4), so the sight-line to the
// train (y 2.3-5.2) crosses the glass ABOVE the band — full train on first load.
camera.position.set(0, 2.6, 14.2);

// ---------- environment: studio room IBL ----------
const pmrem = new THREE.PMREMGenerator(renderer);
scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
scene.environmentIntensity = 0.85;
boot('environment ready');

// ---------- lights (kept in code; glTF carries none) ----------
const key = new THREE.DirectionalLight(0xfff1e0, 2.1);
key.position.set(-6, 9, 8);
scene.add(key);
const rim = new THREE.DirectionalLight(0xdfe8ff, 1.3);
rim.position.set(4, 6, -9);
scene.add(rim);
const fill = new THREE.DirectionalLight(0xffffff, 0.5);
fill.position.set(7, 2, 6);
scene.add(fill);

// ---------- controls ----------
const controls = new OrbitControls(camera, renderer.domElement);
controls.target.set(0, 3.8, 0);
controls.enableDamping = true;
controls.dampingFactor = 0.06;
controls.minDistance = 4;
controls.maxDistance = 30;
controls.autoRotate = true;
controls.autoRotateSpeed = 1.1;
controls.update();

const spinBtn = document.getElementById('spin');
spinBtn.addEventListener('click', () => {
  controls.autoRotate = !controls.autoRotate;
  spinBtn.innerHTML = `auto-spin: <b>${controls.autoRotate ? 'on' : 'off'}</b>`;
});

// ---------- load the ornament ----------
const loading = document.getElementById('loading');
const selectedEl = document.getElementById('selected');
let selectable = [];

new GLTFLoader().load(
  'models/ornament.glb',
  (gltf) => {
    scene.add(gltf.scene);
    const names = [];
    gltf.scene.traverse((o) => {
      if (o.isMesh) {
        names.push(o.name);
        const mats = Array.isArray(o.material) ? o.material : [o.material];
        for (const m of mats) {
          if (m.name && /glass/i.test(m.name)) {
            // Additive "game glass": near-black base adds no diffuse, the interior
            // stays bright, and env/specular highlights ADD as streaks. (Plain alpha
            // multiplies specular by opacity too — at 0.12 there are no reflections.)
            m.depthWrite = false;
            m.transparent = true;
            m.blending = THREE.AdditiveBlending;
            m.opacity = 0.85;
            m.color.setHex(0x10151f);      // faint cool tint — reads as glass, not void
            m.roughness = 0.08;
            m.envMapIntensity = 3.0;
            m.side = THREE.FrontSide;
            o.renderOrder = 1;             // glass before decal (shared bbox center →
          }                                // distance sort is indeterminate)
          if (m.name && /velvet/i.test(m.name)) {
            m.sheen = 0.0;                 // IBL sheen whitens the red into salmon
            m.color.setRGB(0.20, 0.010, 0.022);  // GLB ships linear 0.38 — ACES turns
          }                                // that coral; deepen for a true crimson
          if (m.name && /print/i.test(m.name)) o.renderOrder = 2;
        }
        // transparent shells must not swallow taps meant for the interior
        const isShell = mats.some((m) => m.name && /glass/i.test(m.name));
        if (!isShell) selectable.push(o);
      }
    });
    boot(`ornament loaded · ${names.length} meshes`);
    loading.style.opacity = '0';
    setTimeout(() => loading.remove(), 450);
    window.__ornament = { scene, camera, controls, names, selectable };
  },
  (ev) => { if (ev.total) boot(`glb ${Math.round((ev.loaded / ev.total) * 100)}%`); },
  (err) => { boot('GLB LOAD FAILED: ' + err.message, true); loading.textContent = 'failed to load ornament.glb'; }
);

// ---------- tap to select (click without drag) ----------
const ray = new THREE.Raycaster();
const ptr = new THREE.Vector2();
let downAt = null;
renderer.domElement.addEventListener('pointerdown', (e) => { downAt = [e.clientX, e.clientY]; });
renderer.domElement.addEventListener('pointerup', (e) => {
  if (!downAt) return;
  const moved = Math.hypot(e.clientX - downAt[0], e.clientY - downAt[1]);
  downAt = null;
  if (moved > 8 || !selectable.length) return;
  ptr.set((e.clientX / innerWidth) * 2 - 1, -(e.clientY / innerHeight) * 2 + 1);
  ray.setFromCamera(ptr, camera);
  const hits = ray.intersectObjects(selectable, false);
  selectedEl.innerHTML = `selected: <b>${hits.length ? hits[0].object.name.replace(/_/g, ' ') : '—'}</b>`;
});

// ---------- resize (iOS toolbar-collapse safe) ----------
function resync() {
  const w = innerWidth, h = innerHeight;
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
  renderer.setSize(w, h);
}
window.addEventListener('resize', resync);
if (window.visualViewport) window.visualViewport.addEventListener('resize', resync);
new ResizeObserver(resync).observe(document.body);

// ---------- animate ----------
renderer.setAnimationLoop(() => {
  controls.update();
  renderer.render(scene, camera);
});
boot('first frame scheduled');