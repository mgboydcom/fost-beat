"""Builds the "API legislation tracker" n8n workflow: discovery, classification with Claude, and the apply step.

Usage:
  python3 build_discovery.py api-legislation-discovery.n8n.json [--sheet-url https://docs.google.com/spreadsheets/d/<id>/edit]
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import lib  # noqa: E402
from classification import EVENT_CLASSIFICATION, EVENT_INSTRUCTIONS, MODEL, SYSTEM_PROMPT  # noqa: E402

DEFAULT_SHEET_URL = "https://docs.google.com/spreadsheets/d/1gV8XLkrY3GeOb_rX2qpseKFx6PK-uXYDRkZpWE45-s0/edit"
INSTRUMENT_UPDATE_COLUMNS = ["status", "proposed_date", "adopted_date", "in_force_date", "applies_from_date",
                             "official_url", "source_urls", "last_changed_date", "last_change_event_id",
                             "last_change_source_url", "verified", "verified_by", "next_deadline_date",
                             "next_deadline_label"]

SETUP_NOTE = """## API legislation tracker - setup

1. **Config**: replace `CHANGE-ME@example.com` with the report address.
2. **Classify with Claude** and **Classify again**: create a *Header Auth* credential. Name: `x-api-key`, Value: your Claude API key (Claude Console).
3. **GovInfo search** and **Congress.gov bills**: the *Query Auth* credential from the moratorium tracker (Name `api_key`, value: api.data.gov key).
4. The seven Google Sheets nodes: your Google account. In the three *Update* nodes, check *Column to match on* is `row_number`. **Email report**: Gmail.
5. Test with **Execute workflow** (set `fromDate`/`toDate` in Config for a catch-up), then switch it to **Active**.

Runs every 2 days at 08:00 Madrid time. Sources are rows on the Sources tab: switch one off with `active` = no."""

CONFIG_JS = """const cfg = {
  // ---- EDIT THESE ----
  reportEmail: 'CHANGE-ME@example.com', // address that gets the run report
  lookbackHours: 72,          // normal runs: how far back to search (runs are 48h apart)
  fromDate: '',               // catch-up only: first day, 'YYYY-MM-DD'. Leave '' for normal runs
  toDate: '',                 // catch-up only: last day, 'YYYY-MM-DD'. Leave '' for normal runs
  maxItemsPerRun: 60,         // cap on records sent to Claude per run
  applyThreshold: 0.8,        // official events at or above this confidence update instruments automatically
  newsLanguage: 'hl=en-US&gl=US&ceid=US:en',
  // --------------------
  model: __MODEL__,
  // Terms a record must contain when its source cannot search full text. Never a bare "API":
  // in regulations it often means active pharmaceutical ingredient or the American Petroleum Institute.
  termsPattern: String.raw`\\b(application programming interfaces?|machine[- ]readable|interoperab\\w*|structured formats?)`,
  defaultQuery: '"application programming interface" OR "machine-readable" OR interoperability',
  systemPrompt: __SYSTEM__,
  eventInstructions: __INSTRUCTIONS__,
  outputSchema: __SCHEMA__,
  // List prices per million tokens for claude-haiku-5-5 (prompts up to 100K tokens), for the cost estimate
  prices: { input: 0.10, output: 0.50, cacheRead: 0.01, cacheWrite: 0.125 },
};
const DAY = 24 * 3600 * 1000;
const ymd = d => d.toISOString().slice(0, 10);
let start, end;
if (cfg.fromDate) {
  start = new Date(cfg.fromDate + 'T00:00:00Z');
  end = cfg.toDate ? new Date(new Date(cfg.toDate + 'T00:00:00Z').getTime() + DAY) : new Date();
  if (isNaN(start) || isNaN(end) || start >= end) throw new Error('fromDate/toDate must be YYYY-MM-DD, with fromDate on or before toDate');
} else {
  end = new Date();
  start = new Date(end.getTime() - cfg.lookbackHours * 3600 * 1000);
}
cfg.today = ymd(new Date());
cfg.windowStart = start.toISOString();
cfg.windowEnd = end.toISOString();
cfg.dayFrom = ymd(start);
cfg.dayTo = ymd(new Date(end.getTime() - 1));
cfg.windowLabel = cfg.fromDate ? `${cfg.dayFrom} to ${cfg.dayTo}` : `the last ${cfg.lookbackHours} hours`;
return [{ json: cfg }];"""

SOURCES_JS = r"""// One request per active source row (GovInfo has its own node because it needs a credential).
const cfg = $('Config').first().json;
const yes = v => ['yes', 'true', '1'].includes(String(v || '').trim().toLowerCase());
const sources = $('Read Sources').all().map(i => i.json).filter(s => s.source_id && yes(s.active));
const instruments = $('Read Instruments').all().map(i => i.json);
const ids = r => { try { return JSON.parse(r.official_ids || '{}'); } catch (e) { return {}; } };
const celexes = [...new Set(instruments.map(r => ids(r).celex).filter(Boolean))];
const enc = encodeURIComponent;
const days = Math.max(1, Math.ceil((new Date(cfg.windowEnd) - new Date(cfg.windowStart)) / 86400000));
const SPARQL = 'https://publications.europa.eu/webapi/rdf/sparql?query=';
const D = d => `"${d}"^^<http://www.w3.org/2001/XMLSchema#date>`;
const PFX = 'PREFIX cdm: <http://publications.europa.eu/ontology/cdm#> ';
const ENG = '<http://publications.europa.eu/resource/authority/language/ENG>';
// Legislation (sector 3) plus Commission guidance, communications and proposals (52…XC/DC/PC);
// European Parliament resolutions (52…IP) and other preparatory papers are left out.
const WINDOW = `REGEX(STR(?celex), "^(3|5[0-9]{4}(XC|DC|PC))") && ?date >= ${D(cfg.dayFrom)} && ?date <= ${D(cfg.dayTo)}`;
const out = [];
for (const s of sources) {
  const id = s.source_id;
  let url = '', accept = 'application/json', kind = id;
  if (id === 'federal-register') {
    kind = 'federal_register';
    // Built by hand: n8n's Code node has no URLSearchParams.
    const p = [];
    const add = (k, v) => p.push(enc(k) + '=' + enc(v));
    add('conditions[term]', (s.query || cfg.defaultQuery).replace(/ OR /g, ' | '));
    add('conditions[publication_date][gte]', cfg.dayFrom);
    add('conditions[publication_date][lte]', cfg.dayTo);
    for (const t of ['RULE', 'PRORULE']) add('conditions[type][]', t);
    add('per_page', '100');
    add('order', 'oldest');
    for (const f of ['document_number', 'title', 'abstract', 'publication_date', 'type', 'html_url', 'cfr_references']) add('fields[]', f);
    url = 'https://www.federalregister.gov/api/v1/documents.json?' + p.join('&');
  } else if (id === 'eurlex-terms') {
    kind = 'eurlex_terms';
    url = SPARQL + enc(PFX + `SELECT DISTINCT ?celex ?date ?title WHERE { ?w cdm:resource_legal_id_celex ?celex ; cdm:work_date_document ?date . ?e cdm:expression_belongs_to_work ?w ; cdm:expression_uses_language ${ENG} ; cdm:expression_title ?title . FILTER(${WINDOW}) FILTER(REGEX(STR(?title), "application programming interface|machine-readable|interoperab|structured format", "i")) } ORDER BY ?date LIMIT 200`);
    accept = 'application/sparql-results+json';
  } else if (id === 'eurlex-related') {
    kind = 'eurlex_related';
    if (!celexes.length) continue;     // nothing tracked with a CELEX number yet
    url = SPARQL + enc(PFX + `SELECT DISTINCT ?celex ?date ?title ?base ?rel WHERE { VALUES ?base { ${celexes.map(c => `"${c}"`).join(' ')} } ?b cdm:resource_legal_id_celex ?bc . FILTER(STR(?bc) = ?base) { ?w cdm:resource_legal_based_on_resource_legal ?b . BIND("based_on" AS ?rel) } UNION { ?w cdm:resource_legal_amends_resource_legal ?b . BIND("amends" AS ?rel) } ?w cdm:resource_legal_id_celex ?celex ; cdm:work_date_document ?date . FILTER(${WINDOW}) OPTIONAL { ?e cdm:expression_belongs_to_work ?w ; cdm:expression_uses_language ${ENG} ; cdm:expression_title ?title . } } ORDER BY ?date LIMIT 200`);
    accept = 'application/sparql-results+json';
  } else if (id.startsWith('legislation-gov-uk')) {
    kind = 'legislation_gov_uk';
    url = 'https://www.legislation.gov.uk/all/data.feed?text=' + enc(s.query || '"application programming interface"');
    accept = 'application/atom+xml';
  } else if (s.method === 'news_query') {
    kind = 'news';
    url = `https://news.google.com/rss/search?q=${enc((s.query || cfg.defaultQuery) + ' when:' + days + 'd')}&${cfg.newsLanguage}`;
    accept = 'application/rss+xml';
  } else {
    continue;                          // govinfo-bills has its own node; unknown ids are ignored
  }
  out.push({ json: { source_id: id, kind, url, accept, row_number: s.row_number } });
}
return out.length ? out : [{ json: { _none: true, url: 'https://www.federalregister.gov/api/v1/agencies.json', accept: 'application/json' } }];"""

GOVINFO_REQUEST_JS = r"""// GovInfo bills search (full text), only when its source row is active.
const cfg = $('Config').first().json;
const yes = v => ['yes', 'true', '1'].includes(String(v || '').trim().toLowerCase());
const s = $('Read Sources').all().map(i => i.json).find(r => r.source_id === 'govinfo-bills');
const active = !!(s && yes(s.active));
const terms = (s && s.query) || '"application programming interface" OR "machine-readable" OR interoperability';
const body = JSON.stringify({ query: `collection:BILLS AND (${terms}) AND publishdate:range(${cfg.dayFrom},${cfg.dayTo})`,
  pageSize: 100, offsetMark: '*', sorts: [{ field: 'publishdate', sortOrder: 'ASC' }] });
return [{ json: { active, body, row_number: s ? s.row_number : null } }];"""

FEDERAL_BILLS_JS = r"""// One Congress.gov lookup per bill found by GovInfo (several text versions of a bill become one).
const req = $('GovInfo request').first().json;
let results = [];
try {
  const j = $('GovInfo search').first().json;
  const body = typeof j.data === 'string' ? JSON.parse(j.data) : j;
  results = req.active ? (body.results || []) : [];
} catch (e) { results = []; }
const seen = new Set();
const out = [];
for (const r of results) {
  const m = /^BILLS-(\d+)([a-z]+?)(\d+)[a-z]+$/.exec(r.packageId || '');
  if (!m || seen.has(m[1] + m[2] + m[3])) continue;
  seen.add(m[1] + m[2] + m[3]);
  out.push({ json: { congress: m[1], type: m[2], number: m[3], title: r.title || '', dateIssued: r.dateIssued || '',
    url: `https://api.congress.gov/v3/bill/${m[1]}/${m[2]}/${m[3]}?format=json` } });
}
return out.length ? out : [{ json: { _none: true, url: 'https://api.congress.gov/v3/bill?limit=1&format=json' } }];"""

NORMALISE_JS = r"""// Reads every source's response, keeps records in the window that match the terms (a source's own
// full-text search counts), skips URLs already logged, matches official ids to instruments and builds
// one Claude request per record. Every item carries the run's per-source statistics.
const cfg = $('Config').first().json;
const lc = s => String(s || '').trim().toLowerCase();
const termsRe = new RegExp(cfg.termsPattern, 'i');
const inWindow = d => !!d && d >= cfg.dayFrom && d <= cfg.dayTo;
const stats = {};
const st = (id, row) => (stats[id] = stats[id] || { found: 0, passed: 0, already_logged: 0, sent: 0, events: 0, not_in_scope: 0, error: '', row_number: row || null });
const fail = (id, msg) => { if (!stats[id].error) stats[id].error = String(msg).slice(0, 300); };
const asText = item => {
  const j = (item && item.json) || {};
  if (j.error && typeof j.data !== 'string') return { error: j.error.message || j.error.description || JSON.stringify(j.error) };
  return { body: typeof j.data === 'string' ? j.data : JSON.stringify(j) };
};
const asJson = s => { try { return { v: JSON.parse(s) }; } catch (e) { return { error: 'unreadable response: ' + String(s).slice(0, 120) }; } };
const decode = s => String(s || '').replace(/<!\[CDATA\[([\s\S]*?)\]\]>/g, '$1').replace(/<[^>]+>/g, ' ')
  .replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"').replace(/&#39;|&apos;/g, "'").replace(/&nbsp;/g, ' ')
  .replace(/&amp;/g, '&').replace(/\s+/g, ' ').trim();
const tag = (x, t) => { const m = x.match(new RegExp(`<${t}(?:\\s[^>]*)?>([\\s\\S]*?)</${t}>`)); return m ? decode(m[1]) : ''; };
const ymd = s => { const d = new Date(s); return isNaN(d) ? '' : d.toISOString().slice(0, 10); };
const eurlexUrl = c => `https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:${c}`;
const records = [];
const add = (r) => { stats[r.source_id].found++; if (inWindow(r.date)) records.push(r); };

const reqs = $('Build source requests').all().map(i => i.json);
const resps = $('Fetch sources').all();
reqs.forEach((q, i) => {
  if (q._none) return;
  st(q.source_id, q.row_number);
  const t = asText(resps[i]);
  if (t.error) { fail(q.source_id, t.error); return; }
  const base = { source_id: q.source_id, kind: q.kind };
  if (q.kind === 'federal_register') {
    const p = asJson(t.body);
    if (p.error || !Array.isArray(p.v.results)) { fail(q.source_id, p.error || JSON.stringify(p.v.errors || p.v).slice(0, 200)); return; }
    for (const d of p.v.results) {
      const cfr = (d.cfr_references || [])[0];
      add({ ...base, source_kind: 'official_api', found_via: 'federal_register', title: d.title || '', summary: d.abstract || '',
        url: d.html_url, official_url: d.html_url, date: d.publication_date, matched_by: 'source_search',
        ids: { federal_register_doc: d.document_number || '', cfr_citation: cfr ? `${cfr.title} CFR ${cfr.part}` : '' } });
    }
  } else if (q.kind === 'eurlex_terms' || q.kind === 'eurlex_related') {
    const p = asJson(t.body);
    if (p.error || !p.v.results) { fail(q.source_id, p.error || 'no results in SPARQL response'); return; }
    for (const b of p.v.results.bindings || []) {
      const celex = b.celex.value, rel = b.rel && b.rel.value, related = b.base && b.base.value;
      if (!/^(3|5\d{4}(XC|DC|PC))/.test(celex)) continue;   // same rule as the query: no Parliament resolutions
      add({ ...base, source_kind: 'official_api', found_via: 'eurlex',
        title: (b.title && b.title.value) || `CELEX ${celex} (${rel === 'amends' ? 'amends' : 'based on'} ${related})`,
        summary: '', url: eurlexUrl(celex), official_url: eurlexUrl(celex), date: String(b.date.value).slice(0, 10),
        matched_by: q.kind === 'eurlex_related' ? 'tracked_change' : 'title', ids: { celex }, related_celex: related || '', relation: rel || '' });
    }
  } else if (q.kind === 'legislation_gov_uk') {
    if (!/<feed[\s>]/.test(t.body)) { fail(q.source_id, 'not an Atom feed: ' + t.body.slice(0, 120)); return; }
    for (const e of t.body.match(/<entry>[\s\S]*?<\/entry>/g) || []) {
      const id = tag(e, 'id').replace(/^http:/, 'https:');
      add({ ...base, source_kind: 'official_site', found_via: 'legislation_gov_uk', title: tag(e, 'title'), summary: tag(e, 'summary'),
        url: id, official_url: id, date: ymd(tag(e, 'updated') || tag(e, 'published')), matched_by: 'source_search', ids: {} });
    }
  } else if (q.kind === 'news') {
    if (!/<rss[\s>]/.test(t.body)) { fail(q.source_id, 'not an RSS feed: ' + t.body.slice(0, 120)); return; }
    for (const it of t.body.match(/<item>[\s\S]*?<\/item>/g) || []) {
      add({ ...base, source_kind: 'news', found_via: 'news', title: tag(it, 'title'), summary: tag(it, 'description'),
        url: tag(it, 'link'), official_url: '', date: ymd(tag(it, 'pubDate')), matched_by: 'source_search', ids: {} });
    }
  }
});

// GovInfo bills, with Congress.gov's latest action
const gq = $('GovInfo request').first().json;
if (gq.active) {
  st('govinfo-bills', gq.row_number);
  const g = asText($('GovInfo search').first());
  const gp = g.error ? { error: g.error } : asJson(g.body);
  if (gp.error) fail('govinfo-bills', gp.error);
  else if (gp.v.error) fail('govinfo-bills', `${gp.v.error.code || ''} ${gp.v.error.message || ''}`.trim());
  const bills = $('Federal bills').all().map(i => i.json);
  const answers = $('Congress.gov bills').all();
  const TYPE = { hr: 'H.R.', s: 'S.', hjres: 'H.J.Res.', sjres: 'S.J.Res.', hconres: 'H.Con.Res.', sconres: 'S.Con.Res.', hres: 'H.Res.', sres: 'S.Res.' };
  bills.forEach((b, i) => {
    if (b._none) return;
    const c = asText(answers[i]);
    const bill = (!c.error && (asJson(c.body).v || {}).bill) || {};
    if (c.error) fail('govinfo-bills', 'Congress.gov: ' + c.error);
    const la = bill.latestAction || {};
    const url = bill.legislationUrl || `https://www.congress.gov/bill/${b.congress}th-congress/${b.type === 's' ? 'senate' : 'house'}-bill/${b.number}`;
    add({ source_id: 'govinfo-bills', kind: 'govinfo_bills', source_kind: 'official_api', found_via: 'govinfo',
      title: bill.title || b.title, summary: la.text ? `Latest action (${la.actionDate}): ${la.text}` : '', url, official_url: url,
      date: la.actionDate || b.dateIssued, matched_by: 'source_search',
      ids: { bill_number: `${TYPE[b.type] || b.type.toUpperCase()} ${b.number} (${b.congress}th)` } });
  });
}

// Instruments by official identifier
const norm = s => lc(s).replace(/[^a-z0-9]/g, '');
const index = new Map();
for (const r of $('Read Instruments').all().map(i => i.json)) {
  let o = {};
  try { o = JSON.parse(r.official_ids || '{}'); } catch (e) {}
  for (const [k, v] of Object.entries(o)) if (v) index.set(k + ':' + norm(v), r);
  if (r.official_url) index.set('url:' + lc(r.official_url), r);
}
const findInstrument = rec => {
  if (rec.related_celex) return index.get('celex:' + norm(rec.related_celex)) || null;
  for (const k of ['celex', 'federal_register_doc', 'cfr_citation', 'bill_number']) {
    if (rec.ids[k] && index.get(k + ':' + norm(rec.ids[k]))) return index.get(k + ':' + norm(rec.ids[k]));
  }
  return (rec.official_url && index.get('url:' + lc(rec.official_url))) || null;
};

const logged = new Set($('Read Events').all().map(i => lc(i.json.source_url)).filter(Boolean));
const seen = new Set();
const gated = [];
for (const r of records) {
  const passes = r.matched_by === 'source_search' || r.matched_by === 'tracked_change' || termsRe.test(r.title + ' ' + r.summary);
  if (!passes) continue;
  stats[r.source_id].passed++;
  if (logged.has(lc(r.url)) || seen.has(lc(r.url))) { stats[r.source_id].already_logged++; continue; }
  seen.add(lc(r.url));
  gated.push(r);
}
// Official sources first, then news; oldest first within each, so a capped catch-up continues where it stopped.
const rank = c => (c.source_kind === 'news' ? 1 : 0);
gated.sort((a, b) => rank(a) - rank(b) || String(a.date).localeCompare(String(b.date)));
const limited = gated.slice(0, cfg.maxItemsPerRun);
const meta = { _stats: stats, _notChecked: gated.length - limited.length };
const out = limited.map(r => {
  stats[r.source_id].sent++;
  const inst = findInstrument(r);
  const prompt = [
    `Record found by: ${r.found_via} (${r.source_kind === 'news' ? 'news' : 'official source'})`,
    `Title: ${r.title}`, `Date: ${r.date}`, `URL: ${r.url}`,
    `Details: ${String(r.summary || '').slice(0, 1500)}`,
    `Official identifiers: ${JSON.stringify(r.ids)}`,
    inst ? `\nMatched instrument: ${inst.title} (${inst.instrument_id}); status ${inst.status}; obligation types ${inst.obligation_types}` : '',
    r.related_celex ? `This act ${r.relation === 'amends' ? 'amends' : 'is based on'} the matched instrument (CELEX ${r.related_celex}).` : '',
    '', cfg.eventInstructions,
  ].filter(x => x !== null).join('\n');
  const requestBody = JSON.stringify({ model: cfg.model, max_tokens: 4096, cache_control: { type: 'ephemeral' },
    system: cfg.systemPrompt, messages: [{ role: 'user', content: prompt }],
    output_config: { effort: 'low', format: { type: 'json_schema', schema: cfg.outputSchema } } });
  return { json: { ...r, instrument_id: inst ? inst.instrument_id : '', requestBody, ...meta } };
});
return out.length ? out : [{ json: { _none: true, ...meta } }];"""

DECIDE_JS = r"""// Turns Claude's answers into pending events (out-of-scope records are counted, not logged).
const cfg = $('Config').first().json;
const cands = $('Normalise & filter').all().map(i => i.json);
const answers = $('Classify with Claude').all().map(i => i.json || {});
const retried = $('Claude retries').all();
$('Classify again').all().forEach((a, k) => { const r = retried[k] && retried[k].json; if (r && !r._none) answers[r.idx] = a.json || {}; });
const meta = cands[0] || {};
const stats = JSON.parse(JSON.stringify(meta._stats || {}));
const DATE = /^\d{4}-\d{2}-\d{2}$/;
const usage = { input_tokens: 0, output_tokens: 0, cache_read_input_tokens: 0, cache_creation_input_tokens: 0 };
let claudeErrors = 0, firstClaudeError = '', unreadable = 0, notInScope = 0;
const out = [];
const rand = () => Math.random().toString(36).slice(2, 8).padEnd(6, '0');
cands.forEach((c, idx) => {
  if (c._none) return;
  const a = answers[idx] || {};
  if (a.type === 'error' || a.error) {
    claudeErrors++;
    if (!firstClaudeError) {
      // Claude API errors are { type: 'error', error: { type, message } }; errors raised by n8n itself (no
      // credential chosen, a network failure) can be a plain string or carry message/description/cause.
      const e = a.error, msg = typeof e === 'string' ? e
        : [e && e.type, e && (e.message || e.description), e && e.cause && (e.cause.message || e.cause.code), a.message]
            .filter(Boolean).join(': ');
      firstClaudeError = (msg || JSON.stringify(a).slice(0, 300)).slice(0, 400);
    }
    return;
  }
  for (const k of Object.keys(usage)) usage[k] += Number((a.usage || {})[k] || 0);
  if (a.stop_reason !== 'end_turn') { unreadable++; return; }
  let g;
  try { g = JSON.parse((a.content || []).filter(b => b.type === 'text').map(b => b.text).join('')); } catch (e) { unreadable++; return; }
  if (!g.in_scope) { notInScope++; stats[c.source_id].not_in_scope++; return; }
  const changes = {};
  for (const k of ['status', 'adopted_date', 'in_force_date', 'applies_from_date']) if (g[k] && (k === 'status' || DATE.test(g[k]))) changes[k] = g[k];
  if (g.summary) changes.summary = g.summary;
  if (c.official_url) changes.official_url = c.official_url;
  const proposal = c.instrument_id ? '' :
    `Proposed new instrument: ${g.instrument_type}; ${g.obligation_strength}; ${(g.obligation_types || []).join(', ')}; ` +
    `ISIC ${g.cross_sector ? 'cross-sector' : (g.isic_divisions || []).join(', ')}; countries ${(g.country_codes || []).join(', ')}`;
  stats[c.source_id].events++;
  out.push({ json: { _kind: 'event',
    event_id: `ev-${cfg.today.replace(/-/g, '')}-${rand()}`,
    instrument_id: c.instrument_id || '',
    candidate_title: c.instrument_id ? '' : (g.instrument_title || c.title),
    event_type: g.event_type,
    event_date: DATE.test(g.event_date) ? g.event_date : c.date,
    description: (g.summary || c.title).slice(0, 500),
    source_url: c.url, source_kind: c.source_kind, source_id: c.source_id, found_via: c.found_via,
    detected_date: cfg.today, confidence: Number(g.confidence) || 0,
    proposed_changes: JSON.stringify(changes),
    review_status: 'pending',
    review_note: [g.reviewer_note, proposal].filter(Boolean).join(' | ').slice(0, 500),
    applied_date: '' } });
});
const p = cfg.prices;
const costUsd = (usage.input_tokens * p.input + usage.output_tokens * p.output + usage.cache_read_input_tokens * p.cacheRead + usage.cache_creation_input_tokens * p.cacheWrite) / 1e6;
out.push({ json: { _kind: 'meta', stats, claudeErrors, firstClaudeError, unreadable, notInScope, usage, costUsd,
  notChecked: meta._notChecked || 0, windowLabel: cfg.windowLabel } });
return out;"""

NEW_EVENTS_JS = r"""return $input.all().filter(i => i.json._kind === 'event').map(i => { const { _kind, ...row } = i.json; return { json: row }; });"""

APPLY_JS = r"""// Applies pending events: official, matched, confident events update their instrument (status only
// moves forward; person-checked classification and summaries are never overwritten); everything else
// goes to review. Then next deadlines are recalculated.
const cfg = $('Config').first().json;
const today = cfg.today;
const lc = s => String(s || '').trim().toLowerCase();
const DATE = /^\d{4}-\d{2}-\d{2}$/;
const ORDER = ['proposed', 'adopted', 'in_force', 'partly_applicable', 'fully_applicable'];
const ANYTIME = ['amended', 'repealed', 'withdrawn', 'lapsed'];
const instRows = $('Read Instruments').all().map(i => i.json).filter(r => r.row_number);
const evRows = $('Re-read events').all().map(i => i.json).filter(r => r.row_number);
const meta = $('Decide events').all().map(i => i.json).find(x => x._kind === 'meta') || {};
const byId = new Map(instRows.map(r => [r.instrument_id, r]));
const changes = new Map();          // instrument row_number -> changed fields
const change = inst => { if (!changes.has(inst.row_number)) changes.set(inst.row_number, {}); return changes.get(inst.row_number); };
const cur = (inst, k) => { const c = changes.get(inst.row_number); return c && k in c ? c[k] : inst[k]; };
const eventStatus = new Map(evRows.map(r => [r.row_number, lc(r.review_status)]));
const eventUpdates = [], applied = [], review = [];

for (const ev of evRows.filter(r => lc(r.review_status) === 'pending')) {
  const inst = byId.get(ev.instrument_id);
  const toReview = why => {
    eventUpdates.push({ row_number: ev.row_number, review_status: 'needs_review',
      review_note: [ev.review_note, why].filter(Boolean).join(' | ').slice(0, 500) });
    eventStatus.set(ev.row_number, 'needs_review');
    review.push({ event_id: ev.event_id, title: ev.candidate_title || (inst && inst.title) || ev.description, url: ev.source_url, why });
  };
  if (!ev.instrument_id || !inst) { toReview('no matching instrument'); continue; }
  if (!['official_api', 'official_site'].includes(lc(ev.source_kind))) { toReview('not an official source: check and apply by hand'); continue; }
  if (!(Number(ev.confidence) >= cfg.applyThreshold)) { toReview(`confidence ${ev.confidence || 'missing'} is below ${cfg.applyThreshold}`); continue; }
  let pc = {};
  try { pc = JSON.parse(ev.proposed_changes || '{}'); } catch (e) {}
  const d = DATE.test(ev.event_date) ? ev.event_date : '';
  const implied = { proposed: 'proposed_date', adopted: 'adopted_date', entered_into_force: 'in_force_date', applies_from: 'applies_from_date' };
  if (d && implied[ev.event_type] && !pc[implied[ev.event_type]]) pc[implied[ev.event_type]] = d;
  const c = change(inst);
  const notes = [];
  if (pc.status) {
    const now = lc(cur(inst, 'status')), next = lc(pc.status);
    if (next !== now && (ANYTIME.includes(next) || ORDER.indexOf(next) > ORDER.indexOf(now))) c.status = next;
  }
  for (const k of ['proposed_date', 'adopted_date', 'in_force_date', 'applies_from_date']) {
    if (pc[k] && DATE.test(pc[k]) && !cur(inst, k)) c[k] = pc[k];
  }
  if (pc.official_url && !cur(inst, 'official_url')) c.official_url = pc.official_url;
  const person = lc(cur(inst, 'verified_by')) === 'person';
  if (person && pc.summary && pc.summary.trim() !== String(cur(inst, 'summary') || '').trim()) {
    notes.push('proposed summary differs from the person-checked one; summary left unchanged');
  }
  const urls = String(cur(inst, 'source_urls') || '').split(';').map(s => s.trim()).filter(Boolean);
  if (ev.source_url && !urls.includes(ev.source_url) && ev.source_url !== cur(inst, 'official_url')) {
    urls.push(ev.source_url);
    c.source_urls = urls.join('; ');
  }
  c.last_changed_date = today;
  c.last_change_event_id = ev.event_id;
  c.last_change_source_url = ev.source_url;
  if (!person) { c.verified = 'yes'; c.verified_by = 'official'; }
  if (notes.length) {
    eventUpdates.push({ row_number: ev.row_number, review_status: 'needs_review', applied_date: today,
      review_note: [ev.review_note, ...notes].filter(Boolean).join(' | ').slice(0, 500) });
    eventStatus.set(ev.row_number, 'needs_review');
    review.push({ event_id: ev.event_id, title: inst.title, url: ev.source_url, why: notes.join('; ') });
  } else {
    eventUpdates.push({ row_number: ev.row_number, review_status: 'applied', applied_date: today });
    eventStatus.set(ev.row_number, 'applied');
  }
  applied.push({ instrument_id: inst.instrument_id, title: inst.short_name || inst.title, url: ev.source_url,
    fields: Object.keys(c).filter(k => !['last_changed_date', 'last_change_event_id', 'last_change_source_url', 'verified', 'verified_by'].includes(k)) });
}

// Next deadline: earliest applied applies_from / compliance_deadline event dated today or later
const deadlineTypes = ['applies_from', 'compliance_deadline'];
for (const inst of instRows) {
  if (!changes.has(inst.row_number) && !inst.next_deadline_date) continue;
  const next = evRows
    .filter(e => e.instrument_id === inst.instrument_id && eventStatus.get(e.row_number) === 'applied'
      && deadlineTypes.includes(e.event_type) && DATE.test(e.event_date) && e.event_date >= today)
    .sort((a, b) => a.event_date.localeCompare(b.event_date))[0];
  const date = next ? next.event_date : '', label = next ? String(next.description || '').slice(0, 120) : '';
  if (date !== String(inst.next_deadline_date || '') || label !== String(inst.next_deadline_label || '')) {
    const c = change(inst);
    c.next_deadline_date = date;
    c.next_deadline_label = label;
  }
}

const out = [];
for (const u of eventUpdates) out.push({ json: { _kind: 'event_update', ...u } });
for (const [row, c] of changes) if (Object.keys(c).length) out.push({ json: { _kind: 'instrument_update', row_number: row, ...c } });
for (const [id, s] of Object.entries(meta.stats || {})) {
  if (s.row_number) out.push({ json: { _kind: 'source_update', row_number: s.row_number, last_checked_date: today, last_error: s.error || '' } });
}
out.push({ json: { _kind: 'report', meta, applied, review, instrumentsChanged: [...changes.values()].filter(c => Object.keys(c).length).length } });
return out;"""

ONLY_JS = lambda kind: (
    "return $input.all().filter(i => i.json._kind === '" + kind + "')"
    ".map(i => { const { _kind, ...row } = i.json; return { json: row }; });")

REPORT_JS = r"""// One email per run: per-source counts, what was applied (with sources), what needs review, errors.
const all = $input.all().map(i => i.json);
const rep = all.find(r => r._kind === 'report') || {};
const m = rep.meta || {};
let appended = 0;
try { appended = $('Append events').all().length; } catch (e) { appended = 0; }
const esc = s => String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
const rows = Object.entries(m.stats || {}).map(([id, s]) =>
  `<tr><td>${esc(id)}</td><td>${s.found}</td><td>${s.passed}</td><td>${s.already_logged}</td><td>${s.sent}</td><td>${s.events}</td><td>${esc(s.error)}</td></tr>`).join('');
const list = (title, items) => items.length ? `<p><b>${title}</b></p><ul>${items.map(i => `<li>${i}</li>`).join('')}</ul>` : '';
const applied = rep.applied || [], review = rep.review || [];
const errors = Object.values(m.stats || {}).filter(s => s.error).length + (m.claudeErrors ? 1 : 0);
const html = `
  <p>Searched ${esc(m.windowLabel)}. ${appended} new event(s) logged; ${applied.length} applied automatically; ${review.length} waiting for review; ${rep.instrumentsChanged || 0} instrument row(s) updated.</p>
  <table style="border-collapse:collapse;font-family:sans-serif;font-size:13px" border="1" cellpadding="5">
    <tr style="background:#bba4ff"><th>Source</th><th>Records</th><th>Matched terms</th><th>Already logged</th><th>Sent to Claude</th><th>Events</th><th>Error</th></tr>${rows}</table>
  <p style="font-size:12px;color:#555">Claude: ${m.claudeErrors || 0} error(s)${m.firstClaudeError ? ' (first: ' + esc(m.firstClaudeError) + ')' : ''}; ${m.notInScope || 0} record(s) judged out of scope; ${m.unreadable || 0} unreadable answer(s); estimated cost $${Number(m.costUsd || 0).toFixed(4)}.${m.notChecked ? ` <b>${m.notChecked} record(s) not checked</b>: maxItemsPerRun reached; rerun with a shorter date range.` : ''}</p>
  ${list('Applied automatically', applied.map(a => `${esc(a.title)}: ${esc(a.fields.join(', ') || 'source added')} (<a href="${esc(a.url)}">source</a>)`))}
  ${list('Needs review', review.map(r => `${esc(r.title)} - ${esc(r.why)} (<a href="${esc(r.url)}">source</a>)`))}`;
return [{ json: {
  subject: `API legislation tracker: ${appended} new, ${applied.length} applied, ${review.length} to review${errors ? `, ${errors} error(s)` : ''}`,
  html,
} }];"""


def build(sheet_url):
    s = lambda v: json.dumps(v, ensure_ascii=False)
    config_js = (CONFIG_JS.replace("__MODEL__", s(MODEL)).replace("__SYSTEM__", s(SYSTEM_PROMPT))
                 .replace("__INSTRUCTIONS__", s(EVENT_INSTRUCTIONS)).replace("__SCHEMA__", s(EVENT_CLASSIFICATION)))
    events_cols = ["review_status", "review_note", "applied_date"]
    source_cols = ["last_checked_date", "last_error"]
    query_auth = {"authentication": "genericCredentialType", "genericAuthType": "httpQueryAuth"}
    nodes = [
        lib.sticky("Setup notes", SETUP_NOTE, [-60, -700]),
        lib.schedule("Every 2 days 08:00", [0, 0], 2, 8),
        lib.code("Config", config_js, [200, 0]),
        lib.sheet_read("Read Sources", sheet_url, "Sources", [400, 0]),
        lib.sheet_read("Read Instruments", sheet_url, "Instruments", [600, 0]),
        lib.sheet_read("Read Events", sheet_url, "Events", [800, 0]),
        lib.code("Build source requests", SOURCES_JS, [1000, 0]),
        lib.http_text("Fetch sources", [1200, 0], {
            "url": "={{ $json.url }}", "sendHeaders": True,
            "headerParameters": {"parameters": [{"name": "Accept", "value": "={{ $json.accept }}"}]},
            "options": {"batching": {"batch": {"batchSize": 1, "batchInterval": 1000}}, "timeout": 120000}}),
        lib.code("GovInfo request", GOVINFO_REQUEST_JS, [1400, 0]),
        lib.http_text("GovInfo search", [1600, 0], {
            "method": "={{ $json.active ? 'POST' : 'GET' }}",
            "url": "={{ $json.active ? 'https://api.govinfo.gov/search' : 'https://api.govinfo.gov/collections' }}",
            **query_auth, "sendBody": True, "specifyBody": "json", "jsonBody": "={{ $json.active ? $json.body : '{}' }}"},
            executeOnce=True),
        lib.code("Federal bills", FEDERAL_BILLS_JS, [1800, 0]),
        lib.http_text("Congress.gov bills", [2000, 0], {"url": "={{ $json.url }}", **query_auth,
            "options": {"batching": {"batch": {"batchSize": 1, "batchInterval": 1000}}}}),
        lib.code("Normalise & filter", NORMALISE_JS, [2200, 0]),
        lib.claude_messages("Classify with Claude", [2400, 0], "={{ $json._none ? '{}' : $json.requestBody }}"),
        lib.code("Claude retries", lib.retry_5xx_js("Normalise & filter", "Classify with Claude"), [2600, 0]),
        lib.claude_messages("Classify again", [2800, 0], "={{ $json._none ? '{}' : $json.requestBody }}", interval_ms=15000),
        lib.code("Decide events", DECIDE_JS, [3000, 0]),
        lib.code("New events only", NEW_EVENTS_JS, [3200, -200]),
        lib.sheet_append("Append events", sheet_url, "Events", [3400, -200]),
        lib.sheet_read("Re-read events", sheet_url, "Events", [3200, 100]),
        lib.code("Apply changes", APPLY_JS, [3400, 100]),
        lib.code("Event updates only", ONLY_JS("event_update"), [3600, -100]),
        lib.sheet_update("Update events", sheet_url, "Events", events_cols, [3800, -100]),
        lib.code("Instrument updates only", ONLY_JS("instrument_update"), [3600, 60]),
        lib.sheet_update("Update instruments", sheet_url, "Instruments", INSTRUMENT_UPDATE_COLUMNS, [3800, 60]),
        lib.code("Source updates only", ONLY_JS("source_update"), [3600, 220]),
        lib.sheet_update("Update sources", sheet_url, "Sources", source_cols, [3800, 220]),
        lib.code("Build report", REPORT_JS, [3600, 380]),
        lib.gmail("Email report", [3800, 380], "={{ $('Config').first().json.reportEmail }}"),
    ]
    chain = ["Every 2 days 08:00", "Config", "Read Sources", "Read Instruments", "Read Events", "Build source requests",
             "Fetch sources", "GovInfo request", "GovInfo search", "Federal bills", "Congress.gov bills",
             "Normalise & filter", "Classify with Claude", "Claude retries", "Classify again", "Decide events"]
    branches = {
        # Branches run top to bottom: new events are appended before the Events tab is re-read and applied.
        "Decide events": ["New events only", "Re-read events"],
        "New events only": ["Append events"],
        "Re-read events": ["Apply changes"],
        "Apply changes": ["Event updates only", "Instrument updates only", "Source updates only", "Build report"],
        "Event updates only": ["Update events"],
        "Instrument updates only": ["Update instruments"],
        "Source updates only": ["Update sources"],
        "Build report": ["Email report"],
    }
    return lib.workflow("API legislation tracker", nodes, chain, branches)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--sheet-url", default=DEFAULT_SHEET_URL)
    a = ap.parse_args()
    json.dump(build(a.sheet_url), open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
