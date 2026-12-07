// Tabs (issue #107): the Journal screen splits by task so it stays short. A
// standard tablist - roving tabindex, arrow keys, Home/End - whose panel the
// caller renders with the ids below. The count says the work left (or, for
// the history, its total), never decoration.

"use client";

import { useEffect } from "react";

export interface Onglet<T extends string> {
  id: T;
  libelle: string;
  compte: number;
}

export const idOnglet = (id: string) => `onglet-${id}`;
export const idPanneau = (id: string) => `panneau-${id}`;

export function Onglets<T extends string>({
  onglets,
  actif,
  onChoisir,
  libelle,
}: {
  onglets: Onglet<T>[];
  actif: T;
  onChoisir: (id: T) => void;
  libelle: string;
}) {
  // On a narrow screen the strip scrolls: the current tab is always brought into view.
  useEffect(() => {
    document.getElementById(idOnglet(actif))?.scrollIntoView({ inline: "nearest", block: "nearest" });
  }, [actif]);

  function toucheClavier(evenement: React.KeyboardEvent, index: number) {
    const dernier = onglets.length - 1;
    const cible =
      evenement.key === "ArrowRight"
        ? (index + 1) % onglets.length
        : evenement.key === "ArrowLeft"
          ? (index + dernier) % onglets.length
          : evenement.key === "Home"
            ? 0
            : evenement.key === "End"
              ? dernier
              : null;
    if (cible === null) return;
    evenement.preventDefault();
    onChoisir(onglets[cible].id);
    document.getElementById(idOnglet(onglets[cible].id))?.focus();
  }

  return (
    <div className="onglets" role="tablist" aria-label={libelle}>
      {onglets.map((onglet, index) => (
        <button
          type="button"
          role="tab"
          className="onglet"
          id={idOnglet(onglet.id)}
          key={onglet.id}
          aria-selected={onglet.id === actif}
          aria-controls={idPanneau(onglet.id)}
          tabIndex={onglet.id === actif ? 0 : -1}
          onClick={() => onChoisir(onglet.id)}
          onKeyDown={(evenement) => toucheClavier(evenement, index)}
        >
          {onglet.libelle}
          <span className="onglet-compte">{onglet.compte}</span>
        </button>
      ))}
    </div>
  );
}
