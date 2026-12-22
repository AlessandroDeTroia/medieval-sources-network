<!-- Proporre una marcatura su un passo (REQ-MOD-13), dal Lettore. Il tratto arriva dalla selezione del testo o da una
     menzione, e si allarga o si stringe di una parola alla volta (utile anche sui telefoni, dove selezionare è scomodo).
     Si sceglie la scheda, di qualunque tipo, o se ne propone una nuova; prima di inviare il server dice che cosa
     cambierebbe (marcature sostituite, cambio di tipo, omonimi). Nulla cambia finché un amministratore non decide.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later -->
<script setup lang="ts">
import { ChevronsLeft, ChevronsRight } from 'lucide-vue-next'
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { get, post, type AnteprimaCitazione, type Entity, type Mention, type Page } from '../api'
import { TIPO_ENTITA } from '../etichette'
import Rotella from './Rotella.vue'

const props = defineProps<{
  segmento: { id: number; text: string; mentions: Mention[] }
  start: number; end: number
  /** la menzione da cui si parte, se c'è */
  menzione?: Mention | null
}>()
const emit = defineEmits<{ chiudi: []; inviata: [] }>()

const TIPO: Record<string, string> = { ...TIPO_ENTITA, institution: 'istituzione' }
const inizio = ref(props.start)
const fine = ref(props.end)
watch(() => [props.segmento.id, props.start, props.end], () => { inizio.value = props.start; fine.value = props.end; inviata.value = false; passo.value = 1 })
const testo = computed(() => props.segmento.text.slice(inizio.value, fine.value))

// ------------------------------------------------------------------ una parola in più o in meno ai due lati
const parola = (c: string | undefined) => !!c && /[\p{L}\p{N}'’-]/u.test(c)
function allargaPrima() {
  let i = inizio.value
  while (i > 0 && !parola(props.segmento.text[i - 1])) i--
  while (i > 0 && parola(props.segmento.text[i - 1])) i--
  inizio.value = i
}
function allargaDopo() {
  const t = props.segmento.text
  let i = fine.value
  while (i < t.length && !parola(t[i])) i++
  while (i < t.length && parola(t[i])) i++
  fine.value = i
}
function stringiPrima() {
  const t = props.segmento.text
  let i = inizio.value
  while (i < fine.value && parola(t[i])) i++
  while (i < fine.value && !parola(t[i])) i++
  if (i < fine.value) inizio.value = i
}
function stringiDopo() {
  const t = props.segmento.text
  let i = fine.value
  while (i > inizio.value && parola(t[i - 1])) i--
  while (i > inizio.value && !parola(t[i - 1])) i--
  if (i > inizio.value) fine.value = i
}
const unaParola = computed(() => !/[^\p{L}\p{N}'’-]/u.test(testo.value.trim()))

// ------------------------------------------------------------------ la scheda: una esistente o una nuova
const modo = ref<'esistente' | 'nuova'>('esistente')
const cerca = ref(props.menzione?.label ?? testo.value)
const tipoCerca = ref('')
const trovate = ref<Entity[]>([])
const scelta = ref<Entity | null>(null)
const nuova = ref({ label: '', kind: props.menzione?.kind ?? 'person' })
/** da quando si scrive a quando arriva la risposta: intanto «nessuna scheda» non si può dire */
const cercando = ref(false)
let cercaId = 0
let timer: ReturnType<typeof setTimeout> | undefined
watch([cerca, tipoCerca], ([t]) => {
  clearTimeout(timer)
  const mia = ++cercaId
  cercando.value = t.trim().length >= 2
  if (!cercando.value) { trovate.value = []; return }
  timer = setTimeout(async () => {
    try {
      const r = await get<Page<Entity>>('entita/', { q: t.trim(), ...(tipoCerca.value ? { kind: tipoCerca.value } : {}) })
      if (mia === cercaId) trovate.value = r.results.slice(0, 8)
    } catch { if (mia === cercaId) trovate.value = [] } finally { if (mia === cercaId) cercando.value = false }
  }, 250)
}, { immediate: true })

// ------------------------------------------------------------------ anteprima e invio
const nota = ref('')
const anteprima = ref<AnteprimaCitazione | null>(null)
const errore = ref('')
const inviando = ref(false)
const inviata = ref(false)

// ------------------------------------------------------------------ i passi
const PASSI = ['Il tratto', 'La scheda', 'Controlla e invia'] as const
const passo = ref<1 | 2 | 3>(1)
const radice = ref<HTMLElement | null>(null)
/** Al cambio di passo il fuoco torna al titolo, e il modulo resta in vista anche in un pannello che scorre. */
function vai(n: 1 | 2 | 3) {
  passo.value = n
  void nextTick(() => {
    radice.value?.querySelector<HTMLElement>('#proponi-titolo')?.focus({ preventScroll: true })
    radice.value?.scrollIntoView?.({ block: 'nearest' })
  })
}
const nomeScheda = computed(() => modo.value === 'nuova' ? nuova.value.label.trim() : scelta.value?.label ?? '')
const tipoScheda = computed(() => modo.value === 'nuova' ? nuova.value.kind : scelta.value?.kind ?? '')
onMounted(() => radice.value?.scrollIntoView?.({ block: 'nearest' }))
const corpo = computed(() => ({
  segmento: props.segmento.id, start: inizio.value, end: fine.value, menzione: props.menzione?.id ?? null,
  ...(modo.value === 'nuova' ? { nuova: { label: nuova.value.label.trim(), kind: nuova.value.kind } } : { entita: scelta.value?.id ?? null }),
}))
const pronta = computed(() => modo.value === 'nuova' ? nuova.value.label.trim().length > 1 : !!scelta.value)
let anteprimaId = 0
watch(corpo, async c => {
  const mio = ++anteprimaId
  errore.value = ''
  anteprima.value = null
  if (!pronta.value) return
  try {
    const r = await post<AnteprimaCitazione>('proposte-citazioni/', { ...c, anteprima: true })
    if (mio === anteprimaId) anteprima.value = r
  } catch (e) { if (mio === anteprimaId) errore.value = (e as Error).message }
}, { deep: true })

async function invia() {
  if (!pronta.value || inviando.value) return
  inviando.value = true
  errore.value = ''
  try {
    await post('proposte-citazioni/', { ...corpo.value, nota: nota.value })
    inviata.value = true
    emit('inviata')
  } catch (e) { errore.value = (e as Error).message } finally { inviando.value = false }
}
</script>

<template>
  <section ref="radice" class="proponi" aria-labelledby="proponi-titolo">
    <h3 id="proponi-titolo" tabindex="-1">Proponi una marcatura</h3>
    <template v-if="inviata">
      <p role="status">Proposta inviata: «{{ testo }}» → {{ nomeScheda }}. La decide un amministratore;
        l'esito arriva tra le notifiche.</p>
      <p class="small"><RouterLink to="/amministrazione?scheda=proposte">Le mie proposte</RouterLink> ·
        <button type="button" class="link" @click="emit('chiudi')">Chiudi</button></p>
    </template>
    <template v-else>
      <!-- tre passi, uno alla volta: si vede solo ciò che serve ora; quelli fatti restano come riassunto cliccabile -->
      <ol class="percorso">
        <li v-for="(nome, i) in PASSI" :key="nome" :aria-current="passo === i + 1 ? 'step' : undefined" :class="{ fatto: passo > i + 1 }">
          <button v-if="passo > i + 1" type="button" class="link" @click="vai((i + 1) as 1 | 2 | 3)">{{ i + 1 }}. {{ nome }}</button>
          <span v-else>{{ i + 1 }}. {{ nome }}</span></li>
      </ol>

      <!-- 1. il tratto -->
      <div v-if="passo === 1" class="passo">
        <p class="tratto"><mark>{{ testo }}</mark></p>
        <div class="passi" role="group" aria-label="Allarga o stringi il tratto">
          <span class="lato">inizio
            <button type="button" class="passo-parola" aria-label="Una parola in più prima" title="Una parola in più prima" @click="allargaPrima"><ChevronsLeft :size="14" aria-hidden="true" /></button>
            <button type="button" class="passo-parola" aria-label="Una parola in meno all'inizio" title="Una parola in meno all'inizio" :disabled="unaParola" @click="stringiPrima"><ChevronsRight :size="14" aria-hidden="true" /></button></span>
          <span class="lato">fine
            <button type="button" class="passo-parola" aria-label="Una parola in meno alla fine" title="Una parola in meno alla fine" :disabled="unaParola" @click="stringiDopo"><ChevronsLeft :size="14" aria-hidden="true" /></button>
            <button type="button" class="passo-parola" aria-label="Una parola in più dopo" title="Una parola in più dopo" @click="allargaDopo"><ChevronsRight :size="14" aria-hidden="true" /></button></span>
        </div>
        <p v-if="menzione" class="muted small">Ora: «{{ menzione.surface }}» → {{ menzione.label }} ({{ TIPO[menzione.kind] ?? menzione.kind }})</p>
        <div class="azioni">
          <button type="button" @click="vai(2)">Avanti: la scheda</button>
          <button type="button" class="secondary" @click="emit('chiudi')">Annulla</button>
        </div>
      </div>

      <!-- 2. la scheda -->
      <div v-else-if="passo === 2" class="passo">
        <p class="riassunto small">Tratto: <mark>{{ testo }}</mark></p>
        <div class="modo" role="radiogroup" aria-label="Scheda">
          <label><input v-model="modo" type="radio" value="esistente" /> una scheda che c'è</label>
          <label><input v-model="modo" type="radio" value="nuova" /> una scheda nuova</label>
        </div>
        <template v-if="modo === 'esistente'">
          <div class="cerca">
            <input v-model="cerca" type="search" placeholder="cerca per nome o forma" aria-label="Cerca la scheda" :aria-busy="cercando" />
            <select v-model="tipoCerca" aria-label="Tipo di scheda">
              <option value="">ogni tipo</option>
              <option v-for="(n, k) in TIPO" :key="k" :value="k">{{ n }}</option>
            </select>
          </div>
          <ul v-if="trovate.length" class="trovate">
            <li v-for="e in trovate" :key="e.id">
              <button type="button" class="scheda" :aria-pressed="scelta?.id === e.id" @click="scelta = e">
                {{ e.label }} <small class="muted">{{ TIPO[e.kind] ?? e.kind }}<template v-if="e.mention_count !== undefined"> · {{ e.mention_count }} {{ e.mention_count === 1 ? 'menzione' : 'menzioni' }}</template></small></button>
            </li>
          </ul>
          <p v-else-if="cerca.trim().length > 1 && !cercando" class="muted small">Nessuna scheda con questo nome: puoi proporne una nuova.</p>
        </template>
        <div v-else class="nuova">
          <label>Nome della scheda <input v-model="nuova.label" type="text" placeholder="es. Federico Lancia" /></label>
          <label>Tipo
            <select v-model="nuova.kind"><option v-for="(n, k) in TIPO" :key="k" :value="k">{{ n }}</option></select></label>
        </div>
        <div class="azioni">
          <button type="button" :disabled="!pronta" @click="vai(3)">Avanti: controlla e invia</button>
          <button type="button" class="secondary" @click="vai(1)">Indietro</button>
        </div>
      </div>

      <!-- 3. che cosa cambierebbe, la nota e l'invio -->
      <div v-else class="passo">
        <p class="riassunto"><mark>{{ testo }}</mark> → <strong>{{ nomeScheda }}</strong>
          <small class="muted"> ({{ TIPO[tipoScheda] ?? tipoScheda }}<template v-if="modo === 'nuova'">, nuova</template>)</small></p>
        <p v-if="!anteprima && !errore" class="small"><Rotella testo="Controllo che cosa cambierebbe…" /></p>
        <ul v-if="anteprima?.avvisi.length" class="avvisi" aria-live="polite">
          <li v-for="a in anteprima.avvisi" :key="a.codice + a.messaggio" :class="a.livello">{{ a.messaggio }}</li>
        </ul>
        <p v-else-if="anteprima" class="muted small">Nessun'altra marcatura cambia.</p>
        <p v-if="errore" class="error" role="alert">{{ errore }}</p>
        <label class="nota">Nota per chi decide <textarea v-model="nota" rows="2" placeholder="perché: che cosa dice il testo, una fonte che lo conferma"></textarea></label>
        <div class="azioni">
          <button type="button" :disabled="!pronta || inviando || !!errore || !anteprima" :aria-busy="inviando" @click="invia">Invia la proposta</button>
          <button type="button" class="secondary" @click="vai(2)">Indietro</button>
        </div>
        <p class="muted small">Il testo della fonte non cambia: si propone che cosa è marcato e a quale scheda rimanda.</p>
      </div>
    </template>
  </section>
</template>

<style scoped>
.proponi { border-top: 1px solid var(--line); margin-top: .8rem; padding-top: .6rem; }
.proponi h3 { font-size: 1rem; margin: 0 0 .4rem; }
.tratto { margin: 0 0 .3rem; overflow-wrap: anywhere; }
.tratto mark { background: var(--highlight); color: var(--ink); border-bottom: 2px solid var(--rubric); padding: .05rem .2rem; font-size: 1.05rem; }
.passi { display: flex; flex-wrap: wrap; justify-content: space-between; gap: .3rem .8rem; margin: 0 0 .4rem; font-size: .8rem; color: var(--muted); }
.lato { display: inline-flex; align-items: center; gap: .2rem; }
.passo-parola { display: inline-flex; align-items: center; padding: .1rem .3rem; min-height: 0; background: var(--surface); color: var(--ink);
  border: 1px solid var(--line); border-radius: 4px; }
.passo-parola:disabled { opacity: .4; }
.modo { display: flex; flex-wrap: wrap; gap: .3rem 1rem; margin: .5rem 0 .3rem; }
.modo label { flex-direction: row; align-items: center; gap: .3rem; display: inline-flex; }
.modo input { min-height: 0; padding: 0; margin: 0; }
.cerca { display: flex; flex-wrap: wrap; gap: .3rem; }
.cerca input { flex: 1 1 11rem; min-width: 0; }
.cerca select { flex: 0 1 auto; }
.trovate { list-style: none; padding: 0; margin: .3rem 0; max-height: 11rem; overflow: auto; }
.scheda { width: 100%; text-align: left; background: none; border: 1px solid transparent; color: var(--ink); padding: .25rem .4rem; border-radius: 4px; min-height: 0; }
.scheda:hover { background: var(--highlight); }
.scheda[aria-pressed=true] { border-color: var(--rubric); background: var(--highlight); font-weight: 600; }
.nuova { display: grid; gap: .3rem; }
.nota { margin-top: .4rem; }
.avvisi { margin: .4rem 0; padding-left: 1.1rem; font-size: .85rem; }
.avvisi .attenzione { color: var(--warn, #8a5a00); }
.azioni { display: flex; flex-wrap: wrap; gap: .4rem; margin: .5rem 0 .2rem; }
.percorso { list-style: none; display: flex; flex-wrap: wrap; gap: .2rem .8rem; padding: 0; margin: 0 0 .5rem; font-size: .8rem; color: var(--muted); }
.percorso [aria-current=step] { color: var(--ink); font-weight: 600; border-bottom: 2px solid var(--rubric); }
.percorso .link { font-size: inherit; }
.riassunto { margin: 0 0 .4rem; overflow-wrap: anywhere; }
.riassunto mark { background: var(--highlight); color: var(--ink); padding: 0 .15rem; }
h3:focus { outline: none; }
.link { background: none; border: 0; color: var(--link); cursor: pointer; font: inherit; padding: 0; text-decoration: underline; min-height: 0; }
</style>
