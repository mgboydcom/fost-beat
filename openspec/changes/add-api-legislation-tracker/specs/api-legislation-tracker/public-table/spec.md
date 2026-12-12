# Spec Delta

## Purpose

Publishes the tracker as an embeddable, sortable and filterable table of in-scope instruments for FOSTBeat readers, showing each instrument's obligations, dates and the source of its latest change.

## ADDED Requirements

### Requirement: Live table of in-scope instruments
The page SHALL read the `Instruments` tab live from the Google Sheet each time it loads, and show one row per instrument with `in_scope` true. Each row SHALL show the short name or title, jurisdiction, obligation types, strength, ISIC sections, status, the next deadline, and the latest change date with a link to its source.

#### Scenario: Out-of-scope rows hidden
- **WHEN** the page loads and the sheet holds PSD2 with `in_scope` false
- **THEN** PSD2 does not appear in the table

#### Scenario: Source of latest change
- **WHEN** an instrument's latest change came from EUR-Lex
- **THEN** its row shows the change date linked to the EUR-Lex page

### Requirement: Sorting gives a timeline
Each column SHALL be sortable. By default, the table SHALL be sorted by latest change date, newest first, so it reads as a timeline. Sorting by next deadline SHALL list the soonest upcoming deadlines first and put instruments without one last.

#### Scenario: Default order
- **WHEN** the page first loads
- **THEN** the instrument changed most recently is at the top

### Requirement: Filters
The page SHALL offer filters for obligation type, strength, ISIC section, jurisdiction and status, plus a text search over titles and summaries. Each filter SHALL show how many instruments match.

#### Scenario: Filter by obligation type
- **WHEN** a reader selects "machine-readable"
- **THEN** only instruments whose obligation types include `machine_readable` are shown

### Requirement: Row details
Opening a row SHALL show its summary, who must comply, the standards it references, all of its dates, its ISIC divisions with titles, and links to the official text and sources. It SHALL also show whether it is unverified, verified by an official source or verified by a person.

#### Scenario: Officially verified instrument
- **WHEN** a reader opens an instrument with `verified_by` `official`
- **THEN** the details say "verified: official source" and link to that source

### Requirement: Embeddable page
The page SHALL work inside an iframe on beat.joinfost.io, fill the iframe's width and height, and be usable at phone width without horizontal scrolling of the page itself. Its address SHALL be under the repo's GitHub Pages site.

#### Scenario: Phone width
- **WHEN** the page is shown in a 390px-wide iframe
- **THEN** filters wrap onto several lines and the table scrolls inside its own area
