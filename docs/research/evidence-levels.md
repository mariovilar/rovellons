# Evidence levels and citation conventions

Every factual claim in this documentation carries **a source** and **an evidence label**. Findings, inferences, data and anecdote are never mixed silently.

## Evidence labels

| Label | Meaning |
|---|---|
| `[PR-FT]` | Peer-reviewed article, read in full text (nearly all key papers since v2) |
| `[PR-SUPP]` | Peer-reviewed supplementary material, read |
| `[PR-ABS]` | Peer-reviewed article of which only the abstract or metadata was read |
| `[THESIS]` | Master's or PhD thesis, or research report, not peer-reviewed as such |
| `[INST]` | Statement by an institution or a named researcher (CTFC, UdL, Generalitat, MITECO) with no study cited |
| `[GUIDE]` | Field guide, flora, mycological website or dictionary |
| `[ANEC]` | Pickers, press without a source, folk knowledge |
| `[DATA]` | Direct query of a database (GBIF, DataCite, catalogues) |
| `[INF]` | Our own inference or derived calculation — **never a published finding** |

Figure values read from images carry "(visual reading)" and an approximate tolerance.

## Scope tags

| Tag | Meaning |
|---|---|
| `LAC` | Specific to *Lactarius* sect. *Deliciosi* (the group or one of its species) |
| `≈LAC` | The "marketed" group at Poblet, where *Lactarius* is ~80% of fresh weight ([@karavani2018agrformet](../literature/notes/karavani2018agrformet.md), §2) — a reasonable proxy, not identical |
| `AGR` | An aggregate group: total, edible, marketed or mycorrhizal mushrooms |

### "Marketed" and "*Lactarius*" mean different things in different papers

| Paper | "Marketed" group | Scope |
|---|---|---|
| [@karavani2018agrformet](../literature/notes/karavani2018agrformet.md) (Poblet) | 7 species; *Lactarius* = **80%** of fresh weight | ≈LAC |
| [@demiguel2014foreco](../literature/notes/demiguel2014foreco.md) | 19 species incl. *Boletus*, *Cantharellus*, *Hygrophorus*, *Suillus*, *Tricholoma* (Table 2) | AGR |
| [@taye2016funeco](../literature/notes/taye2016funeco.md) (Soria) | *L.* gr. *deliciosus* = 76% of marketed weight | ≈LAC |

| Paper | Species in its "*Lactarius*" group |
|---|---|
| [@bonet2012foreco](../literature/notes/bonet2012foreco.md), [@liu2016foreco](../literature/notes/liu2016foreco.md) (Poblet) | *L. deliciosus*, *L. sanguifluus*, *L. vinosus* |
| [@bonet2004foreco](../literature/notes/bonet2004foreco.md) (Pyrenees) | *L. deliciosus*, *L. sanguifluus*, *L. semisanguifluus* |
| [@martinezpena2012foreco](../literature/notes/martinezpena2012foreco.md) (Soria) | *L. deliciosus*, *L. quieticolor*, *L. sanguifluus* |

## How to cite

- In prose: `[@citekey](../literature/notes/<citekey>.md)` from any page under `docs/<section>/`. The note holds the full reference, DOI, design and page/table locations.
- Sources not in the local corpus are cited by key plus their public URL.
- Put the location (§, Table, Fig., page) next to every number.
- Quotes: at most 15 words, at most one per source.
- An `[INF]` must say what it is derived from (e.g. `[INF: e^0.282]`).
- When a newer reading contradicts an older statement, the old statement is corrected in place and the change is logged in [changelog.md](changelog.md).
