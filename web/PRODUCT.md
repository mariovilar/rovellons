# Product

<!-- impeccable:product-schema 1 -->

> Written 2026-11-20 by the orchestrator for the site redesign, unattended: the owner delegated the redesign ("et deixo 100% al càrrec … triar la direcció") and left. Facts come from the approved design spec (`docs/superpowers/specs/2026-11-13-cloud-forecast-design.md`) and the code; lines marked *(inferred)* are the orchestrator's reading and await the owner's confirmation.

## Platform

web

## Users

- **Foragers in Catalonia** deciding where and when to look for rovellons (*Lactarius* sect. *Deliciosi*) this week. They open it on a phone, often the evening before or the morning of a trip, sometimes outdoors *(inferred: situation)*.
- **Curious readers and naturalists** who want to know what the project has found and how far to trust it (the findings page, `/troballes`).
- **Researchers and technical readers** checking method, evidence and limits (the MkDocs site under `/docs`, in English).

## Product Purpose

A free, static website with a weekly forecast, per ≈5 km² hexagonal cell, of the share of rovellon records among all fungal records, computed by a frozen statistical model (M2) from public weather and GBIF records, from 1997 to the latest week. It also publishes what the project tested and found, each item with an evidence label. Success: a forager understands this week's map in seconds and trusts it exactly as much as it deserves.

## Positioning

Evidence-traced and honest about limits: every claim carries a source and an evidence label, hypotheses are tested against a public register, and the site states what the model cannot say (in-sample training seasons, September–December only evaluated, records follow where people look). No secret spots, no AI at runtime, no accounts.

## Operating Context

- The map page: a weekly slider back to 1997, five fixed bands from "molt baix" to "molt alt" (one scale for every week), cells outside the model's area of applicability greyed out, a cell panel with the share and its interval and the week's pushes, and "A prop meu" (top cells within a radius; the location never leaves the browser).
- `/troballes`: three groups — contrasted hypotheses (status read from the register), own findings, conjectures `[INF]` — each with "Què vol dir per a tu".
- `/sobre`: method in brief, limits, disclaimers, attribution.
- `/docs`: the project's English documentation (MkDocs Material), published as is.

## Capabilities and Constraints

- Static Next.js export (`output: 'export'`), MapLibre GL + deck.gl `H3HexagonLayer`, Tailwind 4; MkDocs Material for `/docs`. No server, no runtime AI, no database.
- Website copy in Catalan only, all strings in `web/src/strings/ca.ts`; `docs/` stays in English. Copy is approved: redesign does not reword factual copy.
- Map: five bands on one fixed scale for all weeks (spec §5.4); outside-applicability cells greyed with a note; records never shown as points, only counts per cell; basemap ICGC context map, grey in light mode and dark tinted warm in dark mode, with OpenFreeMap fallback (Positron, Dark), with attribution.
- Privacy: the location never leaves the browser; no third-party requests beyond the basemap tiles *(inferred: fonts must be self-hosted, not loaded from a font CDN)*.
- Disk space is scarce on the build machine; bundle ≤ 50 MB.

## Brand Commitments

- Name: "Rovellons". Catalan, plain, non-commercial.
- Honesty over persuasion: no hype, no claims beyond the evidence (AGENTS.md evidence rules).

## Evidence on Hand

- Real forecast bundle (1997–2026) and the curated findings (`web/content/findings.ca.json`).
- No photographs or illustrations of the subject in the repository; any imagery must be authored or sourced with a licence and provenance.

## Product Principles

1. Truth first: the design never makes the forecast look more precise or certain than it is.
2. This week, at a glance: the current week's map is the product; everything else supports reading it.
3. One place, three depths: map (act), findings (understand), docs (verify) feel like one site.
4. Works outdoors on a phone *(inferred)*.

## Accessibility & Inclusion

WCAG AA contrast; band colours distinguishable without relying on hue alone (monotone lightness); keyboard access; reduced motion respected.
