# Blender → Web: Interactive Holiday Scenes

Three procedural scenes **modeled in Blender**, exported as **glTF**, and rendered in the browser
with **three.js** — orbit, tap, and a night-lighting rig does the rest. All verified on iPhone
over Tailscale. **Blender 4.0.2 (headless) · three.js r187 · Vite 8.4.4**

## ❄ Snow Globe — "Journey Home for the Holidays"

A Thomas Kinkade–style light-up holiday snow globe: oval wood base with an engraved gold plaque,
a glass dome over a lit village (church steeple + cottages), a running green/red steam train on a
track that ducks through wreathed tunnel portals, snowman, fence, frozen stream, and soft snow
that **swirls when you shake it**.

![Snow globe](docs/screenshots/sg_hero.jpg)

| | |
|---|---|
| ![Plaque](docs/screenshots/sg_plaque.jpg) | ![Train](docs/screenshots/sg_train.jpg) |
| **Engraved plaque** — legible up close | **The train runs** — four glTF groups animated along the track ellipse web-side |
| ![Mobile](docs/screenshots/sg_mobile.jpg) | **Interactions** — drag to orbit · pinch to zoom · **tap** the village · **double-tap** or ❄ to shake · **lights** toggles the interior glow |

**How it works:** `tools/make_snow_globe.py` (headless bpy) → `public/models/snow-globe.glb`
(124 meshes); viewer `src/snowglobe.js` + `snowglobe.html` (multi-page Vite build). The snow
swirl is a vertex-shader injection seeded per-flake via `COLOR_0` — one uniform seed per flake so
each translates rigidly instead of tearing apart; dome/star/finial wobble on shake; the cool rim
light sits top-down so it edges the glass without raking the snow into a bloom flare.

## 🎀 Glass Ornament — "Happy Holidays 2026"

A retail product photo reconstructed in 3D, then **fact-checked frame-by-frame against the
customer video** (16 sharp-frame passes + photo tie-breaks): a clear teardrop/onion blown-glass
bell with a red velvet bow at the neck (no metal cap — ribbon tied directly on the glass; hanger
loop threaded through the mouth, two V-cut tails draping over the shoulders), a full-wrap green
print band reading **HAPPY HOLIDAYS** in red serif with **2026** in green *below* it on the clear
glass (video frames disagreed on this — the sharp photo settled it), and a **printed** row of
lantern motifs on a thin line across the shoulder (teal cage lantern, red square lantern with
white panel, oil lamp, red tag — flat decals per the photo, not 3D objects). The interior is a
molded 3D diorama: snow fill, a green trolley with cream side band, red trim and rear stack, on
red spoked wheels — a Santa-hatted mouse figure driving, a second red figure behind, gifts and a
sack — plus poinsettia clusters.

| | |
|---|---|
| ![Ornament hero](docs/screenshots/orn_hero.jpg) | ![Ornament interior](docs/screenshots/orn_close.jpg) |
| **Hero** — Cycles transmission glass, printed band facing camera | **Interior close-up** — trolley, figure, "2026" print through the glass |

**How it works:** `tools/make_ornament_textures.py` (system python3 + PIL) draws two print
textures — the band + "2026" decal (banner green/red *sampled from the reference photo*) and the
shoulder lantern-row icons — then `tools/make_ornament.py`
(headless bpy) revolves the glass profile, sweeps every ribbon piece as a rectangular-section
strip along Catmull-Rom paths (V-cut tail ends included), and exports
`public/models/ornament.glb` (96 named meshes, ~35.4K polys, ~1.6 MB). Viewer:
`src/ornament.js` + `ornament.html`.

**Two glass recipes, one model:** Cycles renders with real transmission (IOR 1.45, solidified
walls, refractive caustics ON so the key light actually reaches the diorama); the GLB export
swaps in this project's proven alpha-blend single-shell glass (viewer raises opacity 0.12 +
envMapIntensity 2.5) so it stays cheap on iPhone.

**Pitfalls it paid for:**

- **Caustics off → black interior.** Glass then casts hard shadows over everything inside.
  `caustics_refractive = True` *and* `visible_shadow = False` on shell/decal together give a
  cleanly lit diorama.
- **`primitive_cube_add(size=1)` + `scale` = scale is the FULL dimension**, not half-extent —
  stack props on a computed "box top" and they hover. (The floating-figure bug.)
- **No OIDN denoiser in this Blender build** (empty enum) — raise samples (512) instead.
- **CUDA kernels fail to compile on GB10 + Blender 4.0** (SM121 too new for its kernel source) —
  render on the 20-core CPU; ~5 min per 1200×1600 shot.

## 🎄 Christmas Tree Scene

![Hero](docs/screenshots/hero.jpg)

A procedural Christmas tree with a verified night-lighting rig — 55 named objects, 80K polygons,
2.6 MB GLB.

## Gallery

| | |
|---|---|
| ![Treetop](docs/screenshots/treetop.jpg) | ![Ornament](docs/screenshots/ornament.jpg) |
| **Star topper & tinsel garland** — the star is an extruded five-point shape oriented toward the web camera (glTF is Y-up: a three.js camera at `(x, y, z)` is blender `(x, −z, y)` — aim at raw coords and it renders edge-on, like a spike) | **Ornaments ray-cast into the foliage** — each bauble is placed by ray-casting onto the *actual noise-displaced* cone surface (`hit + normal·r·0.35`), so they sit in the needles instead of floating or sinking |
| ![Tap](docs/screenshots/tap.jpg) | ![Mobile](docs/screenshots/mobile.jpg) |
| **Tap interaction** — every object is named in Blender; names survive export and drive the HUD (`selected: Crimson_Gift`) plus an emissive highlight on the tapped mesh | **iPhone, portrait** — the mobile lite path with the boot log (bottom) showing the full startup timeline: html → module → HDRI → GLB → first frame, all under 600 ms |

## Pipeline

```
Blender (headless bpy)              glTF 2.0                   three.js viewer
tools/make_xmas_tree.py      →   public/models/scene.glb   →   src/main.js
  noise-displaced tiers            80K polys · 2.6 MB           HDRI env + 4-light rig
  raycast-placed ornaments         Y-up coordinate fix          HDR threshold bloom
  named for the click HUD                                 iOS-safe mobile path

tools/make_ornament_textures.py → public/textures/ornament_decal.png
tools/make_ornament.py          → public/models/ornament.glb → src/ornament.js
  lathe + ribbon sweeps            36K polys · 1.6 MB           alpha-glass web recipe
  Cycles transmission render       photo-sampled print band     orbit + tap HUD
```

1. **Generate** — `blender --background --python tools/make_xmas_tree.py` builds the whole
   scene procedurally (no hand-modeling, no asset downloads) and exports `scene.glb`.
2. **Export** — `export_format='GLB', export_apply=True, export_yup=True`, with a defensive
   `io_scene_gltf2` enable on failure. The script prints poly count + file size as proof.
3. **Serve** — Vite dev server on `0.0.0.0:5173`; the viewer auto-loads
   `public/models/scene.glb`. Swap the file, reload, done.
4. **Interact** — raycast tap → HUD + highlight; orbit/pinch via OrbitControls; auto-spin toggle.

## What's in the scene

- **7-tier pine tree** — cones subdivided and displaced with layered Perlin noise
  (broad lobes + fine needle clusters), rims drooped like real branch tips; darker at the
  base, sunlit green toward the top
- **Gold star topper** — extruded five-point star, emissive, facing the default camera
- **12 ornaments** — Ruby, Gold, Silver, Emerald, Sapphire, Amethyst, Pearl, Onyx, Topaz,
  Opal, Jade, Copper (glossy dielectric → full-metal PBR range)
- **70 fairy lights** — warm emissive bulbs merged into ONE mesh (draw-call friendly;
  excluded from shadow casting so they don't speckle the shadow map)
- **Gold tinsel garland** — spiral curve hugging the foliage envelope, baked to mesh
- **5 wrapped gifts** — Crimson, Ice Blue, Emerald, Violet, Kraft; ribbon crosses + bows
- **Tree skirt & snow ground** — snow kept dark-cool (see Lighting)

## Lighting rig (the part that makes it a night scene)

glTF carries **no world lighting** — the environment map is set viewer-side and *is* the
ambient + reflection source. On top of it, a four-light rig:

| Light | Type | Values | Role |
|---|---|---|---|
| night HDRI | `scene.environment` (PMREM) | Poly Haven CC0, intensity 0.75 | ambient + reflections; stars glint in chrome/glass |
| key | DirectionalLight `0xffd2a0` | 1.2, shadows (2048², normalBias 0.03) | warm form + cast shadows |
| rim | SpotLight `0x7fa8ff` | 800 cd, cone 0.5, penumbra 0.6 | cool edge from opposite the camera — a *spot*, because a directional rim floods the whole ground |
| practical | PointLight `0xffb46b` | 16 cd, decay 2, y≈0.8 | warm campfire pool on the snow |
| accent | PointLight `0xffd9a0` | 3 cd | shimmer under the star |

**Glow = HDR threshold bloom.** `EffectComposer` on an explicit `HalfFloatType` render
target (8-bit buffers clamp emissives > 1 before bloom ever sees them), then
`UnrealBloomPass(strength 0.35, radius 0.3, threshold 1.0)` — only true emitters (bulbs,
star) bloom; lit surfaces never. ACES tone mapping throughout.

**Night snow:** albedo ~(0.09, 0.12, 0.20), not near-white. Bright albedo + any key light
reads as a daylight studio floor and instantly kills a night mood.

## Mobile / iOS

- Phones default to a **lite path**: direct `renderer.render`, no composer. HalfFloat +
  MSAA render targets are a known iOS-WebGL framebuffer-incomplete risk → whole-screen
  black. (This exact class of bug bit the sibling
  [xmas-tree-demo](https://github.com/raymondlo84/xmas-tree-demo) project; its lite path is
  the proven pattern.)
- **`?bloom=1`** opts a phone into bloom: half-res `UnrealBloomPass`, MSAA off.
- **Viewport resync** on `resize` + `orientationchange` + `visualViewport.resize` +
  `ResizeObserver` with same-size short-circuit — Safari's toolbar collapse changes the
  visual viewport without firing `window.resize`, which otherwise leaves black bands.
- **`Cache-Control: no-store`** on every response (Vite plugin) — Safari caches
  aggressively and a stale module masquerades as a broken fix.

## Boot log (self-diagnosing page)

An inline script in `index.html` owns a small log panel (bottom-right) — it works even if
the ES module never loads. `?nolog` hides it.

```
0ms    html parsed                  ← page arrived
53ms   three r187 · mobile → lite   ← module loaded, renderer OK, tier decided
76ms   hdri: fetching…
83ms   glb: fetching…  (25/50/75% + overlay counter)
87ms   first frame rendered         ← GPU drew something
579ms  glb: ok — 55 objects         ← scene arrived
```

Stall watchdogs fire red lines if HDRI (>8 s) or GLB (>15 s) hang; a 6 s watchdog reports
"no first frame" (shader/render stall); `window.onerror`, unhandledrejection and
`webglcontextlost` all land in the log verbatim. **Where it stops tells you what broke.**

## Quick start

```bash
npm install
npm run dev        # http://localhost:5173 — binds 0.0.0.0, reachable on your tailnet
```

## Regenerate the scene

```bash
blender --background --python tools/make_xmas_tree.py
# overwrites public/models/scene.glb — the viewer picks it up on reload
```

Tested headless on Blender 4.0.2 (arm64). `tools/make_scene.py` is the earlier gallery demo
(Suzanne + primitives), superseded by the Christmas scene but kept as a minimal recipe
reference.

## Project layout

```
index.html                    page shell + inline boot log + HUD
src/main.js                   viewer: light rig, bloom, tap interaction, iOS resync
tools/make_xmas_tree.py       headless bpy scene generator (the real one)
tools/make_scene.py           first gallery demo (historical)
tools/make_ornament.py        headless bpy glass-ornament generator + Cycles renders
tools/make_ornament_textures.py  PIL print-band texture (colors sampled from the photo)
public/models/scene.glb       exported scene — 55 named objects, 80K polys
public/models/ornament.glb    glass ornament — 96 named meshes
public/textures/night.hdr     Poly Haven "satara night" 1k, CC0
public/textures/ornament_decal.png  print band + 2026 decal (RGBA)
public/textures/ornament_lanterns.png  printed lantern-row icons (RGBA)
vite.config.js                dev server + no-store cache plugin
docs/screenshots/             README imagery (captured from the live viewer)
```

## Pitfalls this project paid for (so you don't have to)

- **glTF is Y-up** — blender `(x,y,z)` → three `(x,z,−y)`; convert camera coords before
  orienting anything in Blender (the star spike bug).
- **Bright IBL washes out metals** — metallic ≈ 1.0 under studio IBL reads cream, not gold;
  keep metallic ≤ 0.6 / roughness ≥ 0.4 with a deeper base color.
- **ACES desaturates hot emissives** — strength > ~4 blows to white and loses hue; keep
  1.5–2.5 and deepen the emissive color instead.
- **Small emissive props need real-world scale** — a 0.34-radius star blobs at wide-shot
  distance; 0.52 reads as a star.
- **No coplanar faces** — props get lifted ~1 cm off the ground or they z-fight.
- **Raycast, don't estimate** — placement on noise-displaced surfaces must use the actual
  hit point + normal, with a fresh depsgraph per cast.
- **Freeze auto-rotate before screenshot/tap tests** — the camera moves between projection
  and raycast and "fails" tests that actually pass.

## Credits

- Night HDRI: [Poly Haven](https://polyhaven.com) — CC0, no attribution required
- Suzanne: the Blender monkey, by the Blender Foundation