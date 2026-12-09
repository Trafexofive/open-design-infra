const { chromium } = require('playwright-core');
// v2 frontend: board loads from Python, ⌘K palette, create note, select → inspector.
(async () => {
  const base = process.env.ATELIER_WEB || 'http://127.0.0.1:3000';
  const browser = await chromium.launch({ executablePath: '/usr/bin/chromium', args: ['--no-sandbox'] });
  const page = await browser.newPage();
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  await page.goto(base + '/', { waitUntil: 'domcontentloaded' });
  await page.waitForSelector('.card', { timeout: 8000 });
  const cards0 = await page.$$eval('.card', es => es.length);
  console.log('cards on load:', cards0);

  // ⌘K palette
  await page.keyboard.press('Control+k');
  await page.waitForSelector('input[placeholder="type a command…"]', { timeout: 4000 });
  console.log('palette open: true');

  // New note → wait for card count to increase (deterministic)
  const before = await page.$$eval('.card', es => es.length);
  await page.click('button:text-is("New note")');
  await page.waitForFunction((n) => document.querySelectorAll('.card').length > n, before, { timeout: 5000 });
  console.log('cards after New note:', await page.$$eval('.card', es => es.length));

  // select a card via pointerdown dispatch (avoids hitting the title input)
  await page.evaluate(() => {
    const c = document.querySelector('.card');
    c.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true }));
  });
  await page.waitForTimeout(300);
  const insp = await page.$eval('.inspector', e => e.textContent || '');
  console.log('inspector shows type:', insp.includes('type'));
  console.log('JS errors:', JSON.stringify(errors));
  await browser.close();
})().catch(e => { console.error('QA7 FAIL', e.message); process.exit(1); });
