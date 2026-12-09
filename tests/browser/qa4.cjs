const { chromium } = require('playwright-core');
// Dashboard/home, settings, schematic card + editor (no spend).
(async () => {
  const base = 'http://127.0.0.1:' + (process.env.ATELIER_PORT || 8807);
  const browser = await chromium.launch({ executablePath: '/usr/bin/chromium', args: ['--no-sandbox'] });
  const page = await browser.newPage();
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  await page.goto(base + '/', { waitUntil: 'domcontentloaded' });
  await page.waitForSelector('#boardsel option', { state: 'attached', timeout: 8000 });
  await page.waitForTimeout(800);

  // home is shown on load
  console.log('home visible on load:', await page.$eval('#home', e => !e.hidden));
  console.log('home workspace cards:', await page.$$eval('#home-boards .bcard', es => es.length));
  console.log('home quick actions:', await page.$$eval('#home-qa button', es => es.map(b => b.textContent)));

  // close home
  await page.click('#home-close');
  await page.waitForTimeout(300);
  console.log('home hidden after close:', await page.$eval('#home', e => e.hidden));

  // settings dialog
  await page.click('[data-k="pal"]');
  await page.waitForSelector('#pal[open]');
  await page.fill('#pq', 'settings');
  await page.click('#pl button:text-is("Settings")');
  await page.waitForSelector('#settings[open]', { timeout: 5000 });
  const prov = await page.$eval('#set-prov', e => e.textContent);
  console.log('provider rows present:', prov.includes('imagegen'), prov.includes('key'));
  await page.click('#set-close');

  // schematic: create via home quick action
  await page.keyboard.press('Home');
  await page.waitForTimeout(400);
  await page.click('#home-qa button:text-is("Schematic")');
  await page.waitForSelector('.it', { timeout: 5000 });
  await page.waitForTimeout(500);
  // find the schematic card and open editor
  const opened = await page.evaluate(async () => {
    const it = S.items.find(i => i.type === 'schematic');
    if (!it) return 'no schematic card';
    openSchematic(it.id);
    return 'opened';
  });
  console.log('schematic editor:', opened);
  await page.waitForSelector('#schem:not([hidden])', { timeout: 4000 });
  await page.click('#schem-list button:text-is("+ piece")');
  await page.waitForTimeout(300);
  console.log('piece rows:', await page.$$eval('.spiece', es => es.length));
  // click on the svg to add points to the selected piece
  const box = await page.$eval('#schem-svg', e => { const r = e.getBoundingClientRect(); return { x: r.x, y: r.y, w: r.width, h: r.height }; });
  const clicks = [[0.3, 0.3], [0.6, 0.3], [0.6, 0.6], [0.3, 0.6]];
  for (const [fx, fy] of clicks) {
    await page.mouse.click(box.x + box.w * fx, box.y + box.h * fy);
    await page.waitForTimeout(120);
  }
  await page.waitForTimeout(400);
  const pts = await page.evaluate(() => { const it = schemIt(); const p = it.data.pieces[0]; return p.pts.length; });
  console.log('points added to piece:', pts);
  await page.click('#schem-close');
  await page.waitForTimeout(500);
  // verify persisted server-side
  const persisted = await page.evaluate(async () => {
    const b = await (await fetch('/api/board')).json();
    const it = Object.values(b.items).find(i => i.type === 'schematic');
    return (it.data.pieces || []).length + '/' + ((it.data.pieces || [])[0] ? ((it.data.pieces[0].pts || []).length) : 0);
  });
  console.log('persisted pieces/points:', persisted);
  console.log('JS pageerrors:', JSON.stringify(errors));
  await browser.close();
})().catch(e => { console.error('QA4 FAIL', e.message); process.exit(1); });
