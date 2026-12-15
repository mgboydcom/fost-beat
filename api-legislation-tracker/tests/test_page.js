// Headless-browser tests for the public table (index.html).
//
// Serves the folder over a local HTTP server and answers the Google Sheet request with the seed
// instruments (seed/instruments.csv) in the sheet's gviz format, with a few rows changed so the
// scenarios have something to show (dates, a deadline, an officially verified row).
//
// Usage (from api-legislation-tracker):  node tests/test_page.js   (SHOT_DIR=<folder> also saves screenshots)
const http = require('http');
const fs = require('fs');
const path = require('path');
const assert = require('assert');
const { chromium } = require('playwright');

const ROOT = path.join(__dirname, '..');
const SHEET = 'TESTSHEET0000000000000000';

function parseCsv(text) {
  const rows = []; let row = [], cell = '', q = false;
  for (let i = 0; i < text.length; i++) {
    const ch = text[i];
    if (q) { if (ch === '"' && text[i + 1] === '"') { cell += '"'; i++; } else if (ch === '"') q = false; else cell += ch; }
    else if (ch === '"') q = true;
    else if (ch === ',') { row.push(cell); cell = ''; }
    else if (ch === '\n') { row.push(cell.replace(/\r$/, '')); rows.push(row); row = []; cell = ''; }
    else cell += ch;
  }
  if (cell || row.length) { row.push(cell); rows.push(row); }
  const [head, ...body] = rows;
  return { head, body: body.filter(r => r.length > 1).map(r => Object.fromEntries(head.map((h, i) => [h, r[i] || '']))) };
}

const { head, body } = parseCsv(fs.readFileSync(path.join(ROOT, 'seed', 'instruments.csv'), 'utf8'));
const byId = id => { const r = body.find(x => x.instrument_id === id); assert(r, id); return r; };
Object.assign(byId('eu-data-act-2023-2854'), { last_changed_date: '2026-12-10', verified: 'yes', verified_by: 'official',
  last_change_source_url: 'https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32026H2394',
  next_deadline_date: '2027-09-12', next_deadline_label: 'Contract terms rules apply' });
const second = body.find(r => r.in_scope === 'yes' && r.instrument_id !== 'eu-data-act-2023-2854' && r.obligation_types.includes('machine_readable'));
Object.assign(second, { last_changed_date: '2026-12-11', next_deadline_date: '2027-01-01', next_deadline_label: 'First reports due' });
body.forEach((r, i) => { if (!['2026-12-10', '2026-12-11'].includes(r.last_changed_date)) r.last_changed_date = `2026-0${1 + (i % 9)}-15`; });
// A seed row that has not changed since it was added: its date is the import date, so the page shows none.
const unchanged = body.find(r => r.in_scope === 'yes' && r.created_date && !['2026-12-10', '2026-12-11'].includes(r.last_changed_date));
Object.assign(unchanged, { last_changed_date: unchanged.created_date, last_change_event_id: '' });

// gviz: the same wrapper and shape Google returns; one typed date column to check Date(y,m,d) handling
const gviz = () => 'google.visualization.Query.setResponse(' + JSON.stringify({ status: 'ok', table: {
  cols: head.map(h => ({ id: h, label: h, type: 'string' })),
  rows: body.map(r => ({ c: head.map(h => {
    if (h === 'created_date' && r[h]) { const [y, m, d] = r[h].split('-'); return { v: `Date(${y},${m - 1},${+d})`, f: `${+d}/${+m}/${y}` }; }
    return r[h] === '' ? null : { v: r[h] };
  }) })) } }) + ');';

const server = http.createServer((req, res) => {
  const p = path.join(ROOT, decodeURIComponent(new URL(req.url, 'http://x').pathname));
  const file = p.endsWith('/') ? p + 'index.html' : p;
  if (!file.startsWith(ROOT) || !fs.existsSync(file)) { res.writeHead(404); return res.end(); }
  res.writeHead(200, { 'content-type': file.endsWith('.html') ? 'text/html' : 'application/json' });
  fs.createReadStream(file).pipe(res);
});

(async () => {
  await new Promise(r => server.listen(0, r));
  const base = `http://127.0.0.1:${server.address().port}/`;
  const browser = await chromium.launch();
  const page = await (await browser.newContext({ deviceScaleFactor: 1 })).newPage();
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  await page.route('https://docs.google.com/**', route => route.fulfill({ status: 200, contentType: 'text/plain', body: gviz() }));
  const names = () => page.$$eval('tbody tr[data-id]', trs => trs.map(t => t.getAttribute('data-id')));
  const status = () => page.textContent('.fa-status');
  const inScopeRows = body.filter(r => r.in_scope === 'yes');
  const inScope = inScopeRows.length;
  let failed = 0;
  const test = async (name, fn) => { try { await fn(); console.log('ok   -', name); } catch (e) { failed++; console.log('FAIL -', name, '\n      ', e.message.split('\n').slice(0,6).join(' ')); } };

  await page.goto(base + '?sheet=' + SHEET);
  await page.waitForSelector('tbody tr[data-id]');

  await test('5.1 out-of-scope rows hidden (PSD2)', async () => {
    const ids = await names();
    assert.strictEqual(ids.length, inScope);
    assert.ok(!ids.includes('eu-second-payment-services-directive'));
    assert.match(await status(), new RegExp(`^${inScope} of ${inScope} instruments$`));
  });
  await test('5.1 default order: changed most recently first', async () => {
    const ids = await names();
    assert.deepStrictEqual(ids.slice(0, 2), [second.instrument_id, 'eu-data-act-2023-2854']);
    assert.strictEqual(await page.getAttribute('th:nth-child(8)', 'aria-sort'), 'descending');
  });
  await test('5.1 latest change links to its source (EUR-Lex)', async () => {
    const a = await page.$('tr[data-id="eu-data-act-2023-2854"] td:nth-child(8) a');
    assert.strictEqual(await a.textContent(), '2026-12-10 ↗');
    assert.match(await a.getAttribute('href'), /eur-lex\.europa\.eu.*32026H2394/);
  });
  await test('seed rows that never changed show no latest change and sort last', async () => {
    assert.strictEqual((await page.textContent(`tr[data-id="${unchanged.instrument_id}"] td:nth-child(8)`)).trim(), '');
    assert.strictEqual((await names()).slice(-1)[0], unchanged.instrument_id);
  });
  await test('5.2 filter by obligation type "machine-readable", with counts', async () => {
    const label = await page.$eval('select[name=obligation] option[value=machine_readable]', o => o.textContent);
    const n = body.filter(r => r.in_scope === 'yes' && r.obligation_types.split('; ').includes('machine_readable')).length;
    assert.strictEqual(label, `Machine-readable (${n})`);
    await page.selectOption('select[name=obligation]', 'machine_readable');
    const ids = await names();
    assert.strictEqual(ids.length, n);
    for (const id of ids) assert.ok(byId(id).obligation_types.includes('machine_readable'), id);
    await page.click('button[type=reset]'); await page.waitForTimeout(50);
    assert.strictEqual((await names()).length, inScope);
  });
  await test('5.2 other filters and text search narrow the table', async () => {
    await page.selectOption('select[name=where]', 'EU');
    const eu = await names();
    assert.ok(eu.length > 0 && eu.every(id => byId(id).country_codes === 'EU'));
    await page.fill('input[name=q]', 'Data Act');
    assert.ok((await names()).includes('eu-data-act-2023-2854'));
    await page.selectOption('select[name=strength]', 'mandate');
    assert.ok((await names()).every(id => byId(id).obligation_strength === 'mandate'));
    const sectionC = await page.$eval('select[name=section]', s => [...s.options].some(o => o.value === 'C'));
    assert.ok(sectionC, 'ISIC section C offered');
    await page.click('button[type=reset]'); await page.waitForTimeout(50);
  });
  const own = code => inScopeRows.filter(r => r.country_codes.split(/;\s*/).includes(code));
  await test('map: countries shaded by their own instruments, EU members outlined', async () => {
    await page.waitForSelector('.fa-map path.fa-c-US');
    const look = code => page.$eval('.fa-map path.fa-c-' + code, p => ({ fill: p.getAttribute('fill'), stroke: p.getAttribute('stroke') }));
    assert.ok(own('US').length >= 6, 'US has 6+');
    assert.strictEqual((await look('US')).fill, '#7a300a');
    assert.strictEqual((await look('FR')).fill, own('FR').length === 1 ? '#f4a15c' : (await look('FR')).fill);
    assert.strictEqual((await look('FR')).stroke, '#1d4ed8', 'France outlined as an EU member');
    assert.strictEqual((await look('AT')).fill, '#e9ecf1', 'Austria has nothing of its own');
    assert.strictEqual((await look('AT')).stroke, '#1d4ed8');
    assert.notStrictEqual((await look('NO')).stroke, '#1d4ed8', 'Norway is not an EU member');
    assert.ok(await page.$('.fa-map path.leaflet-interactive.fa-c-SG') === null, 'Singapore is too small for a shape');
    assert.strictEqual(await page.$$eval('.fa-map path:not([class*="fa-c-"])', d => d.length) >= 1, true, 'Singapore shown as a dot');
    const eu = own('EU').length, xx = own('XX').length;
    assert.strictEqual(await page.textContent('.fa-legend [data-where=EU]'), 'European Union: ' + eu);
    assert.strictEqual(await page.textContent('.fa-legend [data-where=XX]'), 'Global and industry standards: ' + xx);
  });
  await test('map: hovering a member state shows its own and EU-wide counts', async () => {
    await page.hover('.fa-map path.fa-c-DE');
    const t = await page.textContent('.leaflet-tooltip');
    assert.match(t, new RegExp('Germany' + own('DE').length + ' instruments of its own\\s*plus ' + own('EU').length + ' EU-wide'));
  });
  await test('map: clicking a country lists what applies there, clicking again clears', async () => {
    await page.click('.fa-map path.fa-c-DE');
    let ids = await names();
    assert.strictEqual(ids.length, own('DE').length + own('EU').length);
    assert.strictEqual(await page.$eval('select[name=where]', s => s.value), 'DE');
    assert.strictEqual(await page.$eval('.fa-map path.fa-c-DE', p => p.getAttribute('stroke-width')), '2.5');
    await page.dispatchEvent('.fa-map path.fa-c-AT', 'click');   // a member state with nothing of its own (tiny at world zoom)
    ids = await names();
    assert.ok(ids.length === own('EU').length && ids.every(id => byId(id).country_codes === 'EU'));
    assert.strictEqual(await page.$eval('select[name=where]', s => s.selectedOptions[0].textContent), 'Austria (' + own('EU').length + ')');
    await page.dispatchEvent('.fa-map path.fa-c-AT', 'click');
    assert.strictEqual((await names()).length, inScope);
    await page.click('.fa-legend [data-where=XX]');
    ids = await names();
    assert.ok(ids.length === own('XX').length && ids.every(id => byId(id).country_codes === 'XX'));
    assert.strictEqual(await page.getAttribute('.fa-legend [data-where=XX]', 'aria-pressed'), 'true');
    await page.click('button[type=reset]'); await page.waitForTimeout(50);
    assert.strictEqual(await page.getAttribute('.fa-legend [data-where=XX]', 'aria-pressed'), 'false');
  });
  await test('map: Europe button zooms in so small member states can be clicked', async () => {
    const before = await page.$eval('.fa-map path.fa-c-AT', p => p.getBoundingClientRect().width);
    await page.click('.fa-views button:text("Europe")'); await page.waitForTimeout(400);
    const after = await page.$eval('.fa-map path.fa-c-AT', p => p.getBoundingClientRect().width);
    assert.ok(after > before * 3, `Austria ${before}px wide, then ${after}px`);
    await page.click('.fa-map path.fa-c-AT');
    assert.strictEqual(await page.$eval('select[name=where]', s => s.value), 'AT');
    if (process.env.SHOT_DIR) await page.screenshot({ path: path.join(process.env.SHOT_DIR, 'page-europe.png') });
    await page.click('button[type=reset]');
    await page.click('.fa-views button:text("World")'); await page.waitForTimeout(400);
  });
  await test('map: counts follow the other filters', async () => {
    await page.selectOption('select[name=strength]', 'mandate');
    const us = inScopeRows.filter(r => r.country_codes === 'US' && r.obligation_strength === 'mandate').length;
    const fill = await page.$eval('.fa-map path.fa-c-US', p => p.getAttribute('fill'));
    const want = us >= 6 ? '#7a300a' : us >= 3 ? '#b9520f' : us === 2 ? '#e2701f' : us === 1 ? '#f4a15c' : '#e9ecf1';
    assert.strictEqual(fill, want);
    await page.click('button[type=reset]'); await page.waitForTimeout(50);
  });
  await test('5.2 next-deadline sort: soonest first, blanks last', async () => {
    await page.click('th:nth-child(7) button');
    const ids = await names();
    assert.deepStrictEqual(ids.slice(0, 2), [second.instrument_id, 'eu-data-act-2023-2854']);
    await page.click('th:nth-child(7) button');                 // reversed: blanks still last
    const rev = await names();
    assert.deepStrictEqual(rev.slice(0, 2), ['eu-data-act-2023-2854', second.instrument_id]);
    await page.click('th:nth-child(1) button');
    const byName = await page.$$eval('tbody .fa-open', b => b.map(x => x.textContent.toLowerCase()));
    assert.deepStrictEqual(byName, [...byName].sort());
    await page.click('th:nth-child(8) button');
  });
  await test('5.3 officially verified instrument: details say so and link the source', async () => {
    await page.click('tr[data-id="eu-data-act-2023-2854"] .fa-open');
    const d = await page.$('#d-eu-data-act-2023-2854');
    const text = await d.textContent();
    assert.match(text, /verified: official source/);
    assert.match(await d.$eval('dd a', a => a.href), /32026H2394/);
    assert.match(text, /26 Manufacture of computer, electronic and optical products/);
    assert.match(text, /Official text/);
    assert.strictEqual(await page.getAttribute('tr[data-id="eu-data-act-2023-2854"] .fa-open', 'aria-expanded'), 'true');
  });
  await test('5.3 unverified instrument says so', async () => {
    await page.click(`tr[data-id="${second.instrument_id}"] .fa-open`);
    assert.match(await page.textContent(`#d-${second.instrument_id}`), /unverified/);
  });
  await test('5.3 phone width (390px): no horizontal page scroll, filters wrap, table scrolls inside', async () => {
    if (process.env.SHOT_DIR) await page.screenshot({ path: path.join(process.env.SHOT_DIR, 'page-wide.png') });
    await page.setViewportSize({ width: 390, height: 844 });
    const m = await page.evaluate(() => ({ doc: document.documentElement.scrollWidth, win: innerWidth,
      table: document.querySelector('.fa-scroll').scrollWidth, box: document.querySelector('.fa-scroll').clientWidth,
      rows: new Set([...document.querySelectorAll('.fa-filters label')].map(l => Math.round(l.getBoundingClientRect().top))).size }));
    assert.ok(m.doc <= m.win, `page ${m.doc}px wide in a ${m.win}px window`);
    const mapBox = await page.$eval('.fa-map', e => e.getBoundingClientRect().width);
    assert.ok(mapBox <= 390, `map ${mapBox}px wide`);
    await page.waitForTimeout(300);
    const world = await page.evaluate(() => ({ us: document.querySelector('.fa-c-US').getBoundingClientRect().left,
      au: document.querySelector('.fa-c-AU').getBoundingClientRect().right }));
    assert.ok(world.us >= 0 && world.au <= 390, `whole world in view (US from ${world.us}px, Australia to ${world.au}px)`);
    assert.ok(m.table > m.box, 'table scrolls inside its own area');
    assert.ok(m.rows >= 3, `filters on ${m.rows} lines`);
    const right = await page.$eval('#d-eu-data-act-2023-2854 .fa-panel', d => d.getBoundingClientRect().right);
    assert.ok(right <= 390, `row details end at ${right}px`);
    if (process.env.SHOT_DIR) await page.screenshot({ path: path.join(process.env.SHOT_DIR, 'page-390.png') });
  });
  await test('no script errors; without ?sheet the page reads the tracker sheet', async () => {
    assert.deepStrictEqual(errors, []);
    const p2 = await browser.newPage();
    let asked = '';
    await p2.route('https://docs.google.com/**', route => { asked = route.request().url(); route.fulfill({ status: 200, contentType: 'text/plain', body: gviz() }); });
    await p2.goto(base);
    await p2.waitForSelector('tbody tr[data-id]');
    assert.match(asked, /\/d\/1gV8XLkrY3GeOb_rX2qpseKFx6PK-uXYDRkZpWE45-s0\/gviz\//);
    await p2.close();
  });

  await browser.close(); server.close();
  console.log(failed ? `${failed} failed` : 'all passed');
  process.exit(failed ? 1 : 0);
})();
