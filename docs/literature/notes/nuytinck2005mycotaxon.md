---
key: nuytinck2005mycotaxon
title: "Morphology and taxonomy of the European species in Lactarius sect. Deliciosi (Russulales)"
authors: "Nuytinck J., Verbeken A."
year: 2005
venue: "Mycotaxon 92:125–168"
doi: "10.5962/p.414542"
type: monograph
in_corpus: true
read: full-text
evidence: PR-FT
scope: LAC
region: "Europe (incl. Catalan and Andalusian collections)"
topics: [taxonomy, soil]
match: ["part414542", "p.414542"]
access: "open (BHL)"
text_fix: mycotaxon-glyph-substitution
---
# European *Lactarius* sect. *Deliciosi* (Nuytinck & Verbeken 2005)

**One-line takeaway.** The taxonomic reference places *L. deliciosus* on neutral-to-calcareous soils and only *L. quieticolor* on acid soils — reversing the "silicicolous *L. deliciosus*" claim carried in earlier report versions.

## Design
- Morphological monograph with a key, species descriptions, habitats, distributions and examined collections.
- **Text-extraction note:** the PDF text extracts as a monoalphabetic glyph substitution (lowercase a→U+001D … z→U+0036, uppercase via U+0003…, digits/punctuation shifted +0x1B, `>` = space). Passages below were decoded with a script (`scripts/lit/decode_mycotaxon.py`) and spot-verified. Local `literature/text/` should store the decoded text.

## Key results (decoded text)
- Key couplets: *L. deliciosus* = species "occurring on neutral to calcareous soil"; *L. quieticolor* = species "growing on acidic soil".
- *L. deliciosus* habitat: "On neutral to calcareous soils, forming ectomycorrhizae with *Pinus* species"; widespread in Europe, Turkey, Morocco, "certainly not the most common species in central and eastern Europe" (there: *L. deterrimus*).
- *L. sanguifluus*: with *Pinus*, calcareous soils, rather thermophilous, September–November (December in southern Europe).
- *L. semisanguifluus*: with *Pinus*, rich calcareous soils, September–November.
- *L. vinosus*: with *Pinus*, calcareous soils "but presumably less strictly than *L. sanguifluus*", mainly late autumn; more southern Mediterranean distribution.
- *L. cyanopus*: with *P. halepensis* in Mediterranean garrigue, calcareous soil; Catalan collection Vall-llobrega (Baix Empordà), 100 m, 18.11.2002.
- *L. salmonicolor* (*Abies*), *L. deterrimus* and *L. fennoscandicus* (*Picea*): not pine associates.
- Spanish collections examined include *L. deliciosus* from Sant Hilari Sacalm, Montnegre and near Lloret de Mar (Mediterranean vegetation with *Pinus* and *Quercus ilex*, 134 m), and Aracena (*P. pinaster*, *P. pinea*); *L. vinosus* from Sant Hilari Sacalm, the coast (3 m) and Aracena.

## Relevance for the model
- Soil pH within ~5–8 is probably a weak discriminator across the complex; the real unknown is strongly acid (<5) vs calcareous [INF].
- Acid-sand Iberian "*L. deliciosus*" (e.g. [taye2016funeco](taye2016funeco.md), [buntgen2015funeco](buntgen2015funeco.md)) may include *L. quieticolor* — a plausible explanation for the acidity–yield association [INF].
- Species phenology differs (vinosus late autumn) → composition shifts through the season and towards the coast.

## Caveats and inconsistencies
- Habitat statements are qualitative (no measured pH ranges).
- Decoded text has minor artefacts (e.g. "Habirat", stray "d" for spaces); meaning unaffected.

## Data availability
Herbarium collections (GENT and others) listed in the paper.
