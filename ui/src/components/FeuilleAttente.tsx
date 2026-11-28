// The three waiting states: loading, error, empty. The error never shows
// the platform's raw message: it names the problem in French and offers the
// retry.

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
      <div className="attente" role="alert">
        <p>La Boucle ne répond pas.</p>
        <p>Vérifiez votre accès tailnet, puis réessayez.</p>
        <button type="button" className="bouton bouton--second" onClick={() => window.location.reload()}>
          Nouvel essai
        </button>
      </div>
    );
  }
  if (chargement === true) {
    return (
      <div className="attente" aria-busy="true">
        Lecture de la Boucle…
      </div>
    );
  }
  if (vide !== undefined && vide !== null) {
    return <div className="attente">{vide}</div>;
  }
  return null;
}
