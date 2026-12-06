// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
// Segnali di qualità di un'edizione, dalle sue statistiche (REQ-VAL-G6): frasi fisse, soglie dichiarate qui sotto.
// Non sono giudizi sull'edizione ma avvertenze su che cosa le reti possono dire con questi dati.
import type { StatisticheEdizione } from './api'

export interface Segnale { livello: 'attenzione' | 'informazione'; testo: string }

/** Soglie: sotto o sopra questi valori il segnale compare. */
export const SOGLIE = {
  datati: 0.5,              // meno della metà dei documenti datati: periodi e linee del tempo parziali
  inferite: 0.5,            // più della metà delle menzioni sono inferenze
  identificatePersone: 0.2, // poche persone collegate a un archivio di autorità
  unaVolta: 0.7,            // molte schede citate una sola volta
  componente: 0.3,          // la componente principale raccoglie meno di questa quota di persone
  coordinate: 0.5,          // luoghi senza coordinate: la mappa ne mostra pochi
}

const pc = (v: number) => `${Math.round(100 * v)}%`

export function segnali(s: StatisticheEdizione): Segnale[] {
  const out: Segnale[] = []
  const d = s.documenti, m = s.menzioni, p = s.persone, l = s.luoghi, r = s.relazioni.rete_persone
  if (d.totale && d.quota_datati !== null && d.quota_datati < SOGLIE.datati) {
    out.push({ livello: 'attenzione', testo: `Solo il ${pc(d.quota_datati)} dei documenti è datato: periodi, finestre e linea del tempo usano soltanto quelli.` })
  }
  if (m.inferite !== null && m.inferite > SOGLIE.inferite) {
    out.push({ livello: 'attenzione', testo: `Il ${pc(m.inferite)} delle menzioni è un'inferenza (della fonte o del portale), non una lettura del testo: in Esplora vanno incluse per vederle, e la rete dipende da quelle identificazioni.` })
  }
  if (p.schede && p.identificate !== null && p.identificate < SOGLIE.identificatePersone) {
    out.push({ livello: 'attenzione', testo: `Solo il ${pc(p.identificate)} delle persone è collegato a un archivio di autorità: gli omonimi sono difficili da distinguere e le unioni tra fonti vanno fatte a mano.` })
  }
  if (p.schede && p.citate_una_volta !== null && p.citate_una_volta > SOGLIE.unaVolta) {
    out.push({ livello: 'attenzione', testo: `Il ${pc(p.citate_una_volta)} delle persone è citato una sola volta: molte figure compaiono in un solo contesto e la rete sarà frammentata.` })
  }
  if (r.persone > 1 && r.quota_componente_principale !== null && r.quota_componente_principale < SOGLIE.componente) {
    out.push({ livello: 'attenzione', testo: `La rete delle persone è divisa in ${r.componenti} parti e la maggiore raccoglie solo il ${pc(r.quota_componente_principale)} delle persone: le misure di centralità vanno lette dentro ciascuna parte.` })
  }
  if (l.schede && l.con_coordinate != null && l.con_coordinate < SOGLIE.coordinate) {
    out.push({ livello: 'informazione', testo: `Il ${pc(l.con_coordinate)} dei luoghi ha coordinate: la mappa mostra solo quelli.` })
  }
  if (!Object.keys(s.relazioni.fattoidi).length) {
    out.push({ livello: 'informazione', testo: 'La fonte non dichiara relazioni esplicite (parentela, ufficio, dipendenza): le reti si basano sulla co-presenza nel testo.' })
  }
  if (m.riviste !== null && m.riviste === 0 && m.totale) {
    out.push({ livello: 'informazione', testo: 'Nessuna menzione è stata ancora rivista da uno studioso.' })
  }
  return out
}
