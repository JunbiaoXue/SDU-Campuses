/**
 * QA · standalone single-file viewer (../SDU_Campus_3D_Viewer.html, file://)
 * Verifies that the double-clickable HTML, with both GLBs embedded as base64,
 * loads straight from disk without any server/network and that the core UI
 * (switch campus, preset click, reset) works. Writes qa/qa_standalone_result.json.
 *
 * Run:  cd SDU_Campuses/3D_Viewer && node qa/qa_standalone.js
 */
'use strict';
const fs = require('fs');
const path = require('path');
const os = require('os');
const { pathToFileURL } = require('url');
const { chromium } = require('playwright-core');

const ROOT = path.resolve(__dirname, '..');
const HTML = path.resolve(ROOT, '..', 'SDU_Campus_3D_Viewer.html');
const RESULT = path.join(__dirname, 'qa_standalone_result.json');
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

const near = (a, b, eps = 0.05) => Math.abs(a - b) <= eps;

(async () => {
  const url = pathToFileURL(HTML).href;
  const results = {
    suite: 'standalone-file',
    startedAt: new Date().toISOString(),
    url, viewport: VIEWPORT, fileBytes: fs.statSync(HTML).size,
    browser: { executablePath: findChrome(), version: null },
    steps: [], screenshots: {}, presets: {}, consoleErrors: [], consoleWarnings: [], pageErrors: [],
    failedRequests: [], externalRequests: [], requests: [], passed: false,
  };
  const failures = [];
  const check = (name, ok, detail) => {
    results.steps.push({ name, ok: !!ok, detail });
    if (!ok) failures.push(name);
    console.log((ok ? 'PASS ' : 'FAIL ') + name + (ok ? '' : '  → ' + JSON.stringify(detail)));
  };
  let browser;
  try {
    browser = await chromium.launch({ executablePath: results.browser.executablePath, headless: true, args: ['--use-angle=metal', '--enable-webgl', '--ignore-gpu-blocklist', '--disable-gpu-sandbox'] });
    results.browser.version = browser.version();
    const context = await browser.newContext({ viewport: VIEWPORT, deviceScaleFactor: 1 });
    const page = await context.newPage();
    page.on('console', (m) => {
      const rec = { type: m.type(), text: m.text() };
      if (rec.type === 'error') results.consoleErrors.push(rec);
      else if (rec.type === 'warning') results.consoleWarnings.push(rec);
    });
    page.on('pageerror', (e) => results.pageErrors.push(String(e)));
    page.on('request', (r) => { results.requests.push(r.url()); if (!r.url().startsWith('file://')) results.externalRequests.push(r.url()); });
    page.on('requestfailed', (r) => results.failedRequests.push({ url: r.url(), failure: r.failure() ? r.failure().errorText : null }));

    const st = () => page.evaluate(() => window.__SDU_VIEWER__.getState());
    const blur = () => page.evaluate(() => { if (document.activeElement && document.activeElement.blur) document.activeElement.blur(); });
    const ready = async (key) => {
      await page.waitForFunction((k) => {
        const v = window.__SDU_VIEWER__;
        return v && v.ready && document.body.dataset.ready === k && document.getElementById('loading').classList.contains('is-hidden');
      }, key, { timeout: 300000 });
      await page.waitForTimeout(800);
    };
    const tween = async () => {
      await page.waitForTimeout(100);
      await page.waitForFunction(() => !window.__SDU_VIEWER__.getState().tweening, null, { timeout: 30000 });
      await page.waitForTimeout(260);
    };
    const toastGone = async () => {
      await page.waitForFunction(() => !document.getElementById('toast').classList.contains('is-visible'), null, { timeout: 8000 }).catch(() => {});
      await page.waitForTimeout(120);
    };

    const t0 = Date.now();
    await page.goto(url, { waitUntil: 'domcontentloaded' });
    await ready('qingdao');
    results.initialLoadMs = Date.now() - t0;

    let s = await st();
    const env = await page.evaluate(() => ({ protocol: location.protocol, href: location.href, title: document.title, embeddedNodesLeft: document.querySelectorAll('script[type="application/octet-stream"]').length, canvasW: document.getElementById('scene').width, canvasH: document.getElementById('scene').height, loadingHidden: document.getElementById('loading').classList.contains('is-hidden'), perfSupported: !!window.__SDU_VIEWER__ }));
    check('opened via file:// with no server', env.protocol === 'file:' && env.href === url, env);
    check('single-file viewer boots and becomes ready', s.campus === 'qingdao' && s.presetId === 'p01' && s.ready === true && env.loadingHidden === true, { campus: s.campus, presetId: s.presetId, ready: s.ready });
    check('embedded base64 blocks: Qingdao decoded & removed, Jinan kept untouched for lazy load', env.embeddedNodesLeft === 1, env.embeddedNodesLeft);
    check('Qingdao embedded GLB parses with identical stats (2,344,836 tris; 3,158 trees → 21 InstancedMesh)', s.stats.effectiveTriangles === 2344836 && s.stats.vegTreeCount === 3158 && s.stats.instancedMeshes === 21 && s.stats.vegTriangles === 1851084, s.stats);
    check('only Qingdao parsed at startup (Jinan stays embedded/not parsed)', s.loadedCampuses.length === 1 && s.loadedCampuses[0] === 'qingdao', s.loadedCampuses);
    check('canvas fills viewport at 1440×900', env.canvasW === 1440 && env.canvasH === 900, env);
    check('title & campus copy loaded from embedded config', env.title.includes('山东大学校园 3D') && env.title.includes('青岛校区') && (await page.locator('#campus-title').innerText()) === '青岛校区' && (await page.locator('.preset-btn').count()) === 10, env.title);
    await page.screenshot({ path: path.join(__dirname, 'qa_standalone_qingdao.png') });
    results.screenshots.qa_standalone_qingdao = 'qa/qa_standalone_qingdao.png';

    // preset p02 click → library; check camera
    await page.click('.preset-btn[data-preset-id="p02"]');
    await tween();
    s = await st();
    let active = await page.evaluate(() => document.querySelector('.preset-btn.is-active') ? document.querySelector('.preset-btn.is-active').dataset.presetId : null);
    const p02 = PRESETS.qingdao.find((x) => x.id === 'p02');
    check('preset click works in file:// (p02 图书馆: camera + active chip)', s.presetId === 'p02' && active === 'p02' && near(s.position[0], p02.position[0]) && near(s.position[1], p02.position[1]) && near(s.position[2], p02.position[2]) && near(s.fov, p02.fov, 0.02), { active, presetId: s.presetId, pos: s.position });
    await page.screenshot({ path: path.join(__dirname, 'qa_standalone_library.png') });
    results.screenshots.qa_standalone_library = 'qa/qa_standalone_library.png';

    // drag + wheel work in standalone
    const b4 = await st();
    await page.mouse.move(820, 470);
    await page.mouse.down();
    await page.mouse.move(940, 510, { steps: 14 });
    await page.mouse.up();
    await page.waitForTimeout(850);
    const a4 = await st();
    const dragDist = Math.hypot(a4.position[0] - b4.position[0], a4.position[1] - b4.position[1], a4.position[2] - b4.position[2]);
    check('mouse drag rotates the standalone scene (preset highlight cleared)', dragDist > 3 && a4.presetId === null, { dragDist });
    await blur();
    await page.keyboard.press('r');
    await tween();
    s = await st();
    check('keyboard R resets to p01 in standalone', s.presetId === 'p01' && near(s.position[0], 540) && near(s.position[1], 760) && near(s.position[2], 1335), { pos: s.position, presetId: s.presetId });

    // switch to Jinan: second embedded GLB decoded & parsed lazily
    const jStart = Date.now();
    await page.click('#tab-jinan');
    await ready('jinan');
    results.jinanFirstSwitchMs = Date.now() - jStart;
    await toastGone();
    s = await st();
    check('Jinan embedded GLB parses on switch with identical stats (919,753 tris; 817 trees → 11 InstancedMesh)', s.campus === 'jinan' && s.stats.effectiveTriangles === 919753 && s.stats.vegTreeCount === 817 && s.stats.instancedMeshes === 11 && s.stats.vegTriangles === 522254, { campus: s.campus, stats: s.stats, loaded: s.loadedCampuses });
    check('Jinan tab, theme and p01 view are active after switching', (await page.locator('#campus-title').innerText()) === '济南中心校区' && (await page.locator('#campus-tag').innerText()) === '钟鸣泉城' && (await page.locator('.preset-btn').count()) === 8 && s.presetId === 'p01' && near(s.position[0], 540) && near(s.position[1], 710) && near(s.position[2], 960) && near(s.fov, 31.42, 0.02), { presetId: s.presetId, pos: s.position, fov: s.fov });
    check('both embedded models are now decoded & cached', s.loadedCampuses.length === 2 && s.loadedCampuses.includes('jinan') && s.loadedCampuses.includes('qingdao'), s.loadedCampuses);
    const leftAfterJinan = await page.evaluate(() => document.querySelectorAll('script[type="application/octet-stream"]').length);
    check('Jinan base64 block consumed & removed after decoding (no payload left in DOM)', leftAfterJinan === 0, leftAfterJinan);
    await page.screenshot({ path: path.join(__dirname, 'qa_standalone_jinan.png') });
    results.screenshots.qa_standalone_jinan = 'qa/qa_standalone_jinan.png';

    // Jinan preset p02 → 知新楼
    await page.click('.preset-btn[data-preset-id="p02"]');
    await tween();
    s = await st();
    active = await page.evaluate(() => document.querySelector('.preset-btn.is-active') ? document.querySelector('.preset-btn.is-active').dataset.presetId : null);
    const jp02 = PRESETS.jinan.find((x) => x.id === 'p02');
    check('Jinan preset p02 (知新楼 · 钟塔) click works in file://', s.presetId === 'p02' && active === 'p02' && near(s.position[0], jp02.position[0]) && near(s.position[1], jp02.position[1]) && near(s.position[2], jp02.position[2]) && near(s.fov, jp02.fov, 0.02), { active, pos: s.position });
    await page.screenshot({ path: path.join(__dirname, 'qa_standalone_zhixin.png') });
    results.screenshots.qa_standalone_zhixin = 'qa/qa_standalone_zhixin.png';

    // vegetation toggle
    await page.click('#btn-reset');
    await tween();
    await toastGone();
    const vOn = await st();
    await page.click('label.veg-row');
    await page.waitForTimeout(500);
    const vOff = await st();
    check('vegetation toggle works in standalone (fewer rendered triangles)', vOff.vegetation === false && vOff.render.triangles < vOn.render.triangles * 0.6, { on: vOn.render, off: vOff.render });
    await page.click('label.veg-row');
    await page.waitForTimeout(300);

    check('zero console errors', results.consoleErrors.length === 0, results.consoleErrors);
    check('zero uncaught page errors', results.pageErrors.length === 0, results.pageErrors);
    check('zero failed requests', results.failedRequests.length === 0, results.failedRequests);
    check('zero external / network requests (only the local file:// document)', results.externalRequests.length === 0 && results.requests.length === 1 && results.requests[0] === url, results.requests);
    results.initialEmbeddedSize = env;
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
    process.exit(failures.length ? 1 : 0);
  }
})();
