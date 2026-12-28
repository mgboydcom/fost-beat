# Spec Delta

## MODIFIED Requirements

### Requirement: Five newsletter looks
Both images SHALL offer The Drum, Ctrl+Alt+Own, Open Tech FTW!, The Agentic Swarm and Soirée. Choosing one SHALL apply that newsletter's background, text and accent colours, motif, FOSTBeat logo version, cadence label and typeface as defined in the branding canvas: Soirée set in Inter, the others with Outfit headlines.

#### Scenario: The Drum thumbnail
- **WHEN** the ME chooses The Drum for a post thumbnail
- **THEN** the image has the navy background, the red-to-orange beat bars, the dark-background FOSTBeat logo and an orange WEEKLY label

#### Scenario: Soirée banner
- **WHEN** the ME chooses Soirée for an in-email banner
- **THEN** the image has the Electric Blue background, white text set in Inter and a white READ ON FOSTBEAT button

#### Scenario: The Agentic Swarm thumbnail
- **WHEN** the ME chooses The Agentic Swarm for a post thumbnail
- **THEN** the image has the purple background, three arms of white and lavender agents turning in to one centre at the top right, and the name "The Agentic Swarm"

### Requirement: In-email banner fields
The in-email banner SHALL be 1200×600 and show "<NEWSLETTER> · <CATEGORY>", the headline, the standfirst, a button whose text the ME can edit (starting as "READ ON FOSTBEAT →"), and the photo in the 520×488 space on the right.

#### Scenario: Category label
- **WHEN** the ME enters the category "AI and APIs" for The Agentic Swarm
- **THEN** the banner's label reads "THE AGENTIC SWARM · AI AND APIS"

#### Scenario: No photo yet
- **WHEN** no photo has been chosen
- **THEN** the photo space shows the newsletter's dashed placeholder, and the tool notes that the banner has no photo
