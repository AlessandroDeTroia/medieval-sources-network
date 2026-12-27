// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
import { START_LOCATION, createMemoryHistory, createRouter, createWebHistory } from 'vue-router'
import { STATIC, quandoNonAutenticato } from './api'
import { caricaSessione, sessione, sezionePubblica } from './sessione'
import { navigando } from './attesa'
import { impostaTesta } from './seo'
import { BASE, SOLO_CANONICO_ITALIANO, TRADOTTE, tr } from './lingua'

/** La testata resta in alto mentre si scorre: il titolo della sezione si ferma appena sotto. */
const sottoTestata = () => (document.querySelector<HTMLElement>('header.site')?.offsetHeight ?? 0) + 16

export const router = createRouter({
  // con la lingua nell'indirizzo (/en/esplora) i percorsi delle pagine restano gli stessi: il prefisso è la base (REQ-NF-22)
  // la versione dimostrativa gira dentro pagine ospitate: la navigazione resta interna
  history: STATIC ? createMemoryHistory() : createWebHistory(BASE),
  // un indirizzo con #sezione porta lì, come nell'indice della pagina iniziale (REQ-UI-49)
  // una pagina nuova si apre dall'alto; tornando indietro si ritrova il punto in cui si era (REQ-UI-38)
  scrollBehavior: (to, from, salvata) => salvata
    ?? (to.hash ? { el: to.hash, top: sottoTestata() } : to.path !== from.path ? { top: 0 } : undefined),
  routes: [
    // la pagina iniziale presenta il progetto (REQ-UI-49); /progetto, il suo primo indirizzo, ci porta ancora
    { path: '/', name: 'progetto', component: () => import('./views/ProgettoView.vue'), meta: { title: tr('Medieval Sources Network · Reti sociali nelle fonti medievali di CESURA'), indicizza: true, descrizione: tr('Medieval Sources Network di CESURA: persone, luoghi e gruppi nelle cronache e nei documenti del Mezzogiorno medievale, chi compare con chi, dove e quando.') } },
    { path: '/progetto', redirect: { name: 'progetto' } },
    { path: '/fonti', name: 'fonti', component: () => import('./views/FontiView.vue'), meta: { title: tr('Fonti e corpus'), indicizza: true, descrizione: tr('Le edizioni digitali di cronache e documenti medievali raccolte nel portale, per gruppi, con curatori, periodo e testo da leggere.') } },
    { path: '/lettore/:version', name: 'lettore', component: () => import('./views/LettoreView.vue'), props: true, meta: { title: tr('Lettore del testo'), indicizza: true } },
    { path: '/schede', name: 'schede', component: () => import('./views/SchedeView.vue'), meta: { title: tr('Schede di persone, luoghi e gruppi'), indicizza: true, descrizione: tr('Le schede che riuniscono le menzioni di persone, luoghi, gruppi e istituzioni nelle fonti medievali: nomi, varianti, documenti e legami.') } },
    { path: '/schede/:id', name: 'scheda', component: () => import('./views/SchedaView.vue'), props: true, meta: { title: tr('Scheda'), indicizza: true } },
    { path: '/esplora', name: 'esplora', component: () => import('./views/EsploraView.vue'), meta: { title: tr('Esplora le reti sociali delle fonti'), indicizza: true, descrizione: tr('Chi compare con chi nelle fonti medievali: reti di co-presenza nei documenti, per periodo, luogo e fonte, con misure e mappa.') } },
    { path: '/qualita', name: 'qualita', component: () => import('./views/QualitaView.vue'), meta: { title: tr('Qualità dei dati'), indicizza: true, descrizione: tr('Che cosa contengono i corpus del portale, quanto sono completi e con quali limiti: indicatori, licenze e versioni delle edizioni.') } },
    { path: '/bibliografia', name: 'bibliografia', component: () => import('./views/BibliografiaView.vue'), meta: { title: 'Bibliografia per temi', indicizza: true, descrizione: 'Gli studi su cui si fonda il portale, ordinati per temi: reti e storia, fonti medievali, prosopografia, diplomatica, misure e visualizzazione.' } },
    { path: '/come-citare', name: 'come-citare', component: () => import('./views/ComeCitareView.vue'), meta: { title: tr('Come citare'), descrizione: tr('La forma da usare per citare Medieval Sources Network.') } },
    { path: '/note-legali', name: 'note-legali', component: () => import('./views/NoteLegaliView.vue'), meta: { title: tr('Note legali'), descrizione: tr('Crediti e licenze di codice, dati, mappe e caratteri di Medieval Sources Network.') } },
    { path: '/privacy', name: 'privacy', component: () => import('./views/PrivacyView.vue'), meta: { title: tr('Informativa sulla privacy'), descrizione: tr('Quali dati personali tratta Medieval Sources Network, perché, per quanto tempo e come esercitare i propri diritti.') } },
    { path: '/suggerimenti', name: 'suggerimenti', component: () => import('./views/SuggerimentiView.vue'), meta: { title: tr('Suggerimenti'), descrizione: tr('Scrivere a chi cura Medieval Sources Network per segnalare un errore, proporre una fonte o un miglioramento.') } },
    // indirizzi delle versioni precedenti, che riunivano costruzione e analisi in due viste
    { path: '/costruttore', redirect: { name: 'esplora' } },
    { path: '/analisi/:id?', redirect: to => ({ name: 'esplora', query: to.params.id ? { rete: String(to.params.id) } : {} }) },
    { path: '/revisione', name: 'revisione', component: () => import('./views/RevisioneView.vue'), meta: { title: 'Coda di revisione' } },
    { path: '/accedi', name: 'accedi', component: () => import('./views/AccediView.vue'), meta: { title: tr('Accesso') } },
    { path: '/amministrazione', name: 'amministrazione', component: () => import('./views/AmministrazioneView.vue'), meta: { title: 'Amministrazione' } },
  ],
})

// Mentre si apre una pagina (codice della vista, sessione) la testata lo dice (REQ-UI-37)
router.beforeEach(() => { navigando.value = true })
router.afterEach(() => { navigando.value = false })
router.onError(() => { navigando.value = false })

// Portale riservato (installazioni di prova): senza accesso si apre la pagina di accesso, tranne nelle sezioni
// aperte a tutti (REQ-NF-14) e nella pagina iniziale che le accompagna (REQ-UI-49)
router.beforeEach(async to => {
  if (STATIC || to.name === 'accedi') return true
  const s = await caricaSessione()
  if (!s.accesso_riservato || s.autenticato) return true
  if (typeof to.name === 'string' && sezionePubblica(s, to.name)) {
    // una rete salvata non è pubblica: Esplora riparte dalla sua vista
    if (to.name === 'esplora' && to.query.rete) return { name: 'esplora', query: { ...to.query, rete: undefined } }
    return true
  }
  return { name: 'accedi', query: { dopo: to.fullPath } }
})

// Sessione scaduta o revocata mentre si consulta: l'API risponde 401
quandoNonAutenticato(() => {
  const attuale = router.currentRoute.value
  sessione.value = { ...sessione.value, autenticato: false, utente: null, amministratore: false }
  // in una sezione aperta a tutti si resta dove si è, da visitatori
  if (typeof attuale.name === 'string' && sezionePubblica(sessione.value, attuale.name)) return
  if (attuale.name !== 'accedi') void router.push({ name: 'accedi', query: { dopo: attuale.fullPath } })
})

// Testata di ogni pagina (REQ-NF-13); schede e lettore la completano con il nome quando l'hanno caricato
router.afterEach((to, from) => {
  // alla prima apertura di una scheda o di un testo la testata l'ha già scritta il server, che sa se vanno negli
  // indici (REQ-NF-23): la si lascia finché la pagina non ha i suoi dati
  if (from === START_LOCATION && (to.name === 'scheda' || to.name === 'lettore')) return
  impostaTesta({
    titolo: String(to.meta.title ?? ''),
    descrizione: to.meta.descrizione as string | undefined,
    canonico: to.meta.indicizza ? to.path : null,
    tradotta: TRADOTTE.includes(String(to.name)) && !SOLO_CANONICO_ITALIANO.includes(String(to.name)),
  })
})
