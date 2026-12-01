// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
import { createMemoryHistory, createRouter, createWebHistory } from 'vue-router'
import { STATIC } from './api'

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
    { path: '/amministrazione', name: 'amministrazione', component: () => import('./views/AmministrazioneView.vue'), meta: { title: 'Amministrazione' } },
  ],
})

router.afterEach(to => {
  document.title = `${to.meta.title ?? ''} – Medieval Sources Network – Alessandro De Troia`
})
