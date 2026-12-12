// Tests for the API legislation tracker workflow (discovery, classification, apply step).
//
// Runs the workflow's Code nodes in order, the way n8n does. Recorded responses from every source
// (fixtures/) stand in for the HTTP nodes, a small sample sheet stands in for Google Sheets, and a
// scripted Claude answers each record the way the scenario needs.
//
// Usage (from api-legislation-tracker/n8n):
//   python3 build_discovery.py api-legislation-discovery.n8n.json && node tests/test_discovery.js
const fs = require('fs');
const path = require('path');
const assert = require('assert');

const fx = f => fs.readFileSync(path.join(__dirname, 'fixtures', f), 'utf8');
const wf = JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'api-legislation-discovery.n8n.json'), 'utf8'));
const code = n => { const node = wf.nodes.find(x => x.name === n); assert(node, `node ${n} missing`); return node.parameters.jsCode; };
const TODAY = '2026-12-12';

// ---- Sample sheet (rows as n8n reads them: text cells plus row_number) ----
const INSTRUMENTS = () => [
  { row_number: 2, instrument_id: 'eu-data-act-2023-2854', title: 'Data Act (Regulation (EU) 2023/2854)', short_name: 'Data Act',
    official_ids: '{"celex": "32023R2854"}', status: 'in_force', obligation_types: 'api; interoperability', verified: 'no', verified_by: '',
    summary: 'Connected-product data must be accessible.', official_url: 'https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32023R2854', source_urls: '',
    next_deadline_date: '2026-09-12', next_deadline_label: 'old' },
  { row_number: 3, instrument_id: 'eu-open-data-directive-2019-1024', title: 'Open Data Directive (EU) 2019/1024', official_ids: '{"celex": "32019L1024"}',
    status: 'in_force', obligation_types: 'api; machine_readable', verified: 'no', verified_by: '', summary: 'Open data via APIs.', official_url: '', source_urls: '' },
  { row_number: 4, instrument_id: 'eu-gdpr-2016-679', title: 'GDPR (Regulation (EU) 2016/679)', official_ids: '{"celex": "32016R0679"}',
    status: 'in_force', obligation_types: 'machine_readable', verified: 'yes', verified_by: 'person', summary: 'Person-checked summary.',
    official_url: 'https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32016R0679', source_urls: '' },
  { row_number: 5, instrument_id: 'us-cms-pfs-2027', title: 'CY 2027 Physician Fee Schedule', official_ids: '{"federal_register_doc": "2026-22743"}',
    status: 'proposed', obligation_types: 'api', verified: 'no', verified_by: '', summary: 'Payment rule.', official_url: '', source_urls: '' },
  { row_number: 6, instrument_id: 'us-telecom-cyber-act', title: 'Common-Sense Cloud Security Act', official_ids: '{"bill_number": "H.R. 10915 (119th)"}',
    status: 'proposed', obligation_types: 'interoperability', verified: 'no', verified_by: '', summary: 'Bill.', official_url: '', source_urls: '' },
  { row_number: 7, instrument_id: 'xx-old-deadline', title: 'Instrument whose only deadline has passed', official_ids: '{}', status: 'in_force',
    verified: 'no', verified_by: '', summary: 'x', official_url: '', source_urls: '', next_deadline_date: '2026-12-11', next_deadline_label: 'yesterday' },
];
const EVENTS = () => [
  { row_number: 2, event_id: 'ev-20261201-seed01', instrument_id: 'eu-data-act-2023-2854', event_type: 'compliance_deadline', event_date: '2026-09-12',
    description: 'Access by design applies', source_url: 'https://eur-lex.europa.eu/x1', source_kind: 'manual', review_status: 'applied', applied_date: '2026-12-01' },
  { row_number: 3, event_id: 'ev-20261201-seed02', instrument_id: 'eu-data-act-2023-2854', event_type: 'compliance_deadline', event_date: '2027-09-12',
    description: 'Contract terms rules apply', source_url: 'https://eur-lex.europa.eu/x2', source_kind: 'manual', review_status: 'applied', applied_date: '2026-12-01' },
  { row_number: 4, event_id: 'ev-20261201-seed03', instrument_id: 'xx-old-deadline', event_type: 'compliance_deadline', event_date: '2026-12-11',
    description: 'Deadline yesterday', source_url: 'https://example.org/old', source_kind: 'manual', review_status: 'applied', applied_date: '2026-12-01' },
  // Already logged: the pharmacy benefit manager rule's Federal Register page
  { row_number: 5, event_id: 'ev-20261103-logged', instrument_id: '', event_type: 'published', event_date: '2026-11-02',
    description: 'PBM fee disclosure rule', source_url: 'https://www.federalregister.gov/documents/2026/11/02/2026-22306/improving-transparency-into-pharmacy-benefit-manager-fee-disclosure',
    source_kind: 'official_api', review_status: 'needs_review' },
  // A news event a person linked to an instrument and set back to pending
  { row_number: 6, event_id: 'ev-20261110-news01', instrument_id: 'us-cms-pfs-2027', event_type: 'adopted', event_date: '2026-11-10',
    description: 'News report of the final rule', source_url: 'https://news.example.org/cms-final', source_kind: 'news',
    review_status: 'pending', confidence: '0.95' },
];
const SOURCES = () => [
  { row_number: 2, source_id: 'federal-register', method: 'api', active: 'yes', query: '' },
  { row_number: 3, source_id: 'eurlex-terms', method: 'api', active: 'yes', query: '' },
  { row_number: 4, source_id: 'eurlex-related', method: 'api', active: 'yes', query: '' },
  { row_number: 5, source_id: 'legislation-gov-uk', method: 'rss', active: 'yes', query: '"application programming interface"' },
  { row_number: 6, source_id: 'news-global', method: 'news_query', active: 'yes', query: '"application programming interface" regulation' },
  { row_number: 7, source_id: 'govinfo-bills', method: 'api', active: 'yes', query: '' },
  { row_number: 8, source_id: 'news-switched-off', method: 'news_query', active: 'no', query: 'x' },
];

// ---- Scripted Claude ----
const reply = o => ({ json: { type: 'message', stop_reason: 'end_turn', usage: { input_tokens: 300, output_tokens: 250, cache_read_input_tokens: 2500 },
  content: [{ type: 'text', text: JSON.stringify({ in_scope: true, out_of_scope_reason: '', event_type: 'published', event_date: '', instrument_title: '',
    summary: 'Requires FHIR APIs.', instrument_type: 'rule', obligation_types: ['api'], obligation_strength: 'mandate', isic_divisions: ['86'],
    cross_sector: false, country_codes: ['US'], status: '', adopted_date: '', in_force_date: '', applies_from_date: '',
    official_ids: { celex: '', federal_register_doc: '', cfr_citation: '', bill_number: '', other: '' }, confidence: 0.9, reviewer_note: '', ...o }) }] } });
function claude(c, scenario) {
  if (c._none) return { json: { type: 'error', error: { type: 'not_found_error', message: 'placeholder' } } };
  // n8n's own failure (no credential chosen on the node), which arrives as a plain string, not an API error body
  if (scenario === 'n8n-error') return { json: { error: 'Credentials not found' } };
  if (scenario === 'quota') return { json: { type: 'error', error: { type: 'rate_limit_error', message: 'Number of request tokens has exceeded your per-minute rate limit' } } };
  if (c.instrument_id === 'us-cms-pfs-2027') return reply({ event_type: 'adopted', event_date: '2026-11-09', status: 'adopted', confidence: 0.9 });
  if (/32026D0179/.test(c.url)) return reply({ event_type: 'guidance_issued', confidence: 0.5 });                 // low confidence
  if (c.instrument_id === 'eu-gdpr-2016-679') return reply({ event_type: 'guidance_issued', status: 'in_force', summary: 'A different summary.', confidence: 0.95 });
  if (c.instrument_id === 'eu-data-act-2023-2854') return reply({ event_type: 'adopted', event_date: '2026-10-29', status: 'adopted', adopted_date: '2023-12-13', confidence: 0.9 });
  if (c.instrument_id === 'us-telecom-cyber-act') return reply({ event_type: 'other', status: 'proposed', confidence: 0.9 });
  if (c.source_kind === 'news') return reply({ event_type: 'other', confidence: 0.9 });
  if (/Spectrum Sharing/.test(c.title)) return reply({ in_scope: false });                   // passing mention: not logged
  return reply({ event_type: 'published', instrument_title: c.title, confidence: 0.85 });
}

// n8n's Code node sandbox has no browser or Node web globals, which plain Node.js does have.
// Hide them while running node code, so a node that relies on one fails here as it would in n8n.
const NOT_IN_N8N = ['URLSearchParams', 'URL', 'fetch', 'DOMParser', 'TextEncoder', 'TextDecoder', 'Buffer',
  'setTimeout', 'setInterval', 'structuredClone', 'AbortController', 'atob', 'btoa', 'require', 'process'];
const nodeFn = (params, body) => new Function(...params, ...NOT_IN_N8N, body);

function simulate(scenario = 'main') {
  const out = {};
  const items = arr => arr.map(j => ({ json: j }));
  const text = s => ({ json: { data: s } });
  const run = (name, input = []) => {
    const $ = k => { if (!(k in out)) throw new Error(`node ${k} not executed`); return { all: () => out[k], first: () => out[k][0] }; };
    out[name] = nodeFn(['$', '$input', '$getWorkflowStaticData'], code(name))($, { all: () => input }, () => ({}));
    return out[name];
  };
  // Config with a catch-up window covering the fixtures; "today" pinned for repeatable deadline checks
  const cfgCode = code('Config').replace("fromDate: '',", "fromDate: '2025-06-01',").replace("toDate: '',", "toDate: '2026-12-11',")
    .replace('cfg.today = ymd(new Date());', `cfg.today = '${TODAY}';`)
    // The fixtures hold more than 60 records; raise the cap so every source reaches Claude, except in the cap test.
    .replace('maxItemsPerRun: 60,', scenario === 'cap' ? 'maxItemsPerRun: 3,' : 'maxItemsPerRun: 500,');
  out['Config'] = nodeFn(['$', '$input'], cfgCode)();
  let sources = SOURCES();
  if (scenario === 'empty') sources = [];
  out['Read Sources'] = items(sources);
  const instruments = INSTRUMENTS();
  out['Read Instruments'] = items(instruments);
  const events = EVENTS();
  out['Read Events'] = items(events);
  run('Build source requests');

  // Recorded responses; one extra title-only record ("API manufacturers") is added to the EUR-Lex title search
  const eurTerms = JSON.parse(fx('eurlex_terms.json'));
  eurTerms.results.bindings.push({ celex: { value: '32026R9999' }, date: { value: '2026-06-01' },
    title: { value: 'Commission Regulation on registration of API manufacturers' } });
  const resp = { federal_register: fx('federal_register.json'), eurlex_terms: JSON.stringify(eurTerms),
    eurlex_related: fx('eurlex_related.json'), legislation_gov_uk: fx('legislation_gov_uk.xml'), news: fx('google_news.xml') };
  out['Fetch sources'] = out['Build source requests'].map(r => r.json._none ? { json: { data: '{"results":[]}' } } : text(resp[r.json.kind]));

  run('GovInfo request');
  out['GovInfo search'] = [text(scenario === 'govinfo-limited' ? fx('govinfo_rate_limited.json') : fx('govinfo_bills.json'))];
  run('Federal bills');
  out['Congress.gov bills'] = out['Federal bills'].map(b => b.json._none ? { json: { data: '{}' } } :
    text(b.json.number === '5508' ? fx('congress_bill.json') : JSON.stringify({ bill: { title: b.json.title, latestAction: { actionDate: b.json.dateIssued, text: 'Introduced' } } })));

  run('Normalise & filter');
  const cands = out['Normalise & filter'].map(i => i.json);
  const answers = cands.map(c => claude(c, scenario));
  if (scenario === 'overloaded') {
    const i = cands.findIndex(c => c.instrument_id === 'us-cms-pfs-2027');
    answers[i] = { json: { type: 'error', error: { type: 'overloaded_error', message: 'Overloaded' } } };
  }
  out['Classify with Claude'] = answers;
  const retries = run('Claude retries');
  out['Classify again'] = retries.map(r => r.json._none ? { json: {} } : claude(cands[r.json.idx], 'main'));
  const decided = run('Decide events');
  const newEvents = run('New events only', decided).map(i => i.json);
  if (newEvents.length) out['Append events'] = items(newEvents);
  // Re-read: existing rows plus the appended ones, numbered after them
  out['Re-read events'] = items([...events, ...newEvents.map((e, k) => ({ ...e, row_number: events.length + 2 + k }))]);
  const applied = run('Apply changes');
  const evUpdates = run('Event updates only', applied).map(i => i.json);
  const instUpdates = run('Instrument updates only', applied).map(i => i.json);
  const srcUpdates = run('Source updates only', applied).map(i => i.json);
  const report = run('Build report', applied)[0].json;
  const meta = decided.map(i => i.json).find(x => x._kind === 'meta');
  return { cands, newEvents, evUpdates, instUpdates, srcUpdates, report, meta, retries, events, appended: out['Re-read events'].map(i => i.json) };
}

const byRow = (list, row) => list.find(u => u.row_number === row);
const eventFor = (r, id, url = '') => r.appended.find(e => e.instrument_id === id && e.row_number > 6 && e.source_url.includes(url));
const updateFor = (r, id, url) => byRow(r.evUpdates, eventFor(r, id, url).row_number);

const tests = {
  // ---- 3.3 sources ----
  'every active source is searched; switched-off sources are not'() {
    const r = simulate();
    const ids = Object.keys(r.meta.stats).sort();
    assert.deepStrictEqual(ids, ['eurlex-related', 'eurlex-terms', 'federal-register', 'govinfo-bills', 'legislation-gov-uk', 'news-global']);
  },
  'records from each source are normalised with source kind, date, URL and official ids'() {
    const { cands } = simulate();
    const fr = cands.find(c => c.source_id === 'federal-register');
    assert.strictEqual(fr.source_kind, 'official_api'); assert.match(fr.date, /^\d{4}-\d{2}-\d{2}$/); assert.ok(fr.ids.federal_register_doc);
    const eu = cands.find(c => c.source_id === 'eurlex-terms');
    assert.match(eu.url, /^https:\/\/eur-lex\.europa\.eu\/legal-content\/EN\/TXT\/\?uri=CELEX:3/); assert.ok(eu.ids.celex);
    const uk = cands.find(c => c.source_id === 'legislation-gov-uk');
    assert.match(uk.url, /^https:\/\/www\.legislation\.gov\.uk\//); assert.strictEqual(uk.source_kind, 'official_site');
    const news = cands.find(c => c.source_id === 'news-global');
    assert.strictEqual(news.source_kind, 'news');
    const bill = cands.find(c => c.source_id === 'govinfo-bills');
    assert.match(bill.ids.bill_number, /^(H\.R\.|S\.) \d+ \(119th\)$/);
  },
  'a source that fails is reported and the run continues'() {
    const r = simulate('govinfo-limited');
    assert.match(r.meta.stats['govinfo-bills'].error, /OVER_RATE_LIMIT/);
    assert.ok(r.cands.some(c => c.source_id === 'federal-register'), 'other sources still searched');
    assert.match(byRow(r.srcUpdates, 7).last_error, /OVER_RATE_LIMIT/);
    assert.strictEqual(byRow(r.srcUpdates, 2).last_error, '');
    assert.match(r.report.html, /OVER_RATE_LIMIT/);
  },
  // ---- 3.4 keyword filter ----
  'full-text matches pass even without the terms in title or abstract'() {
    const { meta } = simulate();
    const fr = meta.stats['federal-register'];
    assert.strictEqual(fr.passed, fr.found, 'every Federal Register full-text match passes the filter');
  },
  'a title-only record about "API manufacturers" is filtered out'() {
    const { cands } = simulate();
    assert.ok(!cands.some(c => /API manufacturers/.test(c.title)));
    assert.ok(cands.some(c => c.source_id === 'eurlex-terms' && /interoperab/i.test(c.title)));
  },
  // ---- 3.5 classification and matching ----
  'records are matched to instruments by official ids (Federal Register doc, CELEX via EUR-Lex relation, bill number)'() {
    const { cands } = simulate();
    assert.ok(cands.some(c => c.ids.federal_register_doc === '2026-22743' && c.instrument_id === 'us-cms-pfs-2027'));
    assert.ok(cands.some(c => c.related_celex === '32023R2854' && c.instrument_id === 'eu-data-act-2023-2854'));
    assert.ok(cands.some(c => c.ids.bill_number === 'H.R. 10915 (119th)' && c.instrument_id === 'us-telecom-cyber-act'));
  },
  'an act based on the Data Act becomes an event for the Data Act'() {
    const r = simulate();
    assert.ok(eventFor(r, 'eu-data-act-2023-2854', 'CELEX:32026H2394'), 'recommendation based on the Data Act logged');
    assert.ok(eventFor(r, 'eu-data-act-2023-2854', 'CELEX:52025XC05026'), 'Commission guidance on the Data Act logged');
  },
  'European Parliament resolutions citing a tracked act are left out'() {
    const { cands } = simulate();
    assert.ok(!cands.some(c => /CELEX:52\d{3}IP/.test(c.url)));
  },
  'already-logged URLs are skipped'() {
    const { cands, meta } = simulate();
    assert.ok(!cands.some(c => /2026-22306/.test(c.url)));
    assert.ok(meta.stats['federal-register'].already_logged >= 1);
  },
  'unmatched in-scope records become candidates with a proposed classification'() {
    const { newEvents } = simulate();
    const cand = newEvents.find(e => !e.instrument_id && e.source_id === 'eurlex-terms');
    assert.ok(cand.candidate_title); assert.match(cand.review_note, /Proposed new instrument: rule; mandate; api; ISIC 86/);
  },
  'records Claude judges out of scope are not logged'() {
    const { newEvents, meta } = simulate();
    assert.ok(!newEvents.some(e => /Spectrum Sharing/.test(e.description + e.candidate_title)));
    assert.ok(meta.notInScope >= 1);
  },
  'requests use Claude Haiku 5.5 with structured output, effort low and the shared prompt'() {
    const { cands } = simulate();
    const body = JSON.parse(cands[0].requestBody);
    assert.strictEqual(body.model, 'claude-haiku-5-5');
    assert.strictEqual(body.output_config.effort, 'low');
    assert.strictEqual(body.output_config.format.type, 'json_schema');
    assert.match(body.system, /ISIC Rev\. 5 Divisions/);
    assert.ok(!('temperature' in body));
  },
  // ---- 3.6 append and report ----
  'new events are appended as pending, with every required field'() {
    const { newEvents } = simulate();
    assert.ok(newEvents.length > 0);
    for (const e of newEvents) {
      assert.strictEqual(e.review_status, 'pending');
      for (const k of ['event_id', 'event_type', 'event_date', 'description', 'source_url', 'source_kind', 'found_via', 'detected_date']) assert.ok(e[k], `${k} set`);
      assert.match(e.event_id, /^ev-\d{8}-[a-z0-9]{6}$/);
    }
  },
  'the report is sent even when nothing is found'() {
    const r = simulate('empty');
    assert.strictEqual(r.newEvents.length, 0);
    assert.match(r.report.subject, /^API legislation tracker: 0 new/);
    assert.match(r.report.html, /0 new event\(s\) logged/);
  },
  'Claude errors are counted and the first one reported; a 529 is retried once'() {
    const q = simulate('quota');
    assert.ok(q.meta.claudeErrors > 0); assert.match(q.report.html, /rate_limit_error/);
    assert.ok(q.retries.every(r => r.json._none), 'rate limits are not retried');
    const o = simulate('overloaded');
    assert.strictEqual(o.retries.filter(r => !r.json._none).length, 1);
    assert.ok(eventFor(o, 'us-cms-pfs-2027'), 'retried answer used');
  },
  'an error raised by n8n itself (no Claude credential) is named in the report'() {
    const r = simulate('n8n-error');
    assert.strictEqual(r.meta.claudeErrors, r.cands.filter(c => !c._none).length);
    assert.strictEqual(r.meta.firstClaudeError, 'Credentials not found');
    assert.match(r.report.html, /first: Credentials not found/);
  },
  'when the per-run cap is reached, official sources go to Claude before news'() {
    const all = simulate().cands.filter(c => !c._none);
    assert.ok(all.filter(c => c.source_kind !== 'news').length >= 3 && all.some(c => c.source_kind === 'news'), 'fixture has both');
    const r = simulate('cap');
    const sent = r.cands.filter(c => !c._none);
    assert.strictEqual(sent.length, 3);
    assert.ok(sent.every(c => c.source_kind !== 'news'), sent.map(c => c.source_id).join(', '));
    assert.ok(r.meta.notChecked > 0);
  },
  // ---- 4.1 apply ----
  'an official, matched, confident event updates its instrument and credits its source'() {
    const r = simulate();
    const ev = eventFor(r, 'us-cms-pfs-2027');
    const u = byRow(r.instUpdates, 5);
    assert.strictEqual(u.status, 'adopted'); assert.strictEqual(u.adopted_date, '2026-11-09');
    assert.strictEqual(u.last_change_source_url, ev.source_url); assert.strictEqual(u.last_change_event_id, ev.event_id);
    assert.strictEqual(u.verified, 'yes'); assert.strictEqual(u.verified_by, 'official');
    assert.deepStrictEqual(updateFor(r, 'us-cms-pfs-2027'), { row_number: ev.row_number, review_status: 'applied', applied_date: TODAY });
  },
  'automatic updates never change classification fields'() {
    const { instUpdates } = simulate();
    for (const u of instUpdates) for (const k of ['obligation_types', 'obligation_strength', 'isic_divisions', 'cross_sector', 'in_scope', 'summary', 'title']) {
      assert.ok(!(k in u), `${k} must not be written automatically`);
    }
  },
  'news, low-confidence and unmatched events wait for review with a note'() {
    const r = simulate();
    assert.match(byRow(r.evUpdates, 6).review_note, /not an official source/);
    const news = r.appended.find(e => e.source_kind === 'news' && e.row_number > 6);
    assert.match(byRow(r.evUpdates, news.row_number).review_note, /no matching instrument/);
    assert.match(updateFor(r, 'eu-gdpr-2016-679', '32026D0179').review_note, /confidence 0.5 is below 0.8/);
    const cand = r.appended.find(e => !e.instrument_id && e.row_number > 6);
    assert.match(byRow(r.evUpdates, cand.row_number).review_note, /no matching instrument/);
  },
  // ---- 4.2 forward-only status and person-checked rows ----
  'late news of an earlier stage keeps the later status but fills a missing date'() {
    const r = simulate();
    const u = byRow(r.instUpdates, 2);
    assert.ok(!('status' in u), 'in_force is not moved back to adopted');
    assert.strictEqual(u.adopted_date, '2023-12-13');
    assert.strictEqual(updateFor(r, 'eu-data-act-2023-2854', '32026H2394').review_status, 'applied');
  },
  'a person-checked row keeps its summary and verified_by; the event goes to review with a note'() {
    const r = simulate();
    const u = byRow(r.instUpdates, 4);
    assert.ok(!('summary' in u) && !('verified_by' in u) && !('verified' in u));
    assert.ok(u.last_change_source_url, 'the change is still credited to its source');
    const ev = updateFor(r, 'eu-gdpr-2016-679', '32025D1226');
    assert.strictEqual(ev.review_status, 'needs_review'); assert.match(ev.review_note, /person-checked/);
  },
  // ---- 4.3 next deadline ----
  'next deadline is the earliest future applied deadline event'() {
    const r = simulate();
    const u = byRow(r.instUpdates, 2);
    assert.strictEqual(u.next_deadline_date, '2027-09-12'); assert.strictEqual(u.next_deadline_label, 'Contract terms rules apply');
  },
  'a deadline that has passed is cleared'() {
    const r = simulate();
    const u = byRow(r.instUpdates, 7);
    assert.strictEqual(u.next_deadline_date, ''); assert.strictEqual(u.next_deadline_label, '');
  },
};

let failed = 0;
for (const [name, fn] of Object.entries(tests)) {
  try { fn(); console.log('ok   -', name); } catch (e) { failed++; console.log('FAIL -', name, '\n      ', e.message.split('\n')[0]); }
}
console.log(failed ? `${failed} failed` : `all ${Object.keys(tests).length} passed`);
process.exit(failed ? 1 : 0);
