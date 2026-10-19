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
- **Text-extraction note:** the PDF is a page scan with an invisible BHL OCR text layer whose font subset numbers glyphs its own way (A–Z = CID 0x03…, a–z = CID 0x1D…, punctuation and digits from 0x37), so plain extraction returns a substitution cipher. `scripts/lit/decode_mycotaxon.py` decodes it exactly from glyph ids (method and full table in its docstring); local `literature/text/` stores the decoded text.
- **Local copy incomplete:** the BHL PDF has 28 pages for a 44-page article. Printed pp. 136–152 are absent (pdf-page 11 = p. 135, pdf-page 13 = p. 154): the end of *L. deterrimus*, the full accounts of *L. fennoscandicus*, *L. porninsis* and *L. quieticolor*, and most of *L. salmonicolor*. Statements on those species below come from the key only.

## Key results (decoded text; printed pages)
- Key couplets (p. 127): *L. deliciosus* = species "occurring on neutral to calcareous soil"; *L. quieticolor* = the species growing on acid soil.
- *L. deliciosus* habitat (p. 132): "On neutral to calcareous soils, forming ectomycorrhizae with *Pinus* species"; widespread in Europe, Turkey, Morocco, "certainly not the most common species in central and eastern Europe" (there: *L. deterrimus*).
- *L. sanguifluus* (p. 154): with *Pinus*, calcareous soils, rather thermophilous, September–November (December in southern Europe).
- *L. semisanguifluus* (p. 158): with *Pinus*, rich calcareous soils, September–November.
- *L. vinosus* (p. 162): with *Pinus*, calcareous soils "but presumably less strictly than *L. sanguifluus*", mainly late autumn; more southern Mediterranean distribution.
- *L. cyanopus* (p. 130): with *P. halepensis* in Mediterranean garrigue, calcareous soil; Catalan collection Vall-llobrega (Baix Empordà), 100 m, 18.11.2002.
- *L. salmonicolor* (*Abies*), *L. deterrimus* and *L. fennoscandicus* (*Picea*): not pine associates (key, pp. 126–127).
- Spanish collections examined (p. 134) include *L. deliciosus* from Sant Hilari Sacalm, Montnegre and near Lloret de Mar (Mediterranean vegetation with *Pinus* and *Quercus ilex*, 134 m), and Aracena (*P. pinaster*, *P. pinea*); *L. vinosus* from Sant Hilari Sacalm, the coast (3 m) and Aracena. Place names normalised; the OCR text reads "St Hilary Sacalm", "Montenegre mountain", "Lloretta del Mar".

## Relevance for the model
- Soil pH within ~5–8 is probably a weak discriminator across the complex; the real unknown is strongly acid (<5) vs calcareous [INF].
- Acid-sand Iberian "*L. deliciosus*" (e.g. [taye2016funeco](taye2016funeco.md), [buntgen2015funeco](buntgen2015funeco.md)) may include *L. quieticolor* — a plausible explanation for the acidity–yield association [INF].
- Species phenology differs (vinosus late autumn) → composition shifts through the season and towards the coast.

## Caveats and inconsistencies
- Habitat statements are qualitative (no measured pH ranges).
- Decoding is exact (glyph ids, since 2026-10-19); the remaining errors are in the BHL OCR layer itself (e.g. "Hasirat" for *Habitat*, "carigue" for *garrigue*).
- **Key dot-leader lines are unrecoverable from the text layer.** On pp. 126–127 (pdf-pages 2–3) the last line of about ten couplet leads (the line carrying the leader dots) is OCR garbage, e.g. couplet 3 (*L. cyanopus*) and couplet 9 (*L. deliciosus*). The target species or couplet number usually survives at the end of the line, but not always (couplet 7, second lead). Read these lines from the page image. Re-OCR of the scan with tesseract recovered only about half of these lines (tested 2026-10-19), so it is not automated.

## Data availability
Herbarium collections (GENT and others) listed in the paper.
