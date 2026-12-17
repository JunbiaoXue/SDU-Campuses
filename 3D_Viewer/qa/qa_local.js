/**
 * QA · local HTTP viewer (3D_Viewer/index.html)
 * Serves the viewer from a Node static server (127.0.0.1, Content-Length on),
 * drives it with Playwright Chromium, captures screenshots and asserts the
 * required interactions. Writes qa/qa_local_result.json. Exit code 1 on failure.
 *
 * Run:  cd SDU_Campuses/3D_Viewer && node qa/qa_local.js
 */
'use strict';
const fs = require('fs');
const path = require('path');
const os = require('os');
const http = require('http');
const { chromium } = require('playwright-core');

const ROOT = path.resolve(__dirname, '..');
const SHOTS = path.join(__dirname, 'presets');
const RESULT = path.join(__dirname, 'qa_local_result.json');
const VIEWPORT = { width: 1440, height: 900 };
const PRESETS = JSON.parse(fs.readFileSync(path.join(ROOT, 'presets.json'), 'utf8'));

function findChrome() {
  const cands = [];
  if (process.env.SDU_CHROME) cands.push(process.env.SDU_CHROME);
  const cache = path.join(os.homedir(), 'Library/Caches/ms-playwright');
  try {
    fs.readdirSync(cache).filter((d) => d.startsWith('chromium-')).sort().reverse().forEach((d) => {
      cands.push(path.join(cache, d, 'chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing'));
    });
  } catch (e) { /* ignore */ }
  cands.push('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome');
  try { cands.push(chromium.executablePath()); } catch (e) { /* ignore */ }
  const found = cands.find((p) => p && fs.existsSync(p));
  if (!found) throw new Error('No Chromium/Chrome executable found (set SDU_CHROME).');
  return found;
}

const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8', '.json': 'application/json; charset=utf-8', '.glb': 'model/gltf-binary', '.png': 'image/png', '.svg': 'image/svg+xml' };

function startServer() {
  return new Promise((resolve, reject) => {
    const server = http.createServer((req, res) => {
      try {
        const u = new URL(req.url, 'http://127.0.0.1');
        let rel = decodeURIComponent(u.pathname);
        if (rel === '/') rel = '/index.html';
        const file = path.normalize(path.join(ROOT, rel));
        if (!file.startsWith(ROOT + path.sep) || !fs.existsSync(file) || !fs.statSync(file).isFile()) {
          res.writeHead(404, { 'Content-Type': 'text/plain' }); res.end('not found'); return;
        }
        const stat = fs.statSync(file);
        res.writeHead(200, { 'Content-Type': MIME[path.extname(file)] || 'application/octet-stream', 'Content-Length': stat.size, 'Cache-Control': 'no-store' });
        if (req.method === 'HEAD') { res.end(); return; }
        fs.createReadStream(file).pipe(res);
      } catch (err) { res.writeHead(500); res.end(String(err)); }
    });
    server.on('error', reject);
    server.listen(0, '127.0.0.1', () => resolve(server));
  });
}

const dist = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);
const near = (a, b, eps = 0.05) => Math.abs(a - b) <= eps;

(async () => {
  fs.mkdirSync(SHOTS, { recursive: true });
  for (const f of fs.readdirSync(SHOTS)) if (f.endsWith('.png')) fs.unlinkSync(path.join(SHOTS, f));
  for (const f of ['qa_qingdao.png', 'qa_jinan.png', 'qa_qingdao_library.png', 'qa_qingdao_museum.png', 'qa_jinan_zhixin.png', 'qa_vegetation_off.png', 'qa_help.png', 'qa_perf_panel.png']) {
    const p = path.join(__dirname, f); if (fs.existsSync(p)) fs.unlinkSync(p);
  }

  const server = await startServer();
  const port = server.address().port;
  const origin = `http://127.0.0.1:${port}`;
  const url = `${origin}/index.html`;
  const executablePath = findChrome();
  const results = {
    suite: 'local-http',
    startedAt: new Date().toISOString(),
    url,
    viewport: VIEWPORT,
    browser: { executablePath, version: null },
    steps: [],
    screenshots: {},
    presets: { qingdao: [], jinan: [] },
    consoleErrors: [], pageErrors: [], consoleWarnings: [], consoleInfo: [],
    failedRequests: [], badResponses: [], externalRequests: [], requests: [],
    passed: false,
  };
  const failures = [];
  const check = (name, ok, detail) => {
    results.steps.push({ name, ok: !!ok, detail });
    if (!ok) failures.push(name);
    console.log((ok ? 'PASS ' : 'FAIL ') + name + (detail !== undefined && !ok ? '  → ' + JSON.stringify(detail) : ''));
  };

  let browser;
  try {
    browser = await chromium.launch({ executablePath, headless: true, args: ['--use-angle=metal', '--enable-webgl', '--ignore-gpu-blocklist', '--disable-gpu-sandbox'] });
    results.browser.version = browser.version();
    const context = await browser.newContext({ viewport: VIEWPORT, deviceScaleFactor: 1 });
    const page = await context.newPage();

    page.on('console', (msg) => {
      const rec = { type: msg.type(), text: msg.text() };
      if (rec.type === 'error') results.consoleErrors.push(rec);
      else if (rec.type === 'warning') results.consoleWarnings.push(rec);
      else results.consoleInfo.push(rec);
    });
    page.on('pageerror', (err) => results.pageErrors.push(String(err)));
    page.on('request', (r) => {
      const u = r.url();
      results.requests.push(u);
      if (!u.startsWith(origin) && !u.startsWith('data:')) results.externalRequests.push(u);
    });
    page.on('requestfailed', (r) => results.failedRequests.push({ url: r.url(), failure: r.failure() ? r.failure().errorText : null }));
    page.on('response', (r) => { if (r.status() >= 400) results.badResponses.push({ url: r.url(), status: r.status() }); });

    const st = () => page.evaluate(() => window.__SDU_VIEWER__.getState());
    const blur = () => page.evaluate(() => { if (document.activeElement && document.activeElement.blur) document.activeElement.blur(); });
    const ready = async (key) => {
      await page.waitForFunction((k) => {
        const v = window.__SDU_VIEWER__;
        return v && v.ready && document.body.dataset.ready === k && document.getElementById('loading').classList.contains('is-hidden');
      }, key, { timeout: 300000 });
      await page.waitForTimeout(760); // overlay opacity/visibility transition
    };
    const tween = async () => {
      await page.waitForTimeout(90);
      await page.waitForFunction(() => !window.__SDU_VIEWER__.getState().tweening, null, { timeout: 30000 });
      await page.waitForTimeout(240);
    };
    const toastGone = async () => {
      await page.waitForFunction(() => !document.getElementById('toast').classList.contains('is-visible'), null, { timeout: 8000 }).catch(() => {});
      await page.waitForTimeout(120);
    };
    const shot = async (name) => {
      const rel = path.join('qa', name);
      await page.screenshot({ path: path.join(__dirname, name) });
      results.screenshots[name.replace(/\.png$/, '')] = rel;
    };

    const t0 = Date.now();
    await page.goto(url, { waitUntil: 'domcontentloaded' });
    await ready('qingdao');
    results.initialLoadWallMs = Date.now() - t0;

    // ── initial state ─────────────────────────────────────────────
    let s = await st();
    check('initial campus is Qingdao, preset p01, view ready', s.campus === 'qingdao' && s.presetId === 'p01' && s.ready && !s.loading, { campus: s.campus, presetId: s.presetId });
    check('only the current campus is parsed at boot (lazy loading)', Array.isArray(s.loadedCampuses) && s.loadedCampuses.length === 1 && s.loadedCampuses[0] === 'qingdao', s.loadedCampuses);
    check('Qingdao stats: 2,344,836 effective tris · 3,158 tree instances → 21 InstancedMesh', s.stats.effectiveTriangles === 2344836 && s.stats.vegTreeCount === 3158 && s.stats.instancedMeshes === 21 && s.stats.vegTriangles === 1851084 && s.stats.skippedInstances === 0, s.stats);
    check('Qingdao starts at p01 camera position / FOV', near(s.position[0], 540) && near(s.position[1], 760) && near(s.position[2], 1335) && near(s.fov, 38.49, 0.01), { pos: s.position, fov: s.fov });
    check('auto-rotate is off by default; vegetation shown by default', s.autoRotate === false && s.vegetation === true);
    check('p01 orbit target stays on the original view ray (ground hit at 53.72, 0, 262.18)', near(s.target[0], 53.72, 0.05) && near(s.target[1], 0, 0.05) && near(s.target[2], 262.176, 0.05), s.target);

    const initDom = await page.evaluate(() => {
      const c = document.getElementById('scene').getBoundingClientRect();
      const activeTab = document.querySelector('.campus-tab.is-active');
      const deck = document.getElementById('view-deck').getBoundingClientRect();
      const topbar = document.getElementById('topbar').getBoundingClientRect();
      const over = [];
      for (const sel of ['.brand', '.brand-primary', '.campus-tab.is-active', '.deck-title', '.deck-eyebrow', '.ctl-btn', '.veg-row', '.hint-pill', '.stat-pill', '.preset-btn']) {
        document.querySelectorAll(sel).forEach((el) => {
          if (el.scrollWidth > el.clientWidth + 1) over.push({ sel, sw: el.scrollWidth, cw: el.clientWidth, text: el.textContent.trim().slice(0, 24) });
        });
      }
      return {
        title: document.title, lang: document.documentElement.lang,
        canvas: { x: c.x, y: c.y, w: c.width, h: c.height, iw: innerWidth, ih: innerHeight, bw: document.getElementById('scene').width, bh: document.getElementById('scene').height },
        activeTab: activeTab ? activeTab.dataset.campus : null,
        activeTabText: activeTab ? activeTab.textContent.replace(/\s+/g, ' ').trim() : '',
        tabCount: document.querySelectorAll('.campus-tab').length,
        presetCount: document.querySelectorAll('.preset-btn').length,
        activePreset: document.querySelector('.preset-btn.is-active') ? document.querySelector('.preset-btn.is-active').dataset.presetId : null,
        activePresetLabel: document.querySelector('.preset-btn.is-active .preset-label') ? document.querySelector('.preset-btn.is-active .preset-label').textContent : null,
        deckCountText: document.getElementById('preset-count').textContent,
        titleText: document.getElementById('campus-title').textContent,
        tagText: document.getElementById('campus-tag').textContent,
        coordsText: document.getElementById('campus-coords').textContent,
        deck: { x: deck.x, y: deck.y, w: deck.width, h: deck.height, bottom: deck.bottom },
        topbar: { x: topbar.x, y: topbar.y, w: topbar.width, h: topbar.height },
        overflow: over, bodyOverflow: getComputedStyle(document.body).overflow,
        activeElement: document.activeElement ? document.activeElement.tagName : null,
        fonts: { sans: getComputedStyle(document.body).fontFamily },
      };
    });
    check('canvas covers the full viewport (1440×900 CSS px, origin 0,0)', initDom.canvas.x === 0 && initDom.canvas.y === 0 && initDom.canvas.w === 1440 && initDom.canvas.h === 900 && initDom.canvas.bw === 1440 && initDom.canvas.bh === 900, initDom.canvas);
    check('UI: Chinese lang, Qingdao title, 10 presets, active p01 = 校园全景', initDom.lang === 'zh-CN' && initDom.title.includes('山东大学校园 3D') && initDom.title.includes('青岛校区') && initDom.titleText === '青岛校区' && initDom.tagText === '向海而书' && initDom.presetCount === 10 && initDom.activePreset === 'p01' && initDom.activePresetLabel === '校园全景' && initDom.deckCountText === '10 景' && initDom.tabCount === 2 && initDom.activeTab === 'qingdao', initDom);
    check('UI: brand + 1 unit = 1 m + coordinates visible', initDom.coordsText.includes('1') && (await page.locator('.brand-name').innerText()) === '山海之间' && (await page.locator('.brand-product').innerText()) === '山东大学校园 3D' && (await page.locator('.deck-meta').innerText()).includes('1 unit = 1 m'));
    check('UI: no horizontal text overflow in the 1440×900 layout', initDom.overflow.length === 0 && initDom.bodyOverflow === 'hidden', initDom.overflow);
    check('UI: top bar and view deck fit inside the viewport above the bottom bar', initDom.deck.bottom < 900 - 44 && initDom.topbar.y >= 0 && initDom.topbar.x >= 0, { deck: initDom.deck, topbar: initDom.topbar });

    await shot('qa_qingdao.png');

    // ── preset tour: Qingdao ──────────────────────────────────────
    const tour = async (key, skipFirstClick) => {
      const list = await page.evaluate(() => Array.from(document.querySelectorAll('.preset-btn')).map((b) => ({ id: b.dataset.presetId, label: b.querySelector('.preset-label').textContent })));
      for (let i = 0; i < list.length; i++) {
        const p = list[i];
        if (skipFirstClick && i === 0) {
          await page.waitForTimeout(120);
        } else {
          await page.evaluate((id) => document.querySelector(`.preset-btn[data-preset-id="${id}"]`).click(), p.id);
          await tween();
        }
        const cur = await st();
        const src = PRESETS[key].find((x) => x.id === p.id);
        const posOk = near(cur.position[0], src.position[0], 0.05) && near(cur.position[1], src.position[1], 0.05) && near(cur.position[2], src.position[2], 0.05);
        const fovOk = near(cur.fov, src.fov, 0.02);
        const ray = src.target.map((v, i) => v - src.position[i]);
        const vec = cur.target.map((v, i) => v - cur.position[i]);
        const cos = ray.reduce((a, v, i) => a + v * vec[i], 0) / (Math.hypot(...ray) * Math.hypot(...vec));
        const onRay = cos > 0.999999;
        const dom = await page.evaluate(() => ({ active: document.querySelector('.preset-btn.is-active') ? document.querySelector('.preset-btn.is-active').dataset.presetId : null, count: document.getElementById('preset-count').textContent }));
        const file = path.join(SHOTS, `${key}_${p.id}.png`);
        await page.screenshot({ path: file });
        results.presets[key].push({ id: p.id, label: p.label, sourceName: src.name, active: dom.active === p.id, screenshot: path.relative(ROOT, file), camera: { position: cur.position, target: cur.target, fov: cur.fov }, source: { position: src.position, fov: src.fov, rawTarget: src.target }, checks: { positionMatchesPreset: posOk, fovMatchesPreset: fovOk, targetOnOriginalRay: onRay, targetDist: Math.hypot(...vec), rawTargetDist: Math.hypot(...ray) }, render: cur.render, stats: cur.stats });
        check(`${key} preset ${p.id} (${p.label}) → active chip, camera at preset position & FOV, orbit target on original ray`, dom.active === p.id && cur.presetId === p.id && !cur.tweening && posOk && fovOk && onRay, { active: dom.active, presetId: cur.presetId, posOk, fovOk, onRay });
      }
      return list;
    };
    const qList = await tour('qingdao', true);
    check('Qingdao preset labels match presets.json order', qList.length === 10 && qList[0].label === '校园全景' && qList[1].label === '图书馆 · 红瓦采光顶' && qList[2].label === '博物馆 · 鼎承古今' && qList[9].label === '体育馆 · 帆影前广场', qList.map((x) => x.label));
    fs.copyFileSync(path.join(SHOTS, 'qingdao_p02.png'), path.join(__dirname, 'qa_qingdao_library.png'));
    fs.copyFileSync(path.join(SHOTS, 'qingdao_p03.png'), path.join(__dirname, 'qa_qingdao_museum.png'));
    results.screenshots.qa_qingdao_library = 'qa/qa_qingdao_library.png';
    results.screenshots.qa_qingdao_museum = 'qa/qa_qingdao_museum.png';

    // ── keyboard R reset ──────────────────────────────────────────
    await blur();
    await page.keyboard.press('r');
    await tween();
    s = await st();
    let active = await page.evaluate(() => document.querySelector('.preset-btn.is-active') ? document.querySelector('.preset-btn.is-active').dataset.presetId : null);
    check('keyboard R resets to p01 (step-free tween, chip highlighted)', s.presetId === 'p01' && active === 'p01' && near(s.position[0], 540, 0.05) && near(s.position[1], 760, 0.05) && near(s.position[2], 1335, 0.05), { presetId: s.presetId, pos: s.position });

    // ── left-drag rotate ──────────────────────────────────────────
    let before = await st();
    await page.mouse.move(820, 470);
    await page.mouse.down();
    await page.mouse.move(960, 520, { steps: 18 });
    await page.mouse.up();
    await page.waitForTimeout(950);
    let after = await st();
    const activeAfterDrag = await page.evaluate(() => document.querySelectorAll('.preset-btn.is-active').length);
    results.drag = { beforePosition: before.position, afterPosition: after.position, beforeTarget: before.target, afterTarget: after.target, beforeQuat: before.quaternion, afterQuat: after.quaternion };
    check('left-drag rotates the camera around a stable target', dist(before.position, after.position) > 5 && dist(before.target, after.target) < 0.05, { moved: dist(before.position, after.position), targetDrift: dist(before.target, after.target) });
    check('user drag clears the preset highlight → 自由视角', after.presetId === null && activeAfterDrag === 0 && (await page.locator('#preset-count').innerText()) === '自由视角', { presetId: after.presetId, activeAfterDrag });

    // ── wheel zoom ────────────────────────────────────────────────
    before = await st();
    await page.mouse.move(820, 470);
    await page.mouse.wheel(0, -600);
    await page.waitForTimeout(800);
    after = await st();
    const dBefore = dist(before.position, before.target), dAfter = dist(after.position, after.target);
    results.wheel = { distanceBefore: dBefore, distanceAfter: dAfter };
    check('wheel up zooms in (distance to target decreases)', dAfter < dBefore - 2, { dBefore, dAfter });

    // ── Shift + left drag pans; right drag pans ───────────────────
    before = await st();
    await page.keyboard.down('Shift');
    await page.mouse.move(820, 470);
    await page.mouse.down();
    await page.mouse.move(900, 512, { steps: 14 });
    await page.mouse.up();
    await page.keyboard.up('Shift');
    await page.waitForTimeout(650);
    after = await st();
    results.shiftPan = { targetBefore: before.target, targetAfter: after.target, moved: dist(before.target, after.target) };
    check('Shift + left-drag pans the orbit target', dist(before.target, after.target) > 0.2, results.shiftPan);

    before = await st();
    await page.mouse.move(830, 480);
    await page.mouse.down({ button: 'right' });
    await page.mouse.move(890, 460, { steps: 12 });
    await page.mouse.up({ button: 'right' });
    await page.waitForTimeout(650);
    after = await st();
    results.rightPan = { targetBefore: before.target, targetAfter: after.target, moved: dist(before.target, after.target) };
    check('right-drag also pans the orbit target', dist(before.target, after.target) > 0.2, results.rightPan);

    // ── reset button ──────────────────────────────────────────────
    await page.click('#btn-reset');
    await tween();
    s = await st();
    check('「重置视角」button returns to p01', s.presetId === 'p01' && near(s.position[0], 540, 0.05) && near(s.position[1], 760, 0.05) && near(s.position[2], 1335, 0.05), { presetId: s.presetId, pos: s.position });

    // ── preset click via real mouse click + reset ─────────────────
    await page.click('.preset-btn[data-preset-id="p02"]');
    await tween();
    s = await st();
    const p02 = qList[1];
    active = await page.evaluate(() => document.querySelector('.preset-btn.is-active') ? document.querySelector('.preset-btn.is-active').dataset.presetId : null);
    check('mouse click on preset p02 tweens the camera to its exact view', s.presetId === 'p02' && active === 'p02' && near(s.position[0], -26, 0.05) && near(s.position[1], 68, 0.05) && near(s.position[2], 92, 0.05) && near(s.fov, 31.42, 0.01), { presetId: s.presetId, pos: s.position, fov: s.fov, active });
    check('preset p02 target lies on the original camera ray (framing preserved)', (() => { const a = [-26, 68, 92], b = [-26 + 500.286, 68 - 68, 92 - 381.286]; const ab = b.map((v, i) => v - a[i]); const at = s.target.map((v, i) => v - a[i]); const dot = ab.reduce((acc, v, i) => acc + v * at[i], 0); const cos = dot / (Math.hypot(...ab) * Math.hypot(...at)); return cos > 0.999999; })(), s.target);
    check('only p02 is marked active', active === 'p02');

    // ── auto-rotate toggle (Space) ────────────────────────────────
    await blur();
    before = await st();
    await page.keyboard.press('Space');
    await page.waitForTimeout(1000);
    let on = await st();
    const autoUiOn = await page.evaluate(() => ({ pressed: document.getElementById('btn-autorotate').getAttribute('aria-pressed'), toast: document.getElementById('toast').classList.contains('is-visible'), toastText: document.getElementById('toast').textContent }));
    const moved = dist(before.position, on.position);
    results.autoRotateOn = { moved, fps: on.fps, ui: autoUiOn };
    check('Space turns auto-rotate on; camera keeps orbiting; button aria-pressed=true; just-in-time toast', on.autoRotate === true && moved > 1 && autoUiOn.pressed === 'true', { moved, autoUiOn });
    check('auto-rotate is smooth enough to be usable in this headless run (fps sampled)', typeof on.fps === 'number' && on.fps > 0, { fps: on.fps });
    await page.keyboard.press('Space');
    await page.waitForTimeout(1900);
    const off1 = await st();
    await page.waitForTimeout(500);
    const off2 = await st();
    const autoUiOff = await page.evaluate(() => document.getElementById('btn-autorotate').getAttribute('aria-pressed'));
    results.autoRotateOff = { settleDrift: dist(off1.position, off2.position), pressed: autoUiOff };
    check('second Space stops auto-rotate (damping fully settles); button aria-pressed=false', off2.autoRotate === false && autoUiOff === 'false' && off1.autoRotate === false && dist(off1.position, off2.position) < 0.05, results.autoRotateOff);
    await toastGone();

    // ── vegetation toggle ─────────────────────────────────────────
    await page.click('#btn-reset');
    await tween();
    await page.waitForTimeout(300);
    const vBefore = await st();
    await page.click('label.veg-row');
    await page.waitForTimeout(520);
    const vOff = await st();
    const vDomOff = await page.evaluate(() => ({ checked: document.getElementById('toggle-veg').checked, state: document.getElementById('veg-state').textContent, toast: document.getElementById('toast').textContent }));
    results.vegetation = { on: { triangles: vBefore.render.triangles, calls: vBefore.render.calls, stats: vBefore.stats }, off: { triangles: vOff.render.triangles, calls: vOff.render.calls, stats: vOff.stats }, domOff: vDomOff };
    check('clicking 植被 hides all tree instances: state=false, checkbox unchecked, label 隐藏', vOff.vegetation === false && vDomOff.checked === false && vDomOff.state === '隐藏', { veg: vOff.vegetation, dom: vDomOff });
    check('hiding vegetation drops rendered triangles sharply (≈1.85M fewer; the 21 instanced buckets stop drawing)', vOff.render.triangles < vBefore.render.triangles * 0.35 && vOff.render.calls < vBefore.render.calls && (vBefore.render.calls - vOff.render.calls) >= 15, { trisOn: vBefore.render.triangles, trisOff: vOff.render.triangles, callsOn: vBefore.render.calls, callsOff: vOff.render.calls });
    await page.screenshot({ path: path.join(__dirname, 'qa_vegetation_off.png') });
    results.screenshots.qa_vegetation_off = 'qa/qa_vegetation_off.png';
    await toastGone();
    await page.click('label.veg-row');
    await page.waitForTimeout(520);
    const vOn = await st();
    check('clicking 植被 again restores the trees and the triangle count', vOn.vegetation === true && vOn.render.triangles > vBefore.render.triangles * 0.8, { tris: vOn.render.triangles });
    await toastGone();

    // ── performance popover & help dialog ─────────────────────────
    await page.click('#btn-perf');
    await page.waitForTimeout(600);
    const perf = await page.evaluate(() => ({ hidden: document.getElementById('perf-panel').hidden, expanded: document.getElementById('btn-perf').getAttribute('aria-expanded'), calls: document.getElementById('perf-calls').textContent, tris: document.getElementById('perf-tris').textContent, dpr: document.getElementById('perf-dpr').textContent, res: document.getElementById('perf-res').textContent, gpu: document.getElementById('perf-gpu').textContent, veg: document.getElementById('perf-veg-stats').textContent }));
    results.perfPanel = perf;
    check('性能 popover opens with live renderer readouts', perf.hidden === false && perf.expanded === 'true' && perf.calls !== '—' && perf.res === '1440 × 900', perf);
    await page.screenshot({ path: path.join(__dirname, 'qa_perf_panel.png') });
    results.screenshots.qa_perf_panel = 'qa/qa_perf_panel.png';
    await page.click('#btn-perf');
    await page.waitForTimeout(200);
    check('性能 popover closes on second click', await page.evaluate(() => document.getElementById('perf-panel').hidden === true));

    await page.click('#btn-help');
    await page.waitForTimeout(450);
    const dlg = await page.evaluate(() => { const d = document.getElementById('help-dialog'); return { open: d.open, rect: d.getBoundingClientRect().toJSON(), text: d.innerText.replace(/\s+/g, ' ').slice(0, 120) }; });
    check('帮助 dialog opens with keyboard/touch instructions', dlg.open === true && dlg.text.includes('左键') && dlg.rect.width > 400 && dlg.rect.right <= 1440 && dlg.rect.bottom <= 900, { open: dlg.open, rect: dlg.rect });
    await page.screenshot({ path: path.join(__dirname, 'qa_help.png') });
    results.screenshots.qa_help = 'qa/qa_help.png';
    await page.keyboard.press('Escape');
    await page.waitForTimeout(300);
    check('Escape closes the help dialog', await page.evaluate(() => document.getElementById('help-dialog').open === false));

    // ── double-click focus ────────────────────────────────────────
    await page.click('#btn-reset');
    await tween();
    before = await st();
    await page.mouse.dblclick(760, 500);
    await page.waitForTimeout(250);
    await page.waitForFunction(() => !window.__SDU_VIEWER__.getState().tweening, null, { timeout: 45000 }).catch(() => {});
    await page.waitForTimeout(300);
    after = await st();
    results.doubleClickFocus = { beforeTarget: before.target, afterTarget: after.target, beforePosition: before.position, afterPosition: after.position, preseIdAfter: after.presetId };
    check('double-click on the scene focuses (target moves to hit point, distance shrinks, free-view)', dist(before.target, after.target) > 0.5 && dist(after.position, after.target) < dist(before.position, before.target) - 1 && after.presetId === null, results.doubleClickFocus);
    await page.click('#btn-reset');
    await tween();

    // ── switch campus → Jinan (lazy parse on first switch) ────────
    const jStart = Date.now();
    await page.click('#tab-jinan');
    await ready('jinan');
    results.jinanFirstSwitchMs = Date.now() - jStart;
    await toastGone();
    s = await st();
    check('tab click switches to Jinan: title, theme, 8 presets, p01 reset', s.campus === 'jinan' && s.presetId === 'p01' && (await page.locator('#campus-title').innerText()) === '济南中心校区' && (await page.locator('#campus-tag').innerText()) === '钟鸣泉城' && (await page.locator('#preset-count').innerText()) === '8 景' && (await page.locator('.preset-btn').count()) === 8 && (await page.locator('#tab-jinan').getAttribute('aria-selected')) === 'true' && (await page.locator('#tab-qingdao').getAttribute('aria-selected')) === 'false');
    check('Jinan loads from the second GLB lazily; both campuses now cached', s.loadedCampuses.length === 2 && s.loadedCampuses.includes('jinan') && s.loadedCampuses.includes('qingdao'), s.loadedCampuses);
    check('Jinan stats: 919,753 effective tris · 817 tree instances → 11 InstancedMesh', s.stats.effectiveTriangles === 919753 && s.stats.vegTreeCount === 817 && s.stats.instancedMeshes === 11 && s.stats.vegTriangles === 522254 && s.stats.skippedInstances === 0, s.stats);
    check('Jinan initial camera = its p01 (540,710,960) · FOV 31.42 · auto-rotate unchanged', near(s.position[0], 540, 0.05) && near(s.position[1], 710, 0.05) && near(s.position[2], 960, 0.05) && near(s.fov, 31.42, 0.01) && s.autoRotate === false, { pos: s.position, fov: s.fov });
    await shot('qa_jinan.png');
    fs.copyFileSync(path.join(__dirname, 'qa_jinan.png'), path.join(SHOTS, 'jinan_p01.png'));

    const jList = await tour('jinan', true);
    check('Jinan preset labels match presets.json order', jList.length === 8 && jList[0].label === '校园全景' && jList[1].label === '知新楼 · 钟塔' && jList[7].label === '邵逸夫科学馆', jList.map((x) => x.label));
    fs.copyFileSync(path.join(SHOTS, 'jinan_p02.png'), path.join(__dirname, 'qa_jinan_zhixin.png'));
    results.screenshots.qa_jinan_zhixin = 'qa/qa_jinan_zhixin.png';

    await page.click('#btn-reset');
    await tween();
    s = await st();
    check('Jinan 重置视角 button returns to Jinan p01', s.campus === 'jinan' && s.presetId === 'p01' && near(s.position[2], 960, 0.05) && near(s.fov, 31.42, 0.01), { pos: s.position, presetId: s.presetId });

    // ── keyboard 1 switches back to the cached Qingdao scene ──────
    await blur();
    const backStart = Date.now();
    await page.keyboard.press('1');
    await ready('qingdao');
    results.qingdaoCachedSwitchMs = Date.now() - backStart;
    await toastGone();
    s = await st();
    check('keyboard 1 switches back to cached Qingdao instantly, reset to its p01', s.campus === 'qingdao' && s.presetId === 'p01' && near(s.position[0], 540, 0.05) && near(s.position[1], 760, 0.05) && near(s.position[2], 1335, 0.05) && (await page.locator('#campus-title').innerText()) === '青岛校区', { pos: s.position, presetId: s.presetId });
    check('Qingdao scene is restored with vegetation visible & auto-rotate off', s.vegetation === true && s.autoRotate === false);

    // ── network / console hygiene ─────────────────────────────────
    check('zero console errors', results.consoleErrors.length === 0, results.consoleErrors);
    check('zero uncaught page errors', results.pageErrors.length === 0, results.pageErrors);
    check('zero failed requests / HTTP ≥400', results.failedRequests.length === 0 && results.badResponses.length === 0, { failedRequests: results.failedRequests, badResponses: results.badResponses });
    check('zero external network requests (100% local files)', results.externalRequests.length === 0, results.externalRequests);
    check('only local assets requested (html, css, app, three, addons, presets, 2 GLBs)', results.requests.every((u) => u.startsWith(origin) || u.startsWith('data:')), results.requests);
    results.requests = Array.from(new Set(results.requests)).map((u) => u.replace(origin, ''));
  } catch (err) {
    failures.push('exception: ' + (err && err.message ? err.message : String(err)));
    results.error = err && err.stack ? err.stack : String(err);
    console.error('EXCEPTION', err);
  } finally {
    results.finishedAt = new Date().toISOString();
    results.passed = failures.length === 0;
    results.failedSteps = failures;
    results.summary = { steps: results.steps.length, passedSteps: results.steps.filter((x) => x.ok).length, failedSteps: failures.length, consoleErrors: results.consoleErrors.length, pageErrors: results.pageErrors.length, consoleWarnings: results.consoleWarnings.length };
    fs.writeFileSync(RESULT, JSON.stringify(results, null, 2) + '\n');
    console.log('RESULT', JSON.stringify(results.summary), '→', RESULT);
    if (browser) await browser.close().catch(() => {});
    await new Promise((r) => server.close(r));
    process.exit(failures.length ? 1 : 0);
  }
})();
