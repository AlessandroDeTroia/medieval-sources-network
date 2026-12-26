<!-- La documentazione accanto alla rete di Esplora: per periodo documenti, tipi, persone per documento, archivi e durata,
     con i confini da spostare (REQ-CMP-13); quanto la rete e chi sta al centro dipendono da un solo fondo, e la rete senza
     quel fondo (REQ-QUA-10). Gli avvisi stanno prima della lettura; i numeri si aprono a richiesta.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later. -->
<script setup lang="ts">
import { LOCALE, percento, tr } from '../lingua'
import { computed, ref, watch } from 'vue'
import { STATIC, get, type Documentazione, type PeriodoDocumentato } from '../api'
import { ambitoDocumentato, centriPerPeriodo, daAvvisare, dopoLoSpostamento, letturaConfronto, letturaFondo, nomeFondo, nomePeriodo } from '../documentazione'
import Rotella from './Rotella.vue'

const props = defineProps<{ parametri: Record<string, string>; periodi: boolean }>()
const emit = defineEmits<{ scegli: [id: number]; periodo: [dal: number, al: number]; centri: [ids: number[]] }>()

const dati = ref<Documentazione | null>(null)
const prima = ref<Documentazione | null>(null)          // il risultato con i confini precedenti
const confini = ref<number[]>([])
const errore = ref('')
const carico = ref(false)

const ambito = computed(() => ambitoDocumentato(props.parametri))
const chiave = computed(() => JSON.stringify(ambito.value))
let richiesta = 0
async function carica() {
  if (STATIC) return
  const mia = ++richiesta
  errore.value = ''; carico.value = true
  try {
    const r = await get<Documentazione>('esplora/documentazione/', { ...ambito.value, ...(confini.value.length ? { confini: confini.value.join(',') } : {}) })
    if (mia === richiesta) dati.value = r
  } catch (e) { if (mia === richiesta) { errore.value = (e as Error).message; dati.value = null } }
  finally { if (mia === richiesta) carico.value = false }
}
watch(chiave, () => { confini.value = []; prima.value = null; void carica() }, { immediate: true })

const inizi = computed(() => (dati.value?.periodi ?? []).slice(1).map(p => p.dal))
const estremi = computed(() => { const p = dati.value?.periodi ?? []; return { da: p[0]?.dal ?? 0, a: p[p.length - 1]?.al ?? 0 } })
function cambia(nuovi: number[]) {
  prima.value = dati.value
  confini.value = nuovi
  void carica()
}
function sposta(i: number, e: Event) {
  const campo = e.target as HTMLInputElement
  const anno = Number(campo.value)
  const altri = inizi.value.filter((_, j) => j !== i)
  if (!Number.isInteger(anno) || anno <= estremi.value.da || anno > estremi.value.a || altri.includes(anno)) { campo.value = String(inizi.value[i]); return }
  cambia([...altri, anno].sort((a, b) => a - b))
}
const lungo = computed(() => [...(dati.value?.periodi ?? [])].sort((a, b) => b.anni - a.anni)[0])
/** Divide a metà il periodo più lungo. */
function aggiungi() { cambia([...inizi.value, lungo.value.dal + Math.ceil(lungo.value.anni / 2)].sort((a, b) => a - b)) }

const centri = computed(() => dati.value && props.periodi ? centriPerPeriodo(dati.value.periodi) : [])
watch(centri, c => emit('centri', [...new Set(c.flatMap(p => p.centri.map(x => x.id)))]))
const confronti = computed(() => {
  const d = dati.value
  return d ? d.confronti.map((c, i) => ({ avviso: daAvvisare(c), testo: letturaConfronto(d.periodi[i], d.periodi[i + 1], c, d.soglie.minimo_atti) })) : []
})
const spostato = computed(() => dati.value ? dopoLoSpostamento(prima.value, dati.value) : '')
const fondo = computed(() => dati.value ? letturaFondo(dati.value) : null)
const num = (n: number) => n.toLocaleString(LOCALE, { maximumFractionDigits: 1 })
const pct = percento
const primoTipo = (p: PeriodoDocumentato) => { const [t] = Object.entries(p.tipi); return t && p.atti ? `${tr(t[0])} ${pct(t[1] / p.atti)}` : '–' }
const primoFondo = (p: PeriodoDocumentato) => p.fondi[0] ? `${nomeFondo(p.fondi[0])} ${pct(p.fondi[0].quota)}` : '–'
const RIGHE: [string, (p: PeriodoDocumentato) => string][] = [
  [tr('Documenti'), p => num(p.atti)], [tr('Anni'), p => num(p.anni)], [tr('Persone per documento'), p => num(p.persone_per_atto)],
  [tr('Tipo principale'), primoTipo], [tr('Fondo principale'), primoFondo], [tr('Legami dal fondo principale'), p => p.fondi[0] && p.legami ? pct(p.fondi[0].quota_legami) : '–'], [tr('Con legami'), p => num(p.nodi)], [tr('Legami'), p => num(p.legami)],
]
</script>

<template>
  <section v-if="!STATIC" class="documentazione" :aria-label="periodi ? tr('Rete o documentazione') : tr('Da dove vengono i documenti')" :aria-busy="carico">
    <p v-if="carico && !dati" class="small"><Rotella :testo="tr('Guardo da dove vengono i documenti…')" /></p>
    <p v-if="errore" class="muted small">{{ tr('Documentazione non disponibile: {errore}', { errore }) }}</p>
    <template v-if="dati">
      <template v-if="periodi">
        <p v-for="(c, i) in confronti" :key="i" class="small" :class="{ avviso: c.avviso }">{{ c.testo }}</p>
        <p v-if="confronti.length" class="muted small soglie">{{ tr('soglia: {0}', { 0: tr('una voce cambia da {0} in su, tra 0 e 1; servono almeno {1} documenti per periodo', { 0: num(dati.soglie.simile), 1: dati.soglie.minimo_atti }) }) }}</p>
        <p v-if="spostato" class="small spostato" role="status">{{ spostato }}</p>
        <div v-if="centri.some(p => p.centri.length)" class="centri-periodo">
          <p class="muted small">{{ tr('Chi sta al centro, periodo per periodo') }}</p>
          <dl>
            <template v-for="p in centri" :key="p.dal">
              <dt><button type="button" class="link" :title="tr('Mostra la rete di questi anni')" @click="emit('periodo', p.dal, p.al)">{{ p.nome }}</button></dt>
              <dd><template v-for="(x, i) in p.centri" :key="x.id">{{ i ? ', ' : '' }}<button type="button" class="link" :title="tr('{0} legami', { 0: num(x.grado) })" @click="emit('scegli', x.id)">{{ x.label }}</button><template
                v-if="x.entra">{{ ' ' }}<small class="entra" :title="tr('Non era tra i primi dieci del periodo precedente')">{{ tr('entra') }}</small></template></template><template v-if="!p.centri.length">–</template></dd>
            </template>
          </dl>
        </div>
      </template>
      <p v-if="fondo && (fondo.avviso || !periodi)" class="small fondo" :class="{ avviso: fondo.avviso }">{{ fondo.testo }}
        <span class="soglie">{{ tr('soglia: {0}', { 0: tr('quota di documenti o di legami per dire che un fondo domina, {0}', { 0: pct(dati.soglie.nido) }) }) }}</span></p>

      <details v-if="periodi && dati.periodi.length">
        <summary>{{ tr('Documenti e rete per periodo') }}<Rotella v-if="carico" /></summary>
        <div class="scorri"><table class="periodi">
          <thead><tr><td></td><th v-for="p in dati.periodi" :key="p.dal" scope="col">{{ nomePeriodo(p) }}</th></tr></thead>
          <tbody><tr v-for="[nome, valore] in RIGHE" :key="nome"><th scope="row">{{ nome }}</th><td v-for="p in dati.periodi" :key="p.dal">{{ valore(p) }}</td></tr></tbody>
        </table></div>
        <div class="confini" role="group" :aria-label="tr('Confini dei periodi')">
          <label v-for="(anno, i) in inizi" :key="`${i}-${anno}`">{{ tr('{0}° periodo dal', { 0: i + 2 }) }}
            <input type="number" :value="anno" :min="estremi.da + 1" :max="estremi.a" :disabled="carico" @change="sposta(i, $event)" /></label>
          <button v-if="dati.periodi.length < 6 && lungo.anni > 1" type="button" class="link" :disabled="carico" @click="aggiungi">{{ tr('Aggiungi un periodo') }}</button>
          <button v-if="inizi.length > 1" type="button" class="link" :disabled="carico" @click="cambia(inizi.slice(0, -1))">{{ tr('Togli l\'ultimo') }}</button>
          <button v-if="confini.length" type="button" class="link" :disabled="carico" @click="cambia([])">{{ tr('Confini di partenza') }}</button>
        </div>
        <p class="muted small">{{ tr('All\'inizio i periodi hanno un numero simile di documenti. Sposta i confini per vedere se il risultato resta. Conta la sola co-presenza, sulla rete intera') }}<template v-if="dati.non_datati">{{ tr('; {0} documenti senza data restano fuori', { 0: num(dati.non_datati) }) }}</template>.</p>
      </details>

      <details v-if="dati.concentrazione && dati.concentrazione.fondi > 1">
        <summary>{{ tr('La rete senza il fondo principale') }}</summary>
        <p class="small">{{ tr('Senza {0} restano {1} nodi con legami su {2} e {3} legami su {4}.', { 0: nomeFondo(dati.concentrazione.fondo), 1: num(dati.concentrazione.senza.nodi), 2: num(dati.insieme.nodi), 3: num(dati.concentrazione.senza.legami), 4: num(dati.insieme.legami) }) }}</p>
        <div class="scorri"><table class="dipendenza">
          <thead><tr><th scope="col">{{ tr('Con più legami') }}</th><th scope="col">{{ tr('Da quale fondo') }}</th><th scope="col">{{ tr('Posto') }}</th><th scope="col">{{ tr('Senza') }}</th></tr></thead>
          <tbody><tr v-for="x in dati.concentrazione.persone" :key="x.id">
            <td><button type="button" class="link" @click="emit('scegli', x.id)">{{ x.label }}</button></td>
            <td>{{ nomeFondo(x.fondo) }} {{ pct(x.quota) }}</td><td>{{ x.posto }}°</td><td>{{ x.posto_senza ? `${x.posto_senza}°` : tr('nessun legame') }}</td></tr></tbody>
        </table></div>
        <ul class="small fondi"><li v-for="f in dati.insieme.fondi.slice(0, 5)" :key="f.nome">{{ tr('{0}: {1} documenti, {2}', { 0: nomeFondo(f), 1: num(f.atti), 2: pct(f.quota) }) }}</li></ul>
        <p v-if="dati.senza_archivio" class="muted small">{{ tr('Per il {0} dei documenti l\'archivio non è indicato: al suo posto conta l\'edizione.', { 0: pct(dati.senza_archivio) }) }}</p>
      </details>
    </template>
  </section>
</template>

<style scoped>
.documentazione { margin-bottom: .8rem; }
.documentazione > p { margin: 0 0 .5rem; }
summary { cursor: pointer; font-size: .9rem; padding: .2rem 0; }
.scorri { overflow-x: auto; }
table { font-size: .8rem; }
th, td { text-align: left; vertical-align: top; padding: .25rem .3rem; text-transform: none; letter-spacing: 0; font-size: .8rem; }
.link { background: none; border: 0; padding: 0; min-height: 0; font: inherit; color: var(--accent); text-align: left; cursor: pointer; }
.link:hover:not(:disabled) { text-decoration: underline; }
.avviso { background: var(--warn-bg); color: var(--warn); border-radius: 4px; padding: .4rem .6rem; }
tbody th { font-weight: 500; }
.confini { display: flex; flex-wrap: wrap; gap: .4rem .8rem; align-items: center; margin: .5rem 0; font-size: .85rem; }
.confini input { width: 5.2rem; }
.soglie { font-size: .8rem; }
span.soglie { display: block; margin-top: .2rem; }
.fondi { padding-left: 1.1rem; }
.centri-periodo > p { margin: 0 0 .2rem; }
.centri-periodo dl { display: grid; grid-template-columns: max-content minmax(0, 1fr); gap: .25rem .6rem; margin: 0 0 .5rem; font-size: .85rem; }
.centri-periodo dd { margin: 0; }
.centri-periodo dt .link { white-space: nowrap; font-variant-numeric: tabular-nums; }
.entra { color: var(--ok); background: var(--ok-bg); border-radius: 3px; padding: 0 .25rem; }
</style>
