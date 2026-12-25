// Le tre date di un'affermazione (REQ-MOD-06): del fatto, del documento che lo attesta, della redazione dell'opera.
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
import { CERTEZZA } from './etichette'
import { ORIGINI_DATA } from './fonti'
import { tr } from './lingua'

export interface DataConCertezza { da: string | null; a: string | null; certezza: string }
export type OrigineDelFatto = 'documento' | 'passo' | 'prima' | 'studioso'
export interface TreDate {
  /** ``documento``: il passo non dice quando, e vale la data del documento */
  fatto: DataConCertezza & { origine: OrigineDelFatto }
  documento: DataConCertezza
  redazione: DataConCertezza & { origine: string }
  avvisi?: string[]
}
export const AVVISI: Record<string, string> = {
  dopo_il_documento: tr('Il fatto risulta posteriore al documento che lo attesta.'),
  dopo_la_redazione: tr('Il fatto risulta posteriore alla redazione dell\'opera.'),
}
const DAL_FATTO: Partial<Record<OrigineDelFatto, string>> = { passo: tr('dal passo'), prima: tr('il passo ne parla al passato'), studioso: tr('scritta da uno studioso') }

/** «1258», «1250–1285», «1258-08-10», «entro il 1270»: anni interi in breve, il resto come lo scrive il portale. */
export function intervallo(da: string | null, a: string | null): string {
  const inizio = da?.endsWith('-01-01') ? String(Number(da.slice(0, 4))) : da
  const fine = a?.endsWith('-12-31') ? String(Number(a.slice(0, 4))) : a
  if (!da) return a ? tr('entro il {0}', { 0: fine! }) : ''
  if (!a) return tr('dal {0} in poi', { 0: inizio! })
  if (da === a) return da
  // anni interi solo se lo sono tutti e due gli estremi
  if (!da.endsWith('-01-01') || !a.endsWith('-12-31')) return `${da} – ${a}`
  return inizio === fine ? inizio! : `${inizio}–${fine}`
}

const certezza = (d: DataConCertezza) => (d.certezza ? tr('certezza {0}', { 0: CERTEZZA[d.certezza] ?? d.certezza }) : tr('certezza non dichiarata'))

/** Le tre voci da mostrare, sempre nello stesso ordine; anche ciò che non si sa si dice. */
export function voci(t: TreDate): { codice: 'fatto' | 'documento' | 'redazione'; nome: string; data: string; nota: string }[] {
  const { fatto, documento, redazione } = t
  const uno = (d: DataConCertezza, vuota: string, origine = '') => {
    const data = intervallo(d.da, d.a)
    return data ? { data, nota: [origine, certezza(d)].filter(Boolean).join(', ') } : { data: vuota, nota: '' }
  }
  return [
    { codice: 'fatto', nome: tr('Fatto'), ...(fatto.origine === 'documento'
      ? { data: documento.da || documento.a ? tr('non detta: vale quella del documento') : tr('non detta'), nota: '' }
      : uno(fatto, tr('non detta'), DAL_FATTO[fatto.origine])) },
    { codice: 'documento', nome: tr('Documento'), ...uno(documento, tr('senza data propria')) },
    { codice: 'redazione', nome: tr('Redazione dell\'opera'), ...uno(redazione, tr('non nota'), ORIGINI_DATA[redazione.origine]) },
  ]
}
