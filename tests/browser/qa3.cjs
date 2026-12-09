const { chromium } = require('playwright-core');
const fs = require('fs');
// Product-loop QA: toolbar conceal/reveal, Generate variant, pinned tray, zoom-to-card, fit (0).
(async () => {
  const base = 'http://127.0.0.1:' + (process.env.ATELIER_PORT || 8807);
  const browser = await chromium.launch({ executablePath: '/usr/bin/chromium', args: ['--no-sandbox'] });
  const page = await browser.newPage();
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  await page.goto(base + '/', { waitUntil: 'domcontentloaded' });
  await page.waitForSelector('#boardsel option', { state: 'attached', timeout: 8000 });
  const png = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==', 'base64');
  fs.writeFileSync('/tmp/qa-img.png', png);
  if (await page.$('#home:not([hidden])')) await page.click('#home-close');
  await page.waitForTimeout(250);
  await page.waitForTimeout(600);
  const op0 = await page.$eval('#bar', e => getComputedStyle(e).opacity);
  console.log('toolbar opacity at rest:', op0);
  await page.mouse.move(400, 20);
  await page.waitForTimeout(400);
  console.log('toolbar opacity near top:', await page.$eval('#bar', e => getComputedStyle(e).opacity));
  await page.mouse.move(400, 500);
  await page.waitForTimeout(300);
  // upload an image via the hidden file input
  await page.setInputFiles('#file', '/tmp/qa-img.png');
  await page.waitForSelector('.it[data-id] img', { timeout: 6000 });
  console.log('image card present');
  // right-click image -> Generate variant
  await page.evaluate(() => { const hd = document.querySelector('.it:has(img) .hd'); const r = hd.getBoundingClientRect(); hd.dispatchEvent(new MouseEvent('contextmenu', { bubbles: true, cancelable: true, clientX: r.x + 20, clientY: r.y + 10 })); });
  await page.waitForSelector('#ctx:not([hidden]) button', { timeout: 4000 });
  const menu = await page.$$eval('#ctx button', bs => bs.map(b => b.textContent));
  console.log('ctx menu:', JSON.stringify(menu));
  const before = await page.$$eval('.it', es => es.length);
  await page.click('#ctx button:text-is("Generate variant")');
  await page.waitForTimeout(1500);
  const after = await page.$$eval('.it', es => es.length);
  console.log('cards before/after variant:', before, after);
  const refOn = await page.evaluate(async () => {
    const b = await (await fetch('/api/board')).json();
    const imgs = Object.values(b.items).filter(i => i.type === 'image');
    return imgs.map(i => i.data.ref === 1);
  });
  console.log('source marked ref:', JSON.stringify(refOn));
  // pin the image via ctx menu -> tray thumb appears
  await page.evaluate(() => { const hd = document.querySelector('.it:has(img) .hd'); const r = hd.getBoundingClientRect(); hd.dispatchEvent(new MouseEvent('contextmenu', { bubbles: true, cancelable: true, clientX: r.x + 20, clientY: r.y + 10 })); });
  await page.waitForSelector('#ctx:not([hidden]) button:text-is("Pin")', { timeout: 4000 });
  await page.click('#ctx button:text-is("Pin")');
  await page.waitForTimeout(900);
  console.log('pinned tray thumbs:', await page.$$eval('#pintray img', es => es.length));
  // double-click header -> zoom changes
  await page.keyboard.press('0'); await page.waitForTimeout(300); const t0 = await page.$eval('#world', e => e.style.transform);
  await page.evaluate(() => { document.querySelector('.it .hd').dispatchEvent(new MouseEvent('dblclick', { bubbles: true, cancelable: true })); });
  await page.waitForTimeout(400);
  const t1 = await page.$eval('#world', e => e.style.transform);
  console.log('zoom-to-card changed transform:', t0 !== t1);
  // fit with 0
  await page.keyboard.press('0');
  await page.waitForTimeout(400);
  console.log('after fit transform:', await page.$eval('#world', e => e.style.transform));
  console.log('JS pageerrors:', JSON.stringify(errors));
  await browser.close();
})().catch(e => { console.error('QA3 FAIL', e.message); process.exit(1); });
