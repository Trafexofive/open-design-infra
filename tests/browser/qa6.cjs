const { chromium } = require('playwright-core');
const fs = require('fs');
// Library save/insert + palette harmony/extract.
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
  // create a note, save as template
  await page.keyboard.press('n');
  await page.waitForSelector('.it', { timeout: 5000 });
  await page.evaluate(() => select(S.items[0].id));
  await page.click('[data-k="pal"]');
  await page.waitForSelector('#pal[open]');
  await page.fill('#pq', 'library');
  await page.click('#pl button:text-is("Library")');
  await page.waitForSelector('#library[open]', { timeout: 5000 });
  await page.fill('#lib-name', 'my note');
  await page.click('#lib-save');
  await page.waitForTimeout(500);
  console.log('lib rows after save:', await page.$$eval('.librow', es => es.length));
  // insert it
  await page.click('.librow button:text-is("insert")');
  await page.waitForTimeout(600);
  const noteCount = await page.evaluate(() => S.items.filter(i => i.type === 'note').length);
  console.log('note cards after insert:', noteCount);
  // palette tools
  await page.click('[data-k="pal"]');
  await page.waitForSelector('#pal[open]');
  await page.fill('#pq', 'palette tools');
  await page.click('#pl button:text-is("Palette tools")');
  await page.waitForSelector('#ptools[open]', { timeout: 5000 });
  await page.click('#pt-gen');
  await page.waitForTimeout(300);
  const swatches = await page.$$eval('#pt-preview div', es => es.length);
  console.log('palette harmony swatches:', swatches);
  await page.click('#pt-add');
  await page.waitForTimeout(500);
  const swatchCards = await page.evaluate(() => S.items.filter(i => i.type === 'swatch').length);
  console.log('swatch cards after add:', swatchCards);
  console.log('JS pageerrors:', JSON.stringify(errors));
  await browser.close();
})().catch(e => { console.error('QA6 FAIL', e.message); process.exit(1); });
