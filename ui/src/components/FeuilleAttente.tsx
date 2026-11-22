// Les trois états de feuille : chargement, erreur, vide. Un seul geste :
// une feuille en pointillés qui dit ce qui se passe, mot du glossaire.
// L'erreur ne rend jamais le message brut de la plateforme : elle nomme le
// problème en français et propose la reprise.

export function FeuilleAttente({
  chargement,
  erreur,
  vide,
}: {
  chargement?: boolean;
  erreur?: string | null;
  vide?: string | null;
}) {
  if (erreur !== undefined && erreur !== null) {
    return (
      <div className="feuille-attente" role="alert">
        <p>La Boucle ne répond pas.</p>
        <p>Vérifiez votre accès tailnet, puis réessayez.</p>
        <button
          type="button"
          className="bouton bouton--blanc"
          onClick={() => window.location.reload()}
        >
          Nouvel essai
        </button>
      </div>
    );
  }
  if (chargement === true) {
    return <div className="feuille-attente">Le folio se tourne…</div>;
  }
  if (vide !== undefined && vide !== null) {
    return <div className="feuille-attente">{vide}</div>;
  }
  return null;
}
