// Note legali e «Come citare», spostate dal piè di pagina in pagine proprie (REQ-UI-52).
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
import { describe, expect, it } from 'vitest'
import { RILASCIO } from '../src/crediti'
import { sezionePubblica } from '../src/sessione'
import ComeCitareView from '../src/views/ComeCitareView.vue'
import NoteLegaliView from '../src/views/NoteLegaliView.vue'
import { monta } from './aiuti'

describe('Pagine del piè di pagina', () => {
  it('REQ-UI-48 REQ-UI-52 come citare il portale, nella forma di Textor, con i due autori e l\'indirizzo di CESURA', async () => {
    const { wrapper } = await monta(ComeCitareView, {}, '/come-citare')
    const testo = wrapper.text().replace(/\s+/g, ' ')
    const ente = 'CESURA – Centro Europeo di Studi su Umanesimo e Rinascimento Aragonese'
    expect(testo).toContain("Medieval Sources Network. Portale per l'analisi")
    expect(testo).not.toContain('è tenuto a citarne')
    expect(testo).toContain(`narrative e documentarie, ideato e realizzato per ${ente} da Alessandro De Troia e Fulvio Delle Donne, `
      + `versione ${RILASCIO.versione}, https://network.cesura.info`)
    expect(testo).toContain('Le edizioni restano dei rispettivi curatori')
    expect(wrapper.findAll('a').map(a => a.attributes('href'))).toEqual(['https://www.cesura.info', 'https://network.cesura.info'])
  })

  it('REQ-UI-52 REQ-NF-12 note legali: crediti, codice e licenze dei dati', async () => {
    const { wrapper } = await monta(NoteLegaliView, {}, '/note-legali')
    for (const atteso of ['Alessandro De Troia', 'Fulvio Delle Donne', 'AGPL-3.0-or-later', 'CC BY-NC-SA 4.0', 'CC BY 4.0', 'OpenStreetMap'])
      expect(wrapper.text(), atteso).toContain(atteso)
    expect(wrapper.find('a[href="https://github.com/AlessandroDeTroia/medieval-sources-network"]').exists()).toBe(true)
  })

  it('REQ-UI-52 si leggono senza accesso anche con il portale del tutto riservato', () => {
    const chiuso = { autenticato: false, utente: null, amministratore: false, accesso_riservato: true, sezioni_pubbliche: [] }
    for (const nome of ['come-citare', 'note-legali', 'privacy']) expect(sezionePubblica(chiuso, nome), nome).toBe(true)
    expect(sezionePubblica(chiuso, 'fonti')).toBe(false)
  })
})
