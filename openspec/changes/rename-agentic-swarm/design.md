# Design

## Context

`THEMES.aig` holds the name and `MOTIFS.aig` draws the dot grid. File names and alt text are built from the name. Drafts are stored in the browser under the key `aig`.

## Goals / Non-Goals

**Goals:** the new name and motif, with old drafts still loading.

**Non-Goals:** the email header, logo and default thumbnail, which are made elsewhere.

## Decisions

1. **The key stays `aig`.** Renaming it would lose drafts kept in browsers.
2. **The motif is drawn from a formula,** with no random numbers, so every browser makes the same file. It has 24 agents, larger than in the email header, as a thumbnail is often seen small.

## Risks / Trade-offs

- **The branding canvas still shows the dot grid** until it is updated separately. → That is a task in `add-monthly-card-editions`.

## Migration Plan

Merging publishes it. Reverting the merge brings back the old name and motif.
