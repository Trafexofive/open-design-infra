const { chromium } = require('playwright-core');
// v2 card editors: garment svg, sketch canvas, spec tables, gen button, swatch editor.
(async () => {
  const base = 'http://127.0.0.1:3000';
  const browser = await chromium.launch({ executablePath: '/usr/bin/chromium', args: ['--no-sandbox'] });
  const page = await browser.newPage();
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  await page.goto(base + '/', { waitUntil: 'domcontentloaded' });
  await page.waitForSelector('.card', { timeout: 8000 });

  const create = async (name) => {
    await page.keyboard.press('Control+k');
    await page.waitForSelector('input[placeholder="type a command…"]');
    await page.fill('input[placeholder="type a command…"]', name);
    await page.click('button:text-is("' + name + '")');
    await page.waitForTimeout(600);
  };

  await create('New garment flat');
  await create('New sketch');
  await create('New spec');
  await create('New generate');
  await create('New palette');

  await page.waitForTimeout(500);
  console.log('garment <svg> count:', await page.$$eval('.card svg', e => e.length));
  console.log('sketch <canvas> count:', await page.$$eval('.card canvas', e => e.length));
  console.log('spec textareas:', await page.$$eval('.card textarea', e => e.length));
  console.log('generate buttons:', await page.$$eval('button:text-is("Generate")', e => e.length));
  console.log('swatch color inputs:', await page.$$eval('.card input[type=color]', e => e.length));
  console.log('total cards:', await page.$$eval('.card', e => e.length));
  console.log('JS errors:', JSON.stringify(errors));
  await browser.close();
})().catch(e => { console.error('QA8 FAIL', e.message); process.exit(1); });
