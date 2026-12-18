# Classroom MW 550 — Interactive 3D Walkthrough

A photorealistic 3D recreation of **Classroom MW 550** (The University of Hong Kong) built in **Blender 5.3.1** using **100% Principled BSDF** materials, baked with **Cycles GPU (RTX 4070 OptiX)** global illumination, and deployed as an interactive **Three.js** first-person WASD walkthrough web application.

## Live Demo

- **GitHub Pages:** https://phc1125.github.io/Classroom-MW550-3D/

## Interactive 4-Row Lighting & Scenes

Switch between the **Empty Classroom** and the **MEDD 8860** lecture scene (`L` key or the top **SCENE** bar). In **MEDD 8860**, all **16 ($2^4$) independent ON/OFF combinations** of the 4 ceiling fluorescent light rows are rendered in real time from **5 linear Cycles light-group passes** (`base` + `row1` + `row2` + `row3` + `row4`) with Three.js `AgXToneMapping`:

- **`6` / `R1 Front`:** Front ceiling row closest to the projection screen (`Y = 8.70m`)
- **`7` / `R2 Mid-F`:** Mid-front ceiling row (`Y = 6.30m`)
- **`8` / `R3 Mid-B`:** Mid-back ceiling row (`Y = 3.90m`)
- **`9` / `R4 Back`:** Back ceiling row (`Y = 1.50m`)
- **`0` / `All Off` / `All On`:** Toggle all 4 ceiling rows at once (Projector Only mode keeps the glowing *MEDD 8860* slide and subtle corridor ambient)

## Controls & Features

- **`W` `A` `S` `D` / Arrow Keys:** Smooth first-person walking with wall-sliding collision (`Shift` to sprint)
- **Click Viewport / Drag:** 360° mouse look (Pointer Lock on click, `ESC` to release; or click-and-drag)
- **`6`–`9` & `0`:** Independently toggle ceiling light rows `R1`–`R4` or all rows
- **`L` / Scene Bar:** Switch between *Empty* and *MEDD 8860*
- **`M` / Shading Bar:** Toggle **Baked**, **Unlit**, **Wireframe**, and **Random** (per-object color) shading modes
- **`P` / Auto Pan:** Toggle smooth closed-loop cinematic camera tour along the classroom aisles
- **`1`–`5` Keys / Bottom Dock:** Smooth transitions to 5 viewpoints (*Back-Left*, *Glass Wall*, *Front-Right*, *Seating*, *Podium POV*)
- **`F`:** Toggle Walk Mode vs. Free-Fly Mode (`E`/`Space` up, `Q` down)
- **`C`:** Toggle Standing / Seated eye height
- **`H`:** Hide / show HUD overlay
- **Live 2D Floorplan Minimap & Object Inspector:** Tracks position, viewing cone, live status of all 12 ceiling troffers, and highlights individual furniture objects under your cursor.

## Project Structure

- `build_scene.py`, `materials.py`, `geometry_room.py`, `geometry_furniture.py`, `textures.py` — Procedural Blender scene generator (47 Principled BSDF materials, 205 standalone objects)
- `bake_and_export.py`, `build_and_bake_variants.py`, `bake_light_rows.py` — Cycles OptiX lightmap bakers (including 5-pass linear light-group baking) & Draco-compressed glTF/WebP exporters
- `Classroom MW 550*.blend` — Unbaked Blender scenes covering empty classroom, all lights on, front row off, rows 1–2 off, rows 1–3 off, and projector-only states
- `renders/final/` & `renders/lighting/` — Cycles reference renders across camera angles and lighting row combinations
- `web/` — Vite + Three.js interactive walkthrough app (`public/lightmaps/` + `public/models/`)

## Run Locally

```bash
cd web
npm install
npm run dev
```
