// Informativa sulla privacy (REQ-UI-51): contenuto, e lettura senza accesso in ogni installazione.
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
import { afterEach, describe, expect, it, vi } from 'vitest'
import { PRIVACY } from '../src/crediti'
import { azzeraSessione } from '../src/sessione'
import PrivacyView from '../src/views/PrivacyView.vue'
import { monta } from './aiuti'

afterEach(() => { vi.unstubAllGlobals(); azzeraSessione() })

describe('Informativa sulla privacy', () => {
  it('REQ-UI-51 dice chi è il titolare, quali cookie ci sono e quali servizi ricevono dati', async () => {
    const { wrapper } = await monta(PrivacyView, {}, '/privacy')
    const testo = wrapper.text()
    expect(wrapper.find('h1').text()).toBe('Informativa sulla privacy')
    for (const atteso of [PRIVACY.titolare, PRIVACY.contatto, PRIVACY.aggiornata, 'sessionid', 'csrftoken', 'msn-tema', 'msn-esplora', 'OpenStreetMap', 'Google Drive', 'Garante'])
      expect(testo, atteso).toContain(atteso)
    expect(wrapper.find(`a[href="mailto:${PRIVACY.contatto}"]`).exists()).toBe(true)
  })

  it('REQ-UI-51 REQ-NF-10 si apre senza accesso anche con il portale del tutto riservato', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify(
      { autenticato: false, utente: null, amministratore: false, accesso_riservato: true, sezioni_pubbliche: [] }),
      { status: 200, headers: { 'Content-Type': 'application/json' } })))
    const { router } = await import('../src/router')
    await router.push('/progetto')
    expect(router.currentRoute.value.name).toBe('accedi')
    await router.push('/privacy')
    expect(router.currentRoute.value.name).toBe('privacy')
  })
})
