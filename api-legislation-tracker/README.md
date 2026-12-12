# FOSTBeat API legislation tracker

Tracks laws, regulations, regulator guidance and technical standards worldwide that **mandate or
recommend APIs, machine-readable formats or data interoperability**, and publishes them as a
sortable, filterable table for FOSTBeat readers.

```
discovery workflow (n8n, every 2 days, 08:00 Madrid)
  Sources tab -> Federal Register / EUR-Lex / GovInfo + Congress.gov / legislation.gov.uk / Google News
    -> keyword filter -> Claude Haiku 5.5 -> match to Instruments -> Events tab (pending)
  apply step (same run)
    -> official, matched, confident events update Instruments; the rest wait for review
  run report email
                                         Google Sheet ──> index.html (reads the Instruments tab live)
```

| Path | What it is |
|---|---|
| `index.html` | The public table page |
| `schema/api-legislation.schema.json` | JSON Schema for the three tabs (draft 2020-12) |
| `schema/isic-rev5-divisions.json` | ISIC Rev. 5 sections and divisions with their titles |
| `seed/seed.csv` | The starting list of instruments, as collected |
| `seed/instruments.csv`, `seed/events.csv`, `seed/sources.csv` | Rows to import into the sheet |
| `scripts/build_seed.py` | Turns `seed.csv` into `instruments.csv` and `events.csv`, checking every row against the schema |
| `scripts/classify_seed.py` | Asks Claude to propose ISIC divisions, countries and official ids for the seed rows |
| `scripts/classification.py` | The Claude prompt, model and output schemas, shared by the seed script and the workflow |
| `scripts/sheet_rows.py` | Converts between sheet rows and schema objects |
| `n8n/api-legislation-discovery.n8n.json` | The n8n workflow (import this) |
| `n8n/build_discovery.py` | Generates the workflow file; edit this, then rebuild |
| `n8n/lib.py` | Node builders for n8n workflows (Claude call with retry, sheet append/update, report) |
| `n8n/tests/`, `tests/`, `scripts/test_schema.py` | Tests, with recorded responses from every source |

## Scope

In scope: anything, anywhere, that mandates or recommends APIs, machine-readable formats or data
interoperability. That includes health (FHIR), e-invoicing and tax, energy, transport, public
sector open data, connected products, digital markets, and finance outside open banking, such as
securities reporting in XBRL/ESEF and the US Financial Data Transparency Act.

Out of scope: **open banking and open finance** rules (PSD2, the CFPB 1033 rule, and similar).
Platformable covers them at [accelerator.platformable.com](https://accelerator.platformable.com).
They can stay in the sheet with `in_scope` = `no` and a reason; the table hides them.

"API" on its own is not a search term: in regulations it often means an active pharmaceutical
ingredient or the American Petroleum Institute. The workflow looks for "application programming
interface", "machine-readable", "interoperability" and "structured format" instead.

## The sheet

[FOSTBeat API legislation tracker](https://docs.google.com/spreadsheets/d/1gV8XLkrY3GeOb_rX2qpseKFx6PK-uXYDRkZpWE45-s0/edit),
with three tabs. Column names and allowed values come from the schema; list cells hold values separated
by `; `, and yes/no cells hold `yes` or `no`.

```
+---------------------------+          +-------------------------------+
| SOURCES (watch-list)      |          | INSTRUMENTS (public table)    |
|---------------------------|          |-------------------------------|
| source_id (PK)            |          | instrument_id (PK, slug)      |
| name, jurisdiction        |          | title, short_name             |
| country_codes[]           |          | jurisdiction, country_codes[] |
| isic_divisions[]          |          | subdivision_code, level       |
| method: api | rss |       |          | issuing_body, instrument_type |
|   news_query | page_check |          | official_ids{celex, eli,      |
| url, query, active        |          |   fr_doc, cfr, bill_number}   |
| last_checked, last_error  |          | obligation_types[]            |
+-------------+-------------+          | obligation_strength           |
              | 1                      | isic_divisions[], cross_sector|
              | finds                  | who_must_comply, standards[]  |
              | 0..*                   | status, proposed/adopted/     |
+-------------v-------------+  0..*  1 |   in_force/applies_from dates |
| EVENTS (append-only log)  |--------->| next_deadline_date/label      |
|---------------------------| applies  | summary, official_url,        |
| event_id (PK)             |   to     |   source_urls[]               |
| instrument_id (FK, blank  |          | last_changed_date,            |
|   = candidate)            |          |   last_change_event_id,       |
| candidate_title           |          |   last_change_source_url      |
| event_type, event_date    |          | related_instrument_ids[] --+  |
| description, source_url   |          | in_scope, out_of_scope_reason |
| source_kind, source_id    |          | verified, verified_by      |  |
| found_via, confidence     |          | found_via, notes           |  |
| proposed_changes{...}     |          +----------------------------+--+
| review_status, review_note|                  ^  implements / amends  |
| applied_date              |                  +-----------------------+
+---------------------------+
```

- **Instruments**: one row per law, regulation, guidance or standard. This is what the page shows.
- **Events**: every change found (adopted, entered into force, a deadline, guidance issued), with its
  source. Rows are only added, never removed. A blank `instrument_id` means a possible new instrument.
- **Sources**: the watch-list the workflow searches.

**Verification:** `verified_by` is `official` when an official source updated the row
automatically, and `person` when someone checked it by hand. The workflow never changes the
classification of a `person` row (summary, obligations, industries); it only adds dates and sources.

The sheet must be shared as **anyone with the link: Viewer**, because the page reads it from
readers' browsers. Editor access would let anyone change the public table.

### Industries: ISIC Rev. 5

Industries use the United Nations
[ISIC Rev. 5](https://unstats.un.org/unsd/classifications/Econ/isic) classification at
**division** level (87 two-digit codes, such as `86` Human health activities), stored in
`isic_divisions`. Laws that apply to every sector have `cross_sector` = `yes` instead. The table
filters by the 22 sections (letters A to V), and the row details list the divisions with their
titles from `schema/isic-rev5-divisions.json`.

## Sources

| `source_id` | Searches | How it finds records |
|---|---|---|
| `federal-register` | US rules and proposed rules | Full-text search of the Federal Register API |
| `eurlex-terms` | New EU acts and Commission guidance | Title search through the EUR-Lex (Cellar) SPARQL endpoint |
| `eurlex-related` | Changes to tracked EU acts | New acts based on, or amending, a CELEX number in the Instruments tab |
| `govinfo-bills` | US Congress bills | Full-text GovInfo search, then the latest action from Congress.gov |
| `legislation-gov-uk` | UK legislation | Atom feed of a full-text search |
| any id, method `news_query` | News worldwide | Google News search; finds candidates only |

The rows to start with are in `seed/sources.csv`. To change what is searched, edit the Sources tab:

- **Switch a source off:** set `active` to `no`.
- **Change its search:** edit `query`. For `federal-register` and the news rows, `OR` combines terms.
- **Add a news search** (for a country with no official feed): add a row with a new `source_id`
  (lowercase letters, digits and hyphens), `method` = `news_query`, `url` =
  `https://news.google.com/rss/search`, the search in `query`, and `active` = `yes`.
  News never updates an instrument by itself: its events always wait for review.
- **Add another official source** (a new API or feed): this needs a new branch in
  `n8n/build_discovery.py`; rows with ids the workflow does not know are skipped.

`last_checked_date` and `last_error` are filled in by each run.

## Claude setup and cost

The workflow classifies each record with **Claude Haiku 5.5** (`claude-haiku-5-5`) through the
Messages API, with a JSON schema for the reply, so every answer can be read without guesswork.

1. Create an API key in the [Claude Console](https://platform.claude.com) (Settings, API keys).
2. In n8n, create a **Header Auth** credential: Name `x-api-key`, Value the key.
3. Use it in the **Classify with Claude** and **Classify again** nodes.

**Cost:** about $0.001 per record at list prices ($0.10 per million input tokens, $0.50 per
million output tokens); the first real run (60 records) cost $0.051. A run sends at most 60
records (`maxItemsPerRun` in Config), official sources before news, so a run costs at most about
6 cents. A 30-day catch-up can find more than 60 records: the report then says how many were not
checked; raise `maxItemsPerRun` for that run (150 costs about 15 cents) and set it back afterwards.
The run report shows the estimated cost of each run.

The seed script uses the same model. It reads the key from `ANTHROPIC_API_KEY`:

```bash
python3 api-legislation-tracker/scripts/classify_seed.py --dry-run
```

`--dry-run` builds and checks the requests without calling Claude. Without it, the script calls
Claude for every seed row and writes `seed/proposals.csv` to review.

## The workflow

1. Import `n8n/api-legislation-discovery.n8n.json` into n8n. The sticky note in the workflow lists
   each credential:
   - Claude (above);
   - the **Query Auth** credential for api.data.gov (Name `api_key`), shared with the moratorium tracker;
   - Google Sheets and Gmail.
2. In **Config**, replace `CHANGE-ME@example.com` with the address for the run report.
3. In each Google Sheets node, choose the tracker sheet. After choosing it, check that the three
   *Update* nodes still have **Column to match on** set to `row_number`.
4. For a catch-up, set `fromDate` and `toDate` in Config and run it by hand. Clear them afterwards.
5. Switch the workflow to **Active**. It runs every 2 days at 08:00 Madrid time and searches the
   last 72 hours.

To rebuild the workflow file after editing `build_discovery.py` (the sheet address is optional):

```bash
python3 api-legislation-tracker/n8n/build_discovery.py api-legislation-tracker/n8n/api-legislation-discovery.n8n.json
```

## Reviewing events

The run report lists the events applied and those that need review. In the Events tab, filter
`review_status` = `needs_review`; `review_note` says why. Common reasons:

| Note | What to do |
|---|---|
| `no matching instrument` | A possible new instrument (`candidate_title` and a proposed classification in `review_note`). If it is in scope, add a row to Instruments, then put its `instrument_id` on the event. |
| `not an official source` | News. Check the official text. If it is right, update the instrument by hand. |
| `confidence … is below 0.8` | Check the event against its `source_url`. |
| `person-checked` | The instrument was checked by a person, so its summary was kept. Compare the event with the row. |

After checking an event, either set `review_status` to `applied` (you updated the instrument
yourself), to `rejected`, or back to `pending` (after fixing `instrument_id` or the proposed
changes) so the next run applies it. When you check or correct an instrument by hand, set
`verified` = `yes` and `verified_by` = `person`.

## The page

Live at: https://mgboydcom.github.io/fost-beat/api-legislation-tracker/ (once merged to `main`).
`SHEET_ID` in `index.html` points at the tracker sheet.

The blog inserts post HTML with `innerHTML`, which never runs `<script>` tags, so embed the page
with an iframe:

```html
<iframe src="https://mgboydcom.github.io/fost-beat/api-legislation-tracker/"
        title="API legislation tracker"
        style="width:100%;height:1500px;border:0" loading="lazy"></iframe>
```

A world map sits above the table. Each country is shaded by how many instruments of its own it
has (the `country_codes` column), counting only what the other filters leave. EU member states
are outlined in blue, because EU-wide rules apply there too; hovering shows both counts. Clicking
a country sets the **Where** filter, so the table lists everything that applies there (for a member
state, its own instruments plus the EU-wide ones); clicking it again clears it. The **European
Union** and **Global and industry standards** buttons under the map do the same for instruments
with no single country. **Europe** in the map's corner zooms in on Europe, where most instruments
are. Countries too small to draw (Singapore, Malta, ...) appear as dots.

The country shapes are in `map/world.json`, built from Natural Earth (public domain) by
`scripts/build_world.mjs`. It only needs running again to change the shapes; the instructions
are at the top of the script.

The table is sorted by latest change, newest first, so it reads as a timeline. Every column sorts,
and the filters show how many instruments match. Adding `?sheet=<sheet id>` to the address shows
another copy of the sheet, which is useful for checking changes.

## Tests

From the repo root:

```bash
python3 api-legislation-tracker/scripts/test_schema.py
```

```bash
python3 api-legislation-tracker/scripts/build_seed.py --date 2026-12-12
```

```bash
node api-legislation-tracker/n8n/tests/test_discovery.js
```

```bash
node api-legislation-tracker/tests/test_page.js
```

- `test_schema.py` checks the schema and the Sources seed (needs `pip install jsonschema`).
- `build_seed.py` rebuilds the seed CSVs and reports any row that fails the schema.
- `test_discovery.js` runs the workflow's code on recorded responses from every source, with
  scripted Claude replies.
- `test_page.js` checks the page in a headless browser (needs Playwright).

## Roadmap

- **Next explore/change: move the moratorium tracker to Claude.** Replace Gemini Flash Lite in the
  moratorium tracker's two workflows with Claude Haiku 5.5, using the same request, retry and
  report helpers as this tracker.
- **Shared code:** in that change, lift `n8n/lib.py` into a top-level `shared/` folder used by both
  trackers, so the Claude call, retries and sheet updates live in one place.
- **Map:** the table can later be joined by a map; `country_codes` and `subdivision_code` are
  already stored on every instrument.
