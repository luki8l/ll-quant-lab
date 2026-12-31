import { useEffect, useMemo, useRef, useState } from 'react'
import d from '../data/studien/minifonds.json'
import { monthYear, num, pct } from '../lib/fmt'
import { type Bau, bau, firma, KONTO, kurve, M, N, NACHHER, nummer, OFFEN, ORIGINAL, PLAETZE, proJahr, RANG_NACHHER, RANG_VORHER, reihe, rueckgang, SORTEN, SPY, VERGLEICH, wieder } from '../lib/minifonds'
import { Affen, Kalender, Paarvergleich, Wolke880 } from '../parts/Minibilder'
import { Balken, BLAU, GELB, GRAU, Kurve, ROSA } from '../parts/Bilder'
import { Kontobuch } from '../parts/Kontobuch'
import { MiniLive } from '../parts/MiniLive'
import { Vorhang } from '../parts/Vorhang'

const TRICKS: [string, string][] = [['Bremse', 'Liegt der S&P 500 unter seinem 200-Tage-Schnitt, wird nichts Neues gekauft.'], ['Halteband', 'Eine Aktie fliegt erst raus, wenn sie nicht mehr unter den doppelt so vielen Besten ist.'], ['Branchen-Deckel', 'Höchstens ein Drittel der Plätze aus einer Branche.'], ['Ruhig wiegt mehr', 'Aktien, die wenig schwanken, bekommen mehr Geld.']]
const WAS = ['was gut lief', 'was billig ist', 'was gut verdient']
const gleich = (a: Bau, b: Bau) => nummer(a) === nummer(b), vz = (x: number, n = 1) => `${x >= 0.5 * 10 ** (-n - 2) ? '+' : ''}${pct(x, n)}`
const TOP = 88, h = d.fallen.heute, o = d.original, t = d.tricks, f = d.forum, k = d.kalender.map((x) => x.pro_jahr), punkte = (x: number) => num(Math.abs(x) * 100, 1)
/** So viele Jahre bräuchte es beim gleichen Vorsprung, bis der t-Wert bei 2 liegt. */
const JAHRE = Math.round((M / 12) * (2 / o.alles.t) ** 2)

export function Bauen() {
  const [b, setB] = useState<Bau>(ORIGINAL), [bis, setBis] = useState(OFFEN), [auf, setAuf] = useState(false), [runde, setRunde] = useState(1), buehne = useRef<HTMLDivElement>(null)
  const nr = nummer(b), r = reihe(nr), fertig = auf && bis >= M
  const linien = useMemo(() => [{ name: 'Dein Fonds', farbe: BLAU, werte: kurve(reihe(nr)), dick: 3 }, { name: 'Alle gleich viel', farbe: GRAU, werte: kurve(VERGLEICH) }, { name: 'S&P 500', farbe: 'var(--ink)', werte: kurve(SPY), dick: 1.5 }], [nr])
  useEffect(() => {
    if (!auf || bis >= M) return
    if (matchMedia('(prefers-reduced-motion: reduce)').matches) { setBis(M); return }
    const z = setTimeout(() => setBis(bis + 1), 55)
    return () => clearTimeout(z)
  }, [auf, bis])
  const aendern = (x: Partial<Bau>) => { if (!auf) setB({ ...b, ...x }) }
  const los = () => { setAuf(true); const q = buehne.current!.getBoundingClientRect(); if (q.top < 60 || q.top > 200) scrollTo({ top: scrollY + q.top - 70, behavior: 'smooth' }) }
  const zurueck = () => { setAuf(false); setBis(OFFEN); setRunde(runde + 1) }
  const wuerfeln = () => { if (!auf) setB(bau(Math.floor(Math.random() * N))) }
  const w = wieder(TOP), haelt = NACHHER[nr] > 0 && RANG_NACHHER[nr] <= N / 2, sg = d.sieger.fonds
  return (
    <div className="bauen">
      <section className="pad">
        <h1>Bau deinen Mini-Hedgefonds</h1>
        <p className="lead">Ein Instagram-Post zeigt in acht Schritten, wie man sich einen Hedgefonds bastelt. Hier kannst du ihn nachbauen, mit echten Aktien und mit allen Firmen, die es heute nicht mehr gibt. Du siehst nur die Jahre bis 2020. Erst wenn du dich festlegst, geht der Vorhang auf.</p>
        <div className="werkbank">
          <div ref={buehne} className="buehnenteil">
            <Vorhang linien={linien} bis={bis} label={`Dein Fonds, der Vergleich und der S&P 500 von Juli 2011 bis ${fertig ? 'November 2026' : 'Dezember 2020'}`} />
            <dl className="big">
              <div><dt>Dein Fonds, bis 2020</dt><dd>{vz(proJahr(r, 0, OFFEN))}</dd></div>
              <div><dt>S&P 500, bis 2020</dt><dd>{vz(proJahr(SPY, 0, OFFEN))}</dd></div>
              <div><dt>Platz unter {N}</dt><dd>{RANG_VORHER[nr]}</dd></div>
            </dl>
            <div className="chips los">
              {!auf && <button className="solid" onClick={los}>Festlegen, Vorhang auf</button>}
              {!auf && !gleich(b, ORIGINAL) && <button onClick={() => setB(ORIGINAL)}>Original aus dem Post</button>}
              {!auf && <button onClick={wuerfeln}>Würfeln</button>}
              {auf && !fertig && <button onClick={() => setBis(M)}>Vorspulen</button>}
              {fertig && <button className="solid" onClick={zurueck}>Neu bauen</button>}
            </div>
            {!auf && <p className="note">{runde === 1 ? 'Pro Jahr, nach Gebühren. Der Platz zählt den Vorsprung vor „Alle gleich viel“, dem Vergleich aus dem Post.' : `Runde ${runde}. Du weißt jetzt, was nach 2020 kam. Ehrlich war nur dein erster Versuch.`}</p>}
            {fertig && <div className="enthuellt" role="status">
              <p className={`stamp ${haelt ? 'haelt' : 'kippt'}`}>{haelt ? 'Hält' : 'Kippt'}</p>
              <p className="note">Hält heißt: auch nach 2020 vor „Alle gleich viel“ und in der besseren Hälfte.</p>
              <p className="satz">Vorher Platz {RANG_VORHER[nr]}, danach Platz {RANG_NACHHER[nr]} von {N}.</p>
              <p>Seit 2021 brachte dein Fonds {vz(proJahr(r, OFFEN, M))} im Jahr, alle Aktien zu gleichen Teilen {vz(proJahr(VERGLEICH, OFFEN, M))} und der S&P 500 {vz(proJahr(SPY, OFFEN, M))}. Zwischendurch waren einmal {pct(-rueckgang(r, 0, M), 0)} weg.</p>
            </div>}
          </div>
          <fieldset disabled={auf}>
            <legend>Woraus besteht dein Fonds?</legend>
            <div className="sorten">{SORTEN.map((s, i) => { const an = b.mischung.includes(i); return <button key={s} type="button" aria-pressed={an} onClick={() => { const m = an ? b.mischung.filter((x) => x !== i) : [...b.mischung, i].sort(); if (m.length) aendern({ mischung: m }) }}><b>{s}</b><span>{WAS[i]}</span></button> })}</div>
            <div className="taps"><label><span>Aktien je Strategie<b>{b.plaetze}</b></span><input type="range" min={0} max={PLAETZE.length - 1} value={PLAETZE.indexOf(b.plaetze as 2)} aria-valuetext={`${b.plaetze}`} onChange={(e) => aendern({ plaetze: PLAETZE[Number(e.target.value)] })} /></label></div>
            <div className="chips" role="group" aria-label="Auswahl"><button type="button" aria-pressed={!b.note || b.mischung.length < 2} onClick={() => aendern({ note: false })}>Jede wählt für sich</button><button type="button" disabled={b.mischung.length < 2} aria-pressed={b.note && b.mischung.length > 1} onClick={() => aendern({ note: true })}>Gemeinsame Note</button></div>
            <p className="unterzeile">Tricks aus Foren</p>
            <div className="tricks">{TRICKS.map(([n, s], i) => <label key={n}><input type="checkbox" checked={b.tricks[i]} onChange={(e) => aendern({ tricks: b.tricks.map((x, j) => (j === i ? e.target.checked : x)) })} /><span><b>{n}</b>{s}</span></label>)}</div>
          </fieldset>
        </div>
      </section>

      <section className="pad dark">
        <h2>Wie aus {num(o.alles.pro_jahr * 100, 0)} Prozent {num(h.original.pro_jahr * 100, 0)} werden</h2>
        <p className="lead">Zweimal genau das Rezept aus dem Post. Der einzige Unterschied: Einmal nehmen wir die Firmen, die damals im S&P 500 waren. Einmal die Liste von heute, weil die überall gratis steht.</p>
        <div className="two low">
          <Kurve k={{ start: d.von, reihen: { heute: h.kurve.map((x) => x * 100), ehrlich: kurve(reihe(nummer(ORIGINAL))).slice(1), spy: kurve(SPY).slice(1) } }} linien={[['heute', 'Mit der Liste von heute', ROSA], ['ehrlich', 'Mit der Liste von damals', BLAU], ['spy', 'S&P 500', GRAU]]} label="Dasselbe Rezept mit der heutigen und mit der damaligen Mitgliederliste, aus 100 Dollar" />
          <div>
            <p>Die Liste von heute kennt die Gewinner schon. {pct(h.fremd_anteil, 0)} der Plätze im Depot gingen an Aktien, die damals noch gar nicht im Index standen. Sie brachten {pct(h.beitrag_fremd, 0)} des Gewinns:</p>
            <ul className="fremde">{h.fremde.filter((x, i, a) => a.findIndex((y) => y.reihe === x.reihe) === i).slice(0, 5).map((x) => <li key={x.reihe}><b>{firma(x.aktie, '2026-11')}</b><span>gekauft {monthYear(`${x.von}-01`)}, im Index erst ab {monthYear(`${x.index_ab}-01`)}</span><strong>{vz(x.rendite, 0)}</strong></li>)}</ul>
            <p className="note">Dazu fehlen alle, die seitdem übernommen wurden, abgestiegen oder pleite sind. Zweiter Fehler dieser Art: Wer Bilanzen schon am Stichtag kennt statt erst nach der Veröffentlichung, kommt auf {pct(d.fallen.hellsehen.original.pro_jahr)} statt {pct(o.alles.pro_jahr)}.</p>
          </div>
        </div>
      </section>

      <section className="pad">
        <h2>Alle {N} Fonds auf einmal</h2>
        <p className="lead">Jeder Punkt ist ein Fonds, den du oben bauen kannst. Rechts stehen die, die bis 2020 glänzten. Oben die, die danach glänzten.</p>
        <Wolke880 mein={nr} zeigMein={fertig} original={nummer(ORIGINAL)} sieger={d.sieger.nr} />
        <div className="two gap">
          <p>Der beste Fonds bis 2020 kauft nur {sg.mischung.map((x) => SORTEN[['momentum', 'value', 'quality'].indexOf(x)]).join(' und ')}. Danach lag er auf Platz {d.sieger.rang_zu} und brachte {pct(d.sieger.zu.pro_jahr)} im Jahr, der S&P 500 {pct(d.spy.zu.pro_jahr)}. Er hat also gehalten. Sicher ist das nicht: Unter {N} Fonds ganz ohne Können hätte der beste in {num(d.alle.reality_check.offen * 100, 0)} von 100 Fällen genauso geglänzt.</p>
          <p>Über alle Fonds hinweg sagt der Platz vorher nichts über den Platz danach (Zusammenhang {num(d.alle.spearman)}). Von den {TOP} besten waren {w.n} wieder unter den besten {TOP}, bei reinem Zufall wären es rund {num(w.zufall, 0)}. Über die ganze Zeit schlugen nur {pct(d.alle.ueber_spy.alles, 0)} aller Fonds den S&P 500.</p>
        </div>
      </section>

      <section className="pad dark">
        <h2>Ein Monat im Maschinenraum</h2>
        <p className="lead">Das Original mit 100.000 erfundenen Dollar ab Juli 2011. Jeden Monat dasselbe: drei Ranglisten, Stimmen zählen, Aufträge, Abrechnung.</p>
        <Kontobuch start={KONTO.length - 1} />
      </section>

      <section className="pad">
        <div className="two">
          <div>
            <h2>Gegen 5.000 Affen</h2>
            <p className="lead">Jeder Affe hat dieselben Regeln wie das Original, zieht seine Aktien aber blind.</p>
            <Affen />
          </div>
          <div>
            <h2>Und an einem anderen Tag?</h2>
            <p className="lead">Dasselbe Rezept, nur jeden Monat ein paar Tage später umgebaut. Das dürfte fast nichts ändern.</p>
            <Kalender />
          </div>
        </div>
        <p className="gap">Das Original liegt {punkte(o.alles.vorsprung)} Punkte im Jahr vor dem Vergleich, je nach Handelstag bringt es {pct(Math.min(...k))} bis {pct(Math.max(...k))}. Bei so viel Zufall müsste es rund {JAHRE} Jahre so weitergehen, bis man den Vorsprung glauben darf.</p>
      </section>

      <section className="pad dark">
        <h2>Was die Tricks aus den Foren bringen</h2>
        <p className="lead">Jeden Trick 440-mal getestet: derselbe Fonds einmal ohne und einmal mit. Die gemeinsame Note 320-mal.</p>
        <Paarvergleich />
        <p className="gap">Die Bremse klingt vernünftig und kostet am verlässlichsten. In {num(100 - t.bremse.vorsprung_offen.besser * 100, 0)} von 100 Paaren bis 2020 und in {num(100 - t.bremse.vorsprung_zu.besser * 100, 0)} von 100 danach war der Fonds ohne sie besser. Sie nahm {punkte(t.bremse.vorsprung_offen.mittel)} Punkte im Jahr bis 2020 und {punkte(t.bremse.vorsprung_zu.mittel)} danach, und der größte Rückgang war kaum kleiner. Wer ruhige Aktien höher gewichtet, verlor im schlimmsten Moment rund einen Punkt weniger, fast ohne Rendite zu opfern. Halteband und Branchen-Deckel ändern wenig. Die gemeinsame Note schadete hier eher.</p>
      </section>

      <section className="pad">
        <div className="two">
          <div>
            <h2>Die fünf Aktien aus dem Forum</h2>
            <p className="lead">Jemand behauptet {pct(f.behauptet)} im Jahr seit 2010: immer die fünf Aktien halten, die am weitesten über ihrem 200-Tage-Schnitt liegen.</p>
            <Balken zeig={(x) => vz(x)} reihen={[{ name: 'Behauptet', wert: f.behauptet, farbe: ROSA }, { name: 'Nachgebaut, nur Firmen, die es noch gibt', wert: f.nur_yahoo.pro_jahr, farbe: GELB }, { name: 'Nachgebaut, mit allen', wert: f.alle.pro_jahr, farbe: BLAU }, { name: 'Mit allen, ohne 2026', wert: f.alle.ohne_2026, farbe: BLAU }, { name: 'S&P 500', wert: f.spy, farbe: GRAU }]} />
          </div>
          <div className="forumtext">
            <p>Die Behauptung ist fast richtig. Der Schreiber warnt selbst, dass ihm bei Yahoo ein Viertel der alten Firmen fehlt. Mit allen Firmen bleiben {pct(f.alle.pro_jahr)}.</p>
            <p>Ein großer Teil kommt aus zwei Jahren: {vz(f.alle.jahre['2025'], 0)} in 2025 und {vz(f.alle.jahre['2026'], 0)} in 2026, vor allem durch {f.alle.beste_seit_2025.slice(0, 3).map((x) => firma(x.aktie, '2026-11')).join(', ')}. Ohne 2026 sind es {pct(f.alle.ohne_2026)} gegen {pct(f.alle.spy_ohne_2026)} beim S&P 500, und das ist noch nicht von Glück zu trennen (t = {num(f.alle.t_ohne_2026)}).</p>
            <p>Es ist trotzdem die spannendste Spur hier. Deshalb läuft sie jetzt live mit.</p>
          </div>
        </div>
      </section>

      <MiniLive />

      <section className="pad">
        <div className="two">
          <div>
            <h2>Unser Urteil</h2>
            <p className={`stamp ${d.urteil}`} style={{ display: 'inline-block', marginTop: 18 }}>{{ haelt: 'Hält', teils: 'Teils', kippt: 'Kippt' }[d.urteil]}</p>
            <p className="gap">Das Rezept ist kein Unsinn. Es lag vor dem Vergleich aus dem Post und schlug {pct(d.affen.alles.geschlagen, 0)} der Affen. Nur: Der Vorsprung ist nicht sicher (t = {num(o.alles.t)}, nötig wären 2), und ein simpler ETF auf den S&P 500 brachte mit {pct(d.spy.alles.pro_jahr)} im Jahr genauso viel, bei deutlich weniger Schwankung.</p>
            <a className="btn" href="#minifonds">Zur Studie mit Regeln und Quellen</a>
          </div>
          <div>
            <h3>Was wir nicht wissen</h3>
            <ul className="regeln">
              <li>Banken, Versicherer und viele Versorger haben keinen Rohgewinn. In der Quality-Liste stehen deshalb nur rund {num(d.daten.raenge.quality, 0)} von 500 Aktien.</li>
              <li>{d.daten.aus_minuten} verschwundene Aktien kommen aus einer freien Sammlung von Minutenkursen, deren Herkunft nicht ganz klar ist. Ihre Dividenden sind aus den Berichten geschätzt.</li>
              <li>Der Post selbst rechnet mit sechs erfundenen Aktien und behauptet keine Rendite. Den S&P 500 als Auswahl haben wir festgelegt.</li>
              <li>Steuern fehlen. Der Fonds tauscht im Jahr rund das {num(o.alles.umschlag, 0)}-Fache seines Werts, das wird teuer.</li>
            </ul>
          </div>
        </div>
      </section>
    </div>
  )
}
