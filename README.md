# Blender → Web: Interactive Christmas Scene

A procedural Christmas tree built in **Blender**, exported as **glTF**, and rendered in the
browser with **three.js** — orbit, tap objects, and a night-lighting rig verified on iPhone.

```
Blender (headless bpy)           glTF 2.0                 three.js viewer
tools/make_xmas_tree.py   →   public/models/scene.glb  →  src/main.js
  noise-displaced tiers         80K polys · 2.6 MB         HDRI env + 4-light rig
  raycast-placed ornaments      Y-up coordinate fix        HDR threshold bloom
  named for the click HUD                                iOS-safe mobile path
```

## What's in the scene
- **7-tier pine tree** — cones displaced with Perlin noise for organic, drooping branch rims
- **Gold star topper** — extruded five-point star, oriented toward the web camera (glTF is
  Y-up: a three.js camera at `(x, y, z)` is blender `(x, −z, y)` — aiming at raw coords
  renders the star edge-on)
- **12 ornaments** (Ruby → Copper) — ray-cast onto the *actual displaced foliage* so they sit
  in the needles instead of floating
- **70 fairy lights** merged into one mesh (draw-call friendly, excluded from shadow casting)
- **Gold tinsel garland**, **5 wrapped gifts**, **tree skirt**, **snow ground**
- Every interactive object is **named in Blender** — names survive export and drive the
  tap-to-select HUD

## Lighting (verified night rig)
- **Night HDRI** (Poly Haven, CC0 — `public/textures/night.hdr`) through PMREM. glTF carries
  no world lighting; the environment map *is* the ambient + reflection source.
- **Warm key** (shadow-casting, normalBias-tuned) + **cool spot rim** from opposite the camera
  (a directional rim floods the ground; a spot keeps it localized) + **warm practical**
  pooling on the snow + star accent.
- **HDR threshold bloom**: EffectComposer on an explicit `HalfFloatType` render target,
  `UnrealBloomPass(strength 0.35, radius 0.3, threshold 1.0)` — only true emitters glow.
- ACES tone mapping; night-snow albedo kept dark-cool (near-white albedo reads as a daylight
  studio floor and kills the mood).

## Mobile / iOS notes
- Phones default to a **lite path** (direct render, no composer): HalfFloat + MSAA render
  targets are a known iOS-WebGL framebuffer-incomplete risk → whole-screen black.
- **`?bloom=1`** opts a phone into half-res bloom (MSAA off).
- **Boot log** (bottom-right panel) timestamps every startup stage — html → module → HDRI →
  GLB (with %) → first frame — with stall watchdogs and red error lines. It's an inline
  script, so it works even if the ES module never loads.
- `Cache-Control: no-store` on every response (Vite plugin in `vite.config.js`) — Safari
  caches aggressively and stale modules masquerade as broken fixes.

## Run it

```bash
npm install
npm run dev       # http://localhost:5173 — binds 0.0.0.0, reachable on your tailnet
```

## Regenerate the scene

```bash
blender --background --python tools/make_xmas_tree.py
# overwrites public/models/scene.glb — the viewer picks it up on reload
```

Tested with Blender 4.0.2 (headless). `tools/make_scene.py` is the earlier gallery demo,
superseded by the Christmas scene.

## Layout

```
index.html                    page shell + inline boot log
src/main.js                   viewer: light rig, bloom, tap interaction, iOS resize resync
tools/make_xmas_tree.py       headless bpy scene generator (the real one)
tools/make_scene.py           first gallery demo (historical)
public/models/scene.glb       exported scene — 55 named objects
public/textures/night.hdr     Poly Haven "satara night", CC0
```