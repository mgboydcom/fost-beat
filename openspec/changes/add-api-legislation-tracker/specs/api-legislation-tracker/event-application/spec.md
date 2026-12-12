# Spec Delta

## Purpose

Turns logged events into up-to-date instrument rows: changes found in official sources are applied automatically and credited to their source, while everything else waits for a person, so the public table stays current without losing track of where each change came from.

## ADDED Requirements

### Requirement: Automatic application of official events
A pending event SHALL be applied automatically when all three are true: it matches an existing instrument; its `source_kind` is `official_api` or `official_site`; and its confidence is at or above the threshold set in the workflow's Config (default 0.8). Applying sets the event's `review_status` to `applied` and its `applied_date` to the run date.

#### Scenario: New status from the Federal Register
- **GIVEN** a pending event from the Federal Register, matched to an instrument by document number, with confidence 0.9 and proposed status `adopted`
- **WHEN** the apply step runs
- **THEN** the instrument's status becomes `adopted`, its `adopted_date` is set from the event, and the event becomes `applied`

### Requirement: Source shown for every applied change
When an event is applied, the instrument's `last_changed_date`, `last_change_event_id` and `last_change_source_url` SHALL be set from that event. Its `verified` SHALL become true, with `verified_by` `official`, unless a person verified the row already.

#### Scenario: Source recorded
- **WHEN** an EUR-Lex event updates the Data Act
- **THEN** the Data Act row's `last_change_source_url` is the EUR-Lex link from the event

### Requirement: What official events may change
An automatic update SHALL change only status, the date fields and `official_url`, and add to `source_urls`. It SHALL NOT change classification fields (obligation types, strength, ISIC divisions, scope) or the summary of a row whose `verified_by` is `person`. Those changes SHALL go to review.

#### Scenario: Person-checked classification
- **GIVEN** an instrument with `verified_by` `person`
- **WHEN** an official event proposes a different summary
- **THEN** status and dates are applied, the summary is left unchanged, and the event is marked `needs_review` with a note about the summary

### Requirement: Status only moves forward
An automatic update SHALL NOT move an instrument back to an earlier stage in the order proposed, adopted, in force, partly applicable, fully applicable. `amended`, `repealed`, `withdrawn` and `lapsed` MAY apply at any time.

#### Scenario: Late news of an earlier stage
- **GIVEN** an instrument already `in_force`
- **WHEN** an official event reports it as `adopted`
- **THEN** the status stays `in_force`, any missing `adopted_date` is filled, and the event is `applied`

### Requirement: Everything else waits for a person
Events SHALL be set to `needs_review`, with a `review_note` saying why, when they come from news, when their confidence is below the threshold, or when they match no instrument. A person then applies, rejects or turns the event into a new instrument row. Rejected events stay in the tab.

#### Scenario: New instrument found in the news
- **WHEN** a news event describes a decree that matches no instrument
- **THEN** it is set to `needs_review` with the note "no matching instrument", and no instrument row is created

### Requirement: Next deadline kept current
After each apply run, each changed instrument's `next_deadline_date` and `next_deadline_label` SHALL be recalculated from its applied events. They SHALL be cleared when no future deadline remains.

#### Scenario: Deadline passes
- **GIVEN** an instrument whose only future deadline event is dated yesterday
- **WHEN** the apply step runs
- **THEN** its `next_deadline_date` is blank
