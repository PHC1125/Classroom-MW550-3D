import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/examples/jsm/loaders/DRACOLoader.js';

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

  document.querySelectorAll('.mode-btn').forEach((btn) => {
    btn.classList.toggle('active', btn.dataset.renderMode === mode);
  });
}

async function loadInteractiveLightmaps(onProgressFraction) {
  const res = await fetch('./lightmaps/manifest.json');
  if (!res.ok) throw new Error(`Failed to fetch lightmap manifest: HTTP ${res.status}`);
  const manifest = await res.json();
  const { passes, atlases, maxRad } = manifest;
  const total = passes.length * atlases.length;
  let loadedCount = 0;

  const jobs = [];
  const atlasTextures = {};
  for (const atlas of atlases) {
    atlasTextures[atlas] = {};
  }

  for (const pass of passes) {
    for (const atlas of atlases) {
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
  for (const atlas of atlases) {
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

  return { root, meshes, inspectables, chairs, frostedGlassMeshes };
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
const btnLightsAll = document.getElementById('btn-lights-all');
const hudEl = document.getElementById('hud');
const flyHintEl = document.getElementById('fly-hint');
const inspectPill = document.getElementById('inspect-pill');
const inspectName = document.getElementById('inspect-name');

function refreshModeBadge() {
  modeBadgeEl.classList.remove('fly', 'auto');
  if (nav.autoMode) {
    modeBadgeEl.textContent = 'AUTO';
    modeBadgeEl.classList.add('auto');
  } else if (nav.flyMode) {
    modeBadgeEl.textContent = 'FLY';
    modeBadgeEl.classList.add('fly');
  } else {
    modeBadgeEl.textContent = 'WALK';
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
btnMode.addEventListener('click', toggleFlyMode);
btnHeight.addEventListener('click', toggleSitStand);
btnHud.addEventListener('click', toggleHud);
btnShowHud.addEventListener('click', toggleHud);
btnLightsAll.addEventListener('click', toggleAllLightRows);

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
    ['KeyF', 'KeyC', 'KeyH', 'KeyP', 'KeyM', 'KeyL', 'Digit6', 'Digit7', 'Digit8', 'Digit9', 'Digit0'].includes(
      e.code
    )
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

  if (e.code === 'KeyL') cycleScene();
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
  if (e.button !== 0) return;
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
    if (moved < 5 && e.target === canvas && !nav.isPointerLocked) {
      try {
        canvas.requestPointerLock?.();
      } catch (_) {}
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
  } else if (nav.isDragging) {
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

  const chairs = currentSceneEntry?.chairs || [];
  for (const c of chairs) {
    const [cx, cz] = worldToMap(c.x, c.z);
    ctx.fillStyle = c.isGrey ? 'rgba(156, 163, 175, 0.85)' : 'rgba(59, 130, 246, 0.85)';
    ctx.fillRect(cx - 2.5, cz - 2.5, 5, 5);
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
