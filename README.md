# fost-beat

Embeds and tools for the [FOSTBeat](https://beat.joinfost.io) blog, served with GitHub Pages
from the `main` branch. Each project lives in its own folder.

| Folder | What it is |
|---|---|
| [`prediction-trackers/`](prediction-trackers/) | Prediction trackers: AI-assisted evidence gathering from Strapi ideas, editor review in Google Sheets, and an embeddable probability page |
| [`moratorium-tracker/`](moratorium-tracker/) | Data centre moratorium tracker: live Leaflet map for the blog, hourly location lookups, and the n8n workflow that fills the tracker sheet |
| [`api-legislation-tracker/`](api-legislation-tracker/) | API legislation tracker: laws, regulations and standards worldwide that mandate APIs, machine-readable formats or data interoperability. n8n workflow with Claude Haiku 5.5, Google Sheet, and an embeddable sortable table |
| [`blog-blocks/`](blog-blocks/) | Fill-in-the-fields generator for the FOSTBeat article blocks (Into Action, Key Takeaways, Office Hours, Quote, Pull Quote, Gallery, Event Context); outputs HTML to paste into Strapi. Live at https://mgboydcom.github.io/fost-beat/blog-blocks/ |

`moratorium-map.html` at the top level only redirects to
`moratorium-tracker/moratorium-map.html`, so iframes that use the old address keep working.

## OpenSpec

The repo uses [OpenSpec](https://github.com/Fission-AI/OpenSpec) for spec-driven changes.
Specs live in `openspec/`, and the agent skills in `.agents/skills/` (linked from
`.claude/skills/`). In Claude Code, use `/openspec-explore`, `/openspec-propose`,
`/openspec-apply-change`, `/openspec-sync-specs` and `/openspec-archive-change`.

The skills call the `openspec` CLI, so cloud environments need it in their setup script:

```bash
npm install -g @fission-ai/openspec
```
