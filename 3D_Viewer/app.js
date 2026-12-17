/* ═══════════════════════════════════════════════════════════════
   山东大学校园 3D · 山海之间 — SDU Campus Atlas
   Offline Three.js (r170) viewer for the two exported campus GLBs.
   Works from a local HTTP server (index.html) or as a standalone
   file:// document with embedded models (SDU_Campus_3D_Viewer.html).
   No network access at runtime. No external fonts or textures.
   ═══════════════════════════════════════════════════════════════ */

import * as THREE from 'three';
import { OrbitControls } from './vendor/three/examples/jsm/controls/OrbitControls.js';
import { GLTFLoader } from './vendor/three/examples/jsm/loaders/GLTFLoader.js';

/* ───────────────────────── constants ───────────────────────── */

const STANDALONE = (typeof window.__SDU_STANDALONE__ === 'object' && window.__SDU_STANDALONE__)
  ? window.__SDU_STANDALONE__
  : null;

const CAMPUS_ORDER = ['qingdao', 'jinan'];

const CAMPUS_META = {
  qingdao: {
    title: '青岛校区',
    tagline: '向海而书',
    taglineEn: 'A CAMPUS BY THE SEA',
    place: '青岛 · 即墨 · 鳌山湾畔',
    coords: '36.3656° N · 120.6820° E',
    file: './models/Shandong_University_Qingdao_Campus.glb',
    bytes: 26900688,
    vegCount: 3158,
  },
  jinan: {
    title: '济南中心校区',
    tagline: '钟鸣泉城',
    taglineEn: 'THE BELL OF JINAN',
    place: '济南 · 历城 · 山大南路',
    coords: '36.6760° N · 117.0543° E',
    file: './models/Shandong_University_Jinan_Center_Campus.glb',
    bytes: 20680008,
    vegCount: 817,
  },
};

/* Optional manual orbit-target tweaks, keyed by campus → preset id.
   Initial camera position, look direction and FOV always come from
   presets.json; only the pivot point can be nudged here if a raycast
   does not land somewhere useful. */
const PRESET_TARGET_TWEAKS = {
  qingdao: {},
  jinan: {},
};

class ViewerError extends Error {
  constructor(code, message) {
    super(message || code);
    this.name = 'ViewerError';
    this.code = code;
  }
}

/* ───────────────────────── state ───────────────────────── */

const state = {
  campus: 'qingdao',
  presetId: 'p01',
  autoRotate: false,
  vegetation: true,
  interacting: false,
  loading: false,
  ready: false,
  tween: null,
};

const quality = {
  pixelRatio: 1,
  autoReduced: false,
  lowMs: 0,
  warnedSlow: false,
};

const perf = {
  fps: null,
  frames: 0,
  windowStart: 0,
  wasContinuous: false,
  lastUi: 0,
  lastStat: 0,
};

let presetsAll = null;
let renderer = null;
let scene = null;
let camera = null;
let controls = null;
let activeRuntime = null;
let gpuName = 'WebGL 2';
let toastTimer = 0;
let perfPanelOpen = false;

const runtimes = new Map();
const raycaster = new THREE.Raycaster();
const tmpVec = new THREE.Vector3();
const tmpVec2 = new THREE.Vector3();
const tmpMat = new THREE.Matrix4();
const clock = new THREE.Clock();
const TIMING = { start: (typeof performance !== 'undefined' ? performance.now() : 0), marks: [] };
function mark(name) { TIMING.marks.push([name, Math.round(performance.now() - TIMING.start)]); }

let needsRender = true;
let ui = null;

/* ───────────────────────── small helpers ───────────────────────── */

function $(id) { return document.getElementById(id); }

const fmtInt = (n) => Number(n || 0).toLocaleString('en-US');

function fmtTri(n) {
  n = Number(n) || 0;
  if (n >= 1e6) return (n / 1e6).toFixed(2) + 'M';
  if (n >= 1e3) return Math.round(n / 1e3) + 'K';
  return String(Math.round(n));
}

function fmtMB(bytes) {
  return (bytes / 1e6).toFixed(1);
}

function nextPaint() {
  return new Promise((resolve) => {
    requestAnimationFrame(() => setTimeout(resolve, 0));
  });
}

function toError(err, fallback) {
  if (err instanceof Error) return err;
  if (err && err.message) return new Error(err.message);
  return new Error(fallback || '未知错误');
}

function triCountOfGeometry(geo) {
  if (!geo) return 0;
  const pos = geo.getAttribute && geo.getAttribute('position');
  if (!pos) return 0;
  if (geo.index) return Math.floor(geo.index.count / 3);
  return Math.floor(pos.count / 3);
}

function countTriangles(root) {
  let total = 0;
  root.traverse((o) => {
    if (!o.isMesh) return;
    const t = triCountOfGeometry(o.geometry);
    if (o.isInstancedMesh) total += t * o.count;
    else total += t;
  });
  return total;
}

/* ───────────────────────── DOM cache ───────────────────────── */

function cacheUi() {
  ui = {
    canvas: $('scene'),
    topbar: $('topbar'),
    tabs: Array.from(document.querySelectorAll('.campus-tab')),
    campusTitle: $('campus-title'),
    campusTag: $('campus-tag'),
    campusPlace: $('campus-place'),
    campusCoords: $('campus-coords'),
    presetCount: $('preset-count'),
    presetList: $('preset-list'),
    presetScroll: $('preset-scroll'),
    vegDetail: $('veg-detail'),
    vegState: $('veg-state'),
    toggleVeg: $('toggle-veg'),
    btnReset: $('btn-reset'),
    btnAutoRotate: $('btn-autorotate'),
    btnPerf: $('btn-perf'),
    btnHelp: $('btn-help'),
    btnFull: $('btn-full'),
    statPill: $('stat-pill'),
    statText: $('stat-text'),
    toast: $('toast'),
    helpDialog: $('help-dialog'),
    perfPanel: $('perf-panel'),
    perfFps: $('perf-fps'),
    perfCalls: $('perf-calls'),
    perfTris: $('perf-tris'),
    perfDpr: $('perf-dpr'),
    perfRes: $('perf-res'),
    perfGpu: $('perf-gpu'),
    perfVegStats: $('perf-veg-stats'),
    loading: $('loading'),
    loadingTitleMain: $('loading-title-main'),
    loadingTitleTag: $('loading-title-tag'),
    loadingDetail: $('loading-detail'),
    loadingStage: $('loading-stage'),
    loadingBar: $('loading-bar'),
    loadingPercent: $('loading-percent'),
    loadingBytes: $('loading-bytes'),
    loadingProgress: $('loading-progress'),
    fatal: $('fatal'),
    fatalTitle: $('fatal-title'),
    fatalMessage: $('fatal-message'),
    fatalHints: $('fatal-hints'),
    fatalRetry: $('fatal-retry'),
  };
}

/* ───────────────────────── toast / overlay ───────────────────────── */

function showToast(message, ms = 2600) {
  clearTimeout(toastTimer);
  ui.toast.textContent = message;
  ui.toast.classList.add('is-visible');
  toastTimer = window.setTimeout(() => ui.toast.classList.remove('is-visible'), ms);
}

function showLoading(key) {
  const meta = CAMPUS_META[key];
  ui.loadingTitleMain.textContent = meta.title;
  ui.loadingTitleTag.textContent = meta.tagline;
  ui.loadingDetail.textContent = '正在铺开你的校园…';
  ui.loadingStage.textContent = '连接本地模型';
  ui.loading.classList.remove('is-hidden');
  ui.loading.setAttribute('aria-hidden', 'false');
  setLoadingProgress(0, 0, meta.bytes);
}

function setLoadingStage(text) {
  if (ui.loadingStage.textContent !== text) ui.loadingStage.textContent = text;
}

function setLoadingProgress(fraction, loadedBytes, totalBytes) {
  const f = Math.max(0, Math.min(1, Number(fraction) || 0));
  const pct = Math.round(f * 100);
  ui.loadingBar.style.width = (f * 100).toFixed(1) + '%';
  ui.loadingPercent.textContent = pct + '%';
  ui.loadingProgress.setAttribute('aria-valuenow', String(pct));
  if (totalBytes) {
    ui.loadingBytes.textContent = `${fmtMB(loadedBytes || 0)} / ${fmtMB(totalBytes)} MB`;
  }
}

function finishLoading(key) {
  setLoadingStage('校园已就绪');
  ui.loadingPercent.textContent = '100%';
  ui.loadingBar.style.width = '100%';
  ui.loading.classList.add('is-hidden');
  ui.loading.setAttribute('aria-hidden', 'true');
  document.body.dataset.ready = key;
  document.body.classList.remove('is-loading');
}

function showFatal(title, message, hints) {
  ui.fatalTitle.textContent = title || '未能打开校园';
  ui.fatalMessage.textContent = message || '场景没有成功载入。';
  ui.fatalHints.replaceChildren();
  (hints || []).forEach((h) => {
    const li = document.createElement('li');
    li.textContent = h;
    ui.fatalHints.appendChild(li);
  });
  ui.fatal.hidden = false;
  ui.loading.classList.add('is-hidden');
}

function setBusy(busy) {
  document.body.classList.toggle('is-loading', busy);
  ui.tabs.forEach((b) => { b.disabled = busy; });
}

/* ───────────────────────── renderer & scene ───────────────────────── */

function createRenderer() {
  let r;
  try {
    r = new THREE.WebGLRenderer({
      canvas: ui.canvas,
      antialias: true,
      alpha: true,
      powerPreference: 'high-performance',
      stencil: false,
    });
  } catch (err) {
    throw new ViewerError('WEBGL', '无法创建 WebGL 上下文。');
  }
  if (!r || !r.getContext()) throw new ViewerError('WEBGL', '无法创建 WebGL 上下文。');

  quality.pixelRatio = Math.min(window.devicePixelRatio || 1, 1.75);

  r.outputColorSpace = THREE.SRGBColorSpace;
  r.toneMapping = THREE.ACESFilmicToneMapping;
  r.toneMappingExposure = 0.98;
  r.shadowMap.enabled = false;
  r.setClearColor(0x000000, 0);
  r.autoClear = true;

  try {
    const gl = r.getContext();
    const ext = gl.getExtension('WEBGL_debug_renderer_info');
    gpuName = String((ext && gl.getParameter(ext.UNMASKED_RENDERER_WEBGL)) || gl.getParameter(gl.RENDERER) || 'WebGL 2');
  } catch (err) {
    gpuName = 'WebGL 2';
  }

  return r;
}

function setupScene() {
  scene = new THREE.Scene();
  scene.background = null;
  scene.fog = new THREE.Fog(0xcbdde9, 1600, 8200);

  camera = new THREE.PerspectiveCamera(38.49, 1, 0.5, 16000);
  camera.position.set(540, 760, 1335);

  // Clean daylight: cool sky fill from above, warm bounce from the ground,
  // one warm sun, one faint cool counter-light, and soft studio reflections.
  const hemi = new THREE.HemisphereLight(0xe8f3ff, 0x8f8876, 0.6);
  hemi.position.set(0, 800, 0);
  scene.add(hemi);

  const sun = new THREE.DirectionalLight(0xfff1d8, 2.0);
  sun.position.set(640, 1150, 820);
  scene.add(sun);

  const fill = new THREE.DirectionalLight(0xc2d9f2, 0.22);
  fill.position.set(-620, 420, -760);
  scene.add(fill);

  // Soft daylight IBL, prefiltered with PMREM. The equirect source is a
  // tiny procedural sky (zenith blue → hazy horizon → warm ground, with a
  // sun disc aligned to the DirectionalLight). It is far cheaper to build
  // than loading/prefiltering a studio HDR scene and matches this outdoor
  // daylight scene much better than an indoor "room" environment.
  try {
    const env = buildDaylightEnvironment();
    const pmrem = new THREE.PMREMGenerator(renderer);
    const envTarget = pmrem.fromEquirectangular(env.texture);
    scene.environment = envTarget.texture;
    scene.environmentIntensity = 0.55;
    env.texture.dispose();
    pmrem.dispose();
  } catch (err) {
    // IBL is a refinement — hemisphere + sun lights still give a usable scene.
  }
}

function buildDaylightEnvironment() {
  const W = 256;
  const H = 128;
  const data = new Float32Array(W * H * 4);
  const sunDir = new THREE.Vector3(640, 1150, 820).normalize();
  const sunU = Math.atan2(sunDir.z, sunDir.x) / (Math.PI * 2) + 0.5;
  const sunV = Math.asin(THREE.MathUtils.clamp(sunDir.y, -1, 1)) / Math.PI + 0.5;
  const sunPhi = (sunU - 0.5) * Math.PI * 2;
  const sunTheta = (sunV - 0.5) * Math.PI;
  const sunVec = [Math.cos(sunTheta) * Math.cos(sunPhi), Math.sin(sunTheta), Math.cos(sunTheta) * Math.sin(sunPhi)];
  const mix = (a, b, t) => a + (b - a) * t;

  for (let y = 0; y < H; y++) {
    const v = (y + 0.5) / H;
    const theta = (v - 0.5) * Math.PI;
    const sy = Math.sin(theta);
    for (let x = 0; x < W; x++) {
      const u = (x + 0.5) / W;
      const phi = (u - 0.5) * Math.PI * 2;
      const dx = Math.cos(theta) * Math.cos(phi);
      const dz = Math.cos(theta) * Math.sin(phi);
      let r, g, b;

      if (sy >= 0) {
        const t = Math.pow(sy, 0.55);
        r = mix(0.82, 0.25, t);
        g = mix(0.90, 0.48, t);
        b = mix(0.99, 0.86, t);
      } else {
        const t = Math.min(1, -sy * 2.1);
        r = mix(0.62, 0.17, t);
        g = mix(0.59, 0.16, t);
        b = mix(0.53, 0.14, t);
      }

      const dot = Math.max(-1, Math.min(1, dx * sunVec[0] + sy * sunVec[1] + dz * sunVec[2]));
      const ang = Math.acos(dot);
      const disc = Math.exp(-(ang * ang) / (0.045 * 0.045));
      const halo = Math.exp(-(ang * ang) / (0.32 * 0.32));
      r += disc * 9.0 + halo * 0.55;
      g += disc * 7.6 + halo * 0.47;
      b += disc * 5.4 + halo * 0.36;

      const i = (y * W + x) * 4;
      data[i] = r; data[i + 1] = g; data[i + 2] = b; data[i + 3] = 1;
    }
  }

  const texture = new THREE.DataTexture(data, W, H, THREE.RGBAFormat, THREE.FloatType);
  texture.mapping = THREE.EquirectangularReflectionMapping;
  texture.colorSpace = THREE.LinearSRGBColorSpace;
  texture.minFilter = THREE.LinearFilter;
  texture.magFilter = THREE.LinearFilter;
  texture.generateMipmaps = false;
  texture.needsUpdate = true;
  return { texture };
}


function setupControls() {
  controls = new OrbitControls(camera, ui.canvas);
  controls.enableDamping = true;
  controls.dampingFactor = 0.075;
  controls.rotateSpeed = 0.62;
  controls.zoomSpeed = 0.85;
  controls.panSpeed = 0.82;
  controls.screenSpacePanning = true;
  controls.zoomToCursor = false;
  controls.minDistance = 7;
  controls.maxDistance = 4200;
  controls.minPolarAngle = 0.015;
  controls.maxPolarAngle = Math.PI * 0.62;
  controls.target.set(53.72, 0, 262.18);
  controls.autoRotate = false;
  controls.autoRotateSpeed = 0.55;

  // Any genuine pointer interaction hands the camera back to the user:
  // cancel a running tween and drop the preset highlight (free-roam view).
  controls.addEventListener('start', onControlStart);
  controls.addEventListener('end', onControlEnd);

  // Panning needs no custom mapping: OrbitControls r170 already maps
  // right-drag AND Shift/Ctrl/Meta + left-drag to PAN (left-drag alone is
  // ROTATE). We deliberately do not touch mouseButtons here — overriding
  // LEFT=PAN while Shift is held would toggle it back to ROTATE.

  ui.canvas.addEventListener('dblclick', (e) => {
    if (!activeRuntime || state.loading) return;
    const rect = ui.canvas.getBoundingClientRect();
    const ndc = new THREE.Vector2(
      ((e.clientX - rect.left) / rect.width) * 2 - 1,
      -((e.clientY - rect.top) / rect.height) * 2 + 1
    );
    focusAtNdc(ndc);
  });

  window.addEventListener('resize', updateSize, { passive: true });
}

function onControlStart() {
  state.interacting = true;
  document.body.classList.add('is-dragging');
  if (state.tween) state.tween = null;
  if (state.presetId !== null) {
    state.presetId = null;
    updatePresetActive();
  }
  needsRender = true;
}

function onControlEnd() {
  state.interacting = false;
  document.body.classList.remove('is-dragging');
  needsRender = true;
}

function updateSize() {
  if (!renderer || !camera) return;
  const w = Math.max(1, window.innerWidth);
  const h = Math.max(1, window.innerHeight);
  renderer.setPixelRatio(quality.pixelRatio);
  renderer.setSize(w, h, false);
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
  needsRender = true;
  if (perfPanelOpen) updatePerfReadouts();
}

/* ───────────────────────── model loading ───────────────────────── */

async function loadPresets() {
  if (STANDALONE) {
    if (!STANDALONE.presets) throw new ViewerError('PRESETS', '内嵌的观景台数据缺失。');
    return STANDALONE.presets;
  }
  let res;
  try {
    res = await fetch('./presets.json', { cache: 'no-store' });
  } catch (err) {
    throw new ViewerError('PRESETS', '读取 presets.json 失败。');
  }
  if (!res.ok) throw new ViewerError('PRESETS', `读取 presets.json 失败（HTTP ${res.status}）。`);
  return res.json();
}

/**
 * Decode a base64 payload in chunks so the loading overlay can keep
 * painting. Used only by the standalone file:// build.
 */
async function decodeBase64Chunked(text, onProgress) {
  const s = text.trim();
  const len = s.length;
  if (!len) throw new ViewerError('EMBED', '内嵌模型数据为空。');
  let padding = 0;
  if (s.endsWith('==')) padding = 2;
  else if (s.endsWith('=')) padding = 1;
  const byteLength = Math.floor(len / 4) * 3 - padding;
  const out = new Uint8Array(byteLength);
  const CHUNK = 4 * 1024 * 1024; // multiple of 4 → safe split points
  let written = 0;
  for (let at = 0; at < len; at += CHUNK) {
    const piece = s.slice(at, Math.min(len, at + CHUNK));
    const binary = atob(piece);
    for (let i = 0; i < binary.length; i++) out[written++] = binary.charCodeAt(i);
    if (onProgress) onProgress(written / byteLength);
    await new Promise((r) => setTimeout(r, 0));
  }
  return out.buffer;
}

function loadGltfLocal(key, onFraction) {
  const meta = CAMPUS_META[key];
  const loader = new GLTFLoader();
  return new Promise((resolve, reject) => {
    try {
      loader.load(
        meta.file,
        (gltf) => resolve(gltf),
        (evt) => {
          const total = (evt && evt.total) ? evt.total : meta.bytes;
          const loaded = evt && evt.loaded ? evt.loaded : 0;
          const clamped = Math.min(0.82, (loaded / total) * 0.82);
          onFraction(clamped, loaded, total);
        },
        (err) => reject(new ViewerError('MODEL', toError(err, '模型文件载入失败').message || '模型文件载入失败'))
      );
    } catch (err) {
      reject(toError(err, '模型文件载入失败'));
    }
  });
}

async function loadGltfStandalone(key, onFraction) {
  const meta = CAMPUS_META[key];
  const id = STANDALONE.models && STANDALONE.models[key];
  const el = id ? document.getElementById(id) : null;
  if (!el) throw new ViewerError('EMBED', '内嵌模型数据缺失，请重新生成单文件查看器。');

  setLoadingStage('读取内嵌模型');
  const base64 = el.textContent || '';
  const buffer = await decodeBase64Chunked(base64, (f) => {
    onFraction(0.06 + f * 0.26, f * meta.bytes, meta.bytes);
  });
  // Release the (potentially 36 MB) text node as soon as it has been decoded.
  el.textContent = '';
  el.remove();

  setLoadingStage('解析几何与材质…');
  onFraction(0.33, meta.bytes, meta.bytes);
  await nextPaint();

  const loader = new GLTFLoader();
  const gltf = await new Promise((resolve, reject) => {
    try {
      loader.parse(buffer, '', resolve, (err) => reject(toError(err, '内嵌 GLB 解析失败')));
    } catch (err) {
      reject(toError(err, '内嵌 GLB 解析失败'));
    }
  });
  return gltf;
}

async function selectCampus(key, options = {}) {
  if (!CAMPUS_META[key]) return false;
  if (state.loading) return false;
  if (key === state.campus && state.ready) return true;

  const cached = runtimes.get(key);
  if (cached) {
    activateCampus(key, cached);
    return true;
  }

  state.loading = true;
  state.ready = false;
  document.body.removeAttribute('data-ready');
  document.body.dataset.campus = key;
  setBusy(true);
  showLoading(key);
  updateCampusTabs(key);
  mark('loading-start:' + key);

  try {
    const meta = CAMPUS_META[key];
    let gltf;
    if (STANDALONE) {
      gltf = await loadGltfStandalone(key, (fraction, loaded, total) => {
        setLoadingProgress(0.02 + fraction, loaded, total || meta.bytes);
      });
      // loadGltfStandalone already reported up to 0.33; re-base to 0..0.86
      setLoadingProgress(0.86, meta.bytes, meta.bytes);
    } else {
      setLoadingStage('下载模型 · 本地');
      gltf = await loadGltfLocal(key, (fraction, loaded, total) => {
        setLoadingProgress(fraction, loaded, total);
        setLoadingStage('下载模型 · 本地');
      });
      setLoadingProgress(0.84, meta.bytes, meta.bytes);
    }

    mark('gltf-parsed:' + key);
    setLoadingStage('整理光照与树实例…');
    ui.loadingDetail.textContent = '正在布置光照、天空与观景台…';
    if (STANDALONE) setLoadingProgress(0.9, meta.bytes, meta.bytes);
    else setLoadingProgress(0.88, meta.bytes, meta.bytes);
    await nextPaint();

    const runtime = prepareCampus(key, gltf);
    runtimes.set(key, runtime);
    mark('prepared:' + key);

    setLoadingStage('校园已就绪');
    setLoadingProgress(1, meta.bytes, meta.bytes);
    await nextPaint();

    activateCampus(key, runtime);
    mark('activated:' + key);
    finishLoading(key);
    mark('finished:' + key);
    state.loading = false;
    setBusy(false);
    return true;
  } catch (err) {
    state.loading = false;
    setBusy(false);
    const e = toError(err, '未知错误');
    const isWebgl = e.code === 'WEBGL';
    showFatal(
      isWebgl ? '此浏览器无法启用 WebGL' : '校园模型没有成功载入',
      isWebgl
        ? '3D 场景需要 WebGL 2。请换用新版 Chrome / Safari / Edge，并确认浏览器的「硬件加速」已打开。'
        : `读取 ${CAMPUS_META[key].title} 的模型时遇到问题：${e.message || '未知错误'}`,
      isWebgl
        ? ['使用最新版 Chrome、Safari 或 Edge 重新打开本页。', '在浏览器设置中打开「使用图形加速 / 硬件加速」后重试。', '也可以返回文件夹，双击「打开3D校园查看器.command」。']
        : ['确认 3D_Viewer/models 里的两个 .glb 与 presets.json 都在原位置。', '如果打开的是单文件 HTML，请重新运行 python3 make_standalone.py 生成。', '也可以返回文件夹，双击「打开3D校园查看器.command」。']
    );
    return false;
  }
}

function activateCampus(key, runtime) {
  const meta = CAMPUS_META[key];

  if (activeRuntime && activeRuntime !== runtime) activeRuntime.root.visible = false;
  if (!runtime.inScene) {
    scene.add(runtime.root);
    runtime.inScene = true;
  }
  runtime.root.visible = true;
  runtime.vegGroup.visible = state.vegetation;
  activeRuntime = runtime;
  state.campus = key;
  state.ready = true;

  document.body.dataset.campus = key;
  document.body.removeAttribute('data-ready');

  ui.campusTitle.textContent = meta.title;
  ui.campusTag.textContent = meta.tagline;
  ui.campusPlace.textContent = meta.place;
  ui.campusCoords.textContent = meta.coords;
  document.title = `山东大学校园 3D · ${meta.title} ${meta.tagline} · 山海之间`;

  updateCampusTabs(key);
  buildPresetList(key);

  state.presetId = 'p01';
  state.tween = null;
  flushOrbitInertia();
  applyPresetView('p01', { immediate: true });
  syncVegetationUi(runtime);
  updateStatsUI();
  updateAutoRotateUi();

  document.body.dataset.ready = key;
  document.body.dataset.loaded = String(runtimes.size);
  needsRender = true;

  if (perfPanelOpen) updatePerfReadouts();

  try {
    window.dispatchEvent(new CustomEvent('sdu-campus-ready', { detail: { campus: key, preset: 'p01' } }));
  } catch (err) { /* CustomEvent should always exist in supported browsers */ }
}

/* ───────────────────────── model preparation ───────────────────────── */

function tuneMaterials(root) {
  const seen = new Set();
  root.traverse((o) => {
    if (!o.isMesh) return;
    const mats = Array.isArray(o.material) ? o.material : [o.material];
    for (const m of mats) {
      if (!m || seen.has(m)) continue;
      seen.add(m);
      if (m.isMeshStandardMaterial) {
        // Blender exported Principled BSDF → PBR factors as-is. Materials are
        // opaque, double-sided and use no textures. Keep their physical values;
        // the daylight rig + soft PMREM environment supplies the highlights.
        m.envMapIntensity = 1.0;
        if (m.metalness > 0.9) m.metalness = 0.9;
        if (m.roughness < 0.04) m.roughness = 0.04;
      }
    }
  });
}

/**
 * The GLBs contain 817 (Jinan) / 3158 (Qingdao) tree nodes named
 * "GN Instance" sharing a handful of meshes. Rendering them naïvely means
 * thousands of draw calls per frame (3–4 primitives per tree). We merge all
 * leaf meshes with the same geometry + material into InstancedMesh objects
 * inside a dedicated "vegetation" group. Geometry, transforms, materials
 * and the resulting image are unchanged — only the draw-call count drops.
 */
function prepareCampus(key, gltf) {
  const root = gltf.scene;
  root.updateMatrixWorld(true);
  tuneMaterials(root);

  const sourceTriangles = countTriangles(root);

  const candidates = [];
  root.traverse((o) => {
    // GLTFLoader sanitises node names ("GN Instance" → "GN_Instance",
    // duplicates get a numeric suffix), so accept both spellings/prefixes.
    if (o.name && /^GN[_ ]Instance/.test(o.name)) candidates.push(o);
  });
  const candidateSet = new Set(candidates);
  const topInstances = candidates.filter((o) => {
    let p = o.parent;
    while (p) {
      if (candidateSet.has(p)) return false;
      p = p.parent;
    }
    return true;
  });

  const buckets = new Map();
  const rootInverse = new THREE.Matrix4().copy(root.matrixWorld).invert();
  let skippedInstances = 0;
  let vegTreeCount = 0;

  for (const holder of topInstances) {
    const leaves = [];
    holder.traverse((o) => { if (o.isMesh && !o.isInstancedMesh) leaves.push(o); });
    if (!leaves.length || leaves.some((l) => Array.isArray(l.material))) {
      skippedInstances++;
      continue;
    }
    for (const leaf of leaves) {
      const g = leaf.geometry;
      const mat = leaf.material;
      if (!g || !mat) continue;
      const k = g.uuid + '|' + mat.uuid;
      let b = buckets.get(k);
      if (!b) {
        b = { geometry: g, material: mat, matrices: [] };
        buckets.set(k, b);
      }
      tmpMat.multiplyMatrices(rootInverse, leaf.matrixWorld);
      b.matrices.push(tmpMat.clone());
    }
    if (holder.parent) holder.parent.remove(holder);
    vegTreeCount++;
  }

  const vegGroup = new THREE.Group();
  vegGroup.name = '植被 · 实例化';
  let vegTriangles = 0;
  let vegSlots = 0;

  for (const b of buckets.values()) {
    const im = new THREE.InstancedMesh(b.geometry, b.material, b.matrices.length);
    for (let i = 0; i < b.matrices.length; i++) im.setMatrixAt(i, b.matrices[i]);
    im.instanceMatrix.needsUpdate = true;
    im.frustumCulled = true;
    im.name = '植被实例 · ' + (b.material.name || '叶');
    im.userData.vegetation = true;
    im.computeBoundingSphere();
    vegGroup.add(im);
    vegTriangles += triCountOfGeometry(b.geometry) * b.matrices.length;
    vegSlots += b.matrices.length;
  }
  if (vegGroup.children.length) root.add(vegGroup);

  // Objects offered to the double-click focus raycast: all non-vegetation
  // surfaces (buildings, landmarks, plazas, ground). Kept as a flat array so
  // Raycaster never has to walk the InstancedMesh trees.
  const targets = [];
  root.traverse((o) => {
    if (o.isMesh && !o.userData.vegetation) targets.push(o);
  });

  const stats = {
    sourceTriangles,
    effectiveTriangles: sourceTriangles,
    vegTriangles,
    staticTriangles: sourceTriangles - vegTriangles,
    vegTreeCount,
    vegSlots,
    instancedMeshes: buckets.size,
    skippedInstances,
    meshTargets: targets.length,
  };

  try {
    console.info(
      `[SDU 3D] ${key}: ${fmtTri(stats.effectiveTriangles)} tris · ` +
      `${fmtInt(vegTreeCount)} tree instances → ${buckets.size} InstancedMesh · ` +
      `${targets.length} static meshes`
    );
  } catch (err) { /* logging is optional */ }

  return {
    key,
    root,
    vegGroup,
    targets,
    stats,
    views: new Map(),
    inScene: false,
  };
}

/* ───────────────────────── presets & camera ───────────────────────── */

function buildPresetList(key) {
  const list = presetsAll[key] || [];
  ui.presetList.replaceChildren();
  for (const p of list) {
    const li = document.createElement('li');
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'preset-btn';
    btn.dataset.presetId = p.id;
    btn.title = p.name || p.label;
    btn.setAttribute('aria-pressed', 'false');

    const num = document.createElement('span');
    num.className = 'preset-num';
    num.textContent = String(p.id).replace(/^p/i, '').padStart(2, '0');

    const label = document.createElement('span');
    label.className = 'preset-label';
    label.textContent = p.label;

    const arrow = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    arrow.setAttribute('viewBox', '0 0 12 12');
    arrow.setAttribute('fill', 'none');
    arrow.setAttribute('aria-hidden', 'true');
    arrow.classList.add('preset-arrow');
    const path = document.createElementNS('http://www.w3.org/2000/svg', 'path');
    path.setAttribute('d', 'M2.5 6h7M6.2 2.7 9.5 6l-3.3 3.3');
    path.setAttribute('stroke', 'currentColor');
    path.setAttribute('stroke-width', '1.2');
    path.setAttribute('stroke-linecap', 'round');
    path.setAttribute('stroke-linejoin', 'round');
    arrow.appendChild(path);

    btn.append(num, label, arrow);
    li.appendChild(btn);
    ui.presetList.appendChild(li);
  }
  ui.presetCount.textContent = `${list.length} 景`;
  updatePresetActive();
}

function updatePresetActive() {
  if (!ui) return;
  let activeBtn = null;
  ui.presetList.querySelectorAll('.preset-btn').forEach((b) => {
    const on = b.dataset.presetId === state.presetId;
    b.classList.toggle('is-active', on);
    b.setAttribute('aria-pressed', on ? 'true' : 'false');
    if (on) {
      b.setAttribute('aria-current', 'true');
      activeBtn = b;
    } else {
      b.removeAttribute('aria-current');
    }
  });
  if (activeBtn && state.presetId !== null) {
    try { activeBtn.scrollIntoView({ block: 'nearest', inline: 'nearest' }); } catch (err) { /* optional */ }
  }
  ui.presetCount.textContent = state.presetId === null
    ? '自由视角'
    : `${(presetsAll[state.campus] || []).length} 景`;
}

/**
 * Build the actual orbit view for a preset: same camera position and look
 * direction as presets.json, FOV from presets.json, and an orbit target that
 * is snapped (along that same ray) to the first model surface it meets.
 * Because the target stays on the original ray, the initial framing is
 * pixel-identical — but dragging now orbits around the landmark in view
 * instead of an arbitrary point in the sky or far behind it.
 */
function resolvePresetView(key, preset) {
  const pos = new THREE.Vector3().fromArray(preset.position);
  const rawTarget = new THREE.Vector3().fromArray(preset.target);
  let target = rawTarget.clone();

  const tweak = PRESET_TARGET_TWEAKS[key] && PRESET_TARGET_TWEAKS[key][preset.id];
  if (tweak) {
    target.fromArray(tweak);
  } else if (activeRuntime) {
    const dir = rawTarget.clone().sub(pos);
    const rawDist = dir.length();
    if (rawDist > 0.001) {
      dir.normalize();
      raycaster.set(pos, dir);
      raycaster.near = 0;
      raycaster.far = rawDist * 1.06 + 1;
      let hits = null;
      try { hits = raycaster.intersectObjects(activeRuntime.targets, false); } catch (err) { hits = null; }
      if (hits && hits.length) target.copy(hits[0].point);
    }
  }

  return {
    position: pos,
    target,
    fov: Number(preset.fov) || 38.49,
    rawTarget,
  };
}

function getPresetView(preset) {
  const runtime = activeRuntime;
  if (!runtime) return null;
  let v = runtime.views.get(preset.id);
  if (!v) {
    v = resolvePresetView(state.campus, preset);
    runtime.views.set(preset.id, v);
  }
  return v;
}

function presetFromId(id) {
  const list = presetsAll[state.campus] || [];
  return list.find((p) => p.id === id) || null;
}

function flushOrbitInertia() {
  if (!controls) return;
  // OrbitControls keeps accumulated damping deltas in these private vectors.
  // Zero them when a programmatic move starts so the leftover inertia from a
  // previous drag does not tug the camera off the requested view.
  if (controls._sphericalDelta && controls._sphericalDelta.set) controls._sphericalDelta.set(0, 0, 0);
  if (controls._panOffset && controls._panOffset.set) controls._panOffset.set(0, 0, 0);
  if (typeof controls._scale === 'number') controls._scale = 1;
}

function applyPresetView(id, opts = {}) {
  const preset = presetFromId(id);
  if (!preset) return;
  const v = getPresetView(preset);
  flushOrbitInertia();
  camera.position.copy(v.position);
  controls.target.copy(v.target);
  camera.fov = v.fov;
  camera.updateProjectionMatrix();
  controls.update();
  needsRender = true;
  if (opts.immediate) {
    state.presetId = id;
    updatePresetActive();
  }
}

function selectPreset(id) {
  if (!state.ready || state.loading) return false;
  const preset = presetFromId(id);
  if (!preset) return false;
  startViewTween(getPresetView(preset), 1050, id);
  return true;
}

function startViewTween(view, duration, presetId) {
  flushOrbitInertia();
  state.tween = {
    fromPos: camera.position.clone(),
    fromTarget: controls.target.clone(),
    fromFov: camera.fov,
    toPos: view.position.clone(),
    toTarget: view.target.clone(),
    toFov: view.fov,
    started: performance.now(),
    duration,
  };
  if (presetId !== undefined) {
    state.presetId = presetId;
    updatePresetActive();
  }
  needsRender = true;
}

function resetView(announce = false) {
  if (!state.ready || state.loading) return false;
  const preset = presetFromId('p01');
  if (!preset) return false;
  startViewTween(getPresetView(preset), 850, 'p01');
  if (announce) showToast('已回到校园全景', 1700);
  return true;
}

function focusAtNdc(ndc) {
  if (!activeRuntime || !state.ready) return;
  raycaster.setFromCamera(ndc, camera);
  raycaster.near = 0;
  raycaster.far = Infinity;
  let hits = null;
  try { hits = raycaster.intersectObjects(activeRuntime.targets, false); } catch (err) { hits = null; }
  let point = null;
  if (hits && hits.length) {
    point = hits[0].point.clone();
  } else {
    const plane = new THREE.Plane(new THREE.Vector3(0, 1, 0), 0);
    const p = new THREE.Vector3();
    if (raycaster.ray.intersectPlane(plane, p)) point = p;
  }
  if (!point) return;

  const dir = tmpVec.copy(camera.position).sub(controls.target);
  const dist = Math.max(1, dir.length());
  dir.normalize();
  const newDist = Math.max(10, Math.min(dist * 0.62, 260));
  const newPos = point.clone().addScaledVector(dir, newDist);
  if (newPos.y < 1.1) newPos.y = 1.1;
  const newTarget = point.clone();
  if (newTarget.y < 0) newTarget.y = 0;

  startViewTween({ position: newPos, target: newTarget, fov: camera.fov }, 680, null);
  state.presetId = null;
  updatePresetActive();
}

/* ───────────────────────── auto-rotate & vegetation ───────────────────────── */

function setAutoRotate(on, announce = true) {
  state.autoRotate = !!on;
  updateAutoRotateUi();
  needsRender = true;
  if (announce) {
    showToast(state.autoRotate ? '自动旋转 · 开启　按 Space 可随时关闭' : '自动旋转 · 已关闭', 1900);
  }
}

function updateAutoRotateUi() {
  if (!ui) return;
  ui.btnAutoRotate.setAttribute('aria-pressed', state.autoRotate ? 'true' : 'false');
  ui.btnAutoRotate.classList.toggle('is-on', state.autoRotate);
}

function setVegetation(on, announce = true) {
  state.vegetation = !!on;
  for (const rt of runtimes.values()) {
    rt.vegGroup.visible = state.vegetation;
    rt.root.updateMatrixWorld(true);
  }
  if (activeRuntime) syncVegetationUi(activeRuntime);
  needsRender = true;
  updateStatsUI();
  if (announce) {
    const rt = activeRuntime;
    if (!state.vegetation && rt) {
      showToast(`植被已隐藏 · 少画 ${fmtTri(rt.stats.vegTriangles)} 三角面，转动更轻快`, 2400);
    } else {
      showToast('植被已显示', 1600);
    }
  }
}

function syncVegetationUi(runtime) {
  if (!ui) return;
  ui.toggleVeg.checked = !!state.vegetation;
  ui.vegState.textContent = state.vegetation ? '显示' : '隐藏';
  if (runtime) {
    ui.vegDetail.textContent = `${fmtInt(runtime.stats.vegTreeCount)} 株 · 实例化`;
  }
}

function updateCampusTabs(key) {
  if (!ui) return;
  ui.tabs.forEach((b) => {
    const on = b.dataset.campus === key;
    b.classList.toggle('is-active', on);
    b.setAttribute('aria-selected', on ? 'true' : 'false');
    b.tabIndex = on ? 0 : -1;
  });
}

function togglePerfPanel(force) {
  const next = typeof force === 'boolean' ? force : !perfPanelOpen;
  perfPanelOpen = next;
  ui.perfPanel.hidden = !next;
  ui.btnPerf.setAttribute('aria-expanded', next ? 'true' : 'false');
  if (next) updatePerfReadouts();
}

/* ───────────────────────── stats / perf readouts ───────────────────────── */

function updateStatsUI() {
  if (!ui || !activeRuntime) return;
  const rt = activeRuntime;
  const tri = state.vegetation ? rt.stats.effectiveTriangles : rt.stats.staticTriangles;
  ui.statText.textContent = `${CAMPUS_META[state.campus].title} · ${fmtTri(tri)} 三角面`;
  if (perfPanelOpen) updatePerfReadouts();
}

function updatePerfReadouts() {
  if (!ui || !activeRuntime || !renderer) return;
  const rt = activeRuntime;
  const info = renderer.info;
  ui.perfFps.textContent = perf.fps == null ? '—' : String(Math.round(perf.fps));
  ui.perfCalls.textContent = fmtInt(info.render.calls);
  ui.perfTris.textContent = fmtTri(info.render.triangles) + ' / ' + fmtTri(state.vegetation ? rt.stats.effectiveTriangles : rt.stats.staticTriangles);
  ui.perfDpr.textContent = quality.pixelRatio.toFixed(2) + '×';
  ui.perfRes.textContent = `${renderer.domElement.width} × ${renderer.domElement.height}`;
  ui.perfGpu.textContent = gpuName;
  ui.perfGpu.title = gpuName;
  ui.perfVegStats.textContent = state.vegetation
    ? `${fmtInt(rt.stats.vegTreeCount)} 株 · ${fmtTri(rt.stats.vegTriangles)} 面`
    : `已隐藏 · −${fmtTri(rt.stats.vegTriangles)} 面`;
  ui.perfVegStats.style.color = state.vegetation ? '' : 'var(--text-dim)';
}

function measurePerf(now, rendered, dt) {
  if (!rendered) return;

  const continuous = !!(state.autoRotate || state.tween || state.interacting);

  if (continuous && !perf.wasContinuous) {
    perf.frames = 0;
    perf.windowStart = now;
    // "Sustained" means one continuous interaction — separate preset tweens
    // should not accumulate into a false slow-performance alarm.
    quality.lowMs = 0;
  }
  perf.wasContinuous = continuous;

  if (continuous) {
    perf.frames++;
    const span = now - perf.windowStart;
    if (span >= 700) {
      const fps = (perf.frames * 1000) / span;
      perf.fps = fps;
      perf.frames = 0;
      perf.windowStart = now;

      if (fps < 24) quality.lowMs += span;
      else quality.lowMs = Math.max(0, quality.lowMs - span * 0.5);

      if (quality.lowMs >= 2600) {
        if (quality.pixelRatio > 1.01) {
          quality.pixelRatio = Math.min(quality.pixelRatio, 1.0);
          quality.autoReduced = true;
          quality.lowMs = 0;
          updateSize();
          showToast('帧率偏低：已自动降低渲染精度。关闭「植被」可进一步提速。', 3200);
        } else if (!quality.warnedSlow) {
          quality.warnedSlow = true;
          showToast('帧率偏低：可点击左下「植被」开关隐藏树实例，显著提速。', 3200);
        }
      }
    }
  } else {
    // Idle / damping tail: don't sample FPS from sparse repaint frames.
    perf.windowStart = now;
    perf.frames = 0;
  }

  if (perfPanelOpen && now - perf.lastUi > 400) {
    perf.lastUi = now;
    updatePerfReadouts();
  }
}

/* ───────────────────────── main loop ───────────────────────── */

function tick() {
  if (!renderer || !camera || !controls) return;
  const now = performance.now();
  const dt = Math.min(0.1, clock.getDelta());

  if (state.tween) {
    const tw = state.tween;
    const t = Math.max(0, Math.min(1, (now - tw.started) / tw.duration));
    const e = t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
    camera.position.lerpVectors(tw.fromPos, tw.toPos, e);
    controls.target.lerpVectors(tw.fromTarget, tw.toTarget, e);
    camera.fov = tw.fromFov + (tw.toFov - tw.fromFov) * e;
    camera.updateProjectionMatrix();
    needsRender = true;
    if (t >= 1) state.tween = null;
  }

  // Only rotate while no tween is running and the user is not dragging.
  controls.autoRotate = !!(state.autoRotate && !state.tween && !state.interacting);
  const changed = controls.update(dt);
  if (changed) needsRender = true;

  // Don't let an orbit dip the lens below the ground plane.
  if (state.ready && camera.position.y < 0.75) {
    camera.position.y = 0.75;
    controls.update(0);
    needsRender = true;
  }

  let rendered = false;
  if (needsRender) {
    needsRender = false;
    try {
      renderer.render(scene, camera);
      rendered = true;
    } catch (err) {
      showToast('渲染遇到问题，请刷新页面重试。', 4000);
    }
  }

  measurePerf(now, rendered, dt);

  if (rendered && perfPanelOpen) {
    // live readout while the scene is animating
    if (now - perf.lastUi > 400) {
      perf.lastUi = now;
      updatePerfReadouts();
    }
  }
}

/* ───────────────────────── loading / boot ───────────────────────── */

function bindUi() {
  ui.tabs.forEach((btn) => {
    btn.addEventListener('click', (e) => {
      if (e.detail > 0) btn.blur();
      selectCampus(btn.dataset.campus).catch(handleAsyncError);
    });
  });

  const tabList = ui.tabs[0] ? ui.tabs[0].parentElement : null;
  if (tabList) {
    tabList.addEventListener('keydown', (e) => {
      if (e.key !== 'ArrowRight' && e.key !== 'ArrowLeft') return;
      e.preventDefault();
      const next = state.campus === 'qingdao' ? 'jinan' : 'qingdao';
      selectCampus(next).then(() => {
        const t = document.getElementById('tab-' + next);
        if (t) t.focus();
      }).catch(handleAsyncError);
    });
  }

  ui.presetList.addEventListener('click', (e) => {
    const btn = e.target.closest ? e.target.closest('.preset-btn') : null;
    if (!btn) return;
    if (e.detail > 0) btn.blur();
    selectPreset(btn.dataset.presetId);
  });

  ui.btnReset.addEventListener('click', (e) => {
    if (e.detail > 0) ui.btnReset.blur();
    resetView();
  });

  ui.btnAutoRotate.addEventListener('click', (e) => {
    if (e.detail > 0) ui.btnAutoRotate.blur();
    setAutoRotate(!state.autoRotate, true);
  });

  ui.toggleVeg.addEventListener('change', () => {
    setVegetation(ui.toggleVeg.checked, true);
  });

  ui.btnPerf.addEventListener('click', (e) => {
    if (e.detail > 0) ui.btnPerf.blur();
    togglePerfPanel();
  });
  ui.statPill.addEventListener('click', (e) => {
    if (e.detail > 0) ui.statPill.blur();
    togglePerfPanel();
  });

  ui.btnHelp.addEventListener('click', (e) => {
    if (e.detail > 0) ui.btnHelp.blur();
    if (perfPanelOpen) togglePerfPanel(false);
    if (typeof ui.helpDialog.showModal === 'function') {
      try { ui.helpDialog.showModal(); } catch (err) { /* already open */ }
    } else {
      ui.helpDialog.setAttribute('open', '');
    }
  });

  // click on the dialog backdrop closes it
  ui.helpDialog.addEventListener('click', (e) => {
    if (e.target === ui.helpDialog) ui.helpDialog.close();
  });

  ui.btnFull.addEventListener('click', (e) => {
    if (e.detail > 0) ui.btnFull.blur();
    toggleFullscreen().catch(handleAsyncError);
  });

  document.addEventListener('fullscreenchange', updateFullscreenUi);
  document.addEventListener('keydown', onGlobalKeyDown);

  // Clicking the world dismisses the performance popover.
  ui.canvas.addEventListener('pointerdown', () => {
    if (perfPanelOpen) togglePerfPanel(false);
  }, true);

  ui.fatalRetry.addEventListener('click', () => window.location.reload());

  window.addEventListener('sdu-campus-ready', (ev) => {
    if (!ev || !ev.detail) return;
    // A small visual cue on campus switches (not on first paint).
    if (document.body.dataset.sduBooted === '1') {
      const meta = CAMPUS_META[ev.detail.campus];
      if (meta) showToast(`${meta.title} · ${meta.tagline} · 已回到校园全景`, 1800);
    }
  });
}

function onGlobalKeyDown(e) {
  if (e.defaultPrevented || e.ctrlKey || e.metaKey || e.altKey) return;
  if (document.querySelector('dialog[open]')) return;

  const t = e.target;
  if (t && t.closest && t.closest('input, textarea, select, [contenteditable="true"]')) return;

  if (e.key === 'Escape') {
    if (perfPanelOpen) { togglePerfPanel(false); return; }
  }
  if (e.repeat) return;

  if (e.key === 'r' || e.key === 'R') {
    e.preventDefault();
    resetView(true);
  } else if (e.key === '1') {
    e.preventDefault();
    selectCampus('qingdao').catch(handleAsyncError);
  } else if (e.key === '2') {
    e.preventDefault();
    selectCampus('jinan').catch(handleAsyncError);
  } else if (e.code === 'Space' || e.key === ' ') {
    if (t && t.closest && t.closest('button, a, [role="button"], [role="tab"]')) return;
    e.preventDefault();
    setAutoRotate(!state.autoRotate, true);
  }
}

async function toggleFullscreen() {
  try {
    if (!document.fullscreenElement) {
      if (document.documentElement.requestFullscreen) await document.documentElement.requestFullscreen();
      else showToast('此浏览器不支持全屏，可直接放大窗口。', 2200);
    } else if (document.exitFullscreen) {
      await document.exitFullscreen();
    }
  } catch (err) {
    showToast('浏览器没有允许全屏，可直接将窗口拉大。', 2400);
  }
}

function updateFullscreenUi() {
  const on = !!document.fullscreenElement;
  ui.btnFull.setAttribute('aria-pressed', on ? 'true' : 'false');
  const label = ui.btnFull.querySelector('span');
  if (label) label.textContent = on ? '退出全屏' : '全屏';
  ui.btnFull.title = on ? '退出全屏' : '全屏';
  window.setTimeout(updateSize, 30);
}

function handleAsyncError(err) {
  // Keep the viewer usable and surface a friendly message instead of an
  // unhandled rejection if an unexpected async step fails.
  showToast('刚才的操作没有完成，请再试一次。', 2800);
}

/* ───────────────────────── test & integration hook ───────────────────────── */

function installTestHook() {
  window.__SDU_VIEWER__ = {
    get ready() { return !!(state.ready && !state.loading); },
    get campus() { return state.campus; },
    get presetId() { return state.presetId; },
    get autoRotate() { return state.autoRotate; },
    get vegetation() { return state.vegetation; },
    get loading() { return state.loading; },
    getState() {
      return {
        campus: state.campus,
        presetId: state.presetId,
        autoRotate: state.autoRotate,
        vegetation: state.vegetation,
        ready: state.ready,
        loading: state.loading,
        tweening: !!state.tween,
        position: camera ? camera.position.toArray() : null,
        quaternion: camera ? camera.quaternion.toArray() : null,
        target: controls ? controls.target.toArray() : null,
        fov: camera ? camera.fov : null,
        pixelRatio: quality.pixelRatio,
        autoReduced: quality.autoReduced,
        fps: perf.fps,
        stats: activeRuntime ? activeRuntime.stats : null,
        render: renderer ? {
          calls: renderer.info.render.calls,
          triangles: renderer.info.render.triangles,
        } : null,
        loadedCampuses: Array.from(runtimes.keys()),
        timings: TIMING.marks.slice(),
      };
    },
    getCamera() {
      return camera ? {
        position: camera.position.toArray(),
        target: controls.target.toArray(),
        fov: camera.fov,
        quaternion: camera.quaternion.toArray(),
      } : null;
    },
    selectCampus(key) {
      return selectCampus(key).catch((err) => { handleAsyncError(err); return false; });
    },
    selectPreset(id) { return selectPreset(id); },
    resetView() { return resetView(false); },
    setAutoRotate(on) { setAutoRotate(!!on, false); },
    setVegetation(on) { setVegetation(!!on, false); },
  };
}

/* ───────────────────────── boot ───────────────────────── */

async function boot() {
  cacheUi();
  bindUi();
  installTestHook();
  mark('ui-bound');

  try {
    renderer = createRenderer();
  } catch (err) {
    showFatal(
      '此浏览器无法启用 WebGL',
      '3D 场景需要 WebGL 2。请换用新版 Chrome / Safari / Edge，并确认浏览器的「硬件加速」已打开。',
      ['使用最新版 Chrome、Safari 或 Edge 重新打开本页。', '在浏览器设置中打开「使用图形加速 / 硬件加速」后重试。', '也可以返回文件夹，双击「打开3D校园查看器.command」。']
    );
    return;
  }
  mark('renderer-ready');

  try {
    presetsAll = await loadPresets();
  } catch (err) {
    showFatal(
      '观景台数据没有找到',
      (err && err.message) || '读取 presets.json 失败。',
      ['确认 presets.json 与 index.html 位于同一个文件夹。', '若通过单文件查看器打开，请重新运行 python3 make_standalone.py 生成。']
    );
    return;
  }

  mark('presets-loaded');
  setupScene();
  mark('scene-setup');
  setupControls();
  updateSize();
  mark('controls-setup');
  updateCampusTabs('qingdao');
  setBusy(false);
  clock.start();
  renderer.setAnimationLoop(tick);

  const ok = await selectCampus('qingdao');
  if (ok) document.body.dataset.sduBooted = '1';
}

boot().catch((err) => {
  // Last-resort guard so even an unforeseen boot failure is explained on screen.
  try {
    if (ui && ui.fatal) {
      showFatal('查看器启动时遇到问题', (err && err.message) || String(err), [
        '刷新页面后再试一次。',
        '如果仍无法打开，请换用新版 Chrome 或 Safari。',
      ]);
    }
  } catch (e) { /* noop */ }
});
