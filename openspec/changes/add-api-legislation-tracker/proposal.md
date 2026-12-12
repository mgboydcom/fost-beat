# Proposal

## Why

Platformable's audience needs to know which laws, regulations and regulator guidance, anywhere in the world, require or recommend APIs, machine-readable formats or data interoperability. Today this knowledge sits in a slide deck ("API regulations"), the API Landscape's Regulations category and assorted maps such as the EU Digital Regulatory Map. These are incomplete and go stale. The moratorium tracker has shown that a sheet-backed tracker, filled by n8n workflows and published as an embeddable page, works for FOSTBeat. This change builds the same kind of tracker for API-related legislation.

## What Changes

- **New project folder `api-legislation-tracker/`** with its own README, a public table page, n8n workflow build scripts and tests, following the moratorium tracker's layout.
- **Scope:** any binding instrument, regulator guidance or technical standard, globally, that mandates or recommends APIs, machine-readable formats or data interoperability. Open banking and open finance rules are kept in the data but marked out of scope, because accelerator.platformable.com covers them. Other finance rules, such as securities reporting formats, are in scope.
- **Data design: one Google Sheet with three tabs:**
  - `Instruments`: one row per law, guidance or standard, updated as it changes;
  - `Events`: an append-only log of every change found;
  - `Sources`: the watch-list of official sources and regulators.

  It is defined by a JSON Schema (draft 2020-12) and a data model diagram.
- **Industry classification: ISIC Rev. 5 at Division level** (UN, 22 sections, 87 divisions) instead of a home-made sector list. Instruments that apply to all sectors are flagged `cross_sector`.
- **Seed import:** the 85-row seed list compiled during exploration from the deck, the API Landscape, the EU Digital Regulatory Map and identified gaps, loaded as instruments and events.
- **Discovery workflow (n8n):** searches official sources and news every 2 days and appends candidate events:
  - official sources: Federal Register API, EUR-Lex (Cellar SPARQL), GovInfo / Congress.gov, legislation.gov.uk;
  - news: Google News queries.
- **Classification with Claude Haiku 5.5** (`claude-haiku-5-5`) through the Anthropic API, with structured outputs. It decides whether a record is in scope and extracts the obligation type, strength, ISIC divisions and dates.
- **Apply step:** events from official sources update the matching instrument automatically, and the table shows which source made each change. Events from news, low-confidence events and new instruments go to `needs_review` for a person.
- **Public page:** a sortable, filterable table, whose date column doubles as a timeline, embeddable by iframe like the moratorium map. A world map above the table, drawn from the stored ISO country codes, shades countries by their own instruments and filters the table by place.
- **Roadmap (not in this change):** the next explore/change will move the moratorium tracker's two workflows from Gemini to Claude (Haiku 5.5), reusing this change's Claude request code.

## Capabilities

### New Capabilities
- `api-legislation-tracker/data-model`: the Instruments / Events / Sources structure, its JSON Schema, controlled vocabularies (ISIC Rev. 5 divisions, obligation types, statuses), scope rules and identifiers.
- `api-legislation-tracker/discovery`: scheduled and catch-up searching of official sources and news, classification with Claude, and appending candidate events with a run report.
- `api-legislation-tracker/event-application`: how events update instruments: automatically for official sources, by a person otherwise. Also how the latest change and its source are recorded.
- `api-legislation-tracker/public-table`: the embeddable page that lists in-scope instruments with sorting, filters, dates and source links.

### Modified Capabilities
None.

## Impact

- **New folder** `api-legislation-tracker/`: schema, seed data, n8n build scripts and generated workflow files, tests, the page and a README. Nothing changes in `moratorium-tracker/`, `blog-blocks/` or `prediction-trackers/`.
- **New Google Sheet** with the three tabs. It must be shared "anyone with the link: Viewer" for the public page.
- **Credentials in n8n:**
  - a Claude API key (Anthropic Console account with credits or billing);
  - the existing api.data.gov key for GovInfo / Congress.gov;
  - Google Sheets and Gmail.

  The Federal Register, EUR-Lex SPARQL and legislation.gov.uk need no key.
- **Cost:** with Haiku 5.5, roughly $0.30 a month for routine runs and $0.25 for the seed backfill (estimates at list prices).
- **Public repo:** no keys, tokens or email addresses committed; the digest address stays a placeholder.
