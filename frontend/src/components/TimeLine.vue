<!-- Linea del tempo dell'ambito: documenti per anno con il peso aoristico (Ratcliffe 2000).
     Un atto datato a un intervallo si ripartisce sugli anni; il periodo scelto è evidenziato;
     con una o più persone scelte si sovrappongono le loro menzioni. Clic su un anno: periodo di quell'anno;
     clic con Maiusc: estende il periodo fino a quell'anno.
     I documenti senza data propria, con la data ereditata dalla fonte o dalla raccolta (REQ-ARR-26), stanno sopra
     i datati nello stesso colore ma più chiari e tratteggiati: un valore più chiaro e una trama si leggono come
     «meno certo», un colore diverso no (MacEachren et al. 2012).
     Zoom (REQ-ANA-31): la finestra di anni in vista si stringe con la rotellina o i pulsanti e non cambia la rete.
     Il periodo si sceglie sulle colonne o sulla striscia d'insieme in basso, che mostra sempre tutto l'arco: le sue
     maniglie sono gli estremi del periodo, gli stessi delle due caselle sopra (REQ-UI-65). -->
<script setup lang="ts">
import { altezzaTempo } from '../spazi'
import { LOCALE, tr } from '../lingua'
import { CalendarCheck, ChevronLeft, ChevronRight, Maximize2, ScanSearch, ZoomIn, ZoomOut } from 'lucide-vue-next'
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { ANNI_MINIMI, ampiezza, aperto, dentro, ingrandisci, intorno, passoTacche, sposta, uguali, type Finestra, type Periodo } from '../tempo'
import IconaAzione from './IconaAzione.vue'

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
  /** quante fonti danno i dati della linea: quelle scollegate non ci sono (REQ-AGG-09) */
  fonti?: number
  /** telefono: spiegazione a richiesta e parole per il dito (REQ-UI-58) */
  tocco?: boolean
}>()
const emit = defineEmits<{
  period: [dal: number | null, al: number | null]
  /** gli estremi mentre si trascina, per scriverli nelle caselle prima del rilascio; null: finito */
  anteprima: [periodo: Periodo | null]
}>()

// il disegno ha la larghezza vera del riquadro: le date restano leggibili anche in una striscia bassa o sul telefono
const figura = ref<HTMLElement | null>(null)
const larghezza = ref(900)
let osserva: ResizeObserver | null = null
onMounted(() => {
  if (typeof ResizeObserver === 'undefined' || !figura.value) return
  osserva = new ResizeObserver(([e]) => { if (e.contentRect.width > 0) larghezza.value = Math.round(e.contentRect.width) })
  osserva.observe(figura.value)
})
onBeforeUnmount(() => osserva?.disconnect())
const W = computed(() => Math.max(240, larghezza.value))
const H = computed(() => props.compatta ? altezzaTempo.value : 150)
const PAD = computed(() => props.compatta || W.value < 600 ? 16 : 28)
/** margine sopra le colonne: i comandi stanno già su una riga loro */
const SU = computed(() => props.compatta ? 6 : PAD.value)
/** Tutto l'arco dei dati: dal primo all'ultimo anno con documenti o menzioni. */
const limiti = computed<Finestra | null>(() => {
  const all = [...props.series.map(s => s.anno), ...(props.persona ?? []).map(s => s.anno)]
  return all.length ? { da: Math.min(...all), a: Math.max(...all) } : null
})
/** La finestra scelta con lo zoom; null: tutto l'arco. */
const scelta = ref<Finestra | null>(null)
const finestra = computed<Finestra | null>(() => limiti.value && (scelta.value ? dentro(scelta.value, limiti.value) : limiti.value))
const ingrandita = computed(() => !!limiti.value && !uguali(finestra.value!, limiti.value))
const zoomabile = computed(() => !!limiti.value && ampiezza(limiti.value) > ANNI_MINIMI)
function guarda(f: Finestra) { scelta.value = limiti.value && !uguali(f, limiti.value) ? f : null }
// cambiando fonti la finestra resta se cade ancora nell'arco dei dati, altrimenti si torna a vedere tutto
watch(limiti, l => { if (l && scelta.value && (scelta.value.a < l.da || scelta.value.da > l.a)) scelta.value = null })
const periodo = computed<Finestra | null>(() => {
  if (!limiti.value || (props.dal === null && props.al === null)) return null
  return { da: props.dal ?? Math.min(limiti.value.da, props.al!), a: props.al ?? Math.max(limiti.value.a, props.dal!) }
})
// un estremo scelto altrove (dalle caselle, dalla striscia, dall'indirizzo) e fuori dalla finestra: la finestra lo raggiunge
watch(() => [props.dal, props.al] as const, ([dal, al], [primaDal, primaAl]) => {
  const p = periodo.value, f = finestra.value
  if (!p || !f || !ingrandita.value) return
  const fuori = (y: number | null, prima: number | null) => y !== null && y !== prima && (y < f.da || y > f.a)
  if (fuori(dal, primaDal) || fuori(al, primaAl) || p.a < f.da || p.da > f.a) guarda(intorno(p, limiti.value!))
})
const years = computed(() => finestra.value
  ? Array.from({ length: ampiezza(finestra.value) }, (_, i) => finestra.value!.da + i) : [])
const docs = computed(() => new Map(props.series.map(s => [s.anno, s.documenti])))
const eredi = computed(() => new Map(props.series.map(s => [s.anno, s.ereditati ?? 0])))
const conEredi = computed(() => props.series.some(s => (s.ereditati ?? 0) > 0))
const pers = computed(() => new Map((props.persona ?? []).map(s => [s.anno, s.menzioni + (props.ereditate ? s.menzioni_ereditate ?? 0 : 0)])))
/** L'altezza si misura sugli anni in vista: ingrandendo si leggono anche gli anni con pochi documenti. */
const maxDocs = computed(() => Math.max(1e-9, ...years.value.map(y => (docs.value.get(y) ?? 0) + (eredi.value.get(y) ?? 0))))
const h = (v: number) => v / maxDocs.value * (H.value - PAD.value - SU.value)
const fmt = (v: number) => v.toLocaleString(LOCALE, { maximumFractionDigits: 2 })
const maxPers = computed(() => Math.max(1e-9, ...years.value.map(y => pers.value.get(y) ?? 0)))
const step = computed(() => (W.value - 2 * PAD.value) / Math.max(1, years.value.length))
const x = (i: number) => PAD.value + i * step.value
const inPeriod = (y: number) => (props.dal === null || y >= props.dal) && (props.al === null || y <= props.al)
const filtered = computed(() => props.dal !== null || props.al !== null)
const personaPath = computed(() => years.value
  .map((y, i) => `${i ? 'L' : 'M'}${x(i) + step.value / 2},${H.value - PAD.value - (pers.value.get(y) ?? 0) / maxPers.value * (H.value - PAD.value - SU.value)}`).join(' '))
const tacche = (anni: number[], passo: number) => anni.map((y, i) => ({ y, i })).filter(t => t.y % passo === 0 || anni.length === 1)
const ticks = computed(() => tacche(years.value, passoTacche(step.value)))

// ------------------------------------------------------------------ striscia d'insieme: tutto l'arco, sempre
const HI = 26
const passoInsieme = computed(() => (W.value - 2 * PAD.value) / Math.max(1, limiti.value ? ampiezza(limiti.value) : 1))
const xi = (y: number) => PAD.value + (y - (limiti.value?.da ?? 0)) * passoInsieme.value
const profilo = computed(() => {
  // radice quadrata: un anno eccezionale non cancella gli altri; qui si cerca dove guardare, le altezze si leggono sopra
  const max = Math.max(1e-9, ...props.series.map(s => s.documenti + (s.ereditati ?? 0)))
  return props.series.map(s => `M${(xi(s.anno) + passoInsieme.value / 2).toFixed(1)},${HI - 10}v${(-Math.sqrt((s.documenti + (s.ereditati ?? 0)) / max) * (HI - 13)).toFixed(1)}`).join('')
})
const tickInsieme = computed(() => {
  const l = limiti.value
  if (!l) return []
  const passo = passoTacche(passoInsieme.value, 60)
  return Array.from({ length: ampiezza(l) }, (_, i) => l.da + i).filter(y => y % passo === 0)
})

// ------------------------------------------------------------------ rotellina, trascinamento, clic
const disegno = ref<SVGSVGElement | null>(null)
const insieme = ref<SVGSVGElement | null>(null)
/** Dal puntatore alla coordinata del disegno, che si adatta alla larghezza del riquadro. */
function ascissa(svg: SVGSVGElement | null, ev: MouseEvent): number {
  const r = svg?.getBoundingClientRect()
  return r?.width ? (ev.clientX - r.left) / r.width * W.value : 0
}
const stringi = (y: number, f: Finestra) => Math.max(f.da, Math.min(y, f.a))
const annoA = (ev: MouseEvent) => stringi(finestra.value!.da + Math.floor((ascissa(disegno.value, ev) - PAD.value) / step.value), finestra.value!)
const annoInsieme = (ev: MouseEvent) => stringi(limiti.value!.da + Math.floor((ascissa(insieme.value, ev) - PAD.value) / passoInsieme.value), limiti.value!)

function zoom(fattore: number, perno?: number) {
  if (finestra.value) guarda(ingrandisci(finestra.value, limiti.value!, fattore, perno))
}
function scorri(verso: number) {
  if (finestra.value) guarda(sposta(finestra.value, limiti.value!, verso * Math.max(1, Math.round(ampiezza(finestra.value) / 3))))
}
let giro = 0
/** La rotellina ingrandisce; con Maiusc, o di lato, scorre. Dove la pagina scorre (disegno non compatto) serve Ctrl o Cmd. */
function rotella(ev: WheelEvent) {
  if (!zoomabile.value) return
  const dito = ev.deltaMode === 1 ? 30 : 1                 // alcuni browser contano righe, non pixel
  const lato = ev.shiftKey ? ev.deltaY || ev.deltaX : Math.abs(ev.deltaX) > Math.abs(ev.deltaY) ? ev.deltaX : 0
  if (!props.compatta && !ev.ctrlKey && !ev.metaKey && !lato) return
  if (lato && !ingrandita.value) return
  ev.preventDefault()
  giro += (lato || ev.deltaY) * dito * (ev.ctrlKey ? 4 : 1)   // il pizzico sul trackpad arriva come Ctrl con passi piccoli
  if (Math.abs(giro) < 40) return
  const verso = Math.sign(giro)
  giro = 0
  if (lato) guarda(sposta(finestra.value!, limiti.value!, verso * Math.max(1, Math.round(ampiezza(finestra.value!) / 12))))
  else zoom(verso > 0 ? 1.25 : 0.8, annoA(ev))
}

/** Periodo che si sta trascinando sulle colonne: si sceglie al rilascio, così la rete si calcola una volta sola. */
const tratto = ref<Finestra | null>(null)
const sotto = ref<number | null>(null)
let partenza: { anno: number; x: number } | null = null
let trascinato = false
const cattura = (ev: PointerEvent) => (ev.currentTarget as Element).setPointerCapture?.(ev.pointerId)
function premi(ev: PointerEvent) {
  trascinato = false
  if (ev.button || ev.shiftKey) return
  partenza = { anno: annoA(ev), x: ev.clientX }
}
function muovi(ev: PointerEvent) {
  sotto.value = annoA(ev)
  if (!partenza) return
  if (!trascinato && Math.abs(ev.clientX - partenza.x) < 5) return
  if (!trascinato) { trascinato = true; cattura(ev) }
  tratto.value = { da: Math.min(partenza.anno, sotto.value), a: Math.max(partenza.anno, sotto.value) }
  emit('anteprima', { dal: tratto.value.da, al: tratto.value.a })
}
function lascia() {
  const t = tratto.value
  partenza = null; tratto.value = null
  if (t) { emit('anteprima', null); emit('period', t.da, t.a) }
}
function annulla() { partenza = null; presa = null; tratto.value = null; emit('anteprima', null) }
function esci() { sotto.value = null; if (!trascinato) partenza = null }

function pick(y: number, ev: MouseEvent) {
  if (trascinato) { trascinato = false; return }           // il clic che chiude un trascinamento non sceglie un anno
  if (ev.shiftKey && (props.dal !== null || props.al !== null)) {
    // un estremo vuoto non ha limite: non c'è niente da estendere da quel lato
    emit('period', props.dal === null ? null : Math.min(props.dal, y), props.al === null ? null : Math.max(props.al, y))
  } else emit('period', y, y)
}

/** Sulla striscia: le maniglie sono gli estremi del periodo, il centro lo sposta intero, fuori se ne traccia uno nuovo.
    Senza periodo stanno ai bordi dell'arco. Come sulle colonne, la rete si calcola una volta sola, al rilascio. */
const scelti = computed<Finestra>(() => {
  const l = limiti.value!, p = tratto.value ?? periodo.value ?? l
  return { da: stringi(p.da, l), a: stringi(p.a, l) }
})
let presa: { modo: 'da' | 'a' | 'sposta' | 'nuovo'; anno: number; f: Finestra } | null = null
function premiInsieme(ev: PointerEvent) {
  if (ev.button) return
  cattura(ev)
  const f = scelti.value, px = ascissa(insieme.value, ev), anno = annoInsieme(ev)
  const sx = Math.abs(px - xi(f.da)), dx = Math.abs(px - xi(f.a + 1))
  if (Math.min(sx, dx) <= (ev.pointerType === 'touch' ? 18 : 9)) presa = { modo: sx < dx ? 'da' : 'a', anno, f }
  else presa = { modo: periodo.value && anno >= f.da && anno <= f.a ? 'sposta' : 'nuovo', anno, f }
}
function muoviInsieme(ev: PointerEvent) {
  if (!presa) return
  const l = limiti.value!, anno = annoInsieme(ev), { modo, f } = presa
  if (!tratto.value && anno === presa.anno) return         // ancora fermo: un tocco non sceglie niente
  if (modo === 'sposta') {
    const passo = Math.max(l.da - f.da, Math.min(anno - presa.anno, l.a - f.a))
    tratto.value = { da: f.da + passo, a: f.a + passo }
  } else if (modo === 'da') tratto.value = { da: Math.min(anno, f.a), a: f.a }
  else if (modo === 'a') tratto.value = { da: f.da, a: Math.max(anno, f.da) }
  else tratto.value = { da: Math.min(anno, presa.anno), a: Math.max(anno, presa.anno) }
  emit('anteprima', aperto(tratto.value, l))
}
function lasciaInsieme() {
  const t = tratto.value
  if (presa && !t && presa.modo === 'nuovo' && ingrandita.value)      // un tocco fuori dal periodo porta lì la vista
    guarda(sposta(finestra.value!, limiti.value!, presa.anno - Math.round((finestra.value!.da + finestra.value!.a) / 2)))
  presa = null; tratto.value = null
  if (!t) return
  const p = aperto(t, limiti.value!)
  emit('anteprima', null)
  emit('period', p.dal, p.al)
}

// ------------------------------------------------------------------ che cosa si sta leggendo, in parole
const intervallo = (f: Finestra) => f.da === f.a ? String(f.da) : `${f.da}–${f.a}`
/** Il periodo in parole: con un estremo vuoto si dice da che parte non c'è limite. */
const periodoInParole = computed(() => props.dal === null ? tr('fino al {0}', { 0: props.al ?? '' })
  : props.al === null ? tr('dal {0} in poi', { 0: props.dal }) : intervallo({ da: props.dal, a: props.al }))
function descrivi(y: number): string {
  const e = eredi.value.get(y)
  return tr('{y}: {1} documenti datati{2}{3}', { y, 1: fmt(docs.value.get(y) ?? 0), 2: e ? ` ${tr('· {0} con data ereditata', { 0: fmt(e) })}` : '', 3: (props.persona?.length ? ` ${tr('· {0} menzioni {1}', { 0: fmt(pers.value.get(y) ?? 0), 1: (props.quante ?? 1) > 1 ? tr('delle persone scelte') : tr('della persona') })}` : '') })
}
const banda = computed(() => {
  const p = tratto.value ?? periodo.value, f = finestra.value
  if (!p || !f || p.a < f.da || p.da > f.a) return null
  const da = Math.max(p.da, f.da), a = Math.min(p.a, f.a)
  return { x: x(da - f.da), w: (a - da + 1) * step.value }
})
</script>

<template>
  <figure ref="figura" class="timeline" :class="{ compatta, 'a-richiesta': tocco }">
    <template v-if="years.length">
      <div class="barra">
        <p class="letto">
          <template v-if="tratto"><strong>{{ intervallo(tratto) }}</strong> {{ tr('· lascia per scegliere il periodo') }}</template>
          <template v-else-if="sotto !== null">{{ descrivi(sotto) }}</template>
          <template v-else>{{ tr('In vista') }} <strong>{{ intervallo(finestra!) }}</strong><template v-if="periodo">{{ ` ${tr('· periodo scelto')}` }} <strong>{{ periodoInParole }}</strong></template></template>
        </p>
        <div v-if="zoomabile" class="zoom" role="group" :aria-label="tr('Zoom della linea del tempo')">
          <!-- lo zoom non cambia la rete: chi ha stretto la finestra pensando di sì ha qui il passo che manca (REQ-ANA-31) -->
          <IconaAzione v-if="ingrandita && !(periodo && uguali(periodo, finestra!))" class="usa-vista" :icona="CalendarCheck" :testo="tr('Usa questi anni')" lato="destra" variante="tenue"
                       :etichetta="tr('Calcola la rete sugli anni in vista: {0}', { 0: intervallo(finestra!) })" @click="emit('period', finestra!.da, finestra!.a)" />
          <IconaAzione :icona="ChevronLeft" :etichetta="tr('Anni precedenti')" variante="tenue" lato="destra" :disabilitato="finestra!.da === limiti!.da" @click="scorri(-1)" />
          <IconaAzione :icona="ZoomOut" :etichetta="tr('Riduci: più anni in vista')" variante="tenue" lato="destra" :disabilitato="!ingrandita" @click="zoom(2)" />
          <IconaAzione :icona="ZoomIn" :etichetta="tr('Ingrandisci: meno anni in vista')" variante="tenue" lato="destra" :disabilitato="ampiezza(finestra!) <= ANNI_MINIMI" @click="zoom(0.5, periodo && banda ? (Math.max(periodo.da, finestra!.da) + Math.min(periodo.a, finestra!.a)) / 2 : undefined)" />
          <IconaAzione :icona="ChevronRight" :etichetta="tr('Anni seguenti')" variante="tenue" lato="destra" :disabilitato="finestra!.a === limiti!.a" @click="scorri(1)" />
          <IconaAzione v-if="periodo" :icona="ScanSearch" :etichetta="tr('Ingrandisci sul periodo scelto')" variante="tenue" lato="destra" @click="guarda(intorno(periodo, limiti!))" />
          <IconaAzione :icona="Maximize2" :etichetta="tr('Tutto l\'arco: {0}', { 0: intervallo(limiti!) })" variante="tenue" lato="destra" :disabilitato="!ingrandita" @click="scelta = null" />
        </div>
      </div>
      <svg ref="disegno" class="colonne" :viewBox="`0 0 ${W} ${H}`" role="img"
           :aria-label="tr('Documenti per anno dal {0} al {1}', { 0: years[0], 1: years[years.length - 1] })"
           @wheel="rotella" @pointerdown="premi" @pointermove="muovi" @pointerup="lascia" @pointercancel="annulla" @pointerleave="esci">
        <rect v-if="banda" :x="banda.x" :width="banda.w" :y="SU - 6" :height="H - PAD - SU + 6" class="banda" />
        <g v-for="(y, i) in years" :key="y" class="year" @click="pick(y, $event)">
          <title>{{ descrivi(y) }}</title>
          <rect :x="x(i)" :y="SU" :width="step" :height="H - PAD - SU" fill="transparent" />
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
      <!-- l'insieme: il periodo si sceglie con le maniglie, da tastiera con le due caselle; tratteggiata, la parte in vista sopra -->
      <svg v-if="zoomabile" ref="insieme" class="insieme" :class="{ scelto: periodo || tratto }" :viewBox="`0 0 ${W} ${HI}`" aria-hidden="true"
           @pointerdown="premiInsieme" @pointermove="muoviInsieme" @pointerup="lasciaInsieme" @pointercancel="annulla" @dblclick="scelta = null">
        <rect x="0" y="0" :width="W" :height="HI" fill="transparent" />
        <path :d="profilo" class="profilo" :style="{ strokeWidth: Math.max(1, passoInsieme * 0.8) }" />
        <text v-for="y in tickInsieme" :key="y" :x="xi(y) + passoInsieme / 2" :y="HI - 1" class="tacca">{{ y }}</text>
        <rect v-if="ingrandita" class="in-vista" :x="xi(finestra!.da)" y="0.75" :width="xi(finestra!.a + 1) - xi(finestra!.da)" :height="HI - 10.5" />
        <rect class="scelta" :x="xi(scelti.da)" y="0.75" :width="Math.max(2, xi(scelti.a + 1) - xi(scelti.da))" :height="HI - 10.5" />
        <rect v-for="(y, i) in [scelti.da, scelti.a + 1]" :key="i" class="maniglia" :x="xi(y) - 2.5" y="1" width="5" :height="HI - 11" rx="1.5" />
      </svg>
    </template>
    <p v-else class="muted">{{ tr('Nessun documento datato nell\'ambito scelto.') }}</p>
    <figcaption class="muted">
      <!-- compatta: la spiegazione si apre a richiesta; altrimenti è sempre aperta e il titoletto non si vede -->
      <details :open="!(compatta || tocco) || undefined"><summary>{{ tr('Come si legge') }}</summary>{{ tr('Documenti per anno, con il peso aoristico: un atto datato a un intervallo di più anni si ripartisce su di essi (Ratcliffe 2000).') }}<template v-if="conEredi">{{ ` ${tr('In chiaro e tratteggiati, sopra i datati, i documenti senza data propria con la data ereditata dalla fonte o dalla raccolta: si spalmano su tutti gli anni dell\'opera, quindi riempiono la linea ma non dicono quando accadde ciò che raccontano.{0}', { 0: ereditate ? ` ${tr('Sono nel periodo scelto.')}` : ` ${tr('Non entrano nel periodo se non lo chiedi.')}` })}` }}</template><template v-if="persona?.length">{{ ` ${tr('La linea segna le menzioni {0}.', { 0: (quante ?? 1) > 1 ? tr('delle persone scelte, sommate') : tr('della persona scelta') })}` }}</template>
      <template v-if="fonti">{{ tr('{0}{1}: quelle scollegate non contano.', { 0: ' ', 1: fonti === 1 ? tr('I dati vengono da 1 fonte collegata') : tr('I dati vengono da {fonti} fonti collegate', { fonti }) }) }}</template>
      <template v-if="tocco">{{ tr('Tocca un anno, o trascina il dito sulle colonne, per scegliere il periodo.') }}</template><template v-else>{{ tr('Clic su un anno per sceglierlo come periodo; Maiusc+clic per estenderlo; trascina sulle colonne per scegliere più anni.') }}</template>
      <template v-if="zoomabile">{{ tr('La striscia in basso mostra tutto l\'arco (altezze attenuate): trascinane i bordi per scegliere l\'inizio e la fine del periodo, il centro per spostarlo; sono gli stessi anni delle due caselle, e un estremo lasciato al bordo non mette limiti. Per ingrandire: {0}i pulsanti. L\'altezza delle colonne si misura sugli anni in vista; lo zoom non cambia la rete, il periodo sì: «Usa questi anni» sceglie come periodo gli anni in vista.', { 0: tocco ? '' : compatta ? `${tr('la rotellina,')} ` : `${tr('Ctrl (o Cmd) e la rotellina,')} ` }) }}</template></details>
    </figcaption>
  </figure>
</template>

<style scoped>
.timeline { margin: 0; border-radius: var(--radius); background: var(--surface); border: 1px solid var(--line); padding: .5rem .8rem; }
svg { width: 100%; height: auto; display: block; }
.timeline:not(.compatta, .a-richiesta) summary { display: none; }
.a-richiesta summary { cursor: pointer; padding: .4rem 0; }
.compatta { padding: .1rem .6rem; }
.compatta figcaption { font-size: .78rem; }
.compatta summary { cursor: pointer; }
/* striscia bassa: la spiegazione chiusa sta sulla riga dei comandi, aperta va a tutta larghezza sotto il disegno */
.compatta { display: grid; grid-template-columns: minmax(0, 1fr) auto auto; align-items: center; column-gap: .8rem; }
.compatta .barra { display: contents; }
.compatta .zoom { grid-column: 3; grid-row: 1; }
.compatta .letto { grid-column: 1; grid-row: 1; }
.compatta svg, .compatta > .muted:not(figcaption) { grid-column: 1 / -1; }
.compatta figcaption { grid-column: 2; grid-row: 1; margin: 0; }
.compatta figcaption:has(details[open]) { grid-column: 1 / -1; grid-row: auto; }
.compatta details[open] { max-height: 7rem; overflow-y: auto; }
.year { cursor: pointer; }
.barra { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: .1rem .8rem; }
.letto { margin: 0; font-size: .85rem; font-variant-numeric: tabular-nums; min-height: 1.4em; }
.zoom { display: flex; gap: .1rem; margin-left: auto; }
.zoom :deep(.pulsante) { min-width: 1.75rem; min-height: 1.75rem; padding: .1rem .3rem; }
@media (pointer: coarse) { .zoom :deep(.pulsante) { min-width: 2.4rem; min-height: 2.4rem; } }
.colonne, .insieme { touch-action: pan-y; user-select: none; -webkit-user-select: none; }
.insieme { margin-top: .15rem; cursor: crosshair; }
.banda { fill: var(--highlight); }
.profilo { stroke: var(--graph-muted); fill: none; }
.scelta { fill: var(--accent); fill-opacity: .06; stroke: var(--accent); stroke-width: 1; }
.scelto .scelta { fill-opacity: .2; cursor: grab; }
.in-vista { fill: none; stroke: var(--muted); stroke-width: 1; stroke-dasharray: 3 2; pointer-events: none; }
.maniglia { fill: var(--accent); cursor: ew-resize; }
.tacca { font-size: 8.5px; fill: var(--muted); text-anchor: middle; font-family: var(--font-body); }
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
