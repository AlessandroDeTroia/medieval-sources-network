<!-- Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later -->
<script setup lang="ts">
// Navigazione (REQ-UI-19): icona ed etichetta sugli schermi larghi, solo icona (con nome accessibile e suggerimento)
// su quelli stretti, dove la barra scende in basso come nelle applicazioni per telefono. Le etichette restano
// sugli schermi larghi perché icone con etichetta si imparano e si ricordano meglio delle sole icone
// (Wiedenbeck 1999, doi:10.1080/014492999119129); la pagina attiva è sempre evidente (Nielsen e Molich 1990).
import { LINGUA, TRADOTTE, tr } from './lingua'
import { BookMarked, ClipboardCheck, Info, Library, MessageSquare, Network, Settings, Users } from 'lucide-vue-next'
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AttributionBand from './components/AttributionBand.vue'
import AttivitaInCorso from './components/AttivitaInCorso.vue'
import CitazioneRiga from './components/CitazioneRiga.vue'
import CampanellaNotifiche from './components/CampanellaNotifiche.vue'
import MenuUtente from './components/MenuUtente.vue'
import InvitoLingua from './components/InvitoLingua.vue'
import SceltaLingua from './components/SceltaLingua.vue'
import { STATIC } from './api'
import { CREDITI } from './crediti'
import { navigando } from './attesa'
import { avviaAttivita, fermaAttivita } from './attivita'
import { avviaControllo, fermaControllo } from './notifiche'
import { avviaDaDecidere, cifra, daDecidere, descrivi, fermaDaDecidere } from './proposte'
import { esci, sessione, sezionePubblica, visitatore } from './sessione'

// l'icona accanto al nome è la stessa della scheda del browser (REQ-UI-53): un file solo, public/favicon.svg
const ICONA = `${import.meta.env.BASE_URL}favicon.svg`

const VOCI = [
  { a: '/', nome: tr('Il progetto'), titolo: tr('Il progetto'), icona: Info, esatto: true },
  { a: '/fonti', nome: tr('Fonti'), titolo: tr('Fonti e corpus'), icona: Library, esatto: false },
  { a: '/schede', nome: tr('Schede'), titolo: tr('Schede di persone e gruppi'), icona: Users, esatto: false },
  { a: '/esplora', nome: tr('Esplora'), titolo: tr('Esplora le reti'), icona: Network, esatto: false },
  { a: '/revisione', nome: tr('Revisione'), titolo: tr('Coda di revisione'), icona: ClipboardCheck, esatto: false },
  { a: '/bibliografia', nome: tr('Bibliografia'), titolo: tr('Bibliografia per temi'), icona: BookMarked, esatto: false },
  { a: '/amministrazione', nome: tr('Amministrazione'), titolo: tr('Amministrazione'), icona: Settings, esatto: false },
]

// con il portale riservato, chi non ha fatto l'accesso vede solo le sezioni aperte a tutti (REQ-NF-14) e «Il progetto»
const NOMI: Record<string, string> = { '/': 'progetto', '/fonti': 'fonti', '/schede': 'schede', '/esplora': 'esplora', '/bibliografia': 'bibliografia', '/revisione': 'revisione', '/amministrazione': 'amministrazione' }
// e la voce «Suggerimenti» (REQ-UI-67); chi ha un account, con il menu già pieno, la trova nel piè di pagina
const SUGGERIMENTI = { a: '/suggerimenti', nome: tr('Suggerimenti'), titolo: tr('Suggerimenti'), icona: MessageSquare, esatto: true }
const voci = computed(() => {
  const aperte = VOCI.filter(v => sezionePubblica(sessione.value, NOMI[v.a]))
  return visitatore.value && aperte.length ? [...aperte, SUGGERIMENTI] : aperte
})
/** nel piè di pagina solo se non è già nel menu, perché sul telefono resti di una riga (REQ-UI-52) */
const suggerimentiNelPie = computed(() => !STATIC && !voci.value.includes(SUGGERIMENTI))
const router = useRouter()
const route = useRoute()
watch(() => sessione.value.autenticato, a => (a ? avviaControllo() : fermaControllo()), { immediate: true })
// attività in corso (REQ-UI-29): solo per gli amministratori, che avviano importazioni, controlli e arricchimenti
watch(() => sessione.value.amministratore, a => (a ? avviaAttivita() : fermaAttivita()), { immediate: true })
// proposte da decidere (REQ-UI-32): il numero sulla voce Amministrazione, come le notifiche non lette
watch(() => sessione.value.amministratore, a => (a ? avviaDaDecidere() : fermaDaDecidere()), { immediate: true })
const conProposte = (a: string) => a === '/amministrazione' && !STATIC && sessione.value.amministratore && daDecidere.value.totale > 0
const titoloVoce = (v: { a: string; titolo: string }) => conProposte(v.a) ? `${v.titolo}: ${descrivi(daDecidere.value)}` : v.titolo

// le sezioni non tradotte restano in italiano: lo si dice a chi legge e, con lang, ai lettori di schermo (REQ-UI-57)
const inItaliano = computed(() => LINGUA !== 'it' && !!route.name && !TRADOTTE.includes(String(route.name)))

// il piè di pagina compare insieme alla prima pagina: prima starebbe in alto, sotto un corpo ancora vuoto, e
// l'arrivo del testo lo farebbe saltare in fondo (REQ-NF-13)
const pronta = ref(false)
router.isReady().catch(() => {}).then(() => { pronta.value = true })

const uscendo = ref(false)
async function chiudiSessione() {
  uscendo.value = true
  try { await esci() } finally { uscendo.value = false }
  await router.push({ name: sezionePubblica(sessione.value, 'progetto') ? 'progetto' : 'accedi' })
}
</script>

<template>
  <AttributionBand />
  <header class="site">
    <RouterLink to="/" class="brand"><img class="brand-icona" :src="ICONA" alt="" width="32" height="32" /><span class="brand-lungo">Medieval Sources Network</span><span class="brand-corto" aria-hidden="true">MSN</span></RouterLink>
    <nav v-if="voci.length" class="principale" :aria-label="tr('Sezioni del portale')">
      <RouterLink v-for="v in voci" :key="v.a" :to="v.a" :title="titoloVoce(v)" :aria-label="titoloVoce(v)"
                  :class="{ attiva: v.esatto ? route.path === v.a : route.path.startsWith(v.a) || (v.a === '/fonti' && /^\/(lettore|qualita)/.test(route.path)) }">
        <span class="icona-voce"><component :is="v.icona" :size="22" aria-hidden="true" /><span v-if="conProposte(v.a)"
          class="contatore-voce" aria-hidden="true">{{ cifra(daDecidere.totale) }}</span></span><span class="etichetta">{{ v.nome }}</span>
      </RouterLink>
    </nav>
    <div class="azioni">
      <SceltaLingua v-if="!STATIC" />
      <AttivitaInCorso v-if="!STATIC && sessione.amministratore" />
      <CampanellaNotifiche v-if="!STATIC && sessione.autenticato" />
      <MenuUtente :uscendo="uscendo" @esci="chiudiSessione" />
    </div>
    <div v-if="navigando" class="apertura" role="status"><span class="sr-only">{{ tr('Apro la pagina…') }}</span></div>
  </header>
  <div v-if="STATIC" class="demo">
    {{ tr('Versione dimostrativa in sola lettura: un\'istantanea dei dati del portale. Le decisioni di revisione e i controlli sono disattivati; in Esplora si può aprire una selezione di combinazioni precalcolate.') }}
  </div>
  <InvitoLingua v-if="!STATIC" />
  <div v-if="inItaliano" class="demo">{{ tr('Questa sezione è disponibile solo in italiano.') }}</div>
  <main :class="{ largo: route.name === 'esplora' }" :lang="inItaliano ? 'it' : undefined">
    <RouterView />
  </main>
  <footer v-if="pronta" class="site">
    <CitazioneRiga />
    <nav :aria-label="tr('Informazioni sul portale')">
      <a :href="CREDITI.progettoUrl">{{ CREDITI.progetto }}</a>
      <RouterLink v-if="suggerimentiNelPie" :to="{ name: 'suggerimenti' }">{{ tr('Suggerimenti') }}</RouterLink>
      <RouterLink :to="{ name: 'come-citare' }">{{ tr('Come citare') }}</RouterLink>
      <RouterLink :to="{ name: 'note-legali' }">{{ tr('Note legali') }}</RouterLink>
      <RouterLink :to="{ name: 'privacy' }">{{ tr('Privacy') }}</RouterLink>
    </nav>
  </footer>
</template>
