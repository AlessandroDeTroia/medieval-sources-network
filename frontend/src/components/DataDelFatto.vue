<!-- Dare a una relazione la data del fatto, o toglierla (REQ-MOD-06). Serve quando il passo parla di un tempo diverso da
     quello del documento: un atto del 1270 che ricorda un ufficio del 1254. Chi data una relazione l'ha letta, quindi se
     era da rivedere la convalida.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later. -->
<script setup lang="ts">
import { CalendarClock, Check, Undo2 } from 'lucide-vue-next'
import { computed, ref } from 'vue'
import { post, type Relazione } from '../api'
import { leggiData } from '../date-corrette'
import { CERTEZZA } from '../etichette'

const props = defineProps<{ relazione: Relazione }>()
const emit = defineEmits<{ datata: [r: Relazione] }>()

const aMano = computed(() => props.relazione.date?.fatto.origine === 'studioso')
const aperto = ref(false)
const da = ref(''), a = ref(''), certezza = ref('medium'), nota = ref('')
const errore = ref('')
const inCorso = ref<'' | 'salva' | 'togli'>('')

function apri() {
  aperto.value = !aperto.value
  errore.value = ''
  const f = props.relazione.date?.fatto
  da.value = aMano.value ? f?.da ?? '' : ''
  a.value = aMano.value && f?.a !== f?.da ? f?.a ?? '' : ''
  certezza.value = (aMano.value && f?.certezza) || 'medium'
  nota.value = aMano.value ? props.relazione.date_nota ?? '' : ''
}
async function manda(corpo: Record<string, unknown>, quale: 'salva' | 'togli') {
  errore.value = ''; inCorso.value = quale
  try {
    const r = await post<Relazione>(`relazioni/${props.relazione.id}/data/`, corpo)
    aperto.value = false
    emit('datata', r)
  } catch (e) { errore.value = (e as Error).message } finally { inCorso.value = '' }
}
function salva() {
  const x = leggiData(da.value), y = a.value.trim() ? leggiData(a.value) : x
  if (!x || !y) { errore.value = 'Data non valida: si scrive 1258, 8/1258 o 10/8/1258.'; return }
  if (x.dal > y.al) { errore.value = 'La fine viene prima dell\'inizio.'; return }
  if (!nota.value.trim()) { errore.value = 'Serve una nota: da dove viene la data.'; return }
  void manda({ da: x.dal, a: y.al, certezza: certezza.value, nota: nota.value.trim() }, 'salva')
}
</script>

<template>
  <div class="data-del-fatto small">
    <div class="riga">
      <button type="button" class="secondary" :aria-expanded="aperto" @click="apri"><CalendarClock :size="14" aria-hidden="true" />
        {{ aperto ? 'Annulla' : aMano ? 'Cambia la data del fatto' : 'Data il fatto' }}</button>
      <button v-if="aMano && !aperto" type="button" class="secondary" :disabled="!!inCorso" :aria-busy="inCorso === 'togli'" @click="manda({ togli: true }, 'togli')">
        <Undo2 :size="14" aria-hidden="true" /> Togli la data scritta a mano</button>
      <span v-if="aMano && relazione.date_nota" class="muted">{{ relazione.date_nota }}<template v-if="relazione.date_da"> ({{ relazione.date_da }})</template></span>
    </div>
    <form v-if="aperto" @submit.prevent="salva">
      <label>Dal <input v-model="da" type="text" required placeholder="1254 o 10/8/1254" /></label>
      <label>al <input v-model="a" type="text" placeholder="se è un intervallo" /></label>
      <label>Certezza <select v-model="certezza"><option v-for="(nome, k) in CERTEZZA" :key="k" :value="k">{{ nome }}</option></select></label>
      <label class="larga">Da dove viene <input v-model="nota" type="text" required placeholder="come lo dice il passo, o lo studio che lo sostiene" /></label>
      <button type="submit" :disabled="!!inCorso" :aria-busy="inCorso === 'salva'"><Check :size="14" aria-hidden="true" /> Salva la data</button>
      <p v-if="relazione.status === 'non verificato'" class="muted">Salvando la data la relazione è anche convalidata.</p>
    </form>
    <p v-if="errore" class="error" role="alert">{{ errore }}</p>
  </div>
</template>

<style scoped>
.riga { display: flex; flex-wrap: wrap; gap: .4rem; align-items: center; }
button { display: inline-flex; align-items: center; gap: .3rem; }
form { display: flex; flex-wrap: wrap; gap: .4rem .7rem; align-items: end; margin-top: .4rem; }
label { display: flex; flex-direction: column; gap: .1rem; } label input { width: 10rem; max-width: 100%; }
.larga { flex: 1 1 16rem; } .larga input { width: 100%; }
p { margin: .2rem 0 0; } form p { flex-basis: 100%; margin: 0; }
</style>
