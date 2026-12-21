/** Zwei Werkzeuge auf denselben Daten seit 1926: eine Krise durchspielen oder Entnahmen planen. */
export function Umschalter({ an }: { an: 'krisen' | 'entnahme' }) {
  return (
    <div className="umschalter" role="navigation" aria-label="Werkzeug">
      <a href="#krisen" aria-current={an === 'krisen' ? 'page' : undefined}>Krise durchspielen</a>
      <a href="#entnahme" aria-current={an === 'entnahme' ? 'page' : undefined}>Entnahme planen</a>
    </div>
  )
}
