<!-- Verifiche di una rete: robustezza delle classifiche e confronto con un modello nullo (REQ-VAL-51). -->
<script setup lang="ts">
import { decimali, percento, tr } from '../lingua'
import { computed, ref } from 'vue'
import { STATIC, post, type NetworkRun, type Sintesi } from '../api'

const props = defineProps<{ run: NetworkRun }>()
const emit = defineEmits<{ updated: [] }>()
const busy = ref(false)
const error = ref('')

const robust = computed(() => props.run.checks?.find(c => c.kind === 'robustezza')?.result)
const nullo = computed(() => props.run.checks?.find(c => c.kind === 'modello nullo')?.result)
const label = computed(() => new Map(props.run.nodes.map(([id, l]) => [String(id), l])))

const STAT_LABEL: Record<string, string> = {
  modularita: tr('Modularità (Louvain)'), comunita: tr('Comunità'), archi: tr('Archi (coppie distinte)'),
  clustering_medio: tr('Clustering medio'), nodi_componente_principale: tr('Nodi nella componente principale'),
}
const sezioni = computed(() => {
  const s = robust.value?.senza_una_sezione ?? []
  const taus = s.map(x => x.betweenness.tau).filter((t): t is number => t !== null)
  return taus.length ? { min: Math.min(...taus), max: Math.max(...taus), n: s.length } : null
})
function estremi(misura: 'grado' | 'betweenness', segno: 1 | -1, n = 8) {
  return Object.entries(nullo.value?.per_nodo ?? {})
    .filter(([, v]) => v[misura].z !== null && segno * (v[misura].z as number) >= 2)
    .sort((a, b) => segno * ((b[1][misura].z as number) - (a[1][misura].z as number)))
    .slice(0, n)
    .map(([id, v]) => ({ id, label: label.value.get(id) ?? id, ...v[misura] }))
}
const intermediari = computed(() => estremi('betweenness', 1))
const pochiPartner = computed(() => estremi('grado', -1))
const f = (x: number | null | undefined, d = 3) => (x === null || x === undefined ? '–' : Number.isInteger(x) ? String(x) : decimali(x, d))
const p = (s: Sintesi) => (s.p <= 1 / ((nullo.value?.campioni ?? 100) + 1) + 1e-9 ? `< ${decimali(0.01, 2)}` : decimali(s.p, 2))

async function calcola() {
  busy.value = true; error.value = ''
  try { await post(`reti/${props.run.id}/verifica/`, { campioni: 100 }); emit('updated') }
  catch (e) { error.value = (e as Error).message }
  finally { busy.value = false }
}
</script>

<template>
  <section class="checks">
    <h2>{{ tr('Verifiche della rete') }}</h2>
    <template v-if="robust || nullo">
      <template v-if="robust">
        <h3>{{ tr('Le classifiche reggono se cambio le scelte di costruzione?') }}</h3>
        <p class="muted">{{ tr('Tau di Kendall tra la classifica di questa rete e quella della variante (1 = identica), e quota dei primi 10 nodi che restano tra i primi 10 (Kendall 1938; Borgatti, Carley e Krackhardt 2006).') }}</p>
        <table>
          <thead><tr><th>{{ tr('Variante') }}</th><th class="num">{{ tr('Nodi in comune') }}</th><th class="num">{{ tr('τ forza') }}</th><th class="num">{{ tr('τ betweenness') }}</th><th class="num">{{ tr('Primi 10 (betweenness)') }}</th></tr></thead>
          <tbody>
            <tr v-for="v in robust.varianti" :key="v.variante">
              <td>{{ v.variante }}</td><td class="num">{{ v.nodi_comuni }}</td>
              <td class="num">{{ f(v.forza.tau, 2) }}</td><td class="num">{{ f(v.betweenness.tau, 2) }}</td>
              <td class="num">{{ v.betweenness.primi_10 === null ? '–' : percento(v.betweenness.primi_10) }}</td>
            </tr>
          </tbody>
        </table>
        <p v-if="sezioni" class="sezioni">
          {{ tr('Togliendo {0} alla volta ({1} {2}), il τ della betweenness resta tra', { 0: robust.tolta === 'fonte' ? tr('una fonte') : tr('una sezione'), 1: sezioni.n, 2: robust.tolta === 'fonte' ? tr('fonti') : tr('sezioni') }) }}
          <strong>{{ f(sezioni.min, 2) }}</strong> {{ tr('e') }} <strong>{{ f(sezioni.max, 2) }}</strong>{{ tr('; {0} che pesa di più è', { 0: robust.tolta === 'fonte' ? tr('la fonte') : tr('la sezione') }) }}
          <strong>{{ robust.sezione_piu_influente }}</strong>.
        </p>
        <p v-else-if="(robust.sezioni ?? 0) > 1" class="sezioni muted">
          {{ tr('Una sola fonte con {0} sezioni: il confronto togliendo una sezione alla volta non si calcola oltre 30 sezioni.', { 0: robust.sezioni }) }}
        </p>
      </template>

      <template v-if="nullo">
        <h3>{{ tr('La struttura è più di quanto ci si aspetta dal caso?') }}</h3>
        <p class="muted">{{ tr('{0} reti casuali che conservano quante volte compare ogni persona e quante persone ha ogni unità di testo (Strona et al. 2014; Neal, Domagalski e Sagan 2021). Anche le reti casuali hanno modularità alta (Guimerà, Sales-Pardo e Amaral 2004): conta lo scarto. Con {1} campioni il p più piccolo misurabile è circa 0,01.', { 0: nullo.campioni, 1: nullo.campioni }) }}</p>
        <table>
          <thead><tr><th>{{ tr('Statistica') }}</th><th class="num">{{ tr('Osservato') }}</th><th class="num">{{ tr('Atteso dal caso') }}</th><th class="num">z</th><th class="num">p</th></tr></thead>
          <tbody>
            <tr v-for="(s, k) in nullo.globali" :key="k">
              <td>{{ STAT_LABEL[k] ?? k }}</td><td class="num">{{ f(s.osservato) }}</td>
              <td class="num">{{ f(s.media) }} ± {{ f(s.dev) }}</td><td class="num">{{ f(s.z, 1) }}</td><td class="num">{{ p(s) }}</td>
            </tr>
          </tbody>
        </table>
        <div class="grid2">
          <div>
            <h3>{{ tr('Intermediari oltre il caso') }}</h3>
            <p class="muted">{{ tr('Betweenness più alta di quanto spieghi la sola frequenza delle menzioni (z ≥ 2).') }}</p>
            <ol class="estremi"><li v-for="n in intermediari" :key="n.id">{{ n.label }} <span class="muted">{{ tr('z {0}', { 0: f(n.z, 1) }) }}</span></li></ol>
            <p v-if="!intermediari.length" class="muted">{{ tr('Nessuno.') }}</p>
          </div>
          <div>
            <h3>{{ tr('Meno partner del previsto') }}</h3>
            <p class="muted">{{ tr('Persone citate spesso ma con pochi interlocutori distinti (grado, z ≤ −2).') }}</p>
            <ol class="estremi"><li v-for="n in pochiPartner" :key="n.id">{{ n.label }} <span class="muted">{{ tr('{0} invece di {1}, z {2}', { 0: n.osservato, 1: f(n.media, 0), 2: f(n.z, 1) }) }}</span></li></ol>
            <p v-if="!pochiPartner.length" class="muted">{{ tr('Nessuno.') }}</p>
          </div>
        </div>
      </template>
    </template>
    <template v-else>
      <p class="muted">{{ tr('Nessuna verifica calcolata per questa rete.') }}</p>
      <button v-if="!STATIC" :disabled="busy" :aria-busy="busy" @click="calcola">{{ busy ? tr('Calcolo in corso…') : tr('Calcola le verifiche') }}</button>
    </template>
    <p v-if="error" class="error">{{ error }}</p>
  </section>
</template>
