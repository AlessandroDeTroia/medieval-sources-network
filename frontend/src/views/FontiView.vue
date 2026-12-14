<!-- Fonti e corpus: edizioni importate, esito del corpus e indicatori di qualità. In alto che cosa si può fare qui
     (REQ-UI-23); le azioni di ogni versione sono icone con suggerimento (REQ-UI-22).
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later -->
<script setup lang="ts">
import { BookOpen, CircleCheck, CircleX, ClipboardCheck, Gauge, Pin, PowerOff, ShieldAlert, TriangleAlert, X } from 'lucide-vue-next'
import { computed, onMounted, ref, type Component } from 'vue'
import { get, type Corpus, type Page, type Source, type SourceVersion, type StatoVersioni } from '../api'
import ConfrontoVersione from '../components/ConfrontoVersione.vue'
import CosaPuoiFare from '../components/CosaPuoiFare.vue'
import IconaAzione from '../components/IconaAzione.vue'
import { PERMESSI_FONTI } from '../permessi'

const corpora = ref<Corpus[]>([])
const sources = ref<Source[]>([])
const versions = ref<SourceVersion[]>([])
const selected = ref<SourceVersion | null>(null)
const inUso = ref<Map<number, StatoVersioni>>(new Map())
const error = ref('')

const versionsBySource = computed(() => {
  const m = new Map<number, SourceVersion[]>()
  for (const v of versions.value) m.set(v.source, [...(m.get(v.source) ?? []), v])
  return m
})
/** Esito con colore, icona e parola: il colore da solo non basta a distinguerli. */
const ESITI: Record<string, { classe: string; icona: Component; spiega: string }> = {
  accettato: { classe: 'accettato', icona: CircleCheck, spiega: 'Supera tutti i controlli richiesti per entrare nelle reti.' },
  'accettato con riserva': { classe: 'riserva', icona: TriangleAlert, spiega: 'Entra nelle reti, con indicatori da tenere d\'occhio.' },
  'in quarantena': { classe: 'quarantena', icona: ShieldAlert, spiega: 'Importata ma da rivedere: un amministratore decide se accettarla.' },
  rifiutato: { classe: 'rifiutato', icona: CircleX, spiega: 'Non entra nelle reti.' },
}
const esito = (o: string) => ESITI[o] ?? { classe: '', icona: TriangleAlert, spiega: '' }
const fmt = (v: number | null) => (v === null || v === undefined ? '–' : Number.isInteger(v) ? String(v) : v.toFixed(3))
const nomeVersione = (v: SourceVersion) => v.label || v.sha256.slice(0, 12)
function apriQualita(v: SourceVersion) { selected.value = selected.value?.id === v.id ? null : v }

onMounted(async () => {
  try {
    const [c, s, v] = await Promise.all([
      get<Page<Corpus>>('corpora/'), get<Page<Source>>('fonti/'), get<Page<SourceVersion>>('versioni/'),
    ])
    corpora.value = c.results; sources.value = s.results; versions.value = v.results
  } catch (e) { error.value = (e as Error).message }
  try {   // quale versione usano reti ed Esplora: l'ultima, o una precedente fissata (REQ-AGG-08)
    inUso.value = new Map((await get<StatoVersioni[]>('fonti/versioni-in-uso/')).map(x => [x.fonte, x]))
  } catch { /* lo stato si mostra solo se c'è */ }
})
</script>

<template>
  <h1>Fonti e corpus</h1>
  <p class="muted">Le edizioni importate dai portali, con l'esito della valutazione di qualità.
    <span v-if="corpora.length">Corpus: <span v-for="c in corpora" :key="c.id" class="tag corpus">{{ c.name }}</span></span></p>
  <CosaPuoiFare sezione="fonti" :voci="PERMESSI_FONTI" />
  <p v-if="error" class="error" role="alert">{{ error }}</p>

  <div class="scorri">
    <table>
      <thead><tr><th>Fonte</th><th>Portale</th><th>Tipo</th><th>Versione</th><th>Esito</th><th><span class="sr-only">Azioni</span></th></tr></thead>
      <tbody>
        <template v-for="s in sources" :key="s.id">
          <tr v-for="(v, i) in versionsBySource.get(s.id) ?? [null]" :key="v?.id ?? `s${s.id}`" :class="{ scelta: v && selected?.id === v.id }">
            <td><strong v-if="i === 0">{{ s.title }}</strong>
              <span v-if="i === 0 && s.attiva === false" class="tag rifiutato spenta" :title="`Disattivata: ${s.disattivata_motivo}`">
                <PowerOff :size="12" aria-hidden="true" /> disattivata</span></td>
            <td>{{ i === 0 ? s.portal : '' }}</td>
            <td>{{ i === 0 ? s.kind : '' }}</td>
            <td><code v-if="v" :title="v.sha256">{{ nomeVersione(v) }}</code><span v-else class="muted">non importata</span>
              <span v-if="v && inUso.get(s.id)?.in_uso === v.id" class="tag accettato in-uso"
                    :title="inUso.get(s.id)?.fissata ? `Fissata da un amministratore: ${inUso.get(s.id)?.motivo}` : 'Ultima versione importata: la usano reti ed Esplora'">
                <Pin :size="12" aria-hidden="true" /> in uso</span></td>
            <td><span v-if="v" class="tag esito" :class="esito(v.outcome).classe" :title="esito(v.outcome).spiega">
              <component :is="esito(v.outcome).icona" :size="13" aria-hidden="true" /> {{ v.outcome }}</span></td>
            <td v-if="v" class="azioni">
              <IconaAzione :icona="Gauge" :etichetta="`Indicatori di qualità: ${s.title}, ${nomeVersione(v)}`" lato="destra" :premuto="selected?.id === v.id" @click="apriQualita(v)" />
              <IconaAzione :icona="BookOpen" :etichetta="`Leggi il testo: ${s.title}, ${nomeVersione(v)}`" lato="destra" :to="{ name: 'lettore', params: { version: v.id } }" />
              <IconaAzione :icona="ClipboardCheck" :etichetta="`Revisione: ${s.title}, ${nomeVersione(v)}`" lato="destra" :to="{ name: 'revisione', query: { versione: v.id } }" />
            </td>
            <td v-else></td>
          </tr>
        </template>
      </tbody>
    </table>
  </div>

  <section v-if="selected" class="card qualita" aria-labelledby="titolo-qualita">
    <div class="testa">
      <h2 id="titolo-qualita">Indicatori di qualità – versione {{ nomeVersione(selected) }}</h2>
      <IconaAzione :icona="X" etichetta="Chiudi gli indicatori" variante="tenue" lato="destra" @click="selected = null" />
    </div>
    <p>
      Esito: <span class="tag esito" :class="esito(selected.outcome).classe"><component :is="esito(selected.outcome).icona" :size="13" aria-hidden="true" /> {{ selected.outcome }}</span>
      · Pubblicabile: <strong>{{ selected.evaluation?.pubblicabile ? 'sì' : 'no' }}</strong>
      <span v-if="selected.outcome_reason" class="muted"> · {{ selected.outcome_reason }}</span>
    </p>
    <table>
      <thead><tr><th>Indicatore</th><th class="num">Valore</th><th>Livello</th></tr></thead>
      <tbody>
        <tr v-for="ind in selected.evaluation?.indicatori ?? []" :key="ind.code">
          <td>{{ ind.label }} <span v-if="ind.solo_pubblicazione" class="muted">(solo per la pubblicazione)</span></td>
          <td class="num">{{ fmt(ind.valore) }}</td>
          <td><span class="tag" :class="ind.livello">{{ ind.livello }}</span></td>
        </tr>
      </tbody>
    </table>
    <ConfrontoVersione :versione="selected" />
  </section>
</template>

<style scoped>
.scorri { overflow-x: auto; }
.azioni { display: flex; gap: .3rem; white-space: nowrap; }
.tag.spenta { display: inline-flex; align-items: center; gap: .2rem; margin-left: .3rem; }
.tag.esito, .tag.in-uso { display: inline-flex; align-items: center; gap: .25rem; }
.tag.in-uso { margin-left: .3rem; }
.tag.corpus { margin-right: .3rem; }
tr.scelta td { background: var(--highlight); }
.qualita { margin-top: 1.5rem; }
.testa { display: flex; align-items: center; gap: .5rem; }
.testa h2 { margin: 0; flex: 1; }
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
</style>
