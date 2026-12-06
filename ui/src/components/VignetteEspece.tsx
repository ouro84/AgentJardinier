// The reference photo of a candidate species (issue #103, PR 2): a square
// thumbnail loaded straight from the source's CDN (nothing is copied here).
// The credit is kept in alt/title, not on screen. No photo, or a photo that
// fails to load: a plant pictogram of the same size, so nothing shifts.

"use client";

import { useState } from "react";
import { Icone } from "./Icone";
import type { ImageEspece } from "@/lib/types";

export function VignetteEspece({ espece, image }: { espece: string; image: ImageEspece | null }) {
  const [echec, setEchec] = useState(false);

  if (image === null || echec) {
    return (
      <span className="vignette vignette--vide" aria-hidden="true">
        <Icone nom="potted_plant" taille={32} />
      </span>
    );
  }
  return (
    <span className="vignette">
      {/* eslint-disable-next-line @next/next/no-img-element -- a third-party CDN thumbnail, never served by the app */}
      <img
        src={image.url}
        alt={image.credit === null ? `Photo de référence de ${espece}` : `Photo de référence de ${espece} — ${image.credit}`}
        title={image.credit ?? undefined}
        loading="lazy"
        referrerPolicy="no-referrer"
        onError={() => setEchec(true)}
      />
    </span>
  );
}
