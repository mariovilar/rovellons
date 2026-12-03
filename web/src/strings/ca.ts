// All user-facing copy (Catalan). Components import from here; no literal copy elsewhere.

// The approved sentence of /sobre ("Què és"), also the map key's share note (AR P1-4).
const NOT_PROBABILITY = "No és la probabilitat de trobar-ne.";

// The historical plate on /troballes: its Wikimedia Commons file page (public domain,
// {{PD-old-100}}; web/public/plates/sowerby-1797-t202-lactarius-deliciosus.provenance.md).
const PLATE_HREF =
  "https://commons.wikimedia.org/wiki/File:Coloured_Figures_of_English_Fungi_or_Mushrooms_-_t._202.png";

// The plate's credit in parts, shared by its caption and the /sobre credits, so the work title
// and the Latin binomial can be set in italic (src/ui/PlateCredit.tsx). Reads: "James Sowerby,
// Coloured Figures of English Fungi or Mushrooms, làmina 202 (1797), com a Agaricus deliciosus".
// Observer-day counts with the right number: "1 dia", "0 dies", "3 dies".
const days = (n: number) => (n === 1 ? "1 dia" : `${n} dies`);

const PLATE_CREDIT = {
  author: "James Sowerby",
  work: "Coloured Figures of English Fungi or Mushrooms",
  plate: "làmina 202 (1797)",
  as: "com a",
  binomial: "Agaricus deliciosus",
};

export const ca = {
  notProbability: NOT_PROBABILITY,
  plate: PLATE_CREDIT,
  site: {
    name: "Rovellons",
    description: "Previsió setmanal de la brotada de rovellons a Catalunya.",
    // The public origin, for absolute og:image URLs, and as printed on the share images.
    origin: "https://rovellons.vercel.app",
    host: "rovellons.vercel.app",
    // The project's contact address (owner, 2026-12-03), also in the docs, README and CITATION.cff.
    contact: "mario@vilar.dev",
  },
  // Share images (og:image, 1200 × 630; web/scripts/og-images.mjs). New 2026-12-03, owner to
  // approve: the alt text. Titles and subtitles reuse approved copy.
  og: {
    alt: "Pintura d'un bosc de pins i roures a la tardor, amb un grup de rovellons entre la molsa i les fulles.",
  },
  errors: {
    bundle: "No s'han pogut carregar les dades de la previsió. Torna-ho a provar d'aquí a una estona.",
    season: "No s'han pogut carregar les dades d'aquesta temporada. Torna-ho a provar d'aquí a una estona.",
    webgl:
      "Aquest navegador no pot dibuixar el mapa (cal WebGL). Prova-ho amb un altre navegador o dispositiu.",
    notFoundTitle: "No hem trobat aquesta pàgina",
    notFound: "Potser l'adreça no és correcta, o la pàgina encara no existeix.",
    pageTitle: "Alguna cosa ha fallat",
    page: "No s'ha pogut mostrar aquesta pàgina.",
    retry: "Torna-ho a provar",
    backToMap: "Torna al mapa",
  },
  dates: {
    unknown: "data desconeguda",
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
    // The arrows are drawn as icons beside the word (AR P3-1).
    prev: "setmana",
    next: "setmana",
    prevLabel: "Setmana anterior",
    nextLabel: "Setmana següent",
    season: "Temporada",
    seasonSpan: (season: number) => `${season}–${season + 1}`,
    labelLoading: "Carregant…",
    outsideWindow: "Fora de la finestra avaluada (setembre–desembre)",
    // New in the 2026-11-20 redesign (labels for the season profile; owner to approve).
    profile: (season: number) =>
      `Perfil de la temporada ${season}–${season + 1}: quina part de les cel·les cau en cada nivell, setmana a setmana.`,
    // Month initials under the season profile, August first (the season starts in August).
    monthInitials: ["A", "S", "O", "N", "D", "G", "F", "M", "A", "M", "J", "J"],
  },
  legend: {
    title: "Nivell de previsió",
    outside: "Fora de l'àrea d'aplicabilitat del model",
    // New in the 2026-11-20 redesign (labels for the key's new elements; owner to approve).
    unit: "Registres de rovellons esperats de cada 100 registres de bolets.",
    range: (lo: string, hi: string) => `${lo}–${hi}%`,
    above: (lo: string) => `${lo}% o més`,
    noForest: "Sense hexàgon: fora del bosc estudiat, sense previsió",
    // ADR-0026: zoomed in, only the conifer forest of a cell takes its colour.
    forest:
      "Amb el mapa ampliat, el color cobreix només el bosc de coníferes; la previsió és la mateixa per a tota la cel·la",
    more: "Com es calcula",
    toggleShort: "Notes",
    toggle: "Notes de la llegenda",
  },
  share: (x: string, lo: string, hi: string) =>
    `De cada 100 registres de bolets en aquesta zona i setmana, se n'esperen ${x} de rovellons (interval del 95%: ${lo}–${hi}).`,
  push: {
    rain: {
      up: "Pluja dels últims 28 dies per sobre del normal en aquesta zona",
      down: "Pluja dels últims 28 dies per sota del normal en aquesta zona",
    },
    october: {
      up: "Pluja d'octubre per sobre del normal",
      down: "Pluja d'octubre per sota del normal",
    },
    tmax: {
      up: "Màximes de les dues últimes setmanes més altes que de costum",
      down: "Màximes de les dues últimes setmanes més baixes que de costum",
    },
    tmin: {
      up: "Mínimes de les dues últimes setmanes més altes que de costum",
      down: "Mínimes de les dues últimes setmanes més baixes que de costum",
    },
  },
  finds: {
    week: (pres: number, bg: number) =>
      `Aquesta setmana: ${days(pres)} amb rovellons de ${days(bg)} amb registres de bolets.`,
    none: "Aquesta setmana no hi ha cap registre de bolets en aquesta zona.",
    total: (pres: number, bg: number) =>
      `En totes les temporades: ${days(pres)} amb rovellons de ${days(bg)} amb registres de bolets. Els registres segueixen on va la gent, no només on n'hi ha més.`,
    // The map's "pres/bg" label, on hover (desktop only; the cell panel says it in full).
    label: (pres: number, bg: number) => `${days(pres)} amb rovellons de ${days(bg)} amb registres de bolets`,
  },
  outsideAoa:
    "Les condicions d'aquesta setmana s'allunyen de les de l'entrenament: la previsió és poc fiable.",
  panel: {
    title: "Cel·la seleccionada",
    close: "Tanca el panell de la cel·la",
    loadingDetail: "Carregant el detall…",
    errorDetail:
      "No s'ha pogut carregar el detall d'aquesta cel·la (interval i causes). Torna-ho a provar d'aquí a una estona.",
    errorSeason:
      "No s'han pogut carregar les dades d'aquesta cel·la. Torna-ho a provar d'aquí a una estona.",
    pushTitle: "Què hi influeix aquesta setmana",
    chartTitle: "Previsió durant la temporada",
    chartLabel: (season: number, week: string, x: string, min: string, max: string) =>
      `Gràfic de línia: previsió setmanal de la temporada ${season}–${season + 1} en aquesta cel·la, entre ${min}% i ${max}%. La setmana del ${week} és al ${x}%.`,
    chartMarker: "Setmana seleccionada",
    // New in the 2026-11-20 redesign (the chart's notes; owner to approve).
    chartInterval: "interval del 95%",
    chartRecords: "setmanes amb registres de bolets",
    chartFinds: "amb rovellons",
    chartAbove: "Per sobre de l'escala del gràfic",
    // The chart's tooltip (2026-11-28): the week's value, with its 95% interval once the detail
    // file is in, e.g. "8,8% (5,0–15,0%)".
    chartTipValue: (x: string, lo: string, hi: string) => `${x}% (${lo}–${hi}%)`,
    chartTipValueOnly: (x: string) => `${x}%`,
  },
  nearby: {
    button: "A prop meu",
    pick: "Tria un punt al mapa",
    pickHint: "Toca el mapa per triar un punt.",
    locating: "Buscant la teva ubicació…",
    fallback: "No tenim la teva ubicació: toca el mapa per triar un punt",
    privacy: "La teva ubicació no surt del navegador.",
    title: "Les millors zones a prop",
    close: "Tanca «A prop meu» i oblida el punt",
    radius: "Radi de cerca",
    km: (n: number) => `${n} km`,
    distance: (d: string) => `a ${d} km`,
    rank: (n: number) => `${n}.`,
    results: "Zones amb la previsió més alta dins del radi",
    loading: "Calculant…",
    empty:
      "No hi ha cap zona de bosc dins d'aquest radi amb una previsió fiable aquesta setmana.",
  },
  status: {
    updated: (date: string) => `Actualitzat: ${date}`,
    // The Open-Meteo part only when the newest temperature days were filled (ADR-0024).
    dataThrough: (xema: string, era5land: string, fill?: string | null) =>
      `Dades fins a: XEMA ${xema}, ERA5-Land ${era5land}${fill ? `, Open-Meteo ${fill}` : ""}`,
  },
  nav: {
    label: "Navegació principal",
    map: "Mapa",
    finds: "Troballes",
    about: "Sobre",
    docs: "Documentació",
    // The docs are in English: shown after "Documentació" (the link also has hreflang="en").
    docsLang: "(en anglès)",
    home: "Rovellons, inici",
    menuOpen: "Obre el menú",
    menuClose: "Tanca el menú",
  },
  // The header's light/dark toggle: its label names the action, as the docs' toggle does.
  theme: {
    toDark: "Canvia a mode fosc",
    toLight: "Canvia a mode clar",
  },
  findings: {
    title: "Troballes",
    heading: "El que sabem fins ara",
    intro: "Què hem comprovat amb les dades, què hem trobat i què només és una lectura nostra.",
    groups: {
      hypothesis: "Hipòtesis contrastades",
      finding: "El que hem trobat",
      conjecture: "Conjectures (no comprovades)",
    },
    conjectureIntro: "Lectures nostres que encaixen amb les dades però que no hem posat a prova.",
    forYou: "Què vol dir per a tu:",
    source: "Font",
    sourceLabel: (title: string) => `Font: ${title}`,
    status: {
      supported: "Confirmada",
      "not-supported": "No confirmada",
      inconclusive: "No concloent",
      open: "Pendent",
      "in-progress": "En curs",
      retired: "Retirada",
    },
    evidence: {
      "[DATA]": "Dades pròpies",
      "[INF]": "Conjectura",
      "[PR-FT]": "Article revisat",
      "[PR-SUPP]": "Article revisat",
      "[PR-ABS]": "Article revisat",
      "[THESIS]": "Tesi",
      "[INST]": "Institucional",
      "[GUIDE]": "Guia",
      "[ANEC]": "Anècdota",
    },
    // New labels for the redesign (Task 4, awaiting the owner's approval): the register summary
    // at the top of the page and the historical plate's caption.
    register: "Registre d'hipòtesis",
    plate: {
      name: "Lactarius deliciosus",
      alt: "Làmina antiga en color: quatre rovellons de barret ataronjat i zonat, un d'ells tallat pel mig.",
      // Caption: PLATE_CREDIT's parts (src/ui/PlateCredit.tsx sets the work in italic and the
      // binomial in the `latin` italic), then this ending.
      creditEnd: ". Domini públic.",
      sourceLabel: "Font de la làmina (Wikimedia Commons)",
      href: PLATE_HREF,
    },
  },
  about: {
    title: "Sobre",
    heading: "Sobre aquesta previsió",
    whatHeading: "Què és",
    what: `Un indicador setmanal, per zones d'uns 5 km², de la proporció esperada de registres de rovellons entre els registres de bolets. ${NOT_PROBABILITY} Surt del model M2.`,
    modelCard: "Fitxa del model",
    limitsHeading: "Límits",
    limits: [
      "Les troballes segueixen on va la gent, no només on n'hi ha més.",
      "Les temporades fins a la 2022–2023 (setmanes fins al juliol del 2023) són dins de les dades d'entrenament.",
      "Només s'ha avaluat la finestra de setembre a desembre.",
      "La previsió no dona quilos per hectàrea (kg/ha).",
    ],
    disclaimersHeading: "Advertències",
    disclaimers: [
      "Bona part del bosc és privat: la responsabilitat d'on entres és teva.",
      "Això no és cap consell d'identificació ni de comestibilitat.",
      "Cada hexàgon fa uns 5 km²: no assenyala cap lloc concret.",
    ],
    attributionHeading: "Fonts i crèdits",
    // New 2026-12-03 (owner to approve the wording): the contact row, last on the page.
    contactHeading: "Contacte",
    contactLead: "Dubtes, errors o propostes:",
    gbifText:
      "Registres d'observacions: GBIF.org, amb llicències diverses, entre les quals CC BY-NC 4.0. DOI de cada descàrrega:",
    gbifLoading: "Carregant les referències de GBIF…",
    gbifLabel: "Referències DOI de GBIF",
    // New credit line (Task 4, awaiting the owner's approval) for the plate on /troballes.
    // Read as: lead, PLATE_CREDIT's parts (src/ui/PlateCredit.tsx), end.
    plateCredit: {
      lead: "Làmina de Troballes:",
      end: "; domini públic, via Wikimedia Commons",
      href: PLATE_HREF,
    },
    // Mirrors the bundle's manifest.attribution (contracts/bundle/manifest.schema.json: "Data
    // sources and licences to show on the site"), whose strings are English; GBIF is gbifText.
    // When the bundle adds a source, add its Catalan line here. The basemap lines match the map.
    attribution: [
      {
        text: "Meteorologia: Servei Meteorològic de Catalunya (Meteocat), dades XEMA del portal de dades obertes de la Generalitat de Catalunya, Llicència oberta d'ús d'informació – Catalunya",
        href: "https://web.gencat.cat/ca/generalitat/dades-indicadors/dades-obertes/llicencies",
      },
      {
        text: "Copernicus Climate Change Service, ERA5-Land (Muñoz Sabater 2019, doi:10.24381/cds.68d2bb30), CC BY 4.0",
        href: "https://doi.org/10.24381/cds.68d2bb30",
      },
      {
        text: "Temperatura dels darrers dies: Open-Meteo, model ECMWF IFS HRES 9 km, CC BY 4.0",
        href: "https://open-meteo.com/",
      },
      {
        text: "Àrea d'estudi: divisions administratives de l'Institut Cartogràfic i Geològic de Catalunya (ICGC), CC BY 4.0",
        href: "https://www.icgc.cat/",
      },
      {
        text: "Àrea basimètrica del bosc: variables biofísiques de l'arbrat v1.1, de l'ICGC i el CREAF, CC BY 4.0",
        href: "https://www.creaf.cat/",
      },
      {
        text: "Màscara de bosc: mapa de cobertes del sòl de Catalunya 2024 de l'Institut Cartogràfic i Geològic de Catalunya (ICGC), CC BY 4.0",
        href: "https://www.icgc.cat/ca/Geoinformacio-i-mapes/Mapes/Mapa-de-cobertes-del-sol-de-Catalunya",
      },
      {
        text: "Màscara de bosc fora de Catalunya: generada amb informació del Servei de Monitoratge Terrestre de Copernicus de la Unió Europea (Copernicus Land Monitoring Service), CORINE Land Cover 2018",
        href: "https://land.copernicus.eu/",
      },
      { text: "Mapa base: ICGC (CC BY 4.0)", href: "https://www.icgc.cat/ca/Geoinformacio-i-mapes/Servei-de-Mapa-Base" },
      {
        text: "© OpenMapTiles (mapa base fora de Catalunya i mapa base de reserva)",
        href: "https://www.openmaptiles.org/",
      },
      {
        text: "© col·laboradors d'OpenStreetMap (mapa base fora de Catalunya i mapa base de reserva)",
        href: "https://www.openstreetmap.org/copyright",
      },
      { text: "Mapa base de reserva: OpenFreeMap", href: "https://openfreemap.org" },
    ],
  },
} as const;
