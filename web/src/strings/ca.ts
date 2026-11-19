// All user-facing copy (Catalan). Components import from here; no literal copy elsewhere.
export const ca = {
  site: {
    name: "Rovellons",
    description: "Previsió setmanal de la brotada de rovellons a Catalunya.",
  },
  errors: {
    bundle: "No s'han pogut carregar les dades de la previsió. Torna-ho a provar d'aquí a una estona.",
  },
  bands: ["molt baix", "baix", "mitjà", "alt", "molt alt"],
  weekLabels: {
    training: "Temporada d'entrenament (dins la mostra)",
    test: "Temporada de prova (avaluada un cop)",
    live: "En directe",
    retro: "Calculada després de la setmana",
  },
} as const;
