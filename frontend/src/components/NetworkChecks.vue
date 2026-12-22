<!-- Verifiche di una rete: robustezza delle classifiche e confronto con un modello nullo (REQ-VAL-51). -->
<script setup lang="ts">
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
  modularita: 'Modularità (Louvain)', comunita: 'Comunità', archi: 'Archi (coppie distinte)',
  clustering_medio: 'Clustering medio', nodi_componente_principale: 'Nodi nella componente principale',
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
const f = (x: number | null | undefined, d = 3) => (x === null || x === undefined ? '–' : Number.isInteger(x) ? String(x) : x.toFixed(d))
const p = (s: Sintesi) => (s.p <= 1 / ((nullo.value?.campioni ?? 100) + 1) + 1e-9 ? `< ${(0.01).toFixed(2)}` : s.p.toFixed(2))

async function calcola() {
  busy.value = true; error.value = ''
  try { await post(`reti/${props.run.id}/verifica/`, { campioni: 100 }); emit('updated') }
  catch (e) { error.value = (e as Error).message }
  finally { busy.value = false }
}
</script>

<template>
  <section class="checks">
    <h2>Verifiche della rete</h2>
    <template v-if="robust || nullo">
      <template v-if="robust">
        <h3>Le classifiche reggono se cambio le scelte di costruzione?</h3>
        <p class="muted">Tau di Kendall tra la classifica di questa rete e quella della variante (1 = identica), e quota dei primi 10 nodi che restano tra i primi 10 (Kendall 1938; Borgatti, Carley e Krackhardt 2006).</p>
        <table>
          <thead><tr><th>Variante</th><th class="num">Nodi in comune</th><th class="num">τ forza</th><th class="num">τ betweenness</th><th class="num">Primi 10 (betweenness)</th></tr></thead>
          <tbody>
            <tr v-for="v in robust.varianti" :key="v.variante">
              <td>{{ v.variante }}</td><td class="num">{{ v.nodi_comuni }}</td>
              <td class="num">{{ f(v.forza.tau, 2) }}</td><td class="num">{{ f(v.betweenness.tau, 2) }}</td>
              <td class="num">{{ v.betweenness.primi_10 === null ? '–' : `${Math.round(v.betweenness.primi_10 * 100)}%` }}</td>
            </tr>
          </tbody>
        </table>
        <p v-if="sezioni" class="sezioni">
          Togliendo {{ robust.tolta === 'fonte' ? 'una fonte' : 'una sezione' }} alla volta
          ({{ sezioni.n }} {{ robust.tolta === 'fonte' ? 'fonti' : 'sezioni' }}), il τ della betweenness resta tra
          <strong>{{ f(sezioni.min, 2) }}</strong> e <strong>{{ f(sezioni.max, 2) }}</strong>;
          {{ robust.tolta === 'fonte' ? 'la fonte' : 'la sezione' }} che pesa di più è
          <strong>{{ robust.sezione_piu_influente }}</strong>.
        </p>
        <p v-else-if="(robust.sezioni ?? 0) > 1" class="sezioni muted">
          Una sola fonte con {{ robust.sezioni }} sezioni: il confronto togliendo una sezione alla volta non si calcola
          oltre 30 sezioni.
        </p>
      </template>

      <template v-if="nullo">
        <h3>La struttura è più di quanto ci si aspetta dal caso?</h3>
        <p class="muted">{{ nullo.campioni }} reti casuali che conservano quante volte compare ogni persona e quante persone ha ogni unità di testo (Strona et al. 2014; Neal, Domagalski e Sagan 2021). Anche le reti casuali hanno modularità alta (Guimerà, Sales-Pardo e Amaral 2004): conta lo scarto. Con {{ nullo.campioni }} campioni il p più piccolo misurabile è circa 0,01.</p>
        <table>
          <thead><tr><th>Statistica</th><th class="num">Osservato</th><th class="num">Atteso dal caso</th><th class="num">z</th><th class="num">p</th></tr></thead>
          <tbody>
            <tr v-for="(s, k) in nullo.globali" :key="k">
              <td>{{ STAT_LABEL[k] ?? k }}</td><td class="num">{{ f(s.osservato) }}</td>
              <td class="num">{{ f(s.media) }} ± {{ f(s.dev) }}</td><td class="num">{{ f(s.z, 1) }}</td><td class="num">{{ p(s) }}</td>
            </tr>
          </tbody>
        </table>
        <div class="grid2">
          <div>
            <h3>Intermediari oltre il caso</h3>
            <p class="muted">Betweenness più alta di quanto spieghi la sola frequenza delle menzioni (z ≥ 2).</p>
            <ol class="estremi"><li v-for="n in intermediari" :key="n.id">{{ n.label }} <span class="muted">z {{ f(n.z, 1) }}</span></li></ol>
            <p v-if="!intermediari.length" class="muted">Nessuno.</p>
          </div>
          <div>
            <h3>Meno partner del previsto</h3>
            <p class="muted">Persone citate spesso ma con pochi interlocutori distinti (grado, z ≤ −2).</p>
            <ol class="estremi"><li v-for="n in pochiPartner" :key="n.id">{{ n.label }} <span class="muted">{{ n.osservato }} invece di {{ f(n.media, 0) }}, z {{ f(n.z, 1) }}</span></li></ol>
            <p v-if="!pochiPartner.length" class="muted">Nessuno.</p>
          </div>
        </div>
      </template>
    </template>
    <template v-else>
      <p class="muted">Nessuna verifica calcolata per questa rete.</p>
      <button v-if="!STATIC" :disabled="busy" :aria-busy="busy" @click="calcola">{{ busy ? 'Calcolo in corso…' : 'Calcola le verifiche' }}</button>
    </template>
    <p v-if="error" class="error">{{ error }}</p>
  </section>
</template>
