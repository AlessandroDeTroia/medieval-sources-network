<!-- Arricchimenti dal pannello (REQ-ARR-25): ogni modulo con descrizione, versione, riferimenti, parametri e, dove
     serve, un avviso da confermare prima di avviarlo; il registro dice chi ha avviato che cosa, quando e com'è andata,
     e dei lavori in corso la quota, la fase e il tempo che resta, con il comando per interromperli (REQ-ARR-29).
     ?lavoro=… nell'indirizzo mostra ed evidenzia la riga di quel lavoro (REQ-UI-44).
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). -->
<script setup lang="ts">
import { computed, onMounted, onUnmounted, reactive, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { get, post, type Arricchimento, type ModuloArricchimento, type Page, type Source } from '../api'
import { mostraRiga } from '../riga'
import Rotella from './Rotella.vue'
import AvanzamentoLavoro from './AvanzamentoLavoro.vue'

const REPO = 'https://github.com/AlessandroDeTroia/medieval-sources-network/blob/main/'
const moduli = ref<ModuloArricchimento[]>([])
const registro = ref<Arricchimento[]>([])
/** Le fonti, per i moduli che ne chiedono una (es. il confronto con le schede, REQ-ARR-27). */
const fonti = ref<{ id: number; title: string }[]>([])
const valori = reactive<Record<string, Record<string, number | boolean | string | null>>>({})
const file = reactive<Record<string, File | null>>({})
const letto = reactive<Record<string, boolean>>({})
const inviando = ref('')
/** moduli, fonti e registro non ancora arrivati: «nessun lavoro» si dice solo dopo la risposta (REQ-UI-37) */
const caricandoModuli = ref(true)
const caricandoFonti = ref(false)
const caricandoRegistro = ref(true)
const errore = reactive<Record<string, string>>({})
const erroreGenerale = ref('')
let timer: ReturnType<typeof setInterval> | null = null

const titoli = computed(() => Object.fromEntries(moduli.value.map(m => [m.nome, m.titolo])))
const attivi = computed(() => registro.value.some(a => a.stato === 'in coda' || a.stato === 'in corso'))

/** Il lavoro nominato dall'indirizzo, dove portano le notifiche e le attività (REQ-UI-44). */
const route = useRoute()
const cercato = computed(() => Number(route?.query.lavoro) || null)
const nonTrovato = ref(false)

async function caricaRegistro() {
  try {
    const righe = (await get<{ results: Arricchimento[] }>('arricchimenti/')).results ?? []
    const id = cercato.value
    if (id && !righe.some(a => a.id === id)) {   // più vecchio della prima pagina del registro: si chiede da solo
      try { righe.push(await get<Arricchimento>(`arricchimenti/${id}/`)) } catch { /* lo dice mostraCercato */ }
    }
    registro.value = righe
  } catch (e) { erroreGenerale.value = (e as Error).message }
  if (!attivi.value && timer) { clearInterval(timer); timer = null }
}
async function mostraCercato() {
  nonTrovato.value = !!cercato.value && !(await mostraRiga(`lavoro-${cercato.value}`))
}
// un altro clic su una notifica mentre il pannello è aperto: il registro si rilegge, perché il lavoro può essere nuovo
watch(() => route?.query, async () => {
  nonTrovato.value = false
  if (caricandoRegistro.value || !cercato.value) return
  await caricaRegistro()
  await mostraCercato()
  if (attivi.value) segui()
})
onMounted(async () => {
  try {
    const elenco = await get<ModuloArricchimento[]>('arricchimenti/moduli/')
    for (const m of elenco) {                    // i valori prima dei moduli: il modello li legge subito
      valori[m.nome] = Object.fromEntries(m.parametri.map(p => [p.nome, p.predefinito]))
      file[m.nome] = null
      letto[m.nome] = !m.avviso
    }
    moduli.value = elenco
    caricandoModuli.value = false
    if (elenco.some(m => m.parametri.some(p => p.tipo === 'fonte'))) {
      caricandoFonti.value = true
      const r = await get<Page<Source> | Source[]>('fonti/')
      fonti.value = (Array.isArray(r) ? r : r.results ?? []).map(f => ({ id: f.id, title: f.title }))
    }
  } catch (e) { erroreGenerale.value = (e as Error).message }
  finally { caricandoModuli.value = false; caricandoFonti.value = false }
  await caricaRegistro()
  caricandoRegistro.value = false
  await mostraCercato()
  if (attivi.value) segui()
})
let smontato = false
onUnmounted(() => { smontato = true; if (timer) clearInterval(timer) })

function segui() { if (!timer && !smontato) timer = setInterval(caricaRegistro, 3000) }

function scegliFile(m: ModuloArricchimento, ev: Event) {
  file[m.nome] = (ev.target as HTMLInputElement).files?.[0] ?? null
}
function pronto(m: ModuloArricchimento): boolean {
  return letto[m.nome] && (!m.file || !!file[m.nome]) && !inviando.value
    && m.parametri.every(p => p.tipo !== 'fonte' || valori[m.nome]?.[p.nome] != null)
}

async function avvia(m: ModuloArricchimento) {
  errore[m.nome] = ''
  inviando.value = m.nome
  const dati = new FormData()
  dati.append('modulo', m.nome)
  for (const [k, v] of Object.entries(valori[m.nome] ?? {})) dati.append(k, v === null ? '' : String(v))
  if (file[m.nome]) dati.append('file', file[m.nome] as File)
  try {
    const lavoro = await post<Arricchimento>('arricchimenti/', dati)
    registro.value = [lavoro, ...registro.value.filter(a => a.id !== lavoro.id)]
    if (attivi.value) segui()
  } catch (e) { errore[m.nome] = (e as Error).message }
  finally { inviando.value = '' }
}

/** Ferma il lavoro (REQ-ARR-29): in coda non parte, in corso si ferma al passo dopo e annulla le modifiche. */
async function interrompi(a: Arricchimento) {
  erroreGenerale.value = ''
  try {
    const r = await post<Arricchimento>(`arricchimenti/${a.id}/interrompi/`, {})
    registro.value = registro.value.map(x => (x.id === r.id ? r : x))
  } catch (e) { erroreGenerale.value = (e as Error).message }
}

/** I conteggi del modulo in una riga: «presenze 3726 · luogo collegato geonames 272». */
function riassunto(esito: Record<string, unknown>, prefisso = ''): string {
  return Object.entries(esito ?? {}).map(([k, v]) => {
    const nome = `${prefisso}${k.replace(/_/g, ' ')}`
    return v && typeof v === 'object' ? riassunto(v as Record<string, unknown>, `${nome}: `) : `${nome} ${v}`
  }).join(' · ')
}
function quando(iso: string | null): string {
  return iso ? new Date(iso).toLocaleString('it-IT', { dateStyle: 'short', timeStyle: 'short' }) : '—'
}
function parametri(a: Arricchimento): string {
  const p = Object.entries(a.parametri ?? {}).filter(([, v]) => v !== null && v !== '')
    .map(([k, v]) => `${k} ${v === true ? 'sì' : v === false ? 'no' : v}`)
  return [...p, ...(a.nome_file ? [a.nome_file] : [])].join(', ')
}
</script>

<template>
  <section class="card" aria-labelledby="titolo-arricchimenti">
    <h2 id="titolo-arricchimenti">Arricchimenti</h2>
    <p class="muted">Moduli che aggiungono dati alle schede e alle relazioni: tutto resta inferenza o dato esterno finché
      non è rivisto. Ogni lavoro va in coda; il registro qui sotto dice chi l'ha avviato e com'è andato. Un lavoro in
      corso si può interrompere: tutto ciò che aveva scritto viene annullato.</p>
    <p v-if="erroreGenerale" class="error">{{ erroreGenerale }}</p>
    <p v-if="caricandoModuli"><Rotella testo="Carico i moduli…" /></p>
    <details v-for="m in moduli" :key="m.nome" class="modulo">
      <summary><h3>{{ m.titolo }} <span class="muted small"><code>{{ m.nome }}</code> v{{ m.versione }}</span></h3></summary>
      <p>{{ m.descrizione }}
        <a v-if="m.documentazione" :href="REPO + m.documentazione" rel="noopener" target="_blank">Documentazione</a></p>
      <p v-if="m.riferimenti.length" class="muted small">Riferimenti: {{ m.riferimenti.join('; ') }}</p>
      <div v-if="m.avviso" class="avviso" role="note">
        <strong>Prima di avviare</strong>
        <p>{{ m.avviso }}</p>
        <label><input v-model="letto[m.nome]" type="checkbox" /> Ho letto l'avviso</label>
      </div>
      <div class="comandi">
        <label v-if="m.file">File <input type="file" accept=".rds,.csv" @change="scegliFile(m, $event)" />
          <span class="muted small">{{ m.file }}</span></label>
        <template v-for="p in m.parametri" :key="p.nome">
          <label v-if="p.tipo === 'fonte'">{{ p.etichetta }}
            <select v-model.number="valori[m.nome][p.nome]" required :aria-busy="caricandoFonti">
              <option :value="null" disabled>scegli una fonte</option>
              <option v-for="f in fonti" :key="f.id" :value="f.id">{{ f.title }}</option></select></label>
          <label v-else-if="p.tipo === 'anno'">{{ p.etichetta }}
            <input v-model.number="valori[m.nome][p.nome]" type="number" min="1" max="2100" class="anno" /></label>
          <label v-else><input v-model="valori[m.nome][p.nome]" type="checkbox" /> {{ p.etichetta }}</label>
        </template>
        <button type="button" :disabled="!pronto(m)" :aria-busy="inviando === m.nome" @click="avvia(m)">{{ inviando === m.nome ? 'Avvio…' : 'Avvia' }}</button>
      </div>
      <p v-if="errore[m.nome]" class="error">{{ errore[m.nome] }}</p>
      <p class="muted small"><RouterLink to="/amministrazione?scheda=moduli">Opzioni e bibliografia del modulo</RouterLink></p>
    </details>

    <h3>Registro</h3>
    <p v-if="nonTrovato" class="muted" role="status">Il lavoro cercato non è nel registro.</p>
    <p v-if="caricandoRegistro && !registro.length"><Rotella testo="Carico il registro…" /></p>
    <p v-else-if="!registro.length" class="muted">Nessun lavoro avviato dal pannello.</p>
    <table v-else class="registro">
      <thead><tr><th>Avviato</th><th>Modulo</th><th>Da</th><th>Parametri</th><th>Stato</th><th>Esito</th></tr></thead>
      <tbody>
        <tr v-for="a in registro" :id="`lavoro-${a.id}`" :key="a.id" tabindex="-1" :class="{ 'riga-cercata': a.id === cercato }">
          <td>{{ quando(a.creato_il) }}</td>
          <td>{{ titoli[a.modulo] ?? a.modulo }}</td>
          <td>{{ a.avviato_da ?? '—' }}</td>
          <td class="small">{{ parametri(a) }}</td>
          <td><span class="tag" :class="{ ok: a.stato === 'finito', critico: a.stato === 'errore', attenzione: a.stato === 'in coda' || a.stato === 'in corso' }">{{ a.stato }}</span>
            <span v-if="a.finito_il" class="muted small"> {{ quando(a.finito_il) }}</span></td>
          <td class="small">
            <AvanzamentoLavoro v-if="a.stato === 'in coda' || a.stato === 'in corso'" :avanzamento="a.avanzamento"
                               interrompibile :in-coda="a.stato === 'in coda'" @interrompi="interrompi(a)" />
            <template v-else>{{ a.stato === 'errore' || a.stato === 'interrotto' ? a.errore : riassunto(a.esito) }}</template></td>
        </tr>
      </tbody>
    </table>
  </section>
</template>

<style scoped>
.modulo { border-top: 1px solid var(--line); padding: .4rem 0; }
.modulo summary { cursor: pointer; list-style-position: outside; }
.modulo summary h3 { display: inline; margin: .2rem 0; font-size: 1rem; }
.modulo[open] summary { margin-bottom: .4rem; }
.avviso { border-left: 4px solid var(--warn); background: var(--warn-bg); color: var(--ink);
  padding: .5rem .8rem; margin: .5rem 0; }
.avviso p { margin: .3rem 0; }
.comandi { display: flex; gap: .8rem; align-items: center; flex-wrap: wrap; }
.anno { width: 6rem; }
.registro td { vertical-align: top; }
</style>
