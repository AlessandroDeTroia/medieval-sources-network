// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
import { createMemoryHistory, createRouter, createWebHistory } from 'vue-router'
import { STATIC, quandoNonAutenticato } from './api'
import { caricaSessione, sessione } from './sessione'

export const router = createRouter({
  // la versione dimostrativa gira dentro pagine ospitate: la navigazione resta interna
  history: STATIC ? createMemoryHistory() : createWebHistory(),
  routes: [
    { path: '/', name: 'fonti', component: () => import('./views/FontiView.vue'), meta: { title: 'Fonti e corpus' } },
    { path: '/lettore/:version', name: 'lettore', component: () => import('./views/LettoreView.vue'), props: true, meta: { title: 'Lettore del testo' } },
    { path: '/schede', name: 'schede', component: () => import('./views/SchedeView.vue'), meta: { title: 'Schede persona e gruppo' } },
    { path: '/schede/:id', name: 'scheda', component: () => import('./views/SchedaView.vue'), props: true, meta: { title: 'Scheda' } },
    { path: '/esplora', name: 'esplora', component: () => import('./views/EsploraView.vue'), meta: { title: 'Esplora' } },
    // indirizzi delle versioni precedenti, che riunivano costruzione e analisi in due viste
    { path: '/costruttore', redirect: { name: 'esplora' } },
    { path: '/analisi/:id?', redirect: to => ({ name: 'esplora', query: to.params.id ? { rete: String(to.params.id) } : {} }) },
    { path: '/revisione', name: 'revisione', component: () => import('./views/RevisioneView.vue'), meta: { title: 'Coda di revisione' } },
    { path: '/accedi', name: 'accedi', component: () => import('./views/AccediView.vue'), meta: { title: 'Accesso' } },
    { path: '/amministrazione', name: 'amministrazione', component: () => import('./views/AmministrazioneView.vue'), meta: { title: 'Amministrazione' } },
  ],
})

// Portale riservato (installazioni di prova): senza accesso si apre la pagina di accesso
router.beforeEach(async to => {
  if (STATIC || to.name === 'accedi') return true
  const s = await caricaSessione()
  if (s.accesso_riservato && !s.autenticato) return { name: 'accedi', query: { dopo: to.fullPath } }
  return true
})

// Sessione scaduta o revocata mentre si consulta: l'API risponde 401
quandoNonAutenticato(() => {
  const attuale = router.currentRoute.value
  sessione.value = { ...sessione.value, autenticato: false, utente: null, amministratore: false }
  if (attuale.name !== 'accedi') void router.push({ name: 'accedi', query: { dopo: attuale.fullPath } })
})

router.afterEach(to => {
  document.title = `${to.meta.title ?? ''} – Medieval Sources Network – Alessandro De Troia`
})
