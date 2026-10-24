"""Target taxa (ADR-0007) and the lichenized classes left out of the background."""

# GBIF backbone usage keys, matched on 2026-10-24 with /v1/species/match (all EXACT, ACCEPTED).
# A taxonKey predicate also returns synonyms and infraspecific taxa.
# Pine-associated species of sect. Deliciosi (docs/research/taxonomy-hosts.md).
DELICIOSI_PINE: dict[str, int] = {
    "Lactarius deliciosus": 5248629,
    "Lactarius sanguifluus": 5248648,
    "Lactarius semisanguifluus": 5248649,
    "Lactarius vinosus": 5462971,
    "Lactarius quieticolor": 5248728,
    "Lactarius cyanopus": 5463082,
}
# Excluded by ADR-0007 (Abies/Picea associates): L. salmonicolor 5248788,
# L. deterrimus 7925734, L. fennoscandicus 5463476.

FUNGI_KINGDOM_KEY = 5

# Classes treated as lichenized and dropped from the target-group background [INF].
# Lichenized lineages inside other classes (e.g. Verrucariales in Eurotiomycetes) stay in;
# the diagnostics report what lichen datasets leave behind after this filter.
LICHENIZED_CLASSES: frozenset[str] = frozenset(
    {
        "Arthoniomycetes",
        "Candelariomycetes",
        "Coniocybomycetes",
        "Lecanoromycetes",
        "Lichinomycetes",
    }
)
