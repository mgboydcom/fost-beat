# Spec Delta

## Purpose

Defines how the API legislation tracker stores laws, regulations, guidance and standards that require APIs, machine-readable formats or data interoperability, so that workflows, people and the public page share one consistent, validated structure.

## ADDED Requirements

### Requirement: Three tabs with one schema
The tracker SHALL store its data in one Google Sheet with three tabs: `Instruments` (one row per instrument), `Events` (one row per change found) and `Sources` (the watch-list). Every row SHALL be valid against the tracker's JSON Schema (draft 2020-12), and list fields SHALL be stored as values separated by `; `.

#### Scenario: Valid instrument row
- **WHEN** the EU Data Act row has obligation types `api; interoperability` and country code `EU`
- **THEN** the row converted to JSON validates against the schema with no errors

#### Scenario: Invalid country code
- **WHEN** a row has country code `eu` in lower case
- **THEN** schema validation reports the error for that row and field

### Requirement: Stable instrument identifiers
Each instrument SHALL have an `instrument_id` slug that is never changed or reused, and SHALL record any official identifiers available: CELEX number, ELI, Federal Register document number, CFR citation or bill number.

#### Scenario: Instrument with a CELEX number
- **WHEN** the Data Act is stored
- **THEN** it has `instrument_id` `eu-data-act-2023-2854` and `official_ids.celex` `32023R2854`

### Requirement: Obligation type and strength
Each instrument SHALL have one or more obligation types from `api`, `machine_readable` and `interoperability`, and one strength from `mandate`, `recommend` and `standard`.

#### Scenario: E-invoicing law
- **WHEN** a law requires invoices to be submitted in a structured XML format through a government API
- **THEN** its obligation types are `api; machine_readable` and its strength is `mandate`

### Requirement: ISIC Rev. 5 industry classification
Each instrument SHALL list the ISIC Rev. 5 Division codes (two digits, 01-99, as published by the UN) of the industries it applies to, or set `cross_sector` to true when it applies to all industries. Only the 87 published division codes SHALL be accepted.

#### Scenario: Health interoperability rule
- **WHEN** the CMS Interoperability and Prior Authorization rule is stored
- **THEN** its ISIC divisions include `86` (Human health activities) and `65` (Insurance, reinsurance and pension funding)

#### Scenario: Unknown division code
- **WHEN** a row lists ISIC division `04`, which ISIC Rev. 5 does not define
- **THEN** schema validation rejects the row

### Requirement: Scope recorded, not deleted
Instruments outside the tracker's scope SHALL stay in the `Instruments` tab with `in_scope` false and an `out_of_scope_reason`. Open banking and open finance rules SHALL be out of scope; other finance rules SHALL be in scope.

#### Scenario: Open banking directive
- **WHEN** PSD2 is stored
- **THEN** it has `in_scope` false and `out_of_scope_reason` "open banking / open finance"

#### Scenario: Securities reporting format
- **WHEN** the EU's ESEF format rule is stored
- **THEN** it has `in_scope` true

### Requirement: Map-ready location fields
Each instrument SHALL have one or more `country_codes` (ISO 3166-1 alpha-2, `EU` for EU-wide, `XX` for global standards). Subnational instruments SHALL also have an ISO 3166-2 `subdivision_code`.

#### Scenario: Industry standard
- **WHEN** the Catena-X standard is stored
- **THEN** its country code is `XX` and its strength is `standard`

### Requirement: Deadlines as events
Each compliance date of an instrument SHALL be stored as its own event. The instrument's `next_deadline_date` and `next_deadline_label` SHALL equal the earliest future-dated applied event of type `applies_from` or `compliance_deadline`.

#### Scenario: Several deadlines
- **GIVEN** the Data Act has applied deadline events on 2025-09-12 and 2026-09-12, and today is 2026-01-10
- **THEN** its `next_deadline_date` is 2026-09-12
