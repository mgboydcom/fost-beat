# Spec Delta

## Purpose

Finds new laws, regulations, guidance and changes to tracked instruments that concern APIs, machine-readable formats or data interoperability, in official sources and the news, classifies each with Claude, and logs it as an event for the tracker.

## ADDED Requirements

### Requirement: Scheduled and catch-up searches
The discovery workflow SHALL run every 2 days and search each active source on the `Sources` tab for records dated in the last 72 hours. It SHALL also support a by-hand run over a given date range.

#### Scenario: Scheduled run
- **WHEN** the scheduled run starts
- **THEN** each active source is searched for records dated within the last 72 hours

#### Scenario: Catch-up run
- **WHEN** a person sets a start and end date and runs the workflow by hand
- **THEN** each active source is searched for records dated within that range only

### Requirement: Official and news sources
The workflow SHALL search, at least, the Federal Register API, EUR-Lex (Cellar SPARQL), GovInfo with Congress.gov, legislation.gov.uk and Google News queries. Each SHALL be a row on the `Sources` tab, so sources can be switched off or queries changed without code changes.

#### Scenario: Source switched off
- **WHEN** a source's `active` value is false
- **THEN** that source is not searched

#### Scenario: Source fails
- **WHEN** a source returns an error
- **THEN** the run continues with the other sources, the error is written to that source's `last_error`, and the run report names it

### Requirement: Keyword filter before classification
A record SHALL be sent to the model only if it matches the API, machine-readable or interoperability terms: "application programming interface", "machine-readable", "interoperab" and "structured format". Records returned by a source's own full-text search for these terms count as matching. Other records must contain a term in their title or summary. A bare "API" SHALL NOT count: in regulations it often means active pharmaceutical ingredient or the American Petroleum Institute.

#### Scenario: Pharmaceutical rule
- **WHEN** a record from a source without full-text search mentions "API manufacturers" in the drug sense and none of the terms
- **THEN** it is not sent to the model

#### Scenario: Full-text match without the terms in the abstract
- **WHEN** the Federal Register's full-text search for the terms returns a rule whose title and abstract do not contain them
- **THEN** the rule is sent to the model

### Requirement: Changes to tracked EU instruments
The EUR-Lex search SHALL also return new acts that are based on, or amend, an instrument in the table that has a CELEX number. Such records SHALL be sent to the model, and the event SHALL be matched to that instrument by CELEX number.

#### Scenario: Act based on the Data Act
- **WHEN** EUR-Lex has a new Commission recommendation based on the Data Act (CELEX 32023R2854), dated within the search period
- **THEN** it is classified and, if in scope, logged as an event with `instrument_id` `eu-data-act-2023-2854`

### Requirement: Classification with Claude
Each filtered record SHALL be classified by Claude Haiku 5.5 using structured outputs. The output SHALL say whether the record is in scope and its event type. It SHALL also give the obligation types, strength, ISIC divisions or cross-sector, country codes, dates, a one-sentence summary and a confidence between 0 and 1.

#### Scenario: Relevant final rule
- **WHEN** a Federal Register final rule requires health plans to offer FHIR APIs
- **THEN** the result has in scope true, obligation type `api`, ISIC division `65` and event type `adopted` or `published`

#### Scenario: Passing mention
- **WHEN** a record mentions machine-readable formats only in passing, with no requirement or recommendation
- **THEN** the result has in scope false and no event is logged

### Requirement: Append-only events
Every classified in-scope record SHALL be appended to the `Events` tab with `review_status` `pending`. Each event SHALL carry `instrument_id` when its official identifier matches an existing instrument, or `candidate_title` when it does not. Discovery SHALL never modify the `Instruments` tab, and SHALL NOT append an event whose `source_url` is already logged.

#### Scenario: Record about a tracked instrument
- **WHEN** EUR-Lex returns an implementing act whose CELEX number matches no instrument, but which names the Data Act as its basis
- **THEN** a pending event is appended with `candidate_title` set and the Data Act's id in its description

#### Scenario: Already logged
- **WHEN** a record's URL already appears in an event
- **THEN** no new event is appended

### Requirement: Run report
Each run SHALL email a report showing, per source: records found, after the keyword filter, classified in scope, events appended and errors. It SHALL include the first error message from the Claude API, if any. A report SHALL be sent even when nothing is found.

#### Scenario: Nothing found
- **WHEN** a run finds no records in any source
- **THEN** an email is sent stating zero events, with each source's counts
