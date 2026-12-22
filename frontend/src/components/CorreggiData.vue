<!-- Correggere una data proposta prima di accettarla (REQ-UI-41): si allunga, si accorcia o si sposta il tratto di testo
     letto come data (selezionandolo nel passo o parola per parola) e si riscrive la data, o l'intervallo.
     Emette la correzione, null finché nulla è cambiato, e l'errore da mostrare se la data non si legge.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later -->
<script setup lang="ts">
import { ChevronLeft, ChevronRight } from 'lucide-vue-next'
import { computed, ref, watch } from 'vue'
import type { DataCorretta, DataNelTesto } from '../api'
import { allargaAParole, leggiData, spostaConfine } from '../date-corrette'

const props = defineProps<{ data: DataNelTesto }>()
const emit = defineEmits<{ cambia: [c: { corretta: DataCorretta | null; errore: string }] }>()

const testo = computed(() => { const i = props.data.intorno; return i.prima + i.data + i.dopo })
const inizio = ref(props.data.intorno.prima.length)
const fine = ref(inizio.value + props.data.intorno.data.length)
const da = ref(props.data.not_before)
const a = ref(props.data.not_after === props.data.not_before ? '' : props.data.not_after)

const lettaDa = computed(() => leggiData(da.value))
const lettaA = computed(() => (a.value.trim() ? leggiData(a.value) : lettaDa.value))
const errore = computed(() => {
  if (!lettaDa.value || !lettaA.value) return 'Data non valida: scrivi l\'anno (1258), il mese (8/1258) o il giorno (10/8/1258).'
  return lettaDa.value.dal > lettaA.value.al ? 'La fine dell\'intervallo viene prima dell\'inizio.' : ''
})
const periodo = computed(() => {
  if (errore.value) return ''
  const [x, y] = [lettaDa.value!.dal, lettaA.value!.al]
  return x === y ? x : `${x} – ${y}`
})
const corretta = computed<DataCorretta | null>(() => {
  if (errore.value) return null
  const i = props.data.intorno
  const tratto = inizio.value !== i.prima.length || fine.value !== i.prima.length + i.data.length
  if (!tratto && lettaDa.value!.dal === props.data.not_before && lettaA.value!.al === props.data.not_after) return null
  // il server conta i caratteri, JavaScript le unità UTF-16: si riconta
  const caratteri = (n: number) => i.inizio + [...testo.value.slice(0, n)].length
  return { start: caratteri(inizio.value), end: caratteri(fine.value), da: lettaDa.value!.dal, a: lettaA.value!.al }
})
watch([corretta, errore], () => emit('cambia', { corretta: corretta.value, errore: errore.value }), { immediate: true })

function muovi(quale: 'inizio' | 'fine', verso: -1 | 1) {
  if (quale === 'inizio') {
    const n = spostaConfine(testo.value, inizio.value, 'inizio', verso)
    if (n < fine.value) inizio.value = n
  } else {
    const n = spostaConfine(testo.value, fine.value, 'fine', verso)
    if (n > inizio.value) fine.value = n
  }
}
const passo = ref<HTMLElement | null>(null)
function daSelezione() {
  const sel = window.getSelection?.()
  if (!sel || sel.isCollapsed || !sel.rangeCount || !passo.value) return
  const r = sel.getRangeAt(0)
  if (!passo.value.contains(r.startContainer) || !passo.value.contains(r.endContainer)) return
  const prima = document.createRange()
  prima.setStart(passo.value, 0)
  prima.setEnd(r.startContainer, r.startOffset)
  const x = prima.toString().length
  const tratto = allargaAParole(testo.value, x, x + r.toString().length)
  if (!tratto) return
  ;[inizio.value, fine.value] = tratto
  sel.removeAllRanges()
}
</script>

<template>
  <fieldset class="correggi-data">
    <legend>Correggi la data</legend>
    <p class="muted small">Seleziona nel passo il testo giusto della data, oppure sposta l'inizio e la fine di una parola.</p>
    <!-- su una riga sola: gli spazi in più sposterebbero le posizioni -->
    <blockquote ref="passo" class="passo" @mouseup="daSelezione" @touchend="daSelezione" @keyup="daSelezione">{{ testo.slice(0, inizio) }}<mark>{{ testo.slice(inizio, fine) }}</mark>{{ testo.slice(fine) }}</blockquote>
    <div class="confini small">
      <span role="group" aria-label="Inizio del testo">Inizio
        <button type="button" class="secondary" aria-label="Aggiungi una parola all'inizio" title="Aggiungi una parola" @click="muovi('inizio', -1)"><ChevronLeft :size="15" aria-hidden="true" /></button>
        <button type="button" class="secondary" aria-label="Togli una parola all'inizio" title="Togli una parola" @click="muovi('inizio', 1)"><ChevronRight :size="15" aria-hidden="true" /></button></span>
      <span role="group" aria-label="Fine del testo">Fine
        <button type="button" class="secondary" aria-label="Togli una parola alla fine" title="Togli una parola" @click="muovi('fine', -1)"><ChevronLeft :size="15" aria-hidden="true" /></button>
        <button type="button" class="secondary" aria-label="Aggiungi una parola alla fine" title="Aggiungi una parola" @click="muovi('fine', 1)"><ChevronRight :size="15" aria-hidden="true" /></button></span>
    </div>
    <div class="campi">
      <label>Dal <input v-model="da" type="text" autocomplete="off" placeholder="1258, 8/1258, 10/8/1258" /></label>
      <label>Al <input v-model="a" type="text" autocomplete="off" placeholder="come «Dal»" /></label>
    </div>
    <p v-if="errore" class="error small" role="alert">{{ errore }}</p>
    <p v-else class="small">Data del passo: <strong>{{ periodo }}</strong></p>
  </fieldset>
</template>

<style scoped>
.correggi-data { border: 1px solid var(--line); border-radius: var(--radius); margin: 0; padding: .5rem .75rem .65rem; min-width: 0;
  display: flex; flex-direction: column; gap: .45rem; }
.correggi-data p { margin: 0; }
.passo { margin: 0; padding: .5rem .7rem; border-left: 3px solid var(--line); background: var(--surface); font-family: var(--font-text);
  line-height: 1.6; white-space: pre-wrap; max-height: 12rem; overflow: auto; cursor: text; }
mark { padding: 0; border-radius: 2px; color: inherit; background: var(--ok-bg); box-shadow: inset 0 -2px 0 var(--ok); }
.confini { display: flex; flex-wrap: wrap; gap: .3rem 1.2rem; }
.confini span { display: inline-flex; align-items: center; gap: .3rem; }
.confini button { display: inline-flex; align-items: center; }
.campi { display: flex; flex-wrap: wrap; gap: .5rem 1rem; }
.campi label { display: flex; flex-direction: column; align-items: flex-start; gap: .2rem; }
.campi input { width: 11rem; max-width: 100%; }
</style>
