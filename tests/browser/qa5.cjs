const { chromium } = require('playwright-core');
// Timeline/history panel smoke.
(async () => {
  const base = 'http://127.0.0.1:' + (process.env.ATELIER_PORT || 8807);
  const browser = await chromium.launch({ executablePath: '/usr/bin/chromium', args: ['--no-sandbox'] });
  const page = await browser.newPage();
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  await page.goto(base + '/', { waitUntil: 'domcontentloaded' });
  await page.waitForSelector('#boardsel option', { state: 'attached', timeout: 8000 });
  if (await page.$('#home:not([hidden])')) await page.click('#home-close');
  await page.waitForTimeout(250);
  await page.keyboard.press('n');
  await page.waitForTimeout(400);
  await page.keyboard.press('f');
  await page.waitForTimeout(400);
  await page.click('[data-k="pal"]');
  await page.waitForSelector('#pal[open]');
  await page.fill('#pq', 'history');
  await page.click('#pl button:text-is("History")');
  await page.waitForSelector('#history[open]', { timeout: 5000 });
  const rows = await page.$$eval('.hevt', es => es.map(e => e.textContent));
  console.log('history rows:', rows.length);
  console.log('sample:', JSON.stringify(rows.slice(0, 4)));
  console.log('JS pageerrors:', JSON.stringify(errors));
  await browser.close();
})().catch(e => { console.error('QA5 FAIL', e.message); process.exit(1); });
