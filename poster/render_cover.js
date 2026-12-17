// Build the SDU Qingdao × Jinan Bilibili cover from cover.html at exact native size.
const path = require('path');
const { chromium } = require('playwright-core');
const CHROME = process.env.CHROME || chromium.executablePath();
const out = process.argv[2] || path.join(__dirname, 'proof.png');
(async () => {
  const browser = await chromium.launch({ executablePath: CHROME, headless: true, args: ['--force-device-scale-factor=1','--hide-scrollbars','--force-color-profile=srgb'] });
  const page = await browser.newPage({ viewport: { width: 2400, height: 1800 }, deviceScaleFactor: 1 });
  const errors=[]; page.on('pageerror', e=>errors.push(String(e))); page.on('console', m=>{ if(m.type()==='error') errors.push(m.text()); });
  await page.goto('file://' + path.join(__dirname, 'cover.html').replace(/ /g,'%20'), { waitUntil: 'load' });
  await page.evaluate(() => document.fonts.ready);
  await page.waitForTimeout(350);
  const dims = await page.evaluate(() => ({w: document.documentElement.scrollWidth, h: document.documentElement.scrollHeight, fonts: [...document.fonts].length}));
  console.log('STAGE', JSON.stringify(dims), 'ERRORS', errors.length, errors.slice(0,3));
  await page.screenshot({ path: out, type: 'png', clip: {x:0,y:0,width:2400,height:1800} });
  await browser.close();
})();
