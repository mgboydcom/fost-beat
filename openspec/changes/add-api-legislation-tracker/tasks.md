# Tasks

## 1. Project folder and data model

- [x] 1.1 Create `api-legislation-tracker/` with `schema/`, `seed/`, `n8n/`, `n8n/tests/` and `scripts/`. Copy `schema/api-legislation.schema.json` and `schema/isic-rev5-divisions.json` from this change into `api-legislation-tracker/schema/`. Verify that both files load and that the divisions file holds 22 sections and 87 divisions.
- [x] 1.2 Add `api-legislation-tracker/scripts/test_schema.py`. It validates example rows covering every data-model scenario: Data Act valid; lowercase `eu` rejected; ISIC `04` rejected; empty divisions rejected unless cross-sector; PSD2 out of scope with a reason; an applied event without `applied_date` rejected. Verify with `python3 api-legislation-tracker/scripts/test_schema.py` (all checks pass).
- [x] 1.3 Add `api-legislation-tracker/scripts/sheet_rows.py`, which converts between sheet rows (lists separated by `; `, booleans as `yes`/`no`, JSON in `proposed_changes`) and schema objects. Verify with a round-trip test that a row converted to an object and back is unchanged.

## 2. Seed data

- [x] 2.1 Copy the exploration seed list from this change (`seed/seed.csv`) to `api-legislation-tracker/seed/seed.csv`, with all 85 rows and the in/out-of-scope column. Verify that it contains no email addresses or keys (`grep -E '@|key|token'` returns nothing relevant) and that the row count is 85.
- [x] 2.2 Write `scripts/build_seed.py`. It turns the seed into Instruments rows (stable `instrument_id` slugs, `found_via` from the source column, `verified` false), plus one seed event per known date. It validates every row against the schema and writes `seed/instruments.csv` and `seed/events.csv`, plus a list of rows that failed. Verify that it runs and that the failed-rows list is empty, or that each failure is fixed in `seed.csv`.
- [ ] 2.3 Add `scripts/classify_seed.py`. It asks Claude Haiku 5.5 (structured output) to propose ISIC divisions, country codes, obligation types, strength and official ids for each seed row, and writes the proposals to `seed/proposals.csv` for review rather than straight into the seed. Run it with the user's Claude key (`ant auth login` or `ANTHROPIC_API_KEY`). Verify the run cost is reported and every proposal validates.
- [ ] 2.4 Review the proposals with the user, merge the accepted ones into `seed.csv`, and rebuild. Verify that `build_seed.py` reports no failures, and that the Data Act, the CMS 0057-F rule and the India CGST Rule 48 rows have correct ISIC divisions and official ids.

## 3. Discovery workflow

- [x] 3.1 Write `n8n/lib.py` with the self-contained helpers: Claude request node (headers, structured output, effort `low`, error capture, a 5xx/529 retry step), run-report formatting, and sheet append/update nodes. Verify that it imports cleanly and that a unit test builds each helper's node JSON.
- [x] 3.2 Write `n8n/build_discovery.py` with:
  - the Config node: report address placeholder, window of the last 72 hours or `fromDate`/`toDate`, `maxItemsPerRun`, confidence threshold 0.8, keyword patterns;
  - a schedule every 2 days at 08:00 Madrid;
  - nodes that read the Sources tab and the Instruments and Events tabs.

  Verify the generated JSON parses and every Code node compiles.
- [x] 3.3 Add the source branches:
  - Federal Register (documents API, term query, date range);
  - EUR-Lex Cellar SPARQL (acts adopted or published in the window);
  - GovInfo + Congress.gov;
  - legislation.gov.uk (Atom feed);
  - Google News RSS per `news_query` source row.

  Each branch normalises records to `{source_id, title, summary, url, date, official_ids, source_kind}`. Verify with recorded responses saved in `n8n/tests/fixtures/`, one per source.
- [x] 3.4 Add the keyword filter, with no bare "API". Records a source found by its own full-text search (or as a change to a tracked EU act) pass; others need the terms in the title or summary. Verify that a title-only record about "API manufacturers" is filtered out and that every recorded Federal Register full-text match passes.
- [x] 3.5 Add classification with Claude Haiku 5.5 and the matching step (official ids, then `official_url`). Unmatched records become candidates; URLs already in Events are skipped. Verify with simulated Claude replies: a matched event, a candidate, a duplicate URL that is skipped, and an out-of-scope reply that is not logged.
- [x] 3.6 Add the append to Events (all `pending`) and the run report, which is sent even when nothing is found. Verify with simulated runs that the report shows per-source counts and the first Claude error.

## 4. Apply step

- [x] 4.1 Add the apply step after discovery. Official events that are matched and at or above the threshold update status, dates, `official_url`, `source_urls`, `last_changed_date`, `last_change_event_id` and `last_change_source_url`, and set `verified_by` `official` unless it is `person`. Everything else becomes `needs_review` with a note. Verify each event-application scenario in `n8n/tests/test_discovery.js`.
- [x] 4.2 Add the forward-only status rule and the protection for person-verified classification fields. Verify the "late news of an earlier stage" and "person-checked classification" scenarios.
- [x] 4.3 Add the next-deadline recalculation and its write-back. Verify the "several deadlines" and "deadline passes" scenarios.

## 5. Public table page

- [x] 5.1 Build `api-legislation-tracker/index.html`. It reads the Instruments tab live, shows in-scope rows, sorts by latest change by default, and links the latest change to its source. Verify with a headless-browser render against the seed CSVs served as a mocked sheet feed: PSD2 is hidden and the order is newest first.
- [x] 5.2 Add the filters (obligation type, strength, ISIC section, jurisdiction, status, text search) with counts, plus the next-deadline sort. Verify the filter and sort scenarios in the headless browser.
- [x] 5.3 Add the expandable row details (summary, who must comply, standards, dates, ISIC divisions with titles, links, verification label). Verify the "officially verified instrument" scenario, and a 390px-wide render with no horizontal page scroll.

- [x] 5.4 Add the map above the table (`map/world.json` from `scripts/build_world.mjs`, Natural Earth shapes keyed by ISO code, with dots for small countries), its legend with EU-wide and global buttons, the World and Europe views, and the place filter that the map sets. Verify the map scenarios in the headless browser, including the whole world in view at 390px.

## 6. Documentation and roadmap

- [x] 6.1 Write `api-legislation-tracker/README.md` covering:
  - scope (including the open banking/finance exclusion);
  - the data model diagram and a link to the schema;
  - the ISIC Rev. 5 note;
  - sources and how to add one on the Sources tab;
  - Claude setup and cost;
  - review steps for `needs_review` events;
  - the embed code;
  - a **Roadmap** section saying the next explore/change moves the moratorium tracker from Gemini to Claude Haiku 5.5 and lifts `n8n/lib.py` into a shared folder.

  Verify that every command in the README runs as written.
- [x] 6.2 Add the new folder to the root `README.md` folder table. Verify that the table lists all four project folders.

## 7. Rollout

- [x] 7.1 Create the Google Sheet with the three tabs and their headers from the schema, share it as "anyone with the link: Viewer", and import `seed/instruments.csv` and `seed/events.csv`. Add the Sources rows. Verify by reading the tabs back through the Sheets connector and checking the public feed returns the in-scope count.
- [ ] 7.2 Import the workflow into n8n with the Claude key, api.data.gov key, Google and Gmail credentials, and run a 30-day catch-up by hand. Verify that the report email arrives, that each applied event's source link is correct, and that `needs_review` events have notes.
- [ ] 7.3 Activate the schedule. Verify that the first scheduled run's report shows no source errors other than known ones.

## Workflow follow-up

- Merge to `main` so GitHub Pages publishes the table, then embed it on beat.joinfost.io.
- Archive the change after review.
- Start the roadmap explore/change: move the moratorium tracker to Claude and extract `shared/`.
