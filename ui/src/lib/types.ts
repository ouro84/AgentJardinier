// Shapes of the FastAPI payloads the UI reads (contract locked in the M3
// grilling, 2026-11-20). Field names mirror the API: English code, the
// domain words stay French (glossaire fait loi).

export type SourceSeuil = "plante" | "piece" | "defaut";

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
  lumiere: string;
  groupe: string;
  arrosage: string;
  saisonnalite: string;
  arrosage_frequence_jours: number;
  exigences: Exigences;
  resolved: { air_sec: number; air_humide: number; froid: number; chaud: number };
  etats: { ids: string[]; labels: string[] };
  declarations: Record<string, DeclarationParType | null>;
  retards: Retard[];
  conseil: ConseilPlante | null;
}

export interface Piece {
  entity_id: string;
  label: string;
  measures: { temperature: number | null; humidity: number | null };
  last_snapshot: string | null;
  measured: boolean;
  // The room's own thresholds, before any plant override: what an empty
  // threshold in the form inherits.
  seuils: { air_sec: number; air_humide: number; froid: number; chaud: number };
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

export interface SollicitationJournal {
  id: number;
  type: string;
  plante: string | null;
  texte: string;
  envoyee_le: string;
  notation: { pertinent: boolean; rated_at: string } | null;
}

export interface Journal {
  generated_at: string;
  sollicitations: SollicitationJournal[];
  stats: {
    notees: number;
    pertinents: number;
    part_pertinents: number | null;
    proactives_ce_mois: number;
  };
}

export interface PlantInput {
  nom: string;
  espece: string;
  piece: string;
  exigences: Partial<Record<"air_sec" | "air_humide" | "froid" | "chaud", number>>;
  lumiere: string;
  groupe: string;
  arrosage: string;
  saisonnalite: string;
  pot?: string;
  note?: string;
  emplacement?: string;
  pot_matiere?: "terracotta" | "ceramique" | "plastique" | "reserve_eau";
  date_acquisition?: string;
  substrat?: string;
  humidite_cible?: number;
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
