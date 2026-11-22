// E1 - Authentification (PIN) : le PIN est la valeur du bearer (un seul
// secret, issue #18). Clavier au trait du folio, 4 chiffres, vérification
// directe contre un endpoint authentifié ; échec neutre, pas de compteur.

"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { memoriserToken } from "@/lib/auth";

const LONGUEUR_PIN = 4;

export default function ConnexionPage() {
  const router = useRouter();
  const [code, setCode] = useState("");
  const [erreur, setErreur] = useState<string | null>(null);
  const [verification, setVerification] = useState(false);

  function toucher(chiffre: string) {
    if (verification) return;
    const suivant = (code + chiffre).slice(0, LONGUEUR_PIN);
    setErreur(null);
    setCode(suivant);
    if (suivant.length === LONGUEUR_PIN) void verifier(suivant);
  }

  async function verifier(candidat: string) {
    setVerification(true);
    try {
      const reponse = await fetch("/states", {
        headers: { Authorization: `Bearer ${candidat}` },
      });
      if (reponse.ok) {
        memoriserToken(candidat);
        router.replace("/");
        return;
      }
      setErreur("Code incorrect.");
    } catch {
      setErreur("L'app ne répond pas. Êtes-vous sur le tailnet ?");
    }
    setCode("");
    setVerification(false);
  }

  return (
    <main className="folio">
      <p className="tete-mono">
        <span>AgentJardinier · Folio</span>
        <span>Accès</span>
      </p>
      <div className="connexion">
        <h1>AgentJardinier</h1>
        <p className="pied">Code PIN</p>
        <div className="pin-cellules" aria-hidden="true">
          {Array.from({ length: LONGUEUR_PIN }, (_, i) => (
            <span className="pin-cellule" key={i}>
              {code[i] ?? ""}
            </span>
          ))}
        </div>
        <p aria-live="polite" style={{ minHeight: "1.2em", fontWeight: 600, fontSize: 13 }}>
          {erreur ?? (verification ? "Vérification…" : "")}
        </p>
        <div className="clavier" role="group" aria-label="Clavier du code PIN">
          {["1", "2", "3", "4", "5", "6", "7", "8", "9"].map((chiffre) => (
            <button type="button" className="touche" key={chiffre} onClick={() => toucher(chiffre)}>
              {chiffre}
            </button>
          ))}
          <button type="button" className="touche" onClick={() => setCode("")} aria-label="Effacer">
            C
          </button>
          <button type="button" className="touche" onClick={() => toucher("0")}>
            0
          </button>
          <button
            type="button"
            className="touche"
            onClick={() => {
              setCode(code.slice(0, -1));
              setErreur(null);
            }}
            aria-label="Reculer d'un chiffre"
          >
            ←
          </button>
        </div>
        <p className="pied">Accès protégé · tailnet</p>
      </div>
    </main>
  );
}
