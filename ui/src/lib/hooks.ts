// Shared screen hook: the auth gate (E1) + one payload fetch with the three
// states (loading / error / data), and a reload that refetches the truth
// from the server (after a Déclaration or a rating).

"use client";

import { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { apiFetch } from "./api";
import { estAuthentifie } from "./auth";

export function useEcran<T>(chemin: string | null) {
  const router = useRouter();
  const [donnees, setDonnees] = useState<T | null>(null);
  const [erreur, setErreur] = useState<string | null>(null);
  const [chargement, setChargement] = useState(chemin !== null);
  const [version, setVersion] = useState(0);

  useEffect(() => {
    if (!estAuthentifie()) {
      router.replace("/connexion");
      return;
    }
    if (chemin === null) return;
    let vivant = true;
    apiFetch<T>(chemin)
      .then((corps) => {
        if (vivant) {
          setDonnees(corps);
          setErreur(null);
          setChargement(false);
        }
      })
      .catch((e: unknown) => {
        if (vivant) {
          setErreur(e instanceof Error ? e.message : "Erreur inconnue");
          setChargement(false);
        }
      });
    return () => {
      vivant = false;
    };
  }, [chemin, router, version]);

  const recharger = useCallback(() => setVersion((v) => v + 1), []);

  return { donnees, erreur, chargement, recharger };
}
