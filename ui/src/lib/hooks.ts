// Shared screen hook: the auth gate (E1) + one payload fetch with the
// three planche states (loading / error / data).

"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { apiFetch } from "./api";
import { estAuthentifie } from "./auth";

export function useEcran<T>(chemin: string) {
  const router = useRouter();
  const [donnees, setDonnees] = useState<T | null>(null);
  const [erreur, setErreur] = useState<string | null>(null);
  const [chargement, setChargement] = useState(true);

  useEffect(() => {
    if (!estAuthentifie()) {
      router.replace("/connexion");
      return;
    }
    let vivant = true;
    apiFetch<T>(chemin)
      .then((corps) => {
        if (vivant) {
          setDonnees(corps);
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
  }, [chemin, router]);

  return { donnees, erreur, chargement };
}
