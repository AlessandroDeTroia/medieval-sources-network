<!-- Scaricare la rete disegnata (REQ-ESP-01, docs/esporta.md): formato, pulsante e, per chi non ha un account, il motivo e
     il collegamento per entrare. Il file lo scrive il server, che è anche l'unico a decidere chi può averlo.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later -->
<script setup lang="ts">
import { Download, LogIn } from 'lucide-vue-next'
import { computed, ref } from 'vue'
import { useRoute } from 'vue-router'
import { STATIC, scaricaFile, type RichiestaRete } from '../api'
import { tr } from '../lingua'
import { ESPORTARE_RETI, chiPuo, ruoloDi } from '../permessi'
import { sessione } from '../sessione'
import IconaAzione from './IconaAzione.vue'

const props = defineProps<{
  /** la rete che si vede, preparata solo al momento di scaricarla */
  richiesta: () => Omit<RichiestaRete, 'formato'>
  /** ci sono livelli delle relazioni accesi, e la rete non è una salvata che non li conserva */
  livelli: boolean
}>()
const emit = defineEmits<{ scaricato: [dati: Blob, nome: string]; errore: [messaggio: string]; inizio: [] }>()
const route = useRoute()

const FORMATI = [
  { id: 'graphml', nome: 'GraphML', nota: tr('Per Gephi, Cytoscape, igraph e NetworkX: nodi con le misure e legami con il peso.') },
  { id: 'gexf', nome: 'GEXF (Gephi)', nota: tr('Il formato di Gephi: nodi con le misure e legami con il peso.') },
  { id: 'csv-nodi', nome: tr('Nodi (CSV)'), nota: tr('Una riga per nodo, con le misure: si apre con un foglio di calcolo.') },
  { id: 'csv-archi', nome: tr('Legami (CSV)'), nota: tr('Una riga per legame, con il peso: si apre con un foglio di calcolo.') },
]
const A_LIVELLI = [
  { id: 'graphml-livelli', nome: tr('GraphML, un legame per livello'), nota: tr('Ogni livello ha i suoi legami, con il peso di quel livello.') },
  { id: 'csv-livelli', nome: tr('Legami per livello (CSV)'), nota: tr('Una riga per legame e livello, con il peso di quel livello.') },
  { id: 'muxviz', nome: 'muxViz (ZIP)', nota: tr('Elenco esteso dei legami, livelli e nodi per muxViz.') },
  { id: 'multinet', nome: 'multinet, uunet (ZIP)', nota: tr('Per il pacchetto R multinet e la libreria Python uunet.') },
]
const scelto = ref('graphml')
/** Spenti i livelli, un formato a più livelli scelto prima non vale più. */
const formato = computed({
  get: () => !props.livelli && A_LIVELLI.some(f => f.id === scelto.value) ? 'graphml' : scelto.value,
  set: v => { scelto.value = v },
})
const nota = computed(() => [...FORMATI, ...A_LIVELLI].find(f => f.id === formato.value)!.nota)
const permesso = computed(() => chiPuo(ESPORTARE_RETI, ruoloDi(sessione.value, STATIC)))
const perche = computed(() => permesso.value.puoi ? undefined
  : STATIC ? tr('Nella versione dimostrativa la rete non si scarica: si può dal portale, con un account.') : tr('Per scaricare la rete serve un account.'))

const occupato = ref(false)
async function scarica() {
  occupato.value = true
  emit('inizio')
  try {
    const { dati, nome } = await scaricaFile('esplora/esporta/', { formato: formato.value, ...props.richiesta() })
    emit('scaricato', dati, nome)
  } catch (e) { emit('errore', (e as Error).message) } finally { occupato.value = false }
}
</script>

<template>
  <section class="esporta-rete" aria-labelledby="titolo-esporta-rete">
    <h3 id="titolo-esporta-rete">{{ tr('Rete') }}</h3>
    <div class="riga">
      <label>{{ tr('Formato') }}
        <select v-model="formato">
          <option v-for="f in FORMATI" :key="f.id" :value="f.id">{{ f.nome }}</option>
          <optgroup :label="tr('A più livelli')" :disabled="!livelli">
            <option v-for="f in A_LIVELLI" :key="f.id" :value="f.id" :disabled="!livelli">{{ f.nome }}</option>
          </optgroup>
        </select></label>
      <IconaAzione :icona="Download" :testo="tr('Scarica la rete')" :etichetta="tr('Scarica la rete disegnata')" variante="primaria"
                   :bloccato="perche" :occupato="occupato" @click="scarica" />
    </div>
    <p v-if="perche" class="serve">{{ perche }}
      <RouterLink v-if="permesso.accedi" :to="{ name: 'accedi', query: { dopo: route.fullPath } }"><LogIn :size="14" aria-hidden="true" /> {{ tr('Accedi') }}</RouterLink></p>
    <p class="muted small">{{ nota }}<template v-if="!livelli">{{ ` ${tr('I formati a più livelli vogliono almeno un livello delle relazioni acceso.')}` }}</template></p>
  </section>
</template>

<style scoped>
h3 { margin: 0 0 .4rem; font-size: 1rem; }
.riga { display: flex; flex-wrap: wrap; align-items: center; gap: .5rem; }
label { display: inline-flex; flex-direction: row; margin: 0; align-items: center; gap: .4rem; font-size: .85rem; }
p { margin: .4rem 0 0; }
.serve { font-size: .88rem; }
.serve a { display: inline-flex; align-items: center; gap: .2rem; white-space: nowrap; }
</style>
