// All user-facing copy (Catalan). Components import from here; no literal copy elsewhere.
export const ca = {
  site: {
    name: "Rovellons",
    description: "Previsió setmanal de la brotada de rovellons a Catalunya.",
  },
  errors: {
    bundle: "No s'han pogut carregar les dades de la previsió. Torna-ho a provar d'aquí a una estona.",
    season: "No s'han pogut carregar les dades d'aquesta temporada. Torna-ho a provar d'aquí a una estona.",
  },
  bands: ["molt baix", "baix", "mitjà", "alt", "molt alt"],
  weekLabels: {
    training: "Temporada d'entrenament (dins la mostra)",
    test: "Temporada de prova (avaluada un cop)",
    live: "En directe",
    retro: "Calculada després de la setmana",
  },
  map: {
    label: "Mapa de la previsió per cel·la",
    loading: "Carregant les dades de la previsió…",
    attribution: {
      icgc: [
        {
          text: "Mapa base: ICGC (CC BY 4.0)",
          href: "https://www.icgc.cat/ca/Geoinformacio-i-mapes/Servei-de-Mapa-Base",
        },
        {
          text: "fora de Catalunya: © OpenMapTiles © col·laboradors d'OpenStreetMap",
          href: "https://www.openstreetmap.org/copyright",
        },
      ],
      openfreemap: [
        { text: "Mapa base: OpenFreeMap", href: "https://openfreemap.org" },
        { text: "© OpenMapTiles", href: "https://www.openmaptiles.org/" },
        {
          text: "© col·laboradors d'OpenStreetMap",
          href: "https://www.openstreetmap.org/copyright",
        },
      ],
    },
  },
  week: {
    controls: "Tria de la setmana",
    slider: "Setmana",
    weekOf: (date: string) => `Setmana del ${date}`,
    prev: "◀ setmana",
    next: "setmana ▶",
    prevLabel: "Setmana anterior",
    nextLabel: "Setmana següent",
    season: "Temporada",
    seasonSpan: (season: number) => `${season}–${season + 1}`,
    labelLoading: "Carregant…",
    outsideWindow: "Fora de la finestra avaluada (setembre–desembre)",
  },
  legend: {
    title: "Nivell de previsió",
    outside: "Fora de l'àrea d'aplicabilitat del model",
  },
  status: {
    updated: (date: string) => `Actualitzat: ${date}`,
    dataThrough: (xema: string, era5land: string) =>
      `Dades fins a: XEMA ${xema}, ERA5-Land ${era5land}`,
  },
} as const;
