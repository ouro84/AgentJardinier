// E1 - Authentification (PIN), Stitch "Authentification PIN": the PIN is
// the bearer value (one secret, issue #18). Four digits, checked directly
// against an authenticated endpoint once the fourth lands (or on ✓);
// neutral failure, no counter.

"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { Icone } from "@/components/Icone";
import { Logo } from "@/components/Cadre";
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
      setErreur("Code incorrect. Réessayez.");
    } catch {
      setErreur("L'app ne répond pas. Êtes-vous sur le tailnet ?");
    }
    setCode("");
    setVerification(false);
  }

  return (
    <main className="ecran-pin">
      <div className="carte-pin">
        <span className="logo">
          <Logo taille={30} />
        </span>
        <h1>AgentJardinier</h1>
        <p className="acces">
          <span className="point-vif" aria-hidden="true" />
          Accès local par le tailnet
        </p>
        <p className="consigne" id="consigne-pin">
          Entrez votre code PIN
        </p>
        <div className="points-pin" aria-hidden="true">
          {Array.from({ length: LONGUEUR_PIN }, (_, i) => (
            <span key={i} className={i < code.length ? "plein" : undefined} />
          ))}
        </div>
        <p className="visuellement-cache" aria-live="polite">
          {code.length} chiffre{code.length > 1 ? "s" : ""} saisi{code.length > 1 ? "s" : ""} sur {LONGUEUR_PIN}
        </p>
        <p className={`message-pin${erreur === null ? " calme" : ""}`} aria-live="assertive">
          {erreur ?? (verification ? "Vérification…" : "")}
        </p>
        <div className="clavier" role="group" aria-labelledby="consigne-pin">
          {["1", "2", "3", "4", "5", "6", "7", "8", "9"].map((chiffre) => (
            <button type="button" className="touche" key={chiffre} onClick={() => toucher(chiffre)}>
              {chiffre}
            </button>
          ))}
          <button
            type="button"
            className="touche touche--secondaire"
            onClick={() => {
              setCode(code.slice(0, -1));
              setErreur(null);
            }}
            aria-label="Effacer le dernier chiffre"
          >
            <Icone nom="backspace" taille={24} />
          </button>
          <button type="button" className="touche" onClick={() => toucher("0")}>
            0
          </button>
          <button
            type="button"
            className="touche touche--valider"
            onClick={() => void verifier(code)}
            disabled={code.length !== LONGUEUR_PIN || verification}
            aria-label="Valider le code"
          >
            <Icone nom="check" taille={26} />
          </button>
        </div>
        <p className="pied-pin">Session réservée à Arnaud · accès protégé</p>
      </div>
    </main>
  );
}
