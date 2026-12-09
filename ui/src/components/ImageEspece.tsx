// The generated illustration of a species (aquarelle or photo, chosen per
// device). The image is fetched with the bearer and shown from a blob URL;
// until it exists the caller keeps the built-in SVG.

"use client";

import { useEffect, useState } from "react";
import { apiBlob } from "@/lib/api";
import { styleAffiche, useStyleImages } from "@/lib/styleImages";

const CACHE = new Map<string, string>();

export function useUrlImage(cle: string, style: string | null): string | null {
  const cleCache = `${cle}/${style}`;
  // Blob URLs live in the module cache; this state only triggers the re-render
  // when a fetch lands.
  const [, rafraichir] = useState(0);
  useEffect(() => {
    if (style === null || cle === "" || CACHE.has(cleCache)) return;
    let vivant = true;
    apiBlob(`/illustrations/${cle}/${style}`)
      .then((blob) => {
        CACHE.set(cleCache, URL.createObjectURL(blob));
        if (vivant) rafraichir((n) => n + 1);
      })
      .catch(() => {
        // not ready or unreachable: the SVG stays
      });
    return () => {
      vivant = false;
    };
  }, [cle, style, cleCache]);
  return style === null ? null : (CACHE.get(cleCache) ?? null);
}

/** The image to show for a plant's species, or null while there is none. */
export function useImageEspece(illustration: { cle: string; styles: string[] }): string | null {
  const choisi = useStyleImages();
  const style = styleAffiche(choisi, illustration.styles);
  return useUrlImage(illustration.cle, style);
}
