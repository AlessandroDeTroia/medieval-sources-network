<!-- Arricchimenti dal pannello (REQ-ARR-25), ridisegnato per l'uso (REQ-UI-45): in alto ciò che gira adesso; poi i
     moduli raccolti per ciò su cui lavorano, ciascuno con che cosa fa, che cosa ne esce e com'è andata l'ultima volta, e a
     richiesta descrizione, avviso, parametri e avvio; accanto il registro dei lavori conclusi, con filtri e pagine.
     Prima lo sguardo d'insieme, poi i dettagli a richiesta (Shneiderman 1996, doi:10.1109/VL.1996.545307).
     Un lavoro in corso mostra quota, fase e tempo che resta e si può interrompere (REQ-ARR-29).
     ?lavoro=… nell'indirizzo mostra ed evidenzia quel lavoro (REQ-UI-44).
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). -->
<script setup lang="ts">
import { ChevronRight, FileText, Play, SlidersHorizontal } from 'lucide-vue-next'
import { computed, onMounted, onUnmounted, reactive, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { get, post, type Arricchimento, type ModuloArricchimento, type Page, type Source } from '../api'
import { perGruppo } from '../arricchimenti'
import { quando } from '../notifiche'
import { mostraRiga } from '../riga'
import GerarchiaArchivi from './GerarchiaArchivi.vue'
import LavoroArricchimento from './LavoroArricchimento.vue'
import Rotella from './Rotella.vue'

const REPO = 'https://github.com/AlessandroDeTroia/medieval-sources-network/blob/main/'
const STATI = [{ id: 'conclusi', nome: 'Tutti' }, { id: 'finito', nome: 'Finiti' }, { id: 'errore', nome: 'Errori' }, { id: 'interrotto', nome: 'Interrotti' }]
const moduli = ref<ModuloArricchimento[]>([])
const inCorso = ref<Arricchimento[]>([])
const registro = ref<Arricchimento[]>([])
const totale = ref(0)
const pagina = ref(1)
const filtri = reactive({ stato: 'conclusi', modulo: '' })
/** Le fonti, per i moduli che ne chiedono una (es. il confronto con le schede, REQ-ARR-27) e per nominarle nel registro. */
const fonti = ref<{ id: number; title: string }[]>([])
const valori = reactive<Record<string, Record<string, number | boolean | string | null>>>({})
const file = reactive<Record<string, File | null>>({})
const letto = reactive<Record<string, boolean>>({})
const inviando = ref('')
/** moduli, fonti e registro non ancora arrivati: «nessun lavoro» si dice solo dopo la risposta (REQ-UI-37) */
const caricandoModuli = ref(true)
const caricandoFonti = ref(false)
const caricandoRegistro = ref(true)
const pronta = ref(false)
const errore = reactive<Record<string, string>>({})
const avviato = reactive<Record<string, number>>({})
const erroreGenerale = ref('')
let timer: ReturnType<typeof setInterval> | null = null

const gruppi = computed(() => perGruppo(moduli.value))
const perNome = computed(() => new Map(moduli.value.map(m => [m.nome, m])))
const vivo = (a: Arricchimento) => a.stato === 'in coda' || a.stato === 'in corso'
/** L'ultima esecuzione di un modulo: quella detta dal server, o una più recente vista intanto qui. */
const ultimi = computed(() => {
  const u = new Map<string, Arricchimento>()
  for (const a of [...moduli.value.flatMap(m => m.ultimo ?? []), ...registro.value, ...inCorso.value]) {
    if ((u.get(a.modulo)?.id ?? -1) <= a.id) u.set(a.modulo, a)
  }
  return u
})

/** Il lavoro nominato dall'indirizzo, dove portano le notifiche e le attività (REQ-UI-44). */
const route = useRoute()
const cercato = computed(() => Number(route?.query.lavoro) || null)
const nonTrovato = ref(false)

const elenco = (p: Record<string, string>) => get<Page<Arricchimento>>('arricchimenti/', p)
async function caricaInCorso() {
  inCorso.value = ((await elenco({ stato: 'attivi' })).results ?? []).filter(vivo)
}
let richiesta = 0
async function caricaRegistro(n = 1) {
  const mia = ++richiesta
  caricandoRegistro.value = true
  try {
    const r = await elenco({ stato: filtri.stato, ...(filtri.modulo ? { modulo: filtri.modulo } : {}), ...(n > 1 ? { page: String(n) } : {}) })
    if (mia !== richiesta) return
    const righe = (r.results ?? []).filter(a => !vivo(a))
    registro.value = n > 1 ? [...registro.value, ...righe.filter(a => !registro.value.some(x => x.id === a.id))] : righe
    totale.value = r.count ?? righe.length
    pagina.value = n
  } catch (e) { if (mia === richiesta) erroreGenerale.value = (e as Error).message }
  finally { if (mia === richiesta) caricandoRegistro.value = false }
}
/** Mentre qualcosa gira si chiede solo quello; il registro si rilegge quando un lavoro finisce. */
async function aggiorna() {
  const prima = inCorso.value.map(a => a.id)
  try { await caricaInCorso() } catch (e) { erroreGenerale.value = (e as Error).message; return }
  if (prima.some(id => !inCorso.value.some(a => a.id === id))) await caricaRegistro()
  if (!inCorso.value.length && timer) { clearInterval(timer); timer = null }
}
let smontato = false
onUnmounted(() => { smontato = true; if (timer) clearInterval(timer) })
function segui() { if (!timer && !smontato && inCorso.value.length) timer = setInterval(aggiorna, 3000) }

async function mostraCercato() {
  const id = cercato.value
  if (!id) return
  if (![...inCorso.value, ...registro.value].some(a => a.id === id)) {   // più vecchio della prima pagina: si chiede da solo
    try {
      const a = await get<Arricchimento>(`arricchimenti/${id}/`)
      if (vivo(a)) inCorso.value = [a, ...inCorso.value]; else registro.value = [...registro.value, a]
    } catch { /* lo dice nonTrovato */ }
  }
  nonTrovato.value = !(await mostraRiga(`lavoro-${id}`))
}
// un altro clic su una notifica mentre il pannello è aperto: si rilegge, perché il lavoro può essere nuovo
watch(() => route?.query, async () => {
  nonTrovato.value = false
  if (!pronta.value || !cercato.value) return
  await tutto()
})
watch(filtri, () => { if (pronta.value) void caricaRegistro() })
async function tutto() {
  try { await caricaInCorso() } catch (e) { erroreGenerale.value = (e as Error).message }
  await caricaRegistro()
  await mostraCercato()
  segui()
}
onMounted(async () => {
  try {
    const tutti = await get<ModuloArricchimento[]>('arricchimenti/moduli/')
    for (const m of tutti) {                    // i valori prima dei moduli: il modello li legge subito
      valori[m.nome] = Object.fromEntries(m.parametri.map(p => [p.nome, p.predefinito]))
      file[m.nome] = null
      letto[m.nome] = !m.avviso
    }
    moduli.value = tutti
    caricandoModuli.value = false
    if (tutti.some(m => m.parametri.some(p => p.tipo === 'fonte'))) {
      caricandoFonti.value = true
      const r = await get<Page<Source> | Source[]>('fonti/')
      fonti.value = (Array.isArray(r) ? r : r.results ?? []).map(f => ({ id: f.id, title: f.title }))
    }
  } catch (e) { erroreGenerale.value = (e as Error).message }
  finally { caricandoModuli.value = false; caricandoFonti.value = false }
  await tutto()
  pronta.value = true
})

function scegliFile(m: ModuloArricchimento, ev: Event) {
  file[m.nome] = (ev.target as HTMLInputElement).files?.[0] ?? null
}
/** Che cosa manca prima di poter avviare, detto accanto al pulsante; vuoto se si può. */
function manca(m: ModuloArricchimento): string {
  const cose = [
    ...(m.parametri.some(p => p.tipo === 'fonte' && valori[m.nome]?.[p.nome] == null) ? ['scegliere la fonte'] : []),
    ...(m.file && !file[m.nome] ? ['scegliere il file'] : []),
    ...(letto[m.nome] ? [] : ['confermare di aver letto l\'avviso']),
  ]
  return cose.length ? `Prima di avviare: ${cose.join(', ')}.` : ''
}

async function avvia(m: ModuloArricchimento) {
  errore[m.nome] = ''
  delete avviato[m.nome]
  inviando.value = m.nome
  const dati = new FormData()
  dati.append('modulo', m.nome)
  for (const [k, v] of Object.entries(valori[m.nome] ?? {})) dati.append(k, v === null ? '' : String(v))
  if (file[m.nome]) dati.append('file', file[m.nome] as File)
  try {
    const lavoro = await post<Arricchimento>('arricchimenti/', dati)
    if (vivo(lavoro)) inCorso.value = [lavoro, ...inCorso.value.filter(a => a.id !== lavoro.id)]
    else registro.value = [lavoro, ...registro.value.filter(a => a.id !== lavoro.id)]
    avviato[m.nome] = lavoro.id
    segui()
  } catch (e) { errore[m.nome] = (e as Error).message }
  finally { inviando.value = '' }
}

/** Ferma il lavoro (REQ-ARR-29): in coda non parte, in corso si ferma al passo dopo e annulla le modifiche. */
async function interrompi(a: Arricchimento) {
  erroreGenerale.value = ''
  try {
    const r = await post<Arricchimento>(`arricchimenti/${a.id}/interrompi/`, {})
    if (vivo(r)) inCorso.value = inCorso.value.map(x => (x.id === r.id ? r : x))
    else {
      inCorso.value = inCorso.value.filter(x => x.id !== r.id)
      registro.value = [r, ...registro.value.filter(x => x.id !== r.id)]
    }
  } catch (e) { erroreGenerale.value = (e as Error).message }
}
const fonteDi = (a: Arricchimento) => fonti.value.find(f => f.id === Number(a.parametri?.fonte))?.title
const filtrato = computed(() => filtri.stato !== 'conclusi' || !!filtri.modulo)
</script>

<template>
  <div class="arricchimenti">
    <header>
      <h2>Arricchimenti</h2>
      <p class="muted">Moduli che aggiungono dati alle schede e alle relazioni. Ciò che trovano resta inferenza o dato
        esterno finché non è rivisto.</p>
    </header>
    <p v-if="erroreGenerale" class="error" role="alert">{{ erroreGenerale }}</p>

    <section v-if="inCorso.length" class="card in-corso" aria-labelledby="titolo-in-corso">
      <h3 id="titolo-in-corso">In corso adesso</h3>
      <ul>
        <LavoroArricchimento v-for="a in inCorso" :key="a.id" :lavoro="a" :modulo="perNome.get(a.modulo)" :fonti="fonti"
                             :class="{ 'riga-cercata': a.id === cercato }" @interrompi="interrompi(a)" />
      </ul>
    </section>

    <div class="colonne">
      <div class="moduli">
        <GerarchiaArchivi />
        <p v-if="caricandoModuli"><Rotella testo="Carico i moduli…" /></p>
        <section v-for="g in gruppi" :key="g.nome" class="card gruppo" :aria-label="g.nome">
          <h3>{{ g.nome }}</h3>
          <details v-for="m in g.moduli" :key="m.nome" class="modulo">
            <summary>
              <ChevronRight :size="18" class="freccia" aria-hidden="true" />
              <span class="che">
                <strong>{{ m.titolo }}</strong>
                <span v-if="m.breve" class="breve">{{ m.breve }}</span>
                <span class="muted piccolo"><template v-if="m.produce">Produce {{ m.produce }}. </template><template
                  v-if="ultimi.get(m.nome)">Ultima volta: {{ quando(ultimi.get(m.nome)!.creato_il) }}<template v-if="fonteDi(ultimi.get(m.nome)!)">, su {{ fonteDi(ultimi.get(m.nome)!) }}</template></template><template
                  v-else>Mai avviato.</template></span>
              </span>
              <span v-if="ultimi.get(m.nome)" class="tag" :class="{ ok: ultimi.get(m.nome)!.stato === 'finito', critico: ultimi.get(m.nome)!.stato === 'errore', attenzione: vivo(ultimi.get(m.nome)!) }">{{ ultimi.get(m.nome)!.stato }}</span>
            </summary>
            <div class="dettaglio">
              <p>{{ m.descrizione }}</p>
              <div v-if="m.avviso" class="avviso" role="note">
                <strong>Prima di avviare</strong>
                <p>{{ m.avviso }}</p>
                <label class="spunta"><input v-model="letto[m.nome]" type="checkbox" /> Ho letto l'avviso</label>
              </div>
              <div v-if="m.file || m.parametri.length" class="campi">
                <label v-if="m.file" class="intero">File <input type="file" accept=".rds,.csv" @change="scegliFile(m, $event)" />
                  <span>{{ m.file }}</span></label>
                <template v-for="p in m.parametri" :key="p.nome">
                  <label v-if="p.tipo === 'fonte'" class="intero">{{ p.etichetta }}
                    <select v-model.number="valori[m.nome][p.nome]" required :aria-busy="caricandoFonti">
                      <option :value="null" disabled>scegli una fonte</option>
                      <option v-for="f in fonti" :key="f.id" :value="f.id">{{ f.title }}</option></select></label>
                  <label v-else-if="p.tipo === 'anno'">{{ p.etichetta }}
                    <input v-model.number="valori[m.nome][p.nome]" type="number" min="1" max="2100" class="anno" /></label>
                  <label v-else class="spunta intero"><input v-model="valori[m.nome][p.nome]" type="checkbox" /> {{ p.etichetta }}</label>
                </template>
              </div>
              <div class="avvio">
                <button type="button" :disabled="!!manca(m) || !!inviando" :aria-busy="inviando === m.nome" @click="avvia(m)">
                  <Play v-if="inviando !== m.nome" :size="15" aria-hidden="true" />{{ inviando === m.nome ? 'Avvio…' : 'Avvia' }}</button>
                <span v-if="manca(m)" class="muted piccolo">{{ manca(m) }}</span>
                <span v-else-if="avviato[m.nome]" class="piccolo" role="status">Avviato.
                  <button type="button" class="link" @click="mostraRiga(`lavoro-${avviato[m.nome]}`)">Vedi a che punto è</button></span>
              </div>
              <p v-if="errore[m.nome]" class="error" role="alert">{{ errore[m.nome] }}</p>
              <p class="rimandi piccolo">
                <a v-if="m.documentazione" :href="REPO + m.documentazione" rel="noopener" target="_blank"><FileText :size="14" aria-hidden="true" /> Documentazione</a>
                <RouterLink :to="`/amministrazione?scheda=moduli&modulo=enricher/${m.nome}`"><SlidersHorizontal :size="14" aria-hidden="true" /> Opzioni e bibliografia</RouterLink>
                <span class="muted"><code>{{ m.nome }}</code> v{{ m.versione }}</span>
              </p>
            </div>
          </details>
        </section>
      </div>

      <section class="card registro" aria-labelledby="titolo-registro-arricchimenti">
        <div class="testa">
          <h3 id="titolo-registro-arricchimenti">Registro</h3>
          <div class="stati" role="group" aria-label="Com'è andata">
            <button v-for="s in STATI" :key="s.id" type="button" class="chip" :aria-pressed="filtri.stato === s.id" @click="filtri.stato = s.id">{{ s.nome }}</button>
          </div>
          <select v-model="filtri.modulo" aria-label="Modulo">
            <option value="">Tutti i moduli</option>
            <option v-for="m in moduli" :key="m.nome" :value="m.nome">{{ m.titolo }}</option>
          </select>
        </div>
        <p v-if="nonTrovato" class="muted nota" role="status">Il lavoro cercato non è nel registro.</p>
        <p v-if="caricandoRegistro && !registro.length" class="nota"><Rotella testo="Carico il registro…" /></p>
        <p v-else-if="!registro.length" class="muted nota">{{ filtrato ? 'Nessun lavoro con questi filtri.' : inCorso.length ? 'Nessun lavoro concluso.' : 'Nessun lavoro avviato dal pannello.' }}</p>
        <div v-else class="attende" :aria-busy="caricandoRegistro">
          <ul>
            <LavoroArricchimento v-for="a in registro" :key="a.id" :lavoro="a" :modulo="perNome.get(a.modulo)" :fonti="fonti"
                                 :class="{ 'riga-cercata': a.id === cercato }" />
          </ul>
          <button v-if="registro.length < totale" type="button" class="secondary altri" :disabled="caricandoRegistro" @click="caricaRegistro(pagina + 1)">
            Mostra i precedenti ({{ totale - registro.length }})</button>
        </div>
      </section>
    </div>
  </div>
</template>

<style scoped>
header h2 { margin: 0; }
header h2::before { content: none; }
header p { margin: .2rem 0 1rem; }
h3 { margin: 0; }
ul { list-style: none; margin: 0; padding: 0; }
.piccolo { font-size: .84rem; }
.card { padding: 0; overflow: hidden; }
.card > h3, .testa { padding: .7rem .8rem; }
.in-corso { border-color: var(--accent); }
.colonne { display: grid; grid-template-columns: minmax(0, 3fr) minmax(0, 2fr); gap: 1rem; align-items: start; }
.registro { position: sticky; top: 5.2rem; max-height: calc(100vh - 6.2rem); overflow-y: auto; }
.testa { position: sticky; top: 0; z-index: 1; background: var(--surface); display: flex; flex-wrap: wrap; gap: .5rem .8rem; align-items: center; }
.testa select { flex: 1 1 100%; font-size: .88rem; }
.stati { display: flex; flex-wrap: wrap; gap: .25rem; margin-left: auto; }
.chip { min-height: 0; padding: .15rem .6rem; border-radius: 999px; font-size: .84rem; background: var(--surface); color: var(--ink); border: 1px solid var(--line); }
.chip[aria-pressed='true'] { background: var(--ink); color: var(--surface); border-color: var(--ink); }
.nota { margin: 0; padding: .8rem; border-top: 1px solid var(--line); }
.altri { display: block; margin: .6rem auto; font-size: .88rem; }
.modulo { border-top: 1px solid var(--line); }
.modulo summary { display: flex; gap: .6rem; align-items: flex-start; padding: .7rem .8rem; cursor: pointer; list-style: none; }
.modulo summary::-webkit-details-marker { display: none; }
.modulo summary:hover { background: var(--highlight); }
.freccia { flex: none; margin-top: .2rem; color: var(--muted); transition: transform .15s; }
.modulo[open] .freccia { transform: rotate(90deg); }
.che { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: .1rem; line-height: 1.35; }
.dettaglio { padding: 0 .8rem 1rem 2.4rem; }
.dettaglio > p { margin: .2rem 0 .7rem; }
.avviso { border-left: 4px solid var(--warn); background: var(--warn-bg); color: var(--ink); padding: .6rem .8rem; margin: .7rem 0; font-size: .92rem; }
.avviso p { margin: .3rem 0 .5rem; }
.campi { display: flex; flex-wrap: wrap; gap: .7rem 1rem; margin: .7rem 0; }
.campi .intero { flex: 1 1 100%; }
.campi select { width: 100%; }
.spunta { flex-direction: row; align-items: center; gap: .45rem; color: var(--ink); font-size: .92rem; }
.anno { width: 6rem; }
.avvio { display: flex; flex-wrap: wrap; align-items: center; gap: .4rem .8rem; margin: .8rem 0; }
.avvio > button { display: inline-flex; align-items: center; gap: .35rem; padding: .4rem 1rem; }
.link { background: none; border: 0; color: var(--link); padding: 0; min-height: 0; font-size: inherit; text-decoration: underline; }
.rimandi { display: flex; flex-wrap: wrap; gap: .3rem 1.1rem; }
.rimandi a { display: inline-flex; align-items: center; gap: .25rem; }
@media (max-width: 1023px) {
  .colonne { grid-template-columns: minmax(0, 1fr); }
  .registro { position: static; max-height: none; }
  .testa { position: static; }
}
@media (max-width: 640px) { .dettaglio { padding-left: .8rem; } }
@media (prefers-reduced-motion: reduce) { .freccia { transition: none; } }
</style>
