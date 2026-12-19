<!-- Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later -->
<script setup lang="ts">
// Navigazione (REQ-UI-19): icona ed etichetta sugli schermi larghi, solo icona (con nome accessibile e suggerimento)
// su quelli stretti, dove la barra scende in basso come nelle applicazioni per telefono. Le etichette restano
// sugli schermi larghi perché icone con etichetta si imparano e si ricordano meglio delle sole icone
// (Wiedenbeck 1999, doi:10.1080/014492999119129); la pagina attiva è sempre evidente (Nielsen e Molich 1990).
import { ClipboardCheck, Library, Network, Settings, Users } from 'lucide-vue-next'
import { watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AttributionBand from './components/AttributionBand.vue'
import AttivitaInCorso from './components/AttivitaInCorso.vue'
import CampanellaNotifiche from './components/CampanellaNotifiche.vue'
import MenuUtente from './components/MenuUtente.vue'
import { STATIC } from './api'
import { avviaAttivita, fermaAttivita } from './attivita'
import { avviaControllo, fermaControllo } from './notifiche'
import { avviaDaDecidere, cifra, daDecidere, descrivi, fermaDaDecidere } from './proposte'
import { esci, sessione } from './sessione'

const VOCI = [
  { a: '/', nome: 'Fonti', titolo: 'Fonti e corpus', icona: Library, esatto: true },
  { a: '/schede', nome: 'Schede', titolo: 'Schede di persone e gruppi', icona: Users, esatto: false },
  { a: '/esplora', nome: 'Esplora', titolo: 'Esplora le reti', icona: Network, esatto: false },
  { a: '/revisione', nome: 'Revisione', titolo: 'Coda di revisione', icona: ClipboardCheck, esatto: false },
  { a: '/amministrazione', nome: 'Amministrazione', titolo: 'Amministrazione', icona: Settings, esatto: false },
]

const router = useRouter()
const route = useRoute()
watch(() => sessione.value.autenticato, a => (a ? avviaControllo() : fermaControllo()), { immediate: true })
// attività in corso (REQ-UI-29): solo per gli amministratori, che avviano importazioni, controlli e arricchimenti
watch(() => sessione.value.amministratore, a => (a ? avviaAttivita() : fermaAttivita()), { immediate: true })
// proposte da decidere (REQ-UI-32): il numero sulla voce Amministrazione, come le notifiche non lette
watch(() => sessione.value.amministratore, a => (a ? avviaDaDecidere() : fermaDaDecidere()), { immediate: true })
const conProposte = (a: string) => a === '/amministrazione' && !STATIC && sessione.value.amministratore && daDecidere.value.totale > 0
const titoloVoce = (v: { a: string; titolo: string }) => conProposte(v.a) ? `${v.titolo}: ${descrivi(daDecidere.value)}` : v.titolo

async function chiudiSessione() {
  await esci()
  await router.push(sessione.value.accesso_riservato ? { name: 'accedi' } : '/')
}
</script>

<template>
  <AttributionBand />
  <header class="site">
    <RouterLink to="/" class="brand"><span class="brand-lungo">Medieval Sources Network</span><span class="brand-corto" aria-hidden="true">MSN</span></RouterLink>
    <nav v-if="!sessione.accesso_riservato || sessione.autenticato" class="principale" aria-label="Sezioni del portale">
      <RouterLink v-for="v in VOCI" :key="v.a" :to="v.a" :title="titoloVoce(v)" :aria-label="titoloVoce(v)"
                  :class="{ attiva: v.esatto ? route.path === v.a || route.path.startsWith('/lettore') : route.path.startsWith(v.a) }">
        <span class="icona-voce"><component :is="v.icona" :size="22" aria-hidden="true" /><span v-if="conProposte(v.a)"
          class="contatore-voce" aria-hidden="true">{{ cifra(daDecidere.totale) }}</span></span><span class="etichetta">{{ v.nome }}</span>
      </RouterLink>
    </nav>
    <div class="azioni">
      <AttivitaInCorso v-if="!STATIC && sessione.amministratore" />
      <CampanellaNotifiche v-if="!STATIC && sessione.autenticato" />
      <MenuUtente @esci="chiudiSessione" />
    </div>
  </header>
  <div v-if="STATIC" class="demo">
    Versione dimostrativa in sola lettura: un'istantanea dei dati del portale.
    Le decisioni di revisione e i controlli sono disattivati; in Esplora si possono aprire le reti salvate e una selezione di combinazioni precalcolate.
  </div>
  <main :class="{ largo: route.name === 'esplora' }">
    <RouterView />
  </main>
  <footer class="site">
    <p>
      <strong>Medieval Sources Network</strong> è opera di <strong>Alessandro De Troia</strong>
      (<a href="mailto:alessandrodetroia@gmail.com">alessandrodetroia@gmail.com</a>,
      ORCID <a href="https://orcid.org/0009-0004-0661-6516">0009-0004-0661-6516</a>).
    </p>
    <p>
      Codice: <a href="https://github.com/AlessandroDeTroia/medieval-sources-network">AGPL-3.0-or-later</a>.
      I dati derivati dalle fonti mantengono la licenza delle edizioni di origine (CC BY-NC-SA).
    </p>
  </footer>
</template>
