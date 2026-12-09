// Style of the species illustrations, per device (aquarelle / photo).

"use client";

import { memoriserStyle, STYLES_IMAGE, useStyleImages } from "@/lib/styleImages";

export function SelecteurStyle() {
  const style = useStyleImages();
  return (
    <div className="selecteur-style" role="group" aria-label="Style des images">
      <span>Style des images</span>
      <div>
        {STYLES_IMAGE.map((s) => (
          <button
            type="button"
            key={s.valeur}
            className="puce"
            aria-pressed={style === s.valeur}
            onClick={() => memoriserStyle(s.valeur)}
          >
            {s.libelle}
          </button>
        ))}
      </div>
    </div>
  );
}
