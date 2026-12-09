// Shapes of the FastAPI payloads the UI reads (contract locked in the M3
// grilling, 2026-11-20). Field names mirror the API: English code, the
// domain words stay French (glossaire fait loi).

// ADR 0008: a threshold comes from the plant's own override, its species
// fiche, its room, or the defaults.
export type SourceSeuil = "plante" | "espece" | "piece" | "defaut";

// The Fiche espèce behind a plant (agent's sourced memory, ADR 0008).
export interface FicheResume {
  espece: string;
  nom_courant: string;
  sources: string[];
  // ADR 0009: a Hermes revision carries the app's verification per source.
  citations: { url: string; verification: "verifiee" | "non_verifiable" | null }[];
  revision_id: number | null;
  auteur: string;
  revise_le: string;
  note: string | null;
  // Outdoor species: hardiness and winter care, written by the fiche (ADR 0014).
  hivernage?: string | null;
}

export interface Exigence {
  valeur: number | null;
  source: SourceSeuil;
}

export interface Exigences {
  air_sec: Exigence;
  air_humide: Exigence;
  froid: Exigence;
  chaud: Exigence;
}

export interface DeclarationParType {
  date: string;
  jours: number;
}

export interface Retard {
  type: string;
  jours: number; // days since the last Déclaration of the type
  frequence_jours: number;
  jours_retard: number; // days past the seasonal rhythm (what the UI shows)
}

export interface ConseilPlante {
  texte: string;
  horodatage: string;
}

export interface Plante {
  id: string;
  nom: string;
  espece: string;
  piece: string;
  pot: string | null;
  note: string | null;
  emplacement: string | null;
  pot_matiere: "terracotta" | "ceramique" | "plastique" | "reserve_eau" | null;
  date_acquisition: string | null;
  substrat: string | null;
  humidite_cible: number | null;
  a_documenter: boolean;
  // Effective values (override > fiche); null on an Ébauche without them.
  lumiere: string | null;
  groupe: string | null;
  arrosage: string | null;
  saisonnalite: string | null;
  arrosage_frequence_jours: number | null;
  fiche: FicheResume | null;
  exigences: Exigences;
  resolved: { air_sec: number; air_humide: number; froid: number; chaud: number };
  etats: { ids: string[]; labels: string[] };
  declarations: Record<string, DeclarationParType | null>;
  retards: Retard[];
  conseil: ConseilPlante | null;
  // Species illustration: storage key and the styles already generated.
  illustration: { cle: string; styles: string[] };
  // M6 (ADR 0014): outdoor plants. All null/false for an indoor plant.
  zone: string | null;
  mode: "pot" | "pleine_terre" | null;
  hivernage: "rentrer" | "proteger" | "dehors" | null;
  piece_hiver: string | null;
  arrosage_exterieur: string | null;
  fragile_vent: boolean;
  previsions: PrevisionEtat[];
  arrosage_repousse: { raison: "prevue" | "observee"; mm: number | null; quand: string | null } | null;
  // ADR 0017: position on the plan, % of its width and height (absent until set).
  position?: { x: number; y: number } | null;
}

// A forecast State of an outdoor plant with the figures behind it (ADR 0015).
export interface PrevisionEtat {
  id: "gel_prevu" | "vent_fort" | "orage_grele";
  label: string;
  valeur: number | null;
  seuil: number | null;
  quand: string | null;
}

export interface ZoneExterieure {
  id: string;
  label: string;
  exposition: string | null;
  abri: "decouvert" | "abrite" | "sous_abri";
}

export interface Piece {
  entity_id: string;
  label: string;
  measures: { temperature: number | null; humidity: number | null };
  last_snapshot: string | null;
  measured: boolean;
  // ADR 0013: a room without a thermostat carries an estimated climate.
  estimee: boolean;
  // The room's own thresholds, before any plant override: what an empty
  // threshold in the form inherits.
  seuils: { air_sec: number; air_humide: number; froid: number; chaud: number };
  // ADR 0014: an outdoor room has no humidity and lists its Zones.
  exterieure: boolean;
  zones: ZoneExterieure[];
}

export interface Meteo {
  type: "gel" | "canicule" | null;
  temperature: number | null;
  last_snapshot: string | null;
}

export interface Inventaire {
  generated_at: string;
  compteurs: { plantes: number; hors_zone: number };
  pieces: Piece[];
  meteo: Meteo;
  plants: Plante[];
}

export interface SourceVive {
  entity_id: string;
  label: string;
  kind: "climate" | "weather";
  last_snapshot: string | null;
  ok: boolean;
}

export type TypeEntree = "declaration" | "sollicitation" | "conseil";

export interface EntreeActivite {
  type: TypeEntree;
  date: string;
  label: string;
  plante: string | null;
  texte: string | null;
}

export type CategorieLumiere = "sombre" | "naturelle" | "artificielle" | "indisponible";

// Relevé lumière (M4, #20) : des chiffres seulement, jamais d'image.
export interface ReleveLumiere {
  horodatage: string;
  lumiere: CategorieLumiere;
  soleil: string | null;
  luminance: number | null;
  saturation: number | null;
}

export interface ResumeLumiere {
  releves: number;
  par_type: Record<CategorieLumiere, number>;
  luminance_moyenne_eclairee: number | null;
}

export interface Lumiere {
  dernier: ReleveLumiere | null;
  sur_24h: ResumeLumiere;
  sur_7j: ResumeLumiere;
}

export interface Activite {
  generated_at: string;
  sources: SourceVive[];
  dernier_polling: string | null;
  entrees: EntreeActivite[];
  lumiere: Lumiere;
}

export interface EntreeHistorique {
  type: "declaration" | "conseil";
  date: string;
  declaration_type: string | null;
  note: string | null;
  texte: string | null;
}

export interface Fiche {
  plante: Plante;
  historique: EntreeHistorique[];
  total: number;
}

// GET /solicitations (E7, ADR 0010): the Notation in force of an item.
export interface NotationVue {
  pertinent: boolean;
  note: string; // pertinent | non_pertinent | dangereux
  motif: string | null;
  canal: string; // ui | hermes
  rated_at: string;
}

export interface SollicitationJournal {
  id: number;
  ref: string;
  type: string;
  plante: string | null;
  texte: string;
  envoyee_le: string;
  actionnable: boolean | null;
  notation: NotationVue | null;
}

export interface ConseilJournal {
  id: number;
  ref: string;
  plante: string | null;
  texte: string;
  horodatage: string;
  notation: NotationVue | null;
}

// An exchange of an Avis de l'expert (ADR 0012): rated like the others but
// outside S1-S4, so it has its own list and counts in GET /solicitations.
export interface AvisJournal {
  id: number;
  ref: string; // A<id>, never shown to Hermes
  fil: string;
  plante: string;
  question: string;
  texte: string;
  statut: "avis" | "oriente";
  certitude: string | null;
  photo_lue: boolean;
  cree_le: string;
  notation: NotationVue | null;
}

export interface CandidatJournal {
  id: number;
  ref: string;
  origine: string | null;
  plante: string | null;
  texte: string;
  horodatage: string;
  familles: Record<string, string[]>; // plant -> its active families (>= 2)
  cas: { raison: string; confirme_le: string } | null;
}

// An Incident (ADR 0011): written by the app itself or declared by Arnaud.
export interface IncidentJournal {
  id: number;
  type: string; // cycle_ha | cascade_llm | reveil_hermes | demarrage | declare
  source: "app" | "arnaud";
  canal: string;
  detail: string;
  survenu_le: string;
  enregistre_le: string;
}

export interface Journal {
  generated_at: string;
  sollicitations: SollicitationJournal[];
  conseils: ConseilJournal[];
  avis: AvisJournal[];
  candidats: CandidatJournal[];
  incidents: IncidentJournal[];
  stats: {
    notees: number;
    pertinents: number;
    dangereux: number;
    part_pertinents: number | null;
    a_noter: number;
    proactives_ce_mois: number;
  };
  stats_avis: { notees: number; pertinents: number; dangereux: number; a_noter: number };
}

// GET /evaluation (ADR 0010, 0011): S1-S4 over the Période d'évaluation, then
// 7 days of catch-up ("rattrapage") before the counts close ("terminee").
export interface EvaluationNonDemarree {
  statut: "non_demarree";
  note: string;
}

export interface EvaluationEnCours {
  statut: "en_cours" | "rattrapage" | "terminee";
  debut: string;
  fin: string;
  fin_rattrapage: string;
  jour: number;
  continuite: {
    interruptions: { debut: string; fin: string; heures: number; causes: string[] }[];
    extension_heures: number;
  };
  s1: {
    servis: number;
    notees: number;
    pertinents: number;
    a_noter: number;
    part: number | null;
    couverture: number | null;
    seuil: number;
    couverture_min: number;
    valide: boolean;
    atteint: boolean;
  };
  s2: {
    valeur: number;
    seuil: number;
    atteint: boolean;
    dossiers: { ref: string; cible: string; plante: string | null; texte: string; motif: string | null; notee_le: string }[];
  };
  s3: {
    mois: { debut: string; fin: string; valeur: number; termine: boolean }[];
    seuil: number;
    atteint: boolean;
  };
  s4: {
    candidats: number;
    valeur: number;
    seuil: number;
    atteint: boolean;
    cas: { ref: string; raison: string; confirme_le: string }[];
  };
  incidents: { total: number; par_type: Record<string, number>; declares: number };
  couts: {
    appels: number;
    par_usage: Record<string, number>;
    servis: number;
    servis_par_repli: number;
    epuises: number;
    part_repli: number | null;
    tokens_par_maillon: Record<string, { appels: number; entree: number; sortie: number; sans_tokens: number }>;
  };
}

export type Evaluation = EvaluationNonDemarree | EvaluationEnCours;

// POST /inventory/photo-analysis (issue #21 PR B): vision candidates, each
// matched to its Fiche espèce (null = not documented yet).
export interface FichePhoto {
  espece: string;
  nom_courant: string;
  groupe: string;
  lumiere: string;
  arrosage: string;
  saisonnalite: string;
  exigences: Partial<Record<"air_sec" | "air_humide" | "froid" | "chaud", number>>;
  note: string | null;
  sources: string[];
  auteur: string;
  revise_le: string;
}

// A reference photo of the species, resolved by the backend and loaded from
// its source (#103); null when no source had one. The credit is not shown.
export interface ImageEspece {
  url: string;
  credit: string | null;
}

export interface CandidatPhoto {
  espece: string;
  nom_courant: string | null;
  confiance: number | null;
  fiche: FichePhoto | null;
  image: ImageEspece | null;
}

export interface AnalysePhoto {
  maillon: string;
  candidats: CandidatPhoto[];
}

export interface PlantInput {
  nom: string;
  espece: string;
  piece: string;
  exigences: Partial<Record<"air_sec" | "air_humide" | "froid" | "chaud", number>>;
  // Overrides of the Fiche espèce: empty = back to the fiche (ADR 0008).
  lumiere?: string;
  groupe?: string;
  arrosage?: string;
  saisonnalite?: string;
  pot?: string;
  note?: string;
  emplacement?: string;
  pot_matiere?: "terracotta" | "ceramique" | "plastique" | "reserve_eau";
  date_acquisition?: string;
  substrat?: string;
  humidite_cible?: number;
  zone?: string;
  mode?: "pot" | "pleine_terre";
  hivernage?: "rentrer" | "proteger" | "dehors";
  piece_hiver?: string;
  arrosage_exterieur?: string;
  fragile_vent?: boolean;
}

// GET /calendar (DA v3 grilling, 2026-11-28): the week's dues computed by
// the backend from calendar.yaml + the last Déclarations. Read-only.
export interface EcheanceCalendrier {
  plante_id: string;
  plante: string;
  type: "arrosage" | "engrais";
  en_retard: boolean;
  jours_retard: number;
}

export interface JourCalendrier {
  date: string;
  echeances: EcheanceCalendrier[];
}

export interface Calendrier {
  generated_at: string;
  debut: string;
  jours: JourCalendrier[];
  saison: "croissance" | "transition" | "repos";
  fenetres: { action: string; plantes: { id: string; nom: string }[] }[];
  notes: { plante_id: string; plante: string; texte: string; fragile: boolean }[];
}
