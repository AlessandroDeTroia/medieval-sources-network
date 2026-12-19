<!-- Linea del tempo dell'ambito: documenti per anno con il peso aoristico (Ratcliffe 2000).
     Un atto datato a un intervallo si ripartisce sugli anni; il periodo scelto è evidenziato;
     con una o più persone scelte si sovrappongono le loro menzioni. Clic su un anno: periodo di quell'anno;
     clic con Maiusc: estende il periodo fino a quell'anno.
     I documenti senza data propria, con la data ereditata dalla fonte o dalla raccolta (REQ-ARR-26), stanno sopra
     i datati nello stesso colore ma più chiari e tratteggiati: un valore più chiaro e una trama si leggono come
     «meno certo», un colore diverso no (MacEachren et al. 2012). -->
<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'

const props = defineProps<{
  series: { anno: number; documenti: number; ereditati?: number }[]
  persona?: { anno: number; menzioni: number; menzioni_ereditate?: number }[]
  /** il periodo usa anche le date ereditate: la linea della persona le comprende */
  ereditate?: boolean
  /** quante persone sono scelte: con più di una la linea somma le loro menzioni */
  quante?: number
  dal: number | null; al: number | null
  /** striscia bassa, larga quanto il riquadro, con la spiegazione a richiesta (Esplora a tutto schermo) */
  compatta?: boolean
}>()
const emit = defineEmits<{ period: [dal: number, al: number] }>()

// compatta: il disegno ha la larghezza vera del riquadro, così resta basso senza schiacciare le scritte
const figura = ref<HTMLElement | null>(null)
const larghezza = ref(900)
let osserva: ResizeObserver | null = null
onMounted(() => {
  if (typeof ResizeObserver === 'undefined' || !figura.value) return
  osserva = new ResizeObserver(([e]) => { if (e.contentRect.width > 0) larghezza.value = Math.round(e.contentRect.width) })
  osserva.observe(figura.value)
})
onBeforeUnmount(() => osserva?.disconnect())
const W = computed(() => props.compatta ? Math.max(300, larghezza.value) : 900)
const H = computed(() => props.compatta ? 72 : 150)
const PAD = computed(() => props.compatta ? 16 : 28)
const years = computed(() => {
  const all = [...props.series.map(s => s.anno), ...(props.persona ?? []).map(s => s.anno)]
  if (!all.length) return [] as number[]
  const a = Math.min(...all), b = Math.max(...all)
  return Array.from({ length: b - a + 1 }, (_, i) => a + i)
})
const docs = computed(() => new Map(props.series.map(s => [s.anno, s.documenti])))
const eredi = computed(() => new Map(props.series.map(s => [s.anno, s.ereditati ?? 0])))
const conEredi = computed(() => props.series.some(s => (s.ereditati ?? 0) > 0))
const pers = computed(() => new Map((props.persona ?? []).map(s => [s.anno, s.menzioni + (props.ereditate ? s.menzioni_ereditate ?? 0 : 0)])))
const maxDocs = computed(() => Math.max(1e-9, ...props.series.map(s => s.documenti + (s.ereditati ?? 0))))
const h = (v: number) => v / maxDocs.value * (H.value - 2 * PAD.value)
const fmt = (v: number) => v.toLocaleString('it-IT', { maximumFractionDigits: 2 })
const maxPers = computed(() => Math.max(1e-9, ...(props.persona ?? []).map(s => s.menzioni)))
const step = computed(() => (W.value - 2 * PAD.value) / Math.max(1, years.value.length))
const x = (i: number) => PAD.value + i * step.value
const inPeriod = (y: number) => (props.dal === null || y >= props.dal) && (props.al === null || y <= props.al)
const filtered = computed(() => props.dal !== null || props.al !== null)
const personaPath = computed(() => years.value
  .map((y, i) => `${i ? 'L' : 'M'}${x(i) + step.value / 2},${H.value - PAD.value - (pers.value.get(y) ?? 0) / maxPers.value * (H.value - 2 * PAD.value)}`).join(' '))
const ticks = computed(() => {
  const n = years.value.length
  const every = n <= 12 ? 1 : n <= 60 ? 5 : n <= 150 ? 10 : n <= 400 ? 25 : 50
  return years.value.map((y, i) => ({ y, i })).filter(t => t.y % every === 0 || n === 1)
})

function pick(y: number, ev: MouseEvent) {
  if (ev.shiftKey && (props.dal !== null || props.al !== null)) {
    const a = props.dal ?? props.al!, b = props.al ?? props.dal!
    emit('period', Math.min(a, b, y), Math.max(a, b, y))
  } else emit('period', y, y)
}
</script>

<template>
  <figure ref="figura" class="timeline" :class="{ compatta }">
    <svg v-if="years.length" :viewBox="`0 0 ${W} ${H}`" role="img"
         :aria-label="`Documenti per anno dal ${years[0]} al ${years[years.length - 1]}`">
      <g v-for="(y, i) in years" :key="y" class="year" @click="pick(y, $event)">
        <title>{{ y }}: {{ fmt(docs.get(y) ?? 0) }} documenti datati{{ eredi.get(y) ? ` · ${fmt(eredi.get(y)!)} con data ereditata` : '' }}{{ persona?.length ? ` · ${(pers.get(y) ?? 0).toLocaleString('it-IT', { maximumFractionDigits: 2 })} menzioni ${(quante ?? 1) > 1 ? 'delle persone scelte' : 'della persona'}` : '' }}</title>
        <rect :x="x(i)" :y="PAD" :width="step" :height="H - 2 * PAD" fill="transparent" />
        <rect v-if="docs.get(y)" :x="x(i) + step * 0.1" :width="Math.max(step * 0.8, 1)"
              :y="H - PAD - h(docs.get(y)!)" :height="h(docs.get(y)!)"
              :class="['bar', { fuori: filtered && !inPeriod(y) }]" />
        <rect v-if="eredi.get(y)" :x="x(i) + step * 0.1" :width="Math.max(step * 0.8, 1)"
              :y="H - PAD - h((docs.get(y) ?? 0) + eredi.get(y)!)" :height="h(eredi.get(y)!)"
              :class="['bar', 'ereditata', { fuori: filtered && (!inPeriod(y) || !ereditate) }]" />
      </g>
      <defs><pattern id="tratteggio-ereditate" width="5" height="5" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
        <rect width="5" height="5" class="trama-fondo" /><line x1="0" y1="0" x2="0" y2="5" class="trama" /></pattern></defs>
      <path v-if="persona?.length" :d="personaPath" :class="['persona', { 'con-ereditate': ereditate }]" />
      <line :x1="PAD" :x2="W - PAD" :y1="H - PAD" :y2="H - PAD" class="axis" />
      <text v-for="t in ticks" :key="t.y" :x="x(t.i) + step / 2" :y="H - PAD + 14" class="tick">{{ t.y }}</text>
    </svg>
    <p v-else class="muted">Nessun documento datato nell'ambito scelto.</p>
    <figcaption class="muted">
      <!-- compatta: la spiegazione si apre a richiesta; altrimenti è sempre aperta e il titoletto non si vede -->
      <details :open="!compatta || undefined"><summary>Documenti per anno: come si legge</summary>Documenti per anno, con il peso aoristico: un atto datato a un intervallo di più anni si ripartisce su di essi
      (Ratcliffe 2000).<template v-if="conEredi"> In chiaro e tratteggiati, sopra i datati, i documenti senza data propria
      con la data ereditata dalla fonte o dalla raccolta: si spalmano su tutti gli anni dell'opera, quindi riempiono la
      linea ma non dicono quando accadde ciò che raccontano.{{ ereditate ? ' Sono nel periodo scelto.' : ' Non entrano nel periodo se non lo chiedi.' }}</template><template v-if="persona?.length"> La linea segna le menzioni {{ (quante ?? 1) > 1 ? 'delle persone scelte, sommate' : 'della persona scelta' }}.</template>
      Clic su un anno per sceglierlo come periodo; Maiusc+clic per estenderlo.</details>
    </figcaption>
  </figure>
</template>

<style scoped>
.timeline { margin: 0; border-radius: var(--radius); background: var(--surface); border: 1px solid var(--line); padding: .5rem .8rem; }
svg { width: 100%; height: auto; display: block; }
.timeline:not(.compatta) summary { display: none; }
.compatta { padding: .3rem .6rem; }
.compatta figcaption { font-size: .78rem; }
.compatta summary { cursor: pointer; }
.compatta details[open] { max-height: 7rem; overflow-y: auto; }
.year { cursor: pointer; }
.year:hover rect:first-child { fill: var(--highlight); }
.bar { fill: var(--place); }
.bar.fuori { fill: var(--graph-muted); }
.bar.ereditata { fill: url(#tratteggio-ereditate); stroke: var(--place); stroke-width: .5; stroke-opacity: .5; }
.bar.ereditata.fuori { opacity: .45; }
.trama-fondo { fill: var(--place-bg); }
.trama { stroke: var(--place); stroke-width: 1.2; stroke-opacity: .55; }
.persona.con-ereditate { stroke-dasharray: 5 3; }
.persona { fill: none; stroke: var(--accent); stroke-width: 2; }
.axis { stroke: var(--line); }
.tick { font-size: 10px; fill: var(--muted); text-anchor: middle; font-family: var(--font-body); }
figcaption { font-size: .8rem; margin-top: .3rem; }
</style>
