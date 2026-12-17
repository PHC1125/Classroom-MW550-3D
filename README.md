# Classroom MW 550 — Interactive 3D Walkthrough

A photorealistic 3D recreation of **Classroom MW 550** (The University of Hong Kong) built in **Blender 5.3.1** using **100% Principled BSDF** materials, baked with **Cycles GPU (RTX 4070 OptiX)** global illumination, and deployed as an interactive **Three.js** first-person WASD walkthrough web application.

## Live Demo

- **GitHub Pages:** https://phc1125.github.io/Classroom-MW550-3D/

## Included Classroom Scenes

Switch seamlessly between all three Cycles-baked lighting & presentation states in the web app (`L` key or the top **SCENE** bar):

1. **Empty Classroom** (`classroom_mw550.glb`) — Original classroom matching the reference photographs with all ceiling lights on.
2. **All Lights On** (`classroom_mw550_slides_all_on.glb`) — *MEDD 8860 Emerging Technologies in STEM Education* slide projected on the front screen, three illustrated whiteboard quotes/notes pasted on the left-wall whiteboards, and all four rows of fluorescent troffers illuminated.
3. **Front Row Off** (`classroom_mw550_slides_front_off.glb`) — Same lecture setup with the front row of ceiling lights closest to the projection screen switched off for high-contrast screen viewing.

## Controls & Features

- **`W` `A` `S` `D` / Arrow Keys:** Smooth first-person walking with wall-sliding collision (`Shift` to sprint)
- **Click Viewport / Drag:** 360° mouse look (Pointer Lock on click, `ESC` to release; or click-and-drag)
- **`L` / Scene Bar:** Switch between *Empty*, *All Lights On*, and *Front Row Off*
- **`M` / Shading Bar:** Toggle **Baked**, **Unlit**, **Wireframe**, and **Random** (per-object color) shading modes
- **`P` / Auto Pan:** Toggle smooth closed-loop cinematic camera tour along the classroom aisles
- **`1`–`5` Keys / Bottom Dock:** Smooth transitions to 5 viewpoints (*Back-Left*, *Glass Wall*, *Front-Right*, *Seating*, *Podium POV*)
- **`F`:** Toggle Walk Mode vs. Free-Fly Mode (`E`/`Space` up, `Q` down)
- **`C`:** Toggle Standing / Seated eye height
- **`H`:** Hide / show HUD overlay
- **Live 2D Floorplan Minimap & Object Inspector:** Tracks position, viewing cone, and highlights individual furniture objects under your cursor.

## Project Structure

- `build_scene.py`, `materials.py`, `geometry_room.py`, `geometry_furniture.py`, `textures.py` — Procedural Blender scene generator (47 Principled BSDF materials, 205 standalone objects)
- `bake_and_export.py`, `build_and_bake_variants.py` — Cycles OptiX lightmap baker & Draco-compressed glTF/WebP exporter
- `Classroom MW 550.blend`, `Classroom MW 550_slides_all_on.blend`, `Classroom MW 550_slides_front_off.blend` — Unbaked Blender source scenes
- `renders/final/` — `1600×900` Cycles reference renders
- `web/` — Vite + Three.js interactive walkthrough app

## Run Locally

```bash
cd web
npm install
npm run dev
```
