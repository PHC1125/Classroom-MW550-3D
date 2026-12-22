import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/examples/jsm/loaders/DRACOLoader.js';
import { TransformControls } from 'three/examples/jsm/controls/TransformControls.js';
import { OBJLoader } from 'three/examples/jsm/loaders/OBJLoader.js';
import { STLLoader } from 'three/examples/jsm/loaders/STLLoader.js';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';

// ============================================================================
// Scene Variants: Empty Classroom + Interactive 16-State MEDD 8860 Classroom
// ============================================================================
const SCENES = {
  empty: {
    id: 'empty',
    label: 'Empty Classroom',
    meta: 'Empty Classroom • All Lights On',
    url: './models/classroom_mw550.glb',
    interactiveLights: false,
  },
  interactive: {
    id: 'interactive',
    label: 'MEDD 8860',
    meta: 'MEDD 8860 • All Lights On',
    url: './models/classroom_mw550_interactive.glb',
    interactiveLights: true,
  },
};
const SCENE_ORDER = ['empty', 'interactive'];

// Ceiling troffer row positions (4 rows front-to-back, 3 troffers each) for minimap
const TROFFER_ROWS_POS = [
  [
    { x: -2.0, z: -8.7 },
    { x: 0.4, z: -8.7 },
    { x: 2.8, z: -8.7 },
  ],
  [
    { x: -2.0, z: -6.3 },
    { x: 0.4, z: -6.3 },
    { x: 2.8, z: -6.3 },
  ],
  [
    { x: -2.0, z: -3.9 },
    { x: 0.4, z: -3.9 },
    { x: 2.8, z: -3.9 },
  ],
  [
    { x: -2.0, z: -1.5 },
    { x: 0.4, z: -1.5 },
    { x: 2.8, z: -1.5 },
  ],
];

// ============================================================================
// Camera Presets (Three.js Y-up coordinates matching Blender export_yup=True)
// ============================================================================
const PRESETS = [
  {
    name: 'Back-Left',
    pos: new THREE.Vector3(-3.30, 1.50, -0.40),
    target: new THREE.Vector3(0.10, 1.24, -6.80),
  },
  {
    name: 'Glass Wall',
    pos: new THREE.Vector3(-0.55, 1.56, -9.18),
    target: new THREE.Vector3(3.45, 1.28, -3.65),
  },
  {
    name: 'Front-Right',
    pos: new THREE.Vector3(3.05, 1.62, -9.05),
    target: new THREE.Vector3(-0.85, 1.15, -2.75),
  },
  {
    name: 'Seating',
    pos: new THREE.Vector3(2.15, 1.56, -7.55),
    target: new THREE.Vector3(-0.82, 1.22, -2.25),
  },
  {
    name: 'Podium POV',
    pos: new THREE.Vector3(-2.35, 1.60, -8.78),
    target: new THREE.Vector3(0.25, 1.12, -2.60),
  },
];

const AUTO_POS_CURVE = new THREE.CatmullRomCurve3(
  [
    new THREE.Vector3(-2.45, 1.56, -0.85),
    new THREE.Vector3(-2.48, 1.58, -5.80),
    new THREE.Vector3(-0.95, 1.60, -8.35),
    new THREE.Vector3(2.85, 1.62, -8.35),
    new THREE.Vector3(3.05, 1.58, -4.60),
    new THREE.Vector3(2.70, 1.56, -0.90),
  ],
  true,
  'catmullrom',
  0.5
);

const AUTO_TARGET_CURVE = new THREE.CatmullRomCurve3(
  [
    new THREE.Vector3(0.35, 1.22, -6.50),
    new THREE.Vector3(1.20, 1.32, -8.20),
    new THREE.Vector3(2.20, 1.25, -3.50),
    new THREE.Vector3(-0.90, 1.18, -2.40),
    new THREE.Vector3(-1.60, 1.28, -4.80),
    new THREE.Vector3(-0.60, 1.20, -4.60),
  ],
  true,
  'catmullrom',
  0.5
);

const RENDER_MODES = ['baked', 'unlit', 'wireframe', 'random'];

// ============================================================================
// Scene, Camera & Renderer Setup (AgX matches Blender Cycles output)
// ============================================================================
const canvas = document.getElementById('webgl-canvas');
const renderer = new THREE.WebGLRenderer({
  canvas,
  antialias: true,
  powerPreference: 'high-performance',
});
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.setSize(window.innerWidth, window.innerHeight);
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.AgXToneMapping;
renderer.toneMappingExposure = Math.pow(2, -0.02);

const scene = new THREE.Scene();
scene.background = new THREE.Color(0x141820);

// Soft PMREM environment so imported PBR .glb models look natural inside MW 550
const pmrem = new THREE.PMREMGenerator(renderer);
const envRT = pmrem.fromScene(new RoomEnvironment(), 0.04);
scene.environment = envRT.texture;
scene.environmentIntensity = 0.65;

const camera = new THREE.PerspectiveCamera(
  62,
  window.innerWidth / window.innerHeight,
  0.06,
  80
);
camera.rotation.order = 'YXZ';

// Soft shading lights used exclusively for Random Colors mode
const hemiLight = new THREE.HemisphereLight(0xf8fafc, 0x334155, 1.05);
scene.add(hemiLight);
const dirLight1 = new THREE.DirectionalLight(0xffffff, 0.75);
dirLight1.position.set(2.5, 5.0, -3.5);
scene.add(dirLight1);
const dirLight2 = new THREE.DirectionalLight(0xe2e8f0, 0.45);
dirLight2.position.set(-3.5, 3.0, -7.5);
scene.add(dirLight2);

// ============================================================================
// First-Person Navigation & Interactive Light State
// ============================================================================
const STAND_HEIGHT = 1.58;
const SIT_HEIGHT = 1.12;

const nav = {
  yaw: 0,
  pitch: 0,
  velocity: new THREE.Vector3(),
  keys: new Set(),
  flyMode: false,
  autoMode: false,
  autoT: 0,
  autoBlend: 0,
  autoStartPos: new THREE.Vector3(),
  autoStartYaw: 0,
  autoStartPitch: 0,
  seated: false,
  targetEyeY: STAND_HEIGHT,
  isPointerLocked: false,
  isDragging: false,
  lastPointerX: 0,
  lastPointerY: 0,
  transition: null,
  renderMode: 'baked',
  activeSceneId: 'interactive',
  lightRows: [true, true, true, true],
  lightWeights: [1.0, 1.0, 1.0, 1.0],
};

// Shared uniforms updated smoothly every frame for all 7 interactive atlas shaders
const sharedRowUniforms = {
  uW1: { value: 1.0 },
  uW2: { value: 1.0 },
  uW3: { value: 1.0 },
  uW4: { value: 1.0 },
};

function lookAtTarget(pos, target) {
  camera.position.copy(pos);
  const dir = new THREE.Vector3().subVectors(target, pos).normalize();
  nav.yaw = Math.atan2(-dir.x, -dir.z);
  nav.pitch = Math.asin(THREE.MathUtils.clamp(dir.y, -0.98, 0.98));
  camera.rotation.set(nav.pitch, nav.yaw, 0, 'YXZ');
}

function shortestYawDelta(fromYaw, toYaw) {
  let dy = toYaw - fromYaw;
  while (dy > Math.PI) dy -= 2 * Math.PI;
  while (dy < -Math.PI) dy += 2 * Math.PI;
  return dy;
}

function transitionToPreset(index) {
  const p = PRESETS[index];
  if (!p) return;
  if (nav.autoMode) setAutoMode(false);

  const dir = new THREE.Vector3().subVectors(p.target, p.pos).normalize();
  const targetYaw = Math.atan2(-dir.x, -dir.z);
  const targetPitch = Math.asin(THREE.MathUtils.clamp(dir.y, -0.98, 0.98));
  const dy = shortestYawDelta(nav.yaw, targetYaw);

  nav.transition = {
    startPos: camera.position.clone(),
    endPos: p.pos.clone(),
    startYaw: nav.yaw,
    endYaw: nav.yaw + dy,
    startPitch: nav.pitch,
    endPitch: targetPitch,
    elapsed: 0,
    duration: 0.75,
  };
  nav.velocity.set(0, 0, 0);
  nav.targetEyeY = p.pos.y;

  document.querySelectorAll('.preset-btn').forEach((btn, i) => {
    btn.classList.toggle('active', i === index);
  });
}

lookAtTarget(PRESETS[0].pos, PRESETS[0].target);

// ============================================================================
// Additive Cycles Light-Group Shader Material (16 Exact Lighting Combinations)
// ============================================================================
const LIGHTMAP_VERT = /* glsl */ `
  varying vec2 vUv;
  void main() {
    vUv = uv;
    gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
  }
`;

const LIGHTMAP_FRAG = /* glsl */ `
  uniform sampler2D tBase;
  uniform sampler2D tRow1;
  uniform sampler2D tRow2;
  uniform sampler2D tRow3;
  uniform sampler2D tRow4;
  uniform float uW1;
  uniform float uW2;
  uniform float uW3;
  uniform float uW4;
  uniform float uMaxRad;
  varying vec2 vUv;

  vec3 decodeRad(vec3 c) {
    return pow(max(c, vec3(0.0)), vec3(2.2)) * uMaxRad;
  }

  void main() {
    vec3 lin = decodeRad(texture2D(tBase, vUv).rgb)
             + uW1 * decodeRad(texture2D(tRow1, vUv).rgb)
             + uW2 * decodeRad(texture2D(tRow2, vUv).rgb)
             + uW3 * decodeRad(texture2D(tRow3, vUv).rgb)
             + uW4 * decodeRad(texture2D(tRow4, vUv).rgb);
    gl_FragColor = vec4(lin, 1.0);
    #include <tonemapping_fragment>
    #include <colorspace_fragment>
  }
`;

function createAdditiveLightmapMaterial(passTextures, maxRad) {
  return new THREE.ShaderMaterial({
    uniforms: {
      tBase: { value: passTextures.base },
      tRow1: { value: passTextures.row1 },
      tRow2: { value: passTextures.row2 },
      tRow3: { value: passTextures.row3 },
      tRow4: { value: passTextures.row4 },
      uW1: sharedRowUniforms.uW1,
      uW2: sharedRowUniforms.uW2,
      uW3: sharedRowUniforms.uW3,
      uW4: sharedRowUniforms.uW4,
      uMaxRad: { value: maxRad },
    },
    vertexShader: LIGHTMAP_VERT,
    fragmentShader: LIGHTMAP_FRAG,
    side: THREE.FrontSide,
    toneMapped: true,
  });
}

// ============================================================================
// Material Variant Generators (Baked, Unlit, Wireframe, Random Colors)
// ============================================================================
const maxAniso = renderer.capabilities.getMaxAnisotropy();

function getUnlitMaterialForObject(objName, matName) {
  if (matName.includes('Mat_Realtime_Glass_Frosted')) {
    return new THREE.MeshBasicMaterial({
      color: 0x9fc2b8,
      transparent: true,
      opacity: 0.55,
      side: THREE.DoubleSide,
      depthWrite: false,
      toneMapped: false,
    });
  }
  if (matName.includes('Mat_Realtime_Glass_Emerald')) {
    return new THREE.MeshBasicMaterial({
      color: 0x3b7a62,
      transparent: true,
      opacity: 0.36,
      side: THREE.DoubleSide,
      depthWrite: false,
      toneMapped: false,
    });
  }

  let hex = 0xd8d2c5;
  if (objName.startsWith('Chair_')) {
    hex = objName.includes('Grey') ? 0x5c626b : 0x2456cc;
  } else if (objName.startsWith('AdjRoom_Chair_')) {
    hex = 0x555b63;
  } else if (objName.startsWith('Floor_')) {
    hex = 0xe7e6e1;
  } else if (objName.startsWith('Baseboard_') || objName.startsWith('BB_')) {
    hex = 0x261d19;
  } else if (objName.startsWith('Door_')) {
    hex = 0x3d2820;
  } else if (
    objName.startsWith('Ceiling_Tiles') ||
    objName.startsWith('AdjBack_Ceiling') ||
    objName.startsWith('AdjRight_Ceiling')
  ) {
    hex = 0xe9e9e6;
  } else if (objName.startsWith('Ceiling_TBar')) {
    hex = 0xd4d4d0;
  } else if (objName.startsWith('Troffer_') || objName.includes('_Light_')) {
    hex = 0xffffff;
  } else if (objName.startsWith('HVAC_')) {
    hex = 0xcfd1d4;
  } else if (
    objName.startsWith('Whiteboard_') &&
    !objName.includes('Eraser') &&
    !objName.includes('Marker')
  ) {
    hex = 0xf4f6f8;
  } else if (objName.includes('Eraser')) {
    hex = 0x1d4ed8;
  } else if (objName.includes('Marker_Red')) {
    hex = 0xdc2626;
  } else if (objName.includes('Marker_Blue')) {
    hex = 0x2563eb;
  } else if (objName.includes('Marker_Green')) {
    hex = 0x16a34a;
  } else if (objName.includes('Marker_Black')) {
    hex = 0x1f2937;
  } else if (objName === 'Projection_Screen') {
    hex = 0xf3f4f6;
  } else if (objName === 'Ceiling_Projector') {
    hex = 0xe5e7eb;
  } else if (objName === 'Corner_AV_Speaker') {
    hex = 0xbcb5a6;
  } else if (objName === 'Instructor_Podium_Desk' || objName === 'Front_Folding_Table') {
    hex = 0xcbd0d6;
  } else if (
    objName.startsWith('Podium_') ||
    objName === 'Instructor_Office_Chair' ||
    objName === 'Instructor_Drafting_Stool' ||
    objName === 'BackWall_PTZ_Camera'
  ) {
    hex = 0x272a30;
  } else if (objName === 'Trash_Bin') {
    hex = 0x6b7280;
  } else if (objName.startsWith('Ceiling_FireDetector')) {
    hex = 0xdc2626;
  } else if (
    objName.startsWith('Notice_') ||
    objName.startsWith('LightSwitch_') ||
    objName.startsWith('UK_') ||
    objName.startsWith('Wall_Thermostat')
  ) {
    hex = 0xf8fafc;
  } else if (objName.startsWith('AdjBack_') || objName.startsWith('AdjRight_')) {
    hex = 0x9aa9a1;
  } else if (objName.includes('GlassTrack_') || objName.includes('BackWin')) {
    hex = 0x374151;
  }

  return new THREE.MeshBasicMaterial({
    color: hex,
    side: THREE.FrontSide,
    toneMapped: false,
  });
}

function getWireframeMaterialForObject(objName, matName) {
  let hex = 0x94a3b8;
  if (objName.startsWith('Chair_')) {
    hex = objName.includes('Grey') ? 0xd1d5db : 0x38bdf8;
  } else if (matName.includes('Glass')) {
    hex = 0x2dd4bf;
  } else if (
    objName.startsWith('Whiteboard_') ||
    objName.startsWith('Podium_') ||
    objName.startsWith('Instructor_') ||
    objName === 'Projection_Screen' ||
    objName === 'Ceiling_Projector' ||
    objName === 'Front_Folding_Table' ||
    objName === 'Trash_Bin' ||
    objName === 'Corner_AV_Speaker'
  ) {
    hex = 0xfbbf24;
  } else if (objName.startsWith('Troffer_') || objName.startsWith('HVAC_')) {
    hex = 0xe2e8f0;
  }

  return new THREE.MeshBasicMaterial({
    color: hex,
    wireframe: true,
    transparent: true,
    opacity: 0.85,
    toneMapped: false,
  });
}

function getRandomColorMaterial(index, matName) {
  const hue = (index * 0.618033988749895) % 1.0;
  const sat = 0.62 + ((index * 37) % 28) / 100;
  const light = 0.46 + ((index * 19) % 18) / 100;
  const col = new THREE.Color().setHSL(hue, sat, light);
  const isGlass = matName.includes('Glass');
  return new THREE.MeshLambertMaterial({
    color: col,
    transparent: isGlass,
    opacity: isGlass ? 0.45 : 1.0,
    side: isGlass ? THREE.DoubleSide : THREE.FrontSide,
    depthWrite: !isGlass,
  });
}

// ============================================================================
// Multi-Scene Loader, Lightmap Loader & Cache
// ============================================================================
const loadingOverlay = document.getElementById('loading-overlay');
const progressFill = document.getElementById('progress-fill');
const progressText = document.getElementById('progress-text');
const sceneToast = document.getElementById('scene-toast');
const sceneToastText = document.getElementById('scene-toast-text');
const brandMetaEl = document.getElementById('brand-meta');
const lightsBarEl = document.getElementById('lights-bar');

const dracoLoader = new DRACOLoader();
dracoLoader.setDecoderPath('./draco/');

const loader = new GLTFLoader();
loader.setDRACOLoader(dracoLoader);

const textureLoader = new THREE.TextureLoader();

const sceneCache = {};
let currentSceneEntry = null;
let initialLoaded = false;
let pendingSceneRequest = 0;

function applyRenderModeToEntry(entry, mode) {
  if (!entry) return;
  for (const mesh of entry.meshes) {
    const variants = mesh.userData.materials;
    if (variants && variants[mode]) {
      mesh.material = variants[mode];
    }
  }
}

function setRenderMode(mode) {
  if (!RENDER_MODES.includes(mode)) return;
  nav.renderMode = mode;
  scene.background.set(mode === 'wireframe' ? 0x0a0e16 : 0x141820);
  applyRenderModeToEntry(currentSceneEntry, mode);
  if (typeof applyRenderModeToCoCreateItems === 'function') {
    applyRenderModeToCoCreateItems(mode);
  }

  document.querySelectorAll('.mode-btn').forEach((btn) => {
    btn.classList.toggle('active', btn.dataset.renderMode === mode);
  });
}

async function loadInteractiveLightmaps(onProgressFraction) {
  const res = await fetch('./lightmaps/manifest.json');
  if (!res.ok) throw new Error(`Failed to fetch lightmap manifest: HTTP ${res.status}`);
  const manifest = await res.json();
  const { passes, atlases, maxRad, coCreateFloorAtlas } = manifest;
  const allAtlases = coCreateFloorAtlas ? [...atlases, coCreateFloorAtlas] : [...atlases];
  const total = passes.length * allAtlases.length;
  let loadedCount = 0;

  const jobs = [];
  const atlasTextures = {};
  for (const atlas of allAtlases) {
    atlasTextures[atlas] = {};
  }

  for (const pass of passes) {
    for (const atlas of allAtlases) {
      const url = `./lightmaps/${pass}/${atlas}.webp`;
      jobs.push(
        new Promise((resolve, reject) => {
          textureLoader.load(
            url,
            (tex) => {
              tex.flipY = false;
              tex.colorSpace = THREE.NoColorSpace;
              tex.anisotropy = maxAniso;
              tex.wrapS = THREE.ClampToEdgeWrapping;
              tex.wrapT = THREE.ClampToEdgeWrapping;
              tex.needsUpdate = true;
              atlasTextures[atlas][pass] = tex;
              loadedCount += 1;
              onProgressFraction?.(loadedCount / total);
              resolve();
            },
            undefined,
            (err) => reject(err)
          );
        })
      );
    }
  }
  await Promise.all(jobs);

  const atlasMaterials = {};
  for (const atlas of allAtlases) {
    atlasMaterials[atlas] = createAdditiveLightmapMaterial(atlasTextures[atlas], maxRad);
  }
  return atlasMaterials;
}

function prepareLoadedScene(gltf, interactiveMaterials) {
  const root = gltf.scene;
  const meshes = [];
  const inspectables = [];
  const chairs = [];
  const frostedGlassMeshes = [];
  const wallsFloorMeshes = [];
  let meshIndex = 0;

  root.traverse((obj) => {
    if (!obj.isMesh) return;

    const mat = obj.material;
    const matName = mat?.name || '';
    const objName = obj.name || '';
    let bakedMat = mat;

    if (matName.includes('Mat_Baked_')) {
      const atlasKey = matName.replace(/^Mat_Baked_/, '');
      if (interactiveMaterials && interactiveMaterials[atlasKey]) {
        bakedMat = interactiveMaterials[atlasKey];
        if (atlasKey === 'Atlas_WallsFloor') {
          wallsFloorMeshes.push(obj);
        }
      } else {
        const bakedTex = mat.emissiveMap || mat.map;
        if (bakedTex) {
          bakedTex.colorSpace = THREE.SRGBColorSpace;
          bakedTex.anisotropy = maxAniso;
          bakedTex.needsUpdate = true;
        }
        bakedMat = new THREE.MeshBasicMaterial({
          map: bakedTex,
          side: THREE.FrontSide,
          toneMapped: false,
        });
      }
    } else if (matName.includes('Mat_Realtime_Glass_Frosted')) {
      const frostTex = mat.map || mat.emissiveMap;
      if (frostTex) {
        frostTex.colorSpace = THREE.SRGBColorSpace;
        frostTex.anisotropy = maxAniso;
      }
      bakedMat = new THREE.MeshBasicMaterial({
        map: frostTex,
        color: new THREE.Color(0xffffff),
        transparent: true,
        opacity: 0.96,
        side: THREE.DoubleSide,
        depthWrite: false,
        toneMapped: false,
      });
      obj.renderOrder = 2;
      frostedGlassMeshes.push(obj);
    } else if (matName.includes('Mat_Realtime_Glass_Emerald')) {
      bakedMat = new THREE.MeshBasicMaterial({
        color: new THREE.Color(0x366d58),
        transparent: true,
        opacity: 0.34,
        side: THREE.DoubleSide,
        depthWrite: false,
        toneMapped: false,
      });
      obj.renderOrder = 2;
    }

    obj.userData.materials = {
      baked: bakedMat,
      unlit: getUnlitMaterialForObject(objName, matName),
      wireframe: getWireframeMaterialForObject(objName, matName),
      random: getRandomColorMaterial(meshIndex++, matName),
    };
    obj.material = obj.userData.materials[nav.renderMode];
    meshes.push(obj);

    if (objName.startsWith('Chair_')) {
      const wp = new THREE.Vector3();
      obj.getWorldPosition(wp);
      chairs.push({ x: wp.x, z: wp.z, isGrey: objName.includes('Grey') });
    }

    if (
      objName.startsWith('Chair_') ||
      objName.startsWith('Whiteboard_') ||
      objName.startsWith('Podium_') ||
      objName.startsWith('Instructor_') ||
      objName.startsWith('Door_') ||
      objName === 'Projection_Screen' ||
      objName === 'Ceiling_Projector' ||
      objName === 'Corner_AV_Speaker' ||
      objName === 'Front_Folding_Table' ||
      objName === 'Trash_Bin' ||
      objName === 'BackWall_PTZ_Camera'
    ) {
      inspectables.push(obj);
    }
  });

  return { root, meshes, inspectables, chairs, frostedGlassMeshes, wallsFloorMeshes, interactiveMaterials };
}

function updateBrandMetaAndLightsUI() {
  if (nav.activeSceneId === 'empty') {
    brandMetaEl.textContent = SCENES.empty.meta;
    lightsBarEl.classList.add('hidden');
    return;
  }

  lightsBarEl.classList.remove('hidden');
  const onCount = nav.lightRows.filter(Boolean).length;
  if (onCount === 4) {
    brandMetaEl.textContent = 'MEDD 8860 • All Lights On';
  } else if (onCount === 0) {
    brandMetaEl.textContent = 'MEDD 8860 • Projector Only (All Rows Off)';
  } else {
    const activeNums = nav.lightRows
      .map((on, idx) => (on ? `R${idx + 1}` : null))
      .filter(Boolean)
      .join('+');
    brandMetaEl.textContent = `MEDD 8860 • ${activeNums} On`;
  }

  document.querySelectorAll('.light-btn').forEach((btn) => {
    const idx = Number(btn.dataset.row);
    btn.classList.toggle('active', Boolean(nav.lightRows[idx]));
  });

  const btnAll = document.getElementById('btn-lights-all');
  if (btnAll) {
    btnAll.textContent = onCount === 0 ? 'All On (0)' : 'All Off (0)';
  }
}

function activateSceneEntry(sceneId, entry) {
  if (currentSceneEntry && currentSceneEntry.root) {
    scene.remove(currentSceneEntry.root);
  }
  currentSceneEntry = entry;
  nav.activeSceneId = sceneId;
  applyRenderModeToEntry(entry, nav.renderMode);
  scene.add(entry.root);

  document.querySelectorAll('.scene-btn').forEach((btn) => {
    btn.classList.toggle('active', btn.dataset.sceneId === sceneId);
  });
  updateBrandMetaAndLightsUI();
  if (typeof applyCoCreateChairVisibility === 'function') {
    applyCoCreateChairVisibility();
  }
  if (typeof checkPendingUrlCoCreate === 'function') {
    checkPendingUrlCoCreate();
  }
}

function switchScene(sceneId) {
  const cfg = SCENES[sceneId];
  if (!cfg) return;

  if (sceneCache[sceneId]) {
    sceneToast.classList.add('hidden');
    activateSceneEntry(sceneId, sceneCache[sceneId]);
    return;
  }

  const reqId = ++pendingSceneRequest;
  if (initialLoaded) {
    sceneToastText.textContent = `Loading ${cfg.label}... 0%`;
    sceneToast.classList.remove('hidden');
  }

  let glbPct = 0;
  let texPct = cfg.interactiveLights ? 0 : 100;
  const reportProgress = () => {
    const combined = cfg.interactiveLights
      ? Math.round(glbPct * 0.35 + texPct * 0.65)
      : Math.round(glbPct);
    const clamped = Math.min(99, combined);
    if (!initialLoaded) {
      progressFill.style.width = `${clamped}%`;
      progressText.textContent = `${clamped}%`;
    } else if (reqId === pendingSceneRequest) {
      sceneToastText.textContent = `Loading ${cfg.label}... ${clamped}%`;
    }
  };

  const glbPromise = new Promise((resolve, reject) => {
    loader.load(
      cfg.url,
      (gltf) => {
        glbPct = 100;
        reportProgress();
        resolve(gltf);
      },
      (xhr) => {
        if (xhr.total > 0) {
          glbPct = (xhr.loaded / xhr.total) * 100;
          reportProgress();
        }
      },
      (err) => reject(err)
    );
  });

  const mapsPromise = cfg.interactiveLights
    ? loadInteractiveLightmaps((frac) => {
        texPct = frac * 100;
        reportProgress();
      })
    : Promise.resolve(null);

  Promise.all([glbPromise, mapsPromise])
    .then(([gltf, interactiveMaterials]) => {
      const entry = prepareLoadedScene(gltf, interactiveMaterials);
      sceneCache[sceneId] = entry;
      if (reqId !== pendingSceneRequest) return;

      activateSceneEntry(sceneId, entry);

      if (!initialLoaded) {
        initialLoaded = true;
        progressFill.style.width = '100%';
        progressText.textContent = '100%';
        setTimeout(() => {
          loadingOverlay.classList.add('fade-out');
          setTimeout(() => loadingOverlay.remove(), 500);
        }, 120);
      } else {
        sceneToast.classList.add('hidden');
      }
    })
    .catch((err) => {
      console.error(`Failed to load scene ${sceneId}:`, err);
      if (!initialLoaded) {
        progressText.textContent = 'Error loading 3D scene. Check console.';
      } else {
        sceneToastText.textContent = `Failed to load ${cfg.label}`;
        setTimeout(() => sceneToast.classList.add('hidden'), 2500);
      }
    });
}

function cycleScene() {
  const idx = SCENE_ORDER.indexOf(nav.activeSceneId);
  const next = SCENE_ORDER[(idx + 1) % SCENE_ORDER.length];
  switchScene(next);
}

function toggleLightRow(rowIdx) {
  if (nav.activeSceneId !== 'interactive') return;
  nav.lightRows[rowIdx] = !nav.lightRows[rowIdx];
  updateBrandMetaAndLightsUI();
}

function toggleAllLightRows() {
  if (nav.activeSceneId !== 'interactive') return;
  const anyOn = nav.lightRows.some(Boolean);
  const target = !anyOn;
  nav.lightRows = [target, target, target, target];
  updateBrandMetaAndLightsUI();
}

// Start with the interactive MEDD 8860 scene
switchScene('interactive');

// ============================================================================
// Input Handling: WASD + Light Row Toggles + Auto-Pan + Render Modes
// ============================================================================
const crosshairEl = document.getElementById('crosshair');
const modeBadgeEl = document.getElementById('mode-badge');
const btnMode = document.getElementById('btn-mode');
const btnHeight = document.getElementById('btn-height');
const btnHud = document.getElementById('btn-hud');
const btnShowHud = document.getElementById('btn-show-hud');
const btnAuto = document.getElementById('btn-auto');
const btnCoCreate = document.getElementById('btn-cocreate');
const btnScreenshot = document.getElementById('btn-screenshot');
const btnLightsAll = document.getElementById('btn-lights-all');
const cocreatePanelEl = document.getElementById('cocreate-panel');
const ccStickBannerEl = document.getElementById('cc-stick-banner');
const btnCancelStick = document.getElementById('btn-cancel-stick');
const ccSelectionEl = document.getElementById('cc-selection');
const ccSelNameEl = document.getElementById('cc-sel-name');
const ccScaleSlider = document.getElementById('cc-scale-slider');
const ccScaleVal = document.getElementById('cc-scale-val');
const btnSnapFloor = document.getElementById('btn-snap-floor');
const btnRestick = document.getElementById('btn-restick');
const btnDuplicate = document.getElementById('btn-duplicate');
const btnDelete = document.getElementById('btn-delete');
const btnClearAll = document.getElementById('btn-clear-all');
const ccCountEl = document.getElementById('cc-count');
const ccItemsListEl = document.getElementById('cc-items-list');
const btnImportModel = document.getElementById('btn-import-model');
const inputImportModel = document.getElementById('input-import-model');
const btnImportImage = document.getElementById('btn-import-image');
const inputImportImage = document.getElementById('input-import-image');
const sceneToastSpinner = document.getElementById('scene-toast-spinner');
const shutterFlashEl = document.getElementById('shutter-flash');
const hudEl = document.getElementById('hud');
const flyHintEl = document.getElementById('fly-hint');
const inspectPill = document.getElementById('inspect-pill');
const inspectName = document.getElementById('inspect-name');

// ============================================================================
// Co-creation Mode (Remove 41 Chairs, Spawn Defaults, Import 3D & Stick Images)
// ============================================================================
const cocreateGroup = new THREE.Group();
cocreateGroup.name = 'CoCreationGroup';
cocreateGroup.visible = false;
scene.add(cocreateGroup);

const transformControls = new TransformControls(camera, renderer.domElement);
transformControls.setSize(0.75);
const gizmoHelper = transformControls.getHelper();
gizmoHelper.visible = false;
scene.add(gizmoHelper);

const objLoader = new OBJLoader();
const stlLoader = new STLLoader();

const cocreate = {
  active: false,
  items: [],
  selected: null,
  transformMode: 'translate',
  isGizmoDragging: false,
  pendingImage: null, // { obj, name, isRestick }
  ghostMesh: null,
  nextId: 1,
  urlBootstrapped: false,
};

let toastTimer = null;
function showNoticeToast(message, showSpinner = false, durationMs = 2200) {
  if (toastTimer) clearTimeout(toastTimer);
  sceneToastText.textContent = message;
  if (sceneToastSpinner) sceneToastSpinner.style.display = showSpinner ? 'block' : 'none';
  sceneToast.classList.remove('hidden');
  if (durationMs > 0) {
    toastTimer = setTimeout(() => {
      sceneToast.classList.add('hidden');
      if (sceneToastSpinner) sceneToastSpinner.style.display = 'block';
    }, durationMs);
  }
}

transformControls.addEventListener('dragging-changed', (e) => {
  cocreate.isGizmoDragging = Boolean(e.value);
  if (e.value) {
    nav.transition = null;
  }
});

transformControls.addEventListener('objectChange', () => {
  const sel = cocreate.selected;
  if (!sel) return;
  sel.object.position.x = THREE.MathUtils.clamp(sel.object.position.x, -3.75, 4.30);
  sel.object.position.y = THREE.MathUtils.clamp(sel.object.position.y, -0.1, 2.88);
  sel.object.position.z = THREE.MathUtils.clamp(sel.object.position.z, -9.55, -0.05);
  syncScaleUI();
});

function refreshModeBadge() {
  modeBadgeEl.classList.remove('fly', 'auto', 'cocreate');
  if (cocreate.active) {
    modeBadgeEl.textContent = 'CREATE';
    modeBadgeEl.classList.add('cocreate');
  } else if (nav.autoMode) {
    modeBadgeEl.textContent = 'AUTO';
    modeBadgeEl.classList.add('auto');
  } else if (nav.flyMode) {
    modeBadgeEl.textContent = 'FLY';
    modeBadgeEl.classList.add('fly');
  } else {
    modeBadgeEl.textContent = 'WALK';
  }
}

function applyCoCreateChairVisibility() {
  if (!currentSceneEntry) return;
  for (const mesh of currentSceneEntry.meshes) {
    if ((mesh.name || '').startsWith('Chair_')) {
      mesh.visible = !cocreate.active;
    }
  }
  const im = currentSceneEntry.interactiveMaterials;
  if (im && im.Atlas_WallsFloor && im.Atlas_WallsFloor_noc && currentSceneEntry.wallsFloorMeshes) {
    const floorMat = cocreate.active ? im.Atlas_WallsFloor_noc : im.Atlas_WallsFloor;
    for (const mesh of currentSceneEntry.wallsFloorMeshes) {
      if (mesh.userData.materials) {
        mesh.userData.materials.baked = floorMat;
        if (nav.renderMode === 'baked') {
          mesh.material = floorMat;
        }
      }
    }
  }
}

function assignMeshVariants(rootObj, randomSeed = 1) {
  let idx = randomSeed * 7;
  rootObj.traverse((child) => {
    if (!child.isMesh) return;
    const origMat = child.material;
    const matName = origMat?.name || '';
    const objName = child.name || rootObj.name || '';
    if (!child.userData.materials) {
      let baseHex = 0xdbeafe;
      if (origMat?.color) baseHex = origMat.color.getHex();
      const unlitMat = new THREE.MeshBasicMaterial({
        color: origMat?.map ? 0xffffff : baseHex,
        map: origMat?.map || null,
        transparent: Boolean(origMat?.transparent),
        opacity: origMat?.transparent ? origMat.opacity : 1.0,
        side: origMat?.side ?? THREE.FrontSide,
        depthWrite: origMat?.depthWrite ?? !origMat?.transparent,
        toneMapped: false,
      });
      const wireMat = getWireframeMaterialForObject(objName, matName);
      const randMat = getRandomColorMaterial(idx++, matName);
      child.userData.materials = {
        baked: origMat,
        unlit: unlitMat,
        wireframe: wireMat,
        random: randMat,
      };
    }
    child.material = child.userData.materials[nav.renderMode] || origMat;
  });
}

function applyRenderModeToCoCreateItems(mode) {
  for (const item of cocreate.items) {
    item.object.traverse((child) => {
      if (child.isMesh && child.userData.materials?.[mode]) {
        child.material = child.userData.materials[mode];
      }
    });
  }
}

function registerCoCreateItem(obj, label, kind) {
  const id = cocreate.nextId++;
  obj.name = `CoCreate_${id}_${label.replace(/\s+/g, '_')}`;
  obj.userData.coCreateId = id;
  obj.userData.coCreateKind = kind;
  obj.userData.coCreateLabel = label;
  assignMeshVariants(obj, id);
  cocreateGroup.add(obj);
  const item = { id, object: obj, label, kind };
  cocreate.items.push(item);
  renderCoCreateList();
  return item;
}

function selectCoCreateItem(item) {
  cocreate.selected = item || null;
  if (item && cocreate.active) {
    transformControls.attach(item.object);
    transformControls.setMode(cocreate.transformMode);
    transformControls.setSpace(item.kind === 'image' ? 'local' : 'world');
    gizmoHelper.visible = true;
    ccSelectionEl.classList.remove('hidden');
    ccSelNameEl.textContent = item.label;
    btnRestick.classList.toggle('hidden', item.kind !== 'image');
    syncScaleUI();
  } else {
    transformControls.detach();
    gizmoHelper.visible = false;
    ccSelectionEl.classList.add('hidden');
  }
  renderCoCreateList();
}

function setTransformMode(mode) {
  if (!['translate', 'rotate', 'scale'].includes(mode)) return;
  cocreate.transformMode = mode;
  transformControls.setMode(mode);
  document.querySelectorAll('.cc-tmode-btn').forEach((btn) => {
    btn.classList.toggle('active', btn.dataset.tmode === mode);
  });
}

function syncScaleUI() {
  if (!cocreate.selected) return;
  const s = cocreate.selected.object.scale.x;
  const clamped = THREE.MathUtils.clamp(s, 0.2, 3.5);
  ccScaleSlider.value = String(clamped);
  ccScaleVal.textContent = `${s.toFixed(2)}×`;
}

function snapObjectToFloor(obj) {
  obj.updateMatrixWorld(true);
  const box = new THREE.Box3().setFromObject(obj);
  if (Number.isFinite(box.min.y)) {
    obj.position.y -= box.min.y;
  }
}

function deleteCoCreateItem(item) {
  if (!item) return;
  if (cocreate.selected === item) selectCoCreateItem(null);
  cocreateGroup.remove(item.object);
  cocreate.items = cocreate.items.filter((x) => x.id !== item.id);
  renderCoCreateList();
}

function renderCoCreateList() {
  ccCountEl.textContent = String(cocreate.items.length);
  ccItemsListEl.innerHTML = '';
  if (cocreate.items.length === 0) {
    const empty = document.createElement('div');
    empty.className = 'cc-empty-hint';
    empty.textContent = 'No items placed yet.';
    ccItemsListEl.appendChild(empty);
    return;
  }
  for (const item of cocreate.items) {
    const row = document.createElement('div');
    row.className = 'cc-item-row' + (cocreate.selected?.id === item.id ? ' selected' : '');
    const title = document.createElement('span');
    title.textContent = item.label;
    const del = document.createElement('button');
    del.className = 'cc-item-del';
    del.title = 'Remove item';
    del.textContent = '×';
    del.addEventListener('click', (e) => {
      e.stopPropagation();
      deleteCoCreateItem(item);
    });
    row.addEventListener('click', () => selectCoCreateItem(item));
    row.appendChild(title);
    row.appendChild(del);
    ccItemsListEl.appendChild(row);
  }
}

function getSpawnPose(distance = 2.2) {
  const dir = new THREE.Vector3(-Math.sin(nav.yaw), 0, -Math.cos(nav.yaw));
  const pos = camera.position.clone().addScaledVector(dir, distance);
  pos.y = 0;
  clampToRoom(pos);
  const rotY = Math.atan2(camera.position.x - pos.x, camera.position.z - pos.z);
  return { pos, rotY };
}

function buildClonedClassroomGroup(meshNamePrefix) {
  if (!currentSceneEntry?.root) return null;
  let source = null;
  currentSceneEntry.root.traverse((o) => {
    if (!source && o.isMesh && o.name === meshNamePrefix) source = o;
  });
  if (!source) {
    currentSceneEntry.root.traverse((o) => {
      if (!source && o.isMesh && o.name.startsWith(meshNamePrefix)) source = o;
    });
  }
  if (!source) return null;

  const clone = source.clone();
  clone.visible = true;
  clone.position.set(0, 0, 0);
  clone.rotation.set(0, 0, 0);
  clone.scale.set(1, 1, 1);
  if (source.userData.materials) {
    clone.userData.materials = { ...source.userData.materials };
  }

  const group = new THREE.Group();
  clone.updateMatrixWorld(true);
  const box = new THREE.Box3().setFromObject(clone);
  const center = new THREE.Vector3();
  box.getCenter(center);
  clone.position.set(-center.x, -box.min.y, -center.z);
  group.add(clone);
  return group;
}

function buildMobileWhiteboard() {
  const group = new THREE.Group();
  const frameMat = new THREE.MeshStandardMaterial({ color: 0xcbd5e1, roughness: 0.35, metalness: 0.72 });
  const darkMat = new THREE.MeshStandardMaterial({ color: 0x1e293b, roughness: 0.65, metalness: 0.3 });
  const boardMat = new THREE.MeshStandardMaterial({ color: 0xf8fafc, roughness: 0.16, metalness: 0.04 });

  // Board surface (1.50 x 1.05m centered at y=1.34)
  const board = new THREE.Mesh(new THREE.BoxGeometry(1.5, 1.05, 0.032), boardMat);
  board.position.set(0, 1.34, 0);
  board.name = 'Mobile_Whiteboard_Surface';
  group.add(board);

  // Frame trim
  const topBar = new THREE.Mesh(new THREE.BoxGeometry(1.56, 0.04, 0.045), frameMat);
  topBar.position.set(0, 1.88, 0);
  const botBar = new THREE.Mesh(new THREE.BoxGeometry(1.56, 0.04, 0.045), frameMat);
  botBar.position.set(0, 0.80, 0);
  const tray = new THREE.Mesh(new THREE.BoxGeometry(1.42, 0.025, 0.095), frameMat);
  tray.position.set(0, 0.785, 0.055);
  group.add(topBar, botBar, tray);

  // Colored markers + eraser on tray
  const markers = [
    { x: -0.22, color: 0xdc2626 },
    { x: -0.06, color: 0x2563eb },
    { x: 0.10, color: 0x111827 },
  ];
  for (const mk of markers) {
    const m = new THREE.Mesh(
      new THREE.CylinderGeometry(0.01, 0.01, 0.13, 10),
      new THREE.MeshStandardMaterial({ color: mk.color, roughness: 0.4 })
    );
    m.rotation.z = Math.PI / 2;
    m.position.set(mk.x, 0.806, 0.07);
    group.add(m);
  }
  const eraser = new THREE.Mesh(
    new THREE.BoxGeometry(0.11, 0.032, 0.048),
    new THREE.MeshStandardMaterial({ color: 0x1d4ed8, roughness: 0.7 })
  );
  eraser.position.set(0.32, 0.812, 0.065);
  group.add(eraser);

  // Upright legs, crossbars & 4 caster wheels
  for (const side of [-0.76, 0.76]) {
    const post = new THREE.Mesh(new THREE.BoxGeometry(0.04, 1.86, 0.04), frameMat);
    post.position.set(side, 0.99, 0);
    const foot = new THREE.Mesh(new THREE.BoxGeometry(0.045, 0.04, 0.56), frameMat);
    foot.position.set(side, 0.07, 0);
    group.add(post, foot);
    for (const wz of [-0.24, 0.24]) {
      const wheel = new THREE.Mesh(new THREE.CylinderGeometry(0.032, 0.032, 0.024, 12), darkMat);
      wheel.rotation.z = Math.PI / 2;
      wheel.position.set(side, 0.032, wz);
      group.add(wheel);
    }
  }
  const crossbar = new THREE.Mesh(new THREE.BoxGeometry(1.52, 0.035, 0.035), frameMat);
  crossbar.position.set(0, 0.24, 0);
  group.add(crossbar);
  return group;
}

function buildRoundTable() {
  const group = new THREE.Group();
  const woodMat = new THREE.MeshStandardMaterial({ color: 0xc9a372, roughness: 0.48, metalness: 0.04 });
  const baseMat = new THREE.MeshStandardMaterial({ color: 0x262f3d, roughness: 0.5, metalness: 0.6 });

  const top = new THREE.Mesh(new THREE.CylinderGeometry(0.60, 0.60, 0.04, 32), woodMat);
  top.position.set(0, 0.74, 0);
  const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.045, 0.055, 0.70, 18), baseMat);
  pole.position.set(0, 0.37, 0);
  group.add(top, pole);
  for (let i = 0; i < 4; i++) {
    const leg = new THREE.Mesh(new THREE.BoxGeometry(0.05, 0.035, 0.42), baseMat);
    const a = (i * Math.PI) / 2 + Math.PI / 4;
    leg.position.set(Math.sin(a) * 0.2, 0.02, Math.cos(a) * 0.2);
    leg.rotation.y = a;
    group.add(leg);
  }
  return group;
}

function buildPottedPlant() {
  const group = new THREE.Group();
  const potMat = new THREE.MeshStandardMaterial({ color: 0xb96846, roughness: 0.82, metalness: 0.02 });
  const soilMat = new THREE.MeshStandardMaterial({ color: 0x3b281c, roughness: 0.96 });
  const leafMat1 = new THREE.MeshStandardMaterial({ color: 0x2e7d47, roughness: 0.65 });
  const leafMat2 = new THREE.MeshStandardMaterial({ color: 0x3f9e59, roughness: 0.62 });

  const pot = new THREE.Mesh(new THREE.CylinderGeometry(0.20, 0.145, 0.38, 22), potMat);
  pot.position.set(0, 0.19, 0);
  const rim = new THREE.Mesh(new THREE.TorusGeometry(0.20, 0.018, 10, 24), potMat);
  rim.rotation.x = Math.PI / 2;
  rim.position.set(0, 0.375, 0);
  const soil = new THREE.Mesh(new THREE.CylinderGeometry(0.185, 0.185, 0.02, 20), soilMat);
  soil.position.set(0, 0.355, 0);
  group.add(pot, rim, soil);

  const puffs = [
    { p: [0, 0.62, 0], s: [0.22, 0.26, 0.22], m: leafMat1 },
    { p: [0.14, 0.56, 0.10], s: [0.16, 0.19, 0.16], m: leafMat2 },
    { p: [-0.15, 0.55, 0.09], s: [0.17, 0.18, 0.17], m: leafMat2 },
    { p: [0.06, 0.58, -0.14], s: [0.16, 0.21, 0.16], m: leafMat1 },
    { p: [-0.10, 0.66, -0.11], s: [0.15, 0.19, 0.15], m: leafMat2 },
    { p: [0.02, 0.84, 0.01], s: [0.18, 0.22, 0.18], m: leafMat2 },
  ];
  for (const pf of puffs) {
    const leaf = new THREE.Mesh(new THREE.IcosahedronGeometry(1.0, 1), pf.m);
    leaf.position.set(pf.p[0], pf.p[1], pf.p[2]);
    leaf.scale.set(pf.s[0], pf.s[1], pf.s[2]);
    group.add(leaf);
  }
  return group;
}

function spawnDefaultItem(kind, customPose = null) {
  let obj = null;
  let label = kind;
  if (kind === 'blue_chair') {
    obj = buildClonedClassroomGroup('Chair_01_R1C1');
    label = 'Blue Chair';
  } else if (kind === 'grey_chair') {
    obj = buildClonedClassroomGroup('Chair_09_R1C4_Grey');
    label = 'Grey Chair';
  } else if (kind === 'folding_table') {
    obj = buildClonedClassroomGroup('Front_Folding_Table');
    label = 'Folding Table';
  } else if (kind === 'whiteboard') {
    obj = buildMobileWhiteboard();
    label = 'Whiteboard';
  } else if (kind === 'round_table') {
    obj = buildRoundTable();
    label = 'Round Table';
  } else if (kind === 'plant') {
    obj = buildPottedPlant();
    label = 'Potted Plant';
  }
  if (!obj) return null;

  const pose = customPose || getSpawnPose(kind === 'whiteboard' ? 2.6 : 2.1);
  obj.position.copy(pose.pos);
  obj.rotation.y = pose.rotY;
  const item = registerCoCreateItem(obj, label, kind);
  selectCoCreateItem(item);
  return item;
}

function normalizeImportedObject(rawObj) {
  const wrapper = new THREE.Group();
  rawObj.updateMatrixWorld(true);
  const box = new THREE.Box3().setFromObject(rawObj);
  if (!box.isEmpty()) {
    const size = new THREE.Vector3();
    const center = new THREE.Vector3();
    box.getSize(size);
    box.getCenter(center);
    const maxDim = Math.max(size.x, size.y, size.z, 0.001);
    let scale = 1.0;
    if (maxDim > 1.4) scale = 1.2 / maxDim;
    else if (maxDim < 0.45) scale = 0.75 / maxDim;
    rawObj.scale.multiplyScalar(scale);
    rawObj.position.set(-center.x * scale, -box.min.y * scale, -center.z * scale);
  }
  wrapper.add(rawObj);
  return wrapper;
}

function importModelFile(file) {
  if (!file) return;
  const ext = file.name.split('.').pop().toLowerCase();
  const baseName = file.name.replace(/\.[^.]+$/, '');
  showNoticeToast(`Importing ${file.name}...`, true, 0);

  const finalize = (rawObj) => {
    const normalized = normalizeImportedObject(rawObj);
    const pose = getSpawnPose(2.3);
    normalized.position.copy(pose.pos);
    normalized.rotation.y = pose.rotY;
    const item = registerCoCreateItem(normalized, baseName, 'model');
    selectCoCreateItem(item);
    showNoticeToast(`Imported ${baseName}`, false, 2000);
  };

  if (ext === 'glb' || ext === 'gltf') {
    const url = URL.createObjectURL(file);
    loader.load(
      url,
      (gltf) => {
        URL.revokeObjectURL(url);
        finalize(gltf.scene);
      },
      undefined,
      (err) => {
        URL.revokeObjectURL(url);
        console.error('Model import failed:', err);
        showNoticeToast(`Failed to load ${file.name}`, false, 2800);
      }
    );
  } else if (ext === 'obj') {
    const reader = new FileReader();
    reader.onload = () => {
      try {
        const obj = objLoader.parse(String(reader.result));
        obj.traverse((c) => {
          if (c.isMesh && !c.material) {
            c.material = new THREE.MeshStandardMaterial({ color: 0xd1d5db, roughness: 0.55 });
          }
        });
        finalize(obj);
      } catch (err) {
        console.error('OBJ parse failed:', err);
        showNoticeToast(`Failed to parse ${file.name}`, false, 2800);
      }
    };
    reader.readAsText(file);
  } else if (ext === 'stl') {
    const reader = new FileReader();
    reader.onload = () => {
      try {
        const geo = stlLoader.parse(reader.result);
        geo.computeVertexNormals();
        const mesh = new THREE.Mesh(
          geo,
          new THREE.MeshStandardMaterial({ color: 0x94a3b8, roughness: 0.45, metalness: 0.25 })
        );
        finalize(mesh);
      } catch (err) {
        console.error('STL parse failed:', err);
        showNoticeToast(`Failed to parse ${file.name}`, false, 2800);
      }
    };
    reader.readAsArrayBuffer(file);
  } else {
    showNoticeToast('Unsupported format. Use .glb, .gltf, .obj, or .stl', false, 2600);
  }
}

function createImagePlaneObject(tex, aspect) {
  const maxSide = 1.15;
  const w = aspect >= 1 ? maxSide : maxSide * aspect;
  const h = aspect >= 1 ? maxSide / aspect : maxSide;
  const geo = new THREE.PlaneGeometry(w, h);
  const mat = new THREE.MeshBasicMaterial({
    map: tex,
    transparent: true,
    side: THREE.DoubleSide,
    toneMapped: false,
  });
  const mesh = new THREE.Mesh(geo, mat);
  mesh.name = 'Image_Plane';
  const group = new THREE.Group();
  group.add(mesh);
  return group;
}

function cancelImageStick() {
  if (cocreate.ghostMesh) {
    scene.remove(cocreate.ghostMesh);
    cocreate.ghostMesh = null;
  }
  cocreate.pendingImage = null;
  ccStickBannerEl.classList.add('hidden');
}

function enterStickModeForObject(obj, label, existingItem = null) {
  cancelImageStick();
  const ghost = obj.clone();
  ghost.traverse((c) => {
    if (c.isMesh && c.material) {
      const m = c.material.clone();
      m.transparent = true;
      m.opacity = 0.72;
      m.depthWrite = false;
      c.material = m;
    }
  });
  ghost.visible = false;
  scene.add(ghost);
  cocreate.ghostMesh = ghost;
  cocreate.pendingImage = { object: obj, label, existingItem };
  ccStickBannerEl.classList.remove('hidden');
  selectCoCreateItem(null);
}

function startImageStick(file) {
  if (!file) return;
  const url = URL.createObjectURL(file);
  const label = file.name.replace(/\.[^.]+$/, '');
  textureLoader.load(
    url,
    (tex) => {
      tex.colorSpace = THREE.SRGBColorSpace;
      tex.anisotropy = maxAniso;
      const img = tex.image;
      const aspect = img && img.height > 0 ? img.width / img.height : 1.33;
      const group = createImagePlaneObject(tex, aspect);
      enterStickModeForObject(group, label, null);
      URL.revokeObjectURL(url);
    },
    undefined,
    (err) => {
      URL.revokeObjectURL(url);
      console.error('Image import failed:', err);
      showNoticeToast(`Failed to load ${file.name}`, false, 2600);
    }
  );
}

function getStickableSurfaceMeshes() {
  const targets = [];
  if (currentSceneEntry?.meshes) {
    for (const m of currentSceneEntry.meshes) {
      if (m.visible) targets.push(m);
    }
  }
  for (const item of cocreate.items) {
    if (item.kind === 'image') continue;
    if (cocreate.pendingImage?.existingItem?.id === item.id) continue;
    item.object.traverse((c) => {
      if (c.isMesh && c.visible) targets.push(c);
    });
  }
  return targets;
}

function updateImageStickGhost(ndc) {
  if (!cocreate.pendingImage || !cocreate.ghostMesh) return false;
  raycaster.setFromCamera(ndc, camera);
  const hits = raycaster.intersectObjects(getStickableSurfaceMeshes(), false);
  if (hits.length === 0 || !hits[0].face) {
    cocreate.ghostMesh.visible = false;
    return false;
  }
  const hit = hits[0];
  const normal = hit.face.normal.clone().transformDirection(hit.object.matrixWorld).normalize();
  const camToHit = hit.point.clone().sub(camera.position).normalize();
  if (normal.dot(camToHit) > 0) normal.negate();

  const pos = hit.point.clone().addScaledVector(normal, 0.012);
  cocreate.ghostMesh.position.copy(pos);

  // Align local +Z to surface normal while keeping image upright
  if (Math.abs(normal.y) > 0.9) {
    const camFwd = new THREE.Vector3(-Math.sin(nav.yaw), 0, -Math.cos(nav.yaw)).normalize();
    cocreate.ghostMesh.up.copy(normal.y > 0 ? camFwd : camFwd.negate());
  } else {
    cocreate.ghostMesh.up.set(0, 1, 0);
  }
  cocreate.ghostMesh.lookAt(pos.clone().add(normal));
  cocreate.ghostMesh.visible = true;
  return true;
}

function commitPendingImageStick() {
  if (!cocreate.pendingImage || !cocreate.ghostMesh || !cocreate.ghostMesh.visible) return;
  const { object, label, existingItem } = cocreate.pendingImage;
  object.position.copy(cocreate.ghostMesh.position);
  object.quaternion.copy(cocreate.ghostMesh.quaternion);
  cancelImageStick();

  let item = existingItem;
  if (!item) {
    item = registerCoCreateItem(object, label, 'image');
  }
  selectCoCreateItem(item);
  showNoticeToast(`Placed "${label}"`, false, 1600);
}

function setCoCreateMode(enabled) {
  cocreate.active = enabled;
  btnCoCreate.classList.toggle('active', enabled);
  cocreatePanelEl.classList.toggle('hidden', !enabled);
  cocreateGroup.visible = enabled;

  if (enabled) {
    if (nav.autoMode) setAutoMode(false);
    if (nav.isPointerLocked) {
      document.exitPointerLock?.();
    }
    applyCoCreateChairVisibility();
    applyRenderModeToCoCreateItems(nav.renderMode);
  } else {
    cancelImageStick();
    selectCoCreateItem(null);
    applyCoCreateChairVisibility();
  }
  refreshModeBadge();
}

function toggleCoCreateMode() {
  setCoCreateMode(!cocreate.active);
}

function takeScreenshot() {
  const prevGizmoVis = gizmoHelper.visible;
  const prevGhostVis = cocreate.ghostMesh ? cocreate.ghostMesh.visible : false;
  gizmoHelper.visible = false;
  if (cocreate.ghostMesh) cocreate.ghostMesh.visible = false;

  renderer.render(scene, camera);
  const dataUrl = canvas.toDataURL('image/png');

  gizmoHelper.visible = prevGizmoVis;
  if (cocreate.ghostMesh) cocreate.ghostMesh.visible = prevGhostVis;

  const now = new Date();
  const pad = (n) => String(n).padStart(2, '0');
  const stamp = `${now.getFullYear()}${pad(now.getMonth() + 1)}${pad(now.getDate())}_${pad(now.getHours())}${pad(now.getMinutes())}${pad(now.getSeconds())}`;
  const link = document.createElement('a');
  link.download = `classroom_mw550_${stamp}.png`;
  link.href = dataUrl;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);

  shutterFlashEl.classList.add('flash');
  setTimeout(() => shutterFlashEl.classList.remove('flash'), 70);
  showNoticeToast('Screenshot saved!', false, 2200);
}

function createDemoPosterTexture() {
  const c = document.createElement('canvas');
  c.width = 640;
  c.height = 420;
  const ctx = c.getContext('2d');
  const g = ctx.createLinearGradient(0, 0, 640, 420);
  g.addColorStop(0, '#312e81');
  g.addColorStop(1, '#1d4ed8');
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, 640, 420);
  ctx.strokeStyle = 'rgba(255,255,255,0.45)';
  ctx.lineWidth = 8;
  ctx.strokeRect(18, 18, 604, 384);
  ctx.fillStyle = '#fde68a';
  ctx.font = 'bold 34px Segoe UI, sans-serif';
  ctx.fillText('CO-CREATION STUDIO', 54, 118);
  ctx.fillStyle = '#ffffff';
  ctx.font = 'bold 52px Segoe UI, sans-serif';
  ctx.fillText('MW 550 Design Lab', 54, 198);
  ctx.fillStyle = '#cbd5e1';
  ctx.font = '26px Segoe UI, sans-serif';
  ctx.fillText('Stick posters & import custom 3D models', 54, 268);
  ctx.fillText('on any wall, whiteboard, or table surface.', 54, 308);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

function checkPendingUrlCoCreate() {
  if (cocreate.urlBootstrapped) return;
  const params = new URLSearchParams(window.location.search);
  if (params.get('cocreate') !== '1') return;
  cocreate.urlBootstrapped = true;
  setCoCreateMode(true);
  if (params.get('demo') === '1') {
    const wb = spawnDefaultItem('whiteboard', { pos: new THREE.Vector3(-0.3, 0, -5.8), rotY: 0.35 });
    spawnDefaultItem('round_table', { pos: new THREE.Vector3(1.1, 0, -4.1), rotY: 0 });
    spawnDefaultItem('blue_chair', { pos: new THREE.Vector3(0.25, 0, -3.55), rotY: 0.72 });
    spawnDefaultItem('plant', { pos: new THREE.Vector3(-1.85, 0, -7.2), rotY: 0 });
    const poster = createImagePlaneObject(createDemoPosterTexture(), 640 / 420);
    poster.position.set(-3.76, 1.52, -5.65);
    poster.rotation.set(0, Math.PI / 2, 0);
    registerCoCreateItem(poster, 'Design Poster', 'image');
    if (wb) selectCoCreateItem(wb);
  }
}

function setAutoMode(enabled) {
  nav.autoMode = enabled;
  btnAuto.classList.toggle('active', enabled);
  if (enabled) {
    nav.transition = null;
    nav.velocity.set(0, 0, 0);
    let bestT = 0;
    let bestDist = Infinity;
    const samples = 120;
    const tmp = new THREE.Vector3();
    for (let i = 0; i < samples; i++) {
      const t = i / samples;
      AUTO_POS_CURVE.getPointAt(t, tmp);
      const d = tmp.distanceToSquared(camera.position);
      if (d < bestDist) {
        bestDist = d;
        bestT = t;
      }
    }
    nav.autoT = bestT;
    nav.autoBlend = 0;
    nav.autoStartPos.copy(camera.position);
    nav.autoStartYaw = nav.yaw;
    nav.autoStartPitch = nav.pitch;

    document.querySelectorAll('.preset-btn').forEach((btn) => btn.classList.remove('active'));
  }
  refreshModeBadge();
}

function toggleAutoMode() {
  setAutoMode(!nav.autoMode);
}

function toggleFlyMode() {
  if (nav.autoMode) setAutoMode(false);
  nav.flyMode = !nav.flyMode;
  btnMode.classList.toggle('active', nav.flyMode);
  btnMode.textContent = nav.flyMode ? 'Walk Mode (F)' : 'Fly Mode (F)';
  flyHintEl.innerHTML = nav.flyMode
    ? '<strong>E / Space</strong> Up &bull; <strong>Q</strong> Down &bull; <strong>F</strong> Walk Mode'
    : '<strong>C</strong> Sit/Stand &bull; <strong>F</strong> Free-Fly &bull; <strong>1–5</strong> Views &bull; <strong>0</strong> All Lights';
  refreshModeBadge();
}

function toggleSitStand() {
  if (nav.flyMode) return;
  if (nav.autoMode) setAutoMode(false);
  nav.seated = !nav.seated;
  nav.targetEyeY = nav.seated ? SIT_HEIGHT : STAND_HEIGHT;
  btnHeight.classList.toggle('active', nav.seated);
  btnHeight.textContent = nav.seated ? 'Stand (C)' : 'Sit (C)';
}

function toggleHud() {
  const willHide = !hudEl.classList.contains('hidden');
  hudEl.classList.toggle('hidden', willHide);
  btnShowHud.classList.toggle('hidden', !willHide);
}

function cycleRenderMode() {
  const idx = RENDER_MODES.indexOf(nav.renderMode);
  const next = RENDER_MODES[(idx + 1) % RENDER_MODES.length];
  setRenderMode(next);
}

btnAuto.addEventListener('click', toggleAutoMode);
btnCoCreate.addEventListener('click', toggleCoCreateMode);
btnScreenshot.addEventListener('click', takeScreenshot);
btnMode.addEventListener('click', toggleFlyMode);
btnHeight.addEventListener('click', toggleSitStand);
btnHud.addEventListener('click', toggleHud);
btnShowHud.addEventListener('click', toggleHud);
btnLightsAll.addEventListener('click', toggleAllLightRows);
btnCancelStick.addEventListener('click', cancelImageStick);

document.querySelectorAll('.cc-btn[data-spawn]').forEach((btn) => {
  btn.addEventListener('click', () => spawnDefaultItem(btn.dataset.spawn));
});

btnImportModel.addEventListener('click', () => inputImportModel.click());
inputImportModel.addEventListener('change', () => {
  for (const file of inputImportModel.files || []) importModelFile(file);
  inputImportModel.value = '';
});

btnImportImage.addEventListener('click', () => inputImportImage.click());
inputImportImage.addEventListener('change', () => {
  const file = inputImportImage.files?.[0];
  if (file) startImageStick(file);
  inputImportImage.value = '';
});

document.querySelectorAll('.cc-tmode-btn').forEach((btn) => {
  btn.addEventListener('click', () => setTransformMode(btn.dataset.tmode));
});

ccScaleSlider.addEventListener('input', () => {
  if (!cocreate.selected) return;
  const s = parseFloat(ccScaleSlider.value);
  cocreate.selected.object.scale.setScalar(s);
  ccScaleVal.textContent = `${s.toFixed(2)}×`;
});

document.querySelectorAll('.cc-mini-btn[data-rot]').forEach((btn) => {
  btn.addEventListener('click', () => {
    if (!cocreate.selected) return;
    cocreate.selected.object.rotation.y += THREE.MathUtils.degToRad(Number(btn.dataset.rot));
  });
});

btnSnapFloor.addEventListener('click', () => {
  if (!cocreate.selected) return;
  snapObjectToFloor(cocreate.selected.object);
});

btnRestick.addEventListener('click', () => {
  if (!cocreate.selected || cocreate.selected.kind !== 'image') return;
  enterStickModeForObject(cocreate.selected.object, cocreate.selected.label, cocreate.selected);
});

btnDuplicate.addEventListener('click', () => {
  const sel = cocreate.selected;
  if (!sel) return;
  const clone = sel.object.clone();
  clone.position.x += 0.35;
  clampToRoom(clone.position);
  const item = registerCoCreateItem(clone, sel.label, sel.kind);
  selectCoCreateItem(item);
});

btnDelete.addEventListener('click', () => deleteCoCreateItem(cocreate.selected));

btnClearAll.addEventListener('click', () => {
  selectCoCreateItem(null);
  for (const item of cocreate.items) cocreateGroup.remove(item.object);
  cocreate.items = [];
  renderCoCreateList();
});

// Drag-and-drop model / image import onto canvas in Co-creation Mode
canvas.addEventListener('dragover', (e) => {
  if (cocreate.active) e.preventDefault();
});
canvas.addEventListener('drop', (e) => {
  if (!cocreate.active) return;
  e.preventDefault();
  const files = Array.from(e.dataTransfer?.files || []);
  for (const file of files) {
    if (file.type.startsWith('image/')) {
      startImageStick(file);
    } else if (/\.(glb|gltf|obj|stl)$/i.test(file.name)) {
      importModelFile(file);
    }
  }
});

document.querySelectorAll('.light-btn').forEach((btn) => {
  btn.addEventListener('click', () => toggleLightRow(Number(btn.dataset.row)));
});

document.querySelectorAll('.scene-btn').forEach((btn) => {
  btn.addEventListener('click', () => switchScene(btn.dataset.sceneId));
});

document.querySelectorAll('.mode-btn').forEach((btn) => {
  btn.addEventListener('click', () => setRenderMode(btn.dataset.renderMode));
});

document.querySelectorAll('.preset-btn').forEach((btn) => {
  btn.addEventListener('click', () => transitionToPreset(Number(btn.dataset.preset)));
});

function updateKeycapUI(code, pressed) {
  const el = document.querySelector(`.keycap[data-key="${code}"]`);
  if (el) el.classList.toggle('pressed', pressed);
}

window.addEventListener('keydown', (e) => {
  if (
    e.repeat &&
    [
      'KeyF',
      'KeyC',
      'KeyH',
      'KeyP',
      'KeyM',
      'KeyL',
      'KeyB',
      'KeyK',
      'KeyG',
      'KeyR',
      'KeyU',
      'Digit6',
      'Digit7',
      'Digit8',
      'Digit9',
      'Digit0',
    ].includes(e.code)
  ) {
    return;
  }

  nav.keys.add(e.code);
  updateKeycapUI(e.code, true);

  if (
    ['KeyW', 'KeyA', 'KeyS', 'KeyD', 'ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight'].includes(
      e.code
    )
  ) {
    nav.transition = null;
    if (nav.autoMode) setAutoMode(false);
  }

  if (e.code === 'Escape' && cocreate.pendingImage) {
    cancelImageStick();
    return;
  }
  if (cocreate.active && cocreate.selected) {
    if (e.code === 'KeyG') {
      setTransformMode('translate');
      return;
    }
    if (e.code === 'KeyR') {
      setTransformMode('rotate');
      return;
    }
    if (e.code === 'KeyU') {
      setTransformMode('scale');
      return;
    }
    if (e.code === 'Delete' || e.code === 'Backspace') {
      deleteCoCreateItem(cocreate.selected);
      return;
    }
  }

  if (e.code === 'KeyB') toggleCoCreateMode();
  else if (e.code === 'KeyK') takeScreenshot();
  else if (e.code === 'KeyL') cycleScene();
  else if (e.code === 'KeyP') toggleAutoMode();
  else if (e.code === 'KeyM') cycleRenderMode();
  else if (e.code === 'KeyF') toggleFlyMode();
  else if (e.code === 'KeyC') toggleSitStand();
  else if (e.code === 'KeyH') toggleHud();
  else if (e.code === 'Digit1') transitionToPreset(0);
  else if (e.code === 'Digit2') transitionToPreset(1);
  else if (e.code === 'Digit3') transitionToPreset(2);
  else if (e.code === 'Digit4') transitionToPreset(3);
  else if (e.code === 'Digit5') transitionToPreset(4);
  else if (e.code === 'Digit6') toggleLightRow(0);
  else if (e.code === 'Digit7') toggleLightRow(1);
  else if (e.code === 'Digit8') toggleLightRow(2);
  else if (e.code === 'Digit9') toggleLightRow(3);
  else if (e.code === 'Digit0') toggleAllLightRows();
});

window.addEventListener('keyup', (e) => {
  nav.keys.delete(e.code);
  updateKeycapUI(e.code, false);
});

window.addEventListener('blur', () => {
  nav.keys.clear();
  document.querySelectorAll('.keycap.pressed').forEach((el) => el.classList.remove('pressed'));
});

let pointerDownPos = { x: 0, y: 0 };

canvas.addEventListener('mousedown', (e) => {
  if (e.button !== 0 || cocreate.isGizmoDragging) return;
  nav.transition = null;
  if (nav.autoMode) setAutoMode(false);
  nav.isDragging = true;
  nav.lastPointerX = e.clientX;
  nav.lastPointerY = e.clientY;
  pointerDownPos = { x: e.clientX, y: e.clientY };
});

window.addEventListener('mouseup', (e) => {
  if (nav.isDragging) {
    const moved = Math.hypot(e.clientX - pointerDownPos.x, e.clientY - pointerDownPos.y);
    nav.isDragging = false;
    if (moved < 5 && e.target === canvas && !cocreate.isGizmoDragging) {
      if (cocreate.active) {
        if (cocreate.pendingImage) {
          mouseNDC.x = (e.clientX / window.innerWidth) * 2 - 1;
          mouseNDC.y = -(e.clientY / window.innerHeight) * 2 + 1;
          updateImageStickGhost(mouseNDC);
          commitPendingImageStick();
        } else {
          mouseNDC.x = (e.clientX / window.innerWidth) * 2 - 1;
          mouseNDC.y = -(e.clientY / window.innerHeight) * 2 + 1;
          raycaster.setFromCamera(mouseNDC, camera);
          const pickTargets = [];
          for (const item of cocreate.items) {
            item.object.traverse((c) => {
              if (c.isMesh) pickTargets.push(c);
            });
          }
          const hits = raycaster.intersectObjects(pickTargets, false);
          if (hits.length > 0) {
            let cur = hits[0].object;
            while (cur && !cur.userData.coCreateId) cur = cur.parent;
            const found = cur ? cocreate.items.find((x) => x.id === cur.userData.coCreateId) : null;
            selectCoCreateItem(found || null);
          } else {
            selectCoCreateItem(null);
          }
        }
      } else if (!nav.isPointerLocked) {
        try {
          canvas.requestPointerLock?.();
        } catch (_) {}
      }
    }
  }
});

document.addEventListener('pointerlockchange', () => {
  nav.isPointerLocked = document.pointerLockElement === canvas;
  crosshairEl.classList.toggle('hidden', !nav.isPointerLocked);
});

const raycaster = new THREE.Raycaster();
const mouseNDC = new THREE.Vector2(0, 0);
let lastInspectCheck = 0;

window.addEventListener('mousemove', (e) => {
  const sensitivity = 0.0022;
  if (nav.isPointerLocked) {
    nav.transition = null;
    if (nav.autoMode) setAutoMode(false);
    nav.yaw -= e.movementX * sensitivity;
    nav.pitch = THREE.MathUtils.clamp(
      nav.pitch - e.movementY * sensitivity,
      -Math.PI / 2 + 0.08,
      Math.PI / 2 - 0.08
    );
    camera.rotation.set(nav.pitch, nav.yaw, 0, 'YXZ');
  } else if (nav.isDragging && !cocreate.isGizmoDragging) {
    const dx = e.clientX - nav.lastPointerX;
    const dy = e.clientY - nav.lastPointerY;
    nav.lastPointerX = e.clientX;
    nav.lastPointerY = e.clientY;
    nav.yaw += dx * sensitivity * 1.15;
    nav.pitch = THREE.MathUtils.clamp(
      nav.pitch + dy * sensitivity * 1.15,
      -Math.PI / 2 + 0.08,
      Math.PI / 2 - 0.08
    );
    camera.rotation.set(nav.pitch, nav.yaw, 0, 'YXZ');
  } else {
    mouseNDC.x = (e.clientX / window.innerWidth) * 2 - 1;
    mouseNDC.y = -(e.clientY / window.innerHeight) * 2 + 1;
    if (cocreate.active && cocreate.pendingImage) {
      updateImageStickGhost(mouseNDC);
    }
  }
});

// ============================================================================
// Room Wall Collision Clamping (Walk Mode)
// ============================================================================
function clampToRoom(pos) {
  const minX = -3.48;
  const maxZ = -0.34;
  const minZ = -9.26;
  const inGlassBay = pos.z < -2.45 && pos.z > -7.45;
  const maxX = inGlassBay ? 4.02 : 3.48;

  pos.x = THREE.MathUtils.clamp(pos.x, minX, maxX);
  pos.z = THREE.MathUtils.clamp(pos.z, minZ, maxZ);
}

// ============================================================================
// Live 2D Top-Down Minimap (Includes Live 4-Row Ceiling Light Status!)
// ============================================================================
const minimap = document.getElementById('minimap');
const mmCtx = minimap.getContext('2d');

function worldToMap(wx, wz) {
  const pad = 12;
  const mw = minimap.width - pad * 2;
  const mh = minimap.height - pad * 2;
  const u = (wx - -3.8) / 8.15;
  const v = (wz - -9.6) / 9.6;
  return [pad + u * mw, pad + v * mh];
}

function drawMinimap() {
  const ctx = mmCtx;
  ctx.clearRect(0, 0, minimap.width, minimap.height);

  const [xL, yF] = worldToMap(-3.8, -9.6);
  const [xRP, yB] = worldToMap(3.8, 0.0);
  const [xRR] = worldToMap(4.35, 0.0);
  const [, yG0] = worldToMap(3.8, -7.65);
  const [, yG1] = worldToMap(3.8, -2.25);

  ctx.fillStyle = 'rgba(255, 255, 255, 0.07)';
  ctx.fillRect(xL, yF, xRP - xL, yB - yF);
  ctx.fillRect(xRP, yG0, xRR - xRP, yG1 - yG0);

  ctx.strokeStyle = 'rgba(215, 226, 244, 0.45)';
  ctx.lineWidth = 1.5;
  ctx.strokeRect(xL, yF, xRP - xL, yB - yF);

  if (nav.autoMode) {
    ctx.save();
    ctx.strokeStyle = 'rgba(250, 204, 21, 0.45)';
    ctx.lineWidth = 1.2;
    ctx.setLineDash([3, 3]);
    ctx.beginPath();
    const pts = AUTO_POS_CURVE.getPoints(48);
    pts.forEach((pt, idx) => {
      const [mx, my] = worldToMap(pt.x, pt.z);
      if (idx === 0) ctx.moveTo(mx, my);
      else ctx.lineTo(mx, my);
    });
    ctx.closePath();
    ctx.stroke();
    ctx.restore();
  }

  ctx.strokeStyle = '#5eead4';
  ctx.lineWidth = 2.5;
  ctx.beginPath();
  ctx.moveTo(xRR, yG0);
  ctx.lineTo(xRR, yG1);
  ctx.stroke();

  const [sx0] = worldToMap(-0.67, -9.6);
  const [sx1] = worldToMap(2.77, -9.6);
  ctx.strokeStyle = nav.activeSceneId === 'empty' ? '#f8fafc' : '#60a5fa';
  ctx.lineWidth = 3;
  ctx.beginPath();
  ctx.moveTo(sx0, yF + 1);
  ctx.lineTo(sx1, yF + 1);
  ctx.stroke();

  ctx.strokeStyle = '#93c5fd';
  ctx.lineWidth = 2.5;
  for (const wy of [-1.85, -4.55, -7.25]) {
    const [, y0] = worldToMap(-3.8, wy - 0.9);
    const [, y1] = worldToMap(-3.8, wy + 0.9);
    ctx.beginPath();
    ctx.moveTo(xL + 1, y0);
    ctx.lineTo(xL + 1, y1);
    ctx.stroke();
  }

  const [px, pz] = worldToMap(-2.65, -8.15);
  ctx.fillStyle = 'rgba(226, 232, 240, 0.45)';
  ctx.fillRect(px - 9, pz - 5, 18, 10);

  if (cocreate.active) {
    for (const item of cocreate.items) {
      const [ix, iz] = worldToMap(item.object.position.x, item.object.position.z);
      const isSel = cocreate.selected?.id === item.id;
      ctx.fillStyle = isSel ? '#fbbf24' : 'rgba(167, 139, 250, 0.92)';
      ctx.fillRect(ix - 3.5, iz - 3.5, 7, 7);
      if (isSel) {
        ctx.strokeStyle = '#ffffff';
        ctx.lineWidth = 1.2;
        ctx.strokeRect(ix - 4.5, iz - 4.5, 9, 9);
      }
    }
  } else {
    const chairs = currentSceneEntry?.chairs || [];
    for (const c of chairs) {
      const [cx, cz] = worldToMap(c.x, c.z);
      ctx.fillStyle = c.isGrey ? 'rgba(156, 163, 175, 0.85)' : 'rgba(59, 130, 246, 0.85)';
      ctx.fillRect(cx - 2.5, cz - 2.5, 5, 5);
    }
  }

  // Draw 4 ceiling troffer rows (warm amber when ON, dim slate when OFF)
  TROFFER_ROWS_POS.forEach((rowLights, rIdx) => {
    const isOn = nav.activeSceneId === 'empty' ? true : nav.lightRows[rIdx];
    ctx.fillStyle = isOn ? 'rgba(253, 224, 71, 0.9)' : 'rgba(100, 116, 139, 0.35)';
    for (const l of rowLights) {
      const [lx, lz] = worldToMap(l.x, l.z);
      ctx.fillRect(lx - 5, lz - 1.5, 10, 3);
    }
  });

  const [ux, uy] = worldToMap(camera.position.x, camera.position.z);
  const fwdX = -Math.sin(nav.yaw);
  const fwdZ = -Math.cos(nav.yaw);
  const angle = Math.atan2(fwdZ, fwdX);

  ctx.fillStyle = 'rgba(250, 204, 21, 0.25)';
  ctx.beginPath();
  ctx.moveTo(ux, uy);
  ctx.arc(ux, uy, 26, angle - 0.52, angle + 0.52);
  ctx.closePath();
  ctx.fill();

  ctx.fillStyle = '#facc15';
  ctx.beginPath();
  ctx.arc(ux, uy, 4, 0, Math.PI * 2);
  ctx.fill();
  ctx.strokeStyle = '#0f172a';
  ctx.lineWidth = 1.2;
  ctx.stroke();
}

// ============================================================================
// Main Animation Loop
// ============================================================================
const clock = new THREE.Clock();
const forward = new THREE.Vector3();
const right = new THREE.Vector3();
const moveDir = new THREE.Vector3();
const autoPosTmp = new THREE.Vector3();
const autoTargetTmp = new THREE.Vector3();
const autoDirTmp = new THREE.Vector3();

function animate() {
  requestAnimationFrame(animate);
  const dt = Math.min(clock.getDelta(), 0.05);

  // Smoothly interpolate light row weights for realistic ~0.2s fluorescent fade
  const lightLerp = 1 - Math.exp(-11 * dt);
  for (let i = 0; i < 4; i++) {
    const target = nav.lightRows[i] ? 1.0 : 0.0;
    nav.lightWeights[i] += (target - nav.lightWeights[i]) * lightLerp;
  }
  sharedRowUniforms.uW1.value = nav.lightWeights[0];
  sharedRowUniforms.uW2.value = nav.lightWeights[1];
  sharedRowUniforms.uW3.value = nav.lightWeights[2];
  sharedRowUniforms.uW4.value = nav.lightWeights[3];

  // Dim frosted glass partition slightly when classroom ceiling rows are switched off
  if (currentSceneEntry && nav.activeSceneId === 'interactive' && nav.renderMode === 'baked') {
    const avgW =
      (nav.lightWeights[0] + nav.lightWeights[1] + nav.lightWeights[2] + nav.lightWeights[3]) *
      0.25;
    const tint = 0.44 + 0.56 * avgW;
    for (const gm of currentSceneEntry.frostedGlassMeshes) {
      if (gm.material && gm.material.color) {
        gm.material.color.setRGB(tint, tint, tint);
      }
    }
  }

  if (nav.autoMode) {
    nav.autoT = (nav.autoT + dt / 48.0) % 1.0;
    AUTO_POS_CURVE.getPointAt(nav.autoT, autoPosTmp);
    AUTO_TARGET_CURVE.getPointAt(nav.autoT, autoTargetTmp);

    autoDirTmp.subVectors(autoTargetTmp, autoPosTmp).normalize();
    const curveYaw = Math.atan2(-autoDirTmp.x, -autoDirTmp.z);
    const curvePitch = Math.asin(THREE.MathUtils.clamp(autoDirTmp.y, -0.98, 0.98));

    if (nav.autoBlend < 1.0) {
      nav.autoBlend = Math.min(1.0, nav.autoBlend + dt / 1.2);
      const b = nav.autoBlend * nav.autoBlend * (3 - 2 * nav.autoBlend);
      camera.position.lerpVectors(nav.autoStartPos, autoPosTmp, b);
      const dy = shortestYawDelta(nav.autoStartYaw, curveYaw);
      nav.yaw = nav.autoStartYaw + dy * b;
      nav.pitch = THREE.MathUtils.lerp(nav.autoStartPitch, curvePitch, b);
    } else {
      camera.position.copy(autoPosTmp);
      const dy = shortestYawDelta(nav.yaw, curveYaw);
      nav.yaw += dy * Math.min(1, dt * 3.5);
      nav.pitch = THREE.MathUtils.lerp(nav.pitch, curvePitch, Math.min(1, dt * 3.5));
    }
    camera.rotation.set(nav.pitch, nav.yaw, 0, 'YXZ');
  } else if (nav.transition) {
    const tr = nav.transition;
    tr.elapsed += dt;
    const rawT = Math.min(1, tr.elapsed / tr.duration);
    const t = rawT < 0.5 ? 4 * rawT * rawT * rawT : 1 - Math.pow(-2 * rawT + 2, 3) / 2;
    camera.position.lerpVectors(tr.startPos, tr.endPos, t);
    nav.yaw = THREE.MathUtils.lerp(tr.startYaw, tr.endYaw, t);
    nav.pitch = THREE.MathUtils.lerp(tr.startPitch, tr.endPitch, t);
    camera.rotation.set(nav.pitch, nav.yaw, 0, 'YXZ');
    if (rawT >= 1) nav.transition = null;
  } else {
    const fwdInput =
      (nav.keys.has('KeyW') || nav.keys.has('ArrowUp') ? 1 : 0) -
      (nav.keys.has('KeyS') || nav.keys.has('ArrowDown') ? 1 : 0);
    const sideInput =
      (nav.keys.has('KeyD') || nav.keys.has('ArrowRight') ? 1 : 0) -
      (nav.keys.has('KeyA') || nav.keys.has('ArrowLeft') ? 1 : 0);
    const upInput = nav.flyMode
      ? (nav.keys.has('KeyE') || nav.keys.has('Space') ? 1 : 0) -
        (nav.keys.has('KeyQ') ? 1 : 0)
      : 0;

    const speed =
      nav.keys.has('ShiftLeft') || nav.keys.has('ShiftRight') ? 4.2 : 2.15;

    if (nav.flyMode) {
      camera.getWorldDirection(forward);
      right.crossVectors(forward, THREE.Object3D.DEFAULT_UP).normalize();
      moveDir
        .set(0, 0, 0)
        .addScaledVector(forward, fwdInput)
        .addScaledVector(right, sideInput);
      moveDir.y += upInput;
    } else {
      forward.set(-Math.sin(nav.yaw), 0, -Math.cos(nav.yaw));
      right.set(Math.cos(nav.yaw), 0, -Math.sin(nav.yaw));
      moveDir
        .set(0, 0, 0)
        .addScaledVector(forward, fwdInput)
        .addScaledVector(right, sideInput);
    }

    if (moveDir.lengthSq() > 0) {
      moveDir.normalize().multiplyScalar(speed);
    }

    const damp = 1 - Math.exp(-12 * dt);
    nav.velocity.lerp(moveDir, damp);
    camera.position.addScaledVector(nav.velocity, dt);

    if (!nav.flyMode) {
      camera.position.y = THREE.MathUtils.lerp(
        camera.position.y,
        nav.targetEyeY,
        1 - Math.exp(-10 * dt)
      );
      clampToRoom(camera.position);
    } else {
      camera.position.y = THREE.MathUtils.clamp(camera.position.y, 0.25, 2.74);
    }
  }

  const now = performance.now();
  const inspectables = currentSceneEntry?.inspectables || [];
  if (inspectables.length > 0 && now - lastInspectCheck > 120) {
    lastInspectCheck = now;
    raycaster.setFromCamera(nav.isPointerLocked ? new THREE.Vector2(0, 0) : mouseNDC, camera);
    const hits = raycaster.intersectObjects(inspectables, false);
    if (hits.length > 0 && hits[0].distance < 7.0) {
      const pretty = hits[0].object.name.replace(/_/g, ' ');
      inspectName.textContent = pretty;
      inspectPill.classList.remove('hidden');
    } else {
      inspectPill.classList.add('hidden');
    }
  }

  drawMinimap();
  renderer.render(scene, camera);
}

window.addEventListener('resize', () => {
  camera.aspect = window.innerWidth / window.innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(window.innerWidth, window.innerHeight);
});

animate();
