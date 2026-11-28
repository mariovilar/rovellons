---
key: morera2024cora
title: "Species-specific biomass dataset of fungal fruiting bodies of Mediterranean forest ecosystems"
authors: "Morera A., Ponce Á., Martínez de Aragón J., Bonet J.A., de-Miguel S."
year: 2024
venue: "CORA. Repositori de Dades de Recerca, v1.0"
doi: "10.34810/data1293"
type: dataset
in_corpus: true
read: full-text
evidence: DATA
scope: mixed
region: "Catalonia – 132 plots (pine and holm oak), 1995–2023"
topics: [data, taxonomy]
match: ["Morera_et_al_2024_Fungal_Biomass"]
access: "open (CC BY 4.0)"
---
# CORA fruiting-body biomass dataset (Morera et al. 2024)

**One-line takeaway.** A per-species table of mean fruit-body mass (836 taxa) — useful for count→biomass conversion, but **not** the plot × week series.

## Design
- Files: `Morera_et_al_2024_Fungal_Biomass.xlsx` (132,178 bytes) and `readme.txt` (6,556 bytes). Licence CC BY 4.0.
- Readme: built from a network of 132 plots (pine and holm oak), weekly collection June–December, 1995–2023; >300,000 fruit bodies weighed fresh and dry; mean biomass per species estimated.
- Spreadsheet: one sheet, 836 rows × 23 columns (taxonomy per Index Fungorum; mean fresh and dry mass per fruit body with SD and \(n\); fresh/dry ratio; humidity %; lifestyle per FungalTraits). **No plot ID, date, coordinates or yields.**
- Related data descriptor "submitted for review to Scientific Data" (status not verified).

## Key results [DATA]
- *L. deliciosus*: 31.11 g fresh (SD 18.61, \(n = 3378\)); 3.65 g dry (\(n = 2238\)); fresh/dry 8.53.
- *L. sanguifluus*: 23.27 g fresh (SD 12.72, \(n = 3181\)); 3.29 g dry (\(n = 2395\)); fresh/dry 7.06.
- *L. semisanguifluus*: 16.82 g fresh (SD 14.50, \(n = 100\)); 1.99 g dry.
- *L. deterrimus*: 23.42 g fresh (\(n = 111\)) — suspicious in a pine/holm-oak network (possible misidentification) [INF].
- *L. vinosus*, *L. quieticolor*, *L. salmonicolor*: not listed.

## Relevance for the model
- Convert citizen-science counts to fresh biomass (1 kg ≈ 32 *L. deliciosus* or ≈ 43 *L. sanguifluus*) [INF].
- Sample sizes suggest *L. deliciosus* and *L. sanguifluus* are similarly represented in the network [INF].

## Caveats and inconsistencies
- Abstract says >350,000 fruit bodies; methods >300,000. DataCite lists a 222,319-byte TSV export.

## Data availability
Public, CC BY 4.0 (doi:10.34810/data1293). Store a local copy under `data/raw/cora/`.
