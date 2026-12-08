// The visual reading of a plant's État (DA v3): the priority État picks the
// pill hue and the miniature's leaf tint; no État = "dans la zone".

import type { Plante } from "./types";

export const PRIORITE_ETAT = ["air_sec", "air_humide", "froid", "chaud"] as const;

export type TeinteEtat = "ok" | (typeof PRIORITE_ETAT)[number];

const FEUILLES: Record<TeinteEtat, string> = {
  ok: "var(--accent)",
  air_sec: "var(--ambre)",
  air_humide: "var(--teal)",
  froid: "var(--bleu)",
  chaud: "var(--orange)",
};

export function etatPlante(plante: Plante): { teinte: TeinteEtat; libelle: string; feuille: string } {
  const id = PRIORITE_ETAT.find((e) => plante.etats.ids.includes(e));
  // Forecast States (ADR 0014) borrow a hue: frost reads cold, wind and
  // storm read as a warning.
  const prevu: TeinteEtat | undefined = plante.etats.ids.includes("gel_prevu")
    ? "froid"
    : plante.etats.ids.some((e) => e === "vent_fort" || e === "orage_grele")
      ? "chaud"
      : undefined;
  const teinte: TeinteEtat = id ?? prevu ?? "ok";
  const libelle =
    plante.etats.labels.length === 0
      ? "Dans la zone"
      : plante.etats.labels
          .map((mot, i) => (i === 0 ? mot.charAt(0).toUpperCase() + mot.slice(1) : mot))
          .join(" · ");
  return { teinte, libelle, feuille: FEUILLES[teinte] };
}

// The Déclaration families share a hue: water (arrosage), feed (engrais),
// structure (rempotage, taille, bouturage).
export function familleSoin(type: string): "arrosage" | "engrais" | "structure" {
  if (type === "arrosage") return "arrosage";
  if (type === "engrais") return "engrais";
  return "structure";
}

export const TYPES_DECLARATION = ["arrosage", "rempotage", "taille", "bouturage", "engrais"] as const;

export const SAISONS: Record<string, { titre: string; detail: string }> = {
  repos: { titre: "Repos végétatif", detail: "Arrosages espacés, pas d'engrais." },
  transition: { titre: "Transition", detail: "Les arrosages commencent à s'espacer." },
  croissance: { titre: "Croissance", detail: "Arrosages rapprochés, engrais en saison." },
};

export const MOTS_ACTIONS: Record<string, string> = {
  rempotage: "Rempotage",
  taille: "Taille",
  bouturage: "Bouturage",
};
