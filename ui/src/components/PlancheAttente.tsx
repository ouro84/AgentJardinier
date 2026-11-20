// Les trois états de planche : chargement, erreur, vide. Un seul geste :
// une case ciel bordée noir qui dit ce qui se passe, mot du glossaire.

export function PlancheAttente({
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
      <div className="planche-attente" role="alert">
        <p>La Boucle ne répond pas.</p>
        <p>{erreur}</p>
      </div>
    );
  }
  if (chargement === true) {
    return <div className="planche-attente">La planche se dessine…</div>;
  }
  if (vide !== undefined && vide !== null) {
    return <div className="planche-attente">{vide}</div>;
  }
  return null;
}
