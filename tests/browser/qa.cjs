const { chromium } = require('playwright-core');
// Usage: ATELIER_PORT=8807 python3 server.py &
// NODE_PATH=~/.pi/agent/npm/node_modules node tests/browser/qa.cjs
(async () => {
  const base = 'http://127.0.0.1:' + (process.env.ATELIER_PORT || 8807);
  const browser = await chromium.launch({ executablePath: '/usr/bin/chromium', args: ['--no-sandbox'] });
  const page = await browser.newPage();
  const errors = [];
  page.on('pageerror', e => errors.push('pageerror: ' + e.message));
  await page.goto(base + '/', { waitUntil: 'domcontentloaded' });
  await page.waitForSelector('#boardsel option', { state: 'attached', timeout: 8000 });
  if (await page.$('#home:not([hidden])')) await page.click('#home-close');
  await page.waitForTimeout(250);
  console.log('workspaces:', JSON.stringify(await page.$$eval('#boardsel option', os => os.map(o => o.textContent))));
  await page.keyboard.press('n');
  await page.waitForSelector('.it', { timeout: 5000 });
  console.log('cards after N:', await page.$$eval('.it', es => es.length));
  await page.click('.it .hd', { button: 'right' });
  await page.waitForSelector('#ctx:not([hidden]) button', { timeout: 4000 });
  console.log('ctx menu:', JSON.stringify(await page.$$eval('#ctx button', bs => bs.map(b => b.textContent))));
  await page.click('#ctx button:text-is("Duplicate")');
  await page.waitForTimeout(600);
  console.log('cards after duplicate:', await page.$$eval('.it', es => es.length));
  await page.click('#boardbtn');
  await page.waitForSelector('#boards[open]');
  await page.fill('#newboard', 'QA Drop');
  await page.click('#newboardbtn');
  await page.waitForTimeout(1200);
  console.log('workspaces after create:', JSON.stringify(await page.$$eval('#boardsel option', os => os.map(o => o.textContent + '=' + o.value))));
  console.log('cards in new ws:', await page.$$eval('.it', es => es.length));
  await page.selectOption('#boardsel', 'main');
  await page.waitForTimeout(1000);
  console.log('cards back on main:', await page.$$eval('.it', es => es.length));
  console.log('JS pageerrors:', JSON.stringify(errors));
  await browser.close();
})().catch(e => { console.error('QA FAIL', e.message); process.exit(1); });
