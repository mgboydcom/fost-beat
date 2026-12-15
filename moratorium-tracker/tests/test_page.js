// Headless-browser tests for the moratorium map page (moratorium-map.html).
//
// Serves the folder over a local HTTP server, answers the Google Sheet request with a few made-up rows
// in the sheet's gviz format, and blocks map tiles and place lookups (the rows carry lat/lng).
//
// Usage (from moratorium-tracker):  node tests/test_page.js   (SHOT_DIR=<folder> also saves screenshots)
const http = require('http');
const fs = require('fs');
const path = require('path');
const assert = require('assert');
const { chromium } = require('playwright');

const ROOT = path.join(__dirname, '..');
const COLS = ['date_logged', 'country', 'jurisdiction', 'level', 'action_type', 'scope', 'effective_date', 'expiry', 'summary',
  'headline', 'source_url', 'verified', 'official_source_url', 'verified_by', 'lat', 'lng'];
const ROWS = [
  ['2026-10-11', 'United States', 'Tucson, AZ', 'city', 'adopted', 'new data centres', '2026-10-01', '2027-04-01', '', 'Tucson pauses data centres', 'https://example.org/tucson', 'yes', 'https://tucsonaz.gov/agenda/1', 'official', 32.2, -110.9],
  ['2026-12-13', 'United States', 'Galt, CA', 'city', 'proposed', 'new data centres', '2026-12-10', '', '', 'Galt weighs a pause', 'https://example.org/galt', 'no', '', '', 38.25, -121.3],
  ['2026-11-02', 'Ireland', 'Ireland', 'national', 'paused', 'grid connections in Dublin', '', '', '', 'Grid connections paused', 'https://example.org/ie', 'yes', '', 'person', 53.3, -6.2],
  ['2026-11-20', 'Netherlands', 'Amsterdam', 'city', 'other', 'hyperscale sites', '', '', '', 'Amsterdam zoning review', 'https://example.org/ams', 'rejected', '', '', 52.37, 4.9],
  ['2026-11-05', 'Chile', 'Santiago', 'city', 'lifted', '', '', '', '', 'Santiago lifts its pause', 'javascript:alert(1)', 'no', '', '', '', ''],
];
const gviz = () => 'google.visualization.Query.setResponse(' + JSON.stringify({ status: 'ok', table: {
  cols: COLS.map(c => ({ id: c, label: c, type: typeof ROWS[0][COLS.indexOf(c)] === 'number' ? 'number' : 'string' })),
  rows: ROWS.map(r => ({ c: r.map(v => (v === '' ? null : { v })) })) } }) + ');';

const server = http.createServer((req, res) => {
  const file = path.join(ROOT, decodeURIComponent(new URL(req.url, 'http://x').pathname));
  if (!file.startsWith(ROOT) || !fs.existsSync(file) || fs.statSync(file).isDirectory()) { res.writeHead(404); return res.end(); }
  res.writeHead(200, { 'content-type': file.endsWith('.html') ? 'text/html' : 'application/json' });
  fs.createReadStream(file).pipe(res);
});

(async () => {
  await new Promise(r => server.listen(0, r));
  const url = `http://127.0.0.1:${server.address().port}/moratorium-map.html`;
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 1400 }, deviceScaleFactor: 1 });
  const page = await ctx.newPage();
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  await ctx.route('https://docs.google.com/**', r => r.fulfill({ status: 200, contentType: 'text/plain', body: gviz() }));
  await ctx.route('https://nominatim.openstreetmap.org/**', r => r.fulfill({ status: 200, contentType: 'application/json', body: '[]' }));
  await ctx.route('https://tile.openstreetmap.org/**', r => r.abort());
  let failed = 0;
  const test = async (name, fn) => { try { await fn(); console.log('ok   -', name); } catch (e) { failed++; console.log('FAIL -', name, '\n      ', e.message.split('\n').slice(0, 6).join(' ')); } };
  const places = () => page.$$eval('tbody tr td:nth-child(2)', tds => tds.map(td => td.firstChild.textContent));
  const count = () => page.textContent('.fm-count');
  const chip = t => `.fm-chip[data-type="${t}"]`;

  await page.goto(url);
  await page.waitForSelector('tbody tr');
  await page.waitForFunction(() => /entries.* · updated/.test(document.querySelector('.fm-status').textContent), null, { timeout: 15000 })
    .catch(async e => { console.log('status:', await page.textContent('.fm-status'), errors); throw e; });

  await test('table lists every entry, newest logged first, including one the map cannot place', async () => {
    assert.deepStrictEqual(await places(), ['Galt, CA, United States', 'Amsterdam, Netherlands', 'Santiago, Chile', 'Ireland', 'Tucson, AZ, United States']);
    assert.strictEqual(await count(), '5 of 5 entries');
    assert.strictEqual(await page.getAttribute('th:nth-child(1)', 'aria-sort'), 'descending');
  });
  await test('paused and other have different colours, on the chips and in the table', async () => {
    const bg = sel => page.$eval(sel, e => getComputedStyle(e).backgroundColor);
    const paused = await bg(chip('paused') + ' .fm-dot'), other = await bg(chip('other') + ' .fm-dot');
    assert.notStrictEqual(paused, other);
    const colours = await page.$$eval('.fm-chip .fm-dot', ds => ds.map(d => getComputedStyle(d).backgroundColor));
    assert.strictEqual(new Set(colours).size, colours.length, 'every chip has its own colour: ' + colours.join(' '));
    const tag = await page.$eval('tbody tr:nth-child(4) .fm-tag', e => [e.textContent, getComputedStyle(e).backgroundColor]);
    assert.deepStrictEqual(tag, ['paused', paused]);
  });
  await test('headline links to its source; unsafe links are not made', async () => {
    const a = await page.$('tbody tr:nth-child(1) td:nth-child(4) a');
    assert.strictEqual(await a.getAttribute('href'), 'https://example.org/galt');
    assert.strictEqual(await page.$('tbody tr:nth-child(3) td:nth-child(4) a'), null);
    assert.match(await page.textContent('tbody tr:nth-child(3) td:nth-child(4)'), /Santiago lifts its pause/);
  });
  await test('verified column: official record link, person check, rejected, not yet', async () => {
    const v = await page.$$eval('tbody tr td:nth-child(6)', tds => tds.map(td => td.textContent));
    assert.deepStrictEqual(v, ['Not yet', 'Rejected', 'Not yet', 'Yes', 'Official source ↗']);
    assert.strictEqual(await page.getAttribute('tbody tr:nth-child(5) td:nth-child(6) a', 'href'), 'https://tucsonaz.gov/agenda/1');
  });
  await test('sorting by place, then reversing it', async () => {
    await page.click('th:nth-child(2) button');
    assert.deepStrictEqual((await places())[0], 'Amsterdam, Netherlands');
    await page.click('th:nth-child(2) button');
    assert.deepStrictEqual((await places())[0], 'Tucson, AZ, United States');
    assert.strictEqual(await page.getAttribute('th:nth-child(2)', 'aria-sort'), 'descending');
    await page.click('th:nth-child(1) button');
  });
  await test('effective date sorts newest first with blanks last', async () => {
    await page.click('th:nth-child(5) button');
    const p = await places();
    assert.deepStrictEqual(p.slice(0, 2), ['Galt, CA, United States', 'Tucson, AZ, United States']);
    await page.click('th:nth-child(1) button');
  });
  await test('filter chips hide rows on the map and in the table', async () => {
    const dots = () => page.$$eval('.fm-map path.leaflet-interactive', p => p.length);
    assert.strictEqual(await dots(), 4, 'Santiago has no location');
    await page.click(chip('proposed'));
    assert.strictEqual(await count(), '4 of 5 entries');
    assert.ok(!(await places()).includes('Galt, CA, United States'));
    assert.strictEqual(await dots(), 3);
    await page.click(chip('proposed'));
    assert.strictEqual(await count(), '5 of 5 entries');
  });
  await test('search narrows the table, and says when nothing matches', async () => {
    await page.fill('.fm-tablebar input', 'dublin');
    assert.deepStrictEqual(await places(), ['Ireland']);
    await page.fill('.fm-tablebar input', 'zzz');
    assert.strictEqual(await count(), '0 of 5 entries');
    assert.strictEqual(await page.isVisible('.fm-empty'), true);
    await page.fill('.fm-tablebar input', '');
    assert.strictEqual(await page.isVisible('.fm-empty'), false);
  });
  if (process.env.SHOT_DIR) await page.screenshot({ path: path.join(process.env.SHOT_DIR, 'moratorium-desktop.png'), fullPage: true });

  await test('phone width (390px): no sideways page scroll, table scrolls inside', async () => {
    await page.setViewportSize({ width: 390, height: 844 });
    await page.waitForTimeout(200);
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth), 'page fits');
    assert.ok(await page.$eval('.fm-scroll', e => e.scrollWidth > e.clientWidth), 'table scrolls sideways');
    if (process.env.SHOT_DIR) await page.screenshot({ path: path.join(process.env.SHOT_DIR, 'moratorium-phone.png'), fullPage: true });
  });
  await test('no script errors', async () => { assert.deepStrictEqual(errors, []); });

  await browser.close(); server.close();
  console.log(failed ? failed + ' failed' : 'all passed');
  process.exit(failed ? 1 : 0);
})();
