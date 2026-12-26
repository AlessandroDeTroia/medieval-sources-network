<!-- Registrare un evento con più partecipanti dal passo che si legge, o aggiungervi quelli di un altro passo (REQ-MOD-04).
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later. -->
<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { get, post, type EventoScheda, type Mention, type VocabolarioGruppi } from '../api'
import { DATA_NON_VALIDA, VUOTO, estremi, vocabolarioGruppi } from '../gruppi-ed-eventi'

const props = defineProps<{ segmento: number; menzioni: Mention[] }>()
const voc = ref<VocabolarioGruppi>(VUOTO)
const nome = ref(''), tipo = ref(''), luogo = ref<number | ''>(''), da = ref(''), a = ref('')
const esistente = ref<EventoScheda | null>(null)
const trovati = ref<EventoScheda[]>([])
const errore = ref(''), fatto = ref(''), occupato = ref(false), aperto = ref(false)
type Riga = { id: number; label: string; dentro: boolean; ruolo: string; parte: string }
const righe = ref<Riga[]>([])

const unici = (tieni: (m: Mention) => boolean) => [...new Map(props.menzioni.filter(tieni).map(m => [m.entity, m])).values()]
const luoghi = computed(() => unici(m => m.kind === 'place'))
const scelti = computed(() => righe.value.filter(r => r.dentro))
watch(() => props.segmento, () => {
  righe.value = unici(m => m.kind !== 'place').map(m => ({ id: m.entity, label: m.label, dentro: false, ruolo: 'partecipante', parte: '' }))
  luogo.value = ''; fatto.value = ''; errore.value = ''
}, { immediate: true })

async function apri(e: Event) {
  aperto.value = (e.target as HTMLDetailsElement).open
  if (aperto.value && !voc.value.eventi.length) try { voc.value = await vocabolarioGruppi() } catch (x) { errore.value = (x as Error).message }
}
// un evento già registrato con quel nome si riusa: altri passi, anche di altre fonti, possono raccontarlo
let timer: ReturnType<typeof setTimeout> | undefined
let giro = 0
watch(nome, t => {
  clearTimeout(timer)
  const mio = ++giro
  trovati.value = []
  if (esistente.value || t.trim().length < 3) return
  timer = setTimeout(async () => {
    const r = await get<EventoScheda[]>('eventi/', { q: t.trim() }).catch(() => [])
    if (mio === giro) trovati.value = r.slice(0, 5)
  }, 250)
})
onBeforeUnmount(() => clearTimeout(timer))

async function salva() {
  errore.value = ''; fatto.value = ''
  const tempo = estremi(da.value, a.value)
  if (!esistente.value && !tempo) { errore.value = DATA_NON_VALIDA; return }
  occupato.value = true
  try {
    const partecipanti = scelti.value.map(r => ({ scheda: r.id, ruolo: r.ruolo, parte: r.parte.trim() }))
    const e = esistente.value
      ? await post<EventoScheda>(`eventi/${esistente.value.id}/partecipanti/`, { segmento: props.segmento, partecipanti })
      : await post<EventoScheda>('eventi/', { segmento: props.segmento, tipo: tipo.value, nome: nome.value.trim(), luogo: luogo.value || null,
          ...(da.value.trim() || a.value.trim() ? tempo : {}), partecipanti })
    fatto.value = `${e.nome}: ${e.partecipanti.length} partecipazioni registrate.`
    esistente.value = null; nome.value = ''; da.value = ''; a.value = ''
    for (const r of righe.value) { r.dentro = false; r.parte = ''; r.ruolo = 'partecipante' }
  } catch (x) { errore.value = (x as Error).message } finally { occupato.value = false }
}
</script>

<template>
  <details class="nuovo-evento" @toggle="apri">
    <summary>Registra un evento con più partecipanti</summary>
    <form v-if="aperto" @submit.prevent="salva">
      <p v-if="esistente" class="small">Aggiungi a <strong>{{ esistente.nome }}</strong> <button type="button" class="link" @click="esistente = null">cambia</button></p>
      <template v-else>
        <label>Nome dell'evento <input v-model="nome" type="text" required maxlength="300" placeholder="es. Battaglia di Benevento" /></label>
        <p v-if="trovati.length" class="small">Già registrato?
          <button v-for="e in trovati" :key="e.id" type="button" class="secondary" @click="esistente = e; trovati = []">{{ e.nome }}</button></p>
        <label>Che cos'è <select v-model="tipo" required><option value="" disabled>scegli</option><option v-for="t in voc.eventi" :key="t.codice" :value="t.codice">{{ t.etichetta }}</option></select></label>
        <label v-if="luoghi.length">Dove <select v-model="luogo"><option value="">non detto</option><option v-for="l in luoghi" :key="l.entity" :value="l.entity">{{ l.label }}</option></select></label>
        <label>Quando <input v-model="da" type="text" placeholder="26/2/1266; vuoto, vale la data dei passi" /></label>
        <label v-if="da.trim()">fino al <input v-model="a" type="text" placeholder="se è un intervallo" /></label>
      </template>
      <fieldset>
        <legend>Chi vi partecipa, secondo questo passo</legend>
        <p v-if="!righe.length" class="muted small">Il passo non cita persone né gruppi.</p>
        <div v-for="r in righe" :key="r.id" class="riga">
          <label class="spunta"><input v-model="r.dentro" type="checkbox" /> {{ r.label }}</label>
          <template v-if="r.dentro">
            <select v-model="r.ruolo" :aria-label="`Ruolo di ${r.label}`"><option v-for="x in voc.ruoli_evento" :key="x.codice" :value="x.codice" :title="x.significato">{{ x.etichetta }}</option></select>
            <input v-model="r.parte" type="text" maxlength="300" placeholder="da che parte sta, se si dice" :aria-label="`Da che parte sta ${r.label}`" />
          </template>
        </div>
      </fieldset>
      <button type="submit" :disabled="occupato || !scelti.length || (!esistente && (!nome.trim() || !tipo))" :aria-busy="occupato">{{ esistente ? 'Aggiungi i partecipanti' : 'Registra l\'evento' }}</button>
    </form>
    <p v-if="fatto" class="small" role="status">{{ fatto }}</p>
    <p v-if="errore" class="error small" role="alert">{{ errore }}</p>
  </details>
</template>

<style scoped>
.nuovo-evento { margin-top: 1rem; border-top: 1px solid var(--line); padding-top: .6rem; }
summary { cursor: pointer; font-weight: 600; font-size: .95rem; } form { margin-top: .5rem; }
label { display: block; margin-bottom: .4rem; font-size: .9rem; } select, input[type=text] { width: 100%; }
fieldset { border: 0; padding: 0; margin: 0 0 .5rem; min-width: 0; } legend { font-size: .9rem; padding: 0; margin-bottom: .2rem; }
.riga { display: grid; gap: .25rem; margin-bottom: .35rem; }
.spunta { display: flex; flex-direction: row; align-items: center; gap: .35rem; margin: 0; } .spunta input { width: auto; min-height: 0; }
.link { background: none; border: 0; padding: 0; min-height: 0; color: var(--link); cursor: pointer; font: inherit; text-decoration: underline; }
form .secondary { margin: 0 .3rem .3rem 0; }
</style>
