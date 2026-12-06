<!-- Esplora: una sola vista per costruire e analizzare le reti (REQ-ANA-09, 10, 11).
     A sinistra ambito e filtri; i filtri disponibili dipendono dall'ambito scelto. A destra grafo,
     misure, linea del tempo e mappa si aggiornano insieme a ogni cambio. Ogni combinazione sta
     nell'indirizzo, così si può citare; salvata, diventa una rete riproducibile con impronta.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). -->
<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  EMPTY_QUERY, NotPrecomputed, STATIC, exploreKey, exploreParams, get, parseExplore, post,
  type Decisione, type Exploration, type ExploreQuery, type NetworkRun, type NetworkRunSummary, type Page, type ScopeOptions, type SourceVersion,
} from '../api'
import GraphCanvas from '../components/GraphCanvas.vue'
import { DEFINIZIONI, MISURE_EVIDENZA, NODI_MOLTI, evidenze, filtra, spiegazioni } from '../rete'
import TermineSpiegato from '../components/TermineSpiegato.vue'
import PlacesMap from '../components/PlacesMap.vue'
import NetworkChecks from '../components/NetworkChecks.vue'
import TimeLine from '../components/TimeLine.vue'
import { caricaSessione, sessione } from '../sessione'

const route = useRoute()
const router = useRouter()

const q = reactive<ExploreQuery>(structuredClone(EMPTY_QUERY))
const options = ref<ScopeOptions | null>(null)
const result = ref<Exploration | null>(null)
const saved = ref<NetworkRun | null>(null)
const runs = ref<NetworkRunSummary[]>([])
const demoIndex = ref<{ k: string; l: string }[]>([])
const loading = ref(false)
const error = ref('')
const missing = ref(false)                 // versione dimostrativa: combinazione non precalcolata
const personFilter = ref('')
const trovate = ref<{ id: number; label: string; menzioni: number }[]>([])
const saveName = ref('')
const saveStatus = ref('')
const sizeBy = ref('forza')
const colorBy = ref('comunita')
const sortBy = ref('forza')
/** La tabella delle misure per nodo si apre solo a richiesta (e solo allora si ordina e si disegna). */
const misureAperte = ref(false)
const selected = ref<string | null>(null)
// su schermi stretti i filtri partono chiusi, così il grafo è subito visibile
const filtersOpen = ref((() => { try { return window.matchMedia('(min-width: 901px)').matches } catch { return true } })())

const KIND_LABEL: Record<string, string> = { person: 'persone', place: 'luoghi', group: 'gruppi' }
const KIND_ONE: Record<string, string> = { person: 'persona', place: 'luogo', group: 'gruppo' }
const UNIT_LABEL: Record<string, string> = { sentence: 'nella stessa frase', paragraph: 'nello stesso paragrafo', document: 'nello stesso documento' }
const MEASURES = ['grado', 'forza', 'betweenness', 'closeness', 'eigenvector']
const EXPORTS = [
  { code: 'graphml', label: 'GraphML' }, { code: 'gexf', label: 'GEXF (Gephi)' },
  { code: 'csv-nodi', label: 'CSV nodi' }, { code: 'csv-archi', label: 'CSV archi' },
]
const fmt = (v: unknown) => typeof v === 'number' ? (Number.isInteger(v) ? String(v) : v.toFixed(4)) : String(v ?? '–')
const num = (v: number) => v.toLocaleString('it-IT', { maximumFractionDigits: 2 })

// ------------------------------------------------------------------ ambito
const editions = computed(() => (options.value?.portali ?? [])
  .filter(p => !q.portale || p.nome === q.portale)
  .flatMap(p => p.edizioni.map(e => ({ ...e, portale: p.nome })))
  .filter(e => !q.tipo_fonte || e.tipo === q.tipo_fonte))
const kindName = (v: string) => options.value?.tipi_fonte.find(t => t.valore === v)?.nome ?? v
const scopeLabel = computed(() => {
  const parts: string[] = []
  if (q.fonti.length) parts.push(q.fonti.map(id => editions.value.find(e => e.id === id)?.titolo ?? `edizione ${id}`).join(', '))
  if (q.portale) parts.push(`portale ${q.portale}`)
  if (q.tipo_fonte) parts.push(`fonti ${kindName(q.tipo_fonte).toLowerCase()}`)
  if (q.raccolta) parts.push(`raccolta ${options.value?.raccolte.find(r => r.slug === q.raccolta)?.nome ?? q.raccolta}`)
  return parts.length ? parts.join(' · ') : 'tutto il portale'
})
// cambiando portale o tipo, restano scelte solo le edizioni che vi appartengono
watch(() => [q.portale, q.tipo_fonte], () => {
  const ok = new Set(editions.value.map(e => e.id))
  if (q.fonti.some(id => !ok.has(id))) q.fonti = q.fonti.filter(id => ok.has(id))
})

// ------------------------------------------------------------------ filtri dipendenti
const avail = computed(() => result.value?.disponibili)
// Persone: niente elenco (in un ambito grande sono migliaia); si cercano per nome e si aggiungono alla rete ego.
// Il server cerca tra tutte le persone dell'ambito; la versione dimostrativa tra le più citate che conosce.
const nomi = ref(new Map<number, string>())
const nomeDi = (id: number) => nomi.value.get(id) ?? result.value?.persone?.find(p => p.id === id)?.label ?? `persona ${id}`
let cercaTimer: ReturnType<typeof setTimeout> | undefined
let cercaId = 0
watch(personFilter, testo => {
  clearTimeout(cercaTimer)
  const t = testo.trim()
  if (t.length < 2) { trovate.value = []; return }
  const id = ++cercaId
  cercaTimer = setTimeout(async () => {
    let r: { id: number; label: string; menzioni: number }[]
    if (STATIC) {
      const f = t.toLowerCase()
      r = (avail.value?.persone ?? []).filter(p => p.label.toLowerCase().includes(f)).sort((a, b) => b.menzioni - a.menzioni).slice(0, 15)
    } else {
      const scope = exploreParams({ ...EMPTY_QUERY, fonti: q.fonti, portale: q.portale, tipo_fonte: q.tipo_fonte, raccolta: q.raccolta, inferenze: q.inferenze })
      try { r = await get<typeof r>('esplora/persone/', { ...scope, q: t }) } catch { r = [] }
    }
    if (id === cercaId) trovate.value = r.filter(p => !q.persone.includes(p.id))
  }, STATIC ? 0 : 200)
})
function aggiungiPersona(p: { id: number; label: string }) {
  nomi.value.set(p.id, p.label)
  if (!q.persone.includes(p.id)) q.persone = [...q.persone, p.id]
  personFilter.value = ''
  trovate.value = []
}
function togliPersona(id: number) { q.persone = q.persone.filter(x => x !== id) }
function primaTrovata() { if (trovate.value.length) aggiungiPersona(trovate.value[0]) }
const inferredShare = computed(() => {
  const m = avail.value?.menzioni
  return m && m.totali ? m.inferite / m.totali : 0
})
function setPeriod(dal: number | null, al: number | null) { q.dal = dal; q.al = al }

// Menzioni inferite (REQ-RET-09): nei registri le persone sono tutte identificate dalla conversione TEI della fonte,
// quindi sono inferenze dichiarate. Se senza di esse la rete è vuota (o quasi), si includono e lo si dice;
// chi le esclude di proposito resta con la sua scelta finché non cambia ambito.
const inferenzeToccate = ref(false)
const inferenzeAutomatiche = ref(false)
function scegliInferenze(v: boolean) { inferenzeToccate.value = true; inferenzeAutomatiche.value = false; q.inferenze = v }
function forseInferenze(r: Exploration) {
  const m = r.disponibili?.menzioni
  if (q.inferenze || inferenzeToccate.value || !m?.inferite) return
  if (r.nodes.length === 0 || m.inferite / m.totali >= 0.9) { inferenzeAutomatiche.value = true; q.inferenze = true }
}
watch(() => [q.fonti.join(), q.portale, q.tipo_fonte, q.raccolta], () => {
  inferenzeToccate.value = false
  if (inferenzeAutomatiche.value) { inferenzeAutomatiche.value = false; q.inferenze = false }
})
function focusPerson(id: number, label: string) { aggiungiPersona({ id, label }) }

// ------------------------------------------------------------------ indirizzo ↔ stato
// i watcher di Vue girano dopo: si ricorda la combinazione impostata dal codice per non ricalcolarla due volte
let applied = ''
const keyOf = (x: ExploreQuery) => exploreKey(exploreParams(x))
function assign(next: ExploreQuery) {
  inferenzeAutomatiche.value = false
  Object.assign(q, next)
  applied = keyOf(q)
}
function applyRoute() {
  const next = parseExplore(route.query as Record<string, unknown>)
  if (keyOf(next) === keyOf(q)) return false
  assign(next)
  return true
}

let timer: ReturnType<typeof setTimeout> | undefined
watch(q, () => {
  const key = keyOf(q)
  if (key === applied) return
  applied = key
  saveStatus.value = ''
  clearTimeout(timer)
  timer = setTimeout(() => {
    const query: Record<string, string> = exploreParams(q)
    // si esce dalla rete salvata appena si cambia un filtro: la si ritrova tra le reti salvate
    if (saved.value && exploreKey(query) === exploreKey(paramsOfRun(saved.value))) query.rete = String(saved.value.id)
    else saved.value = null
    router.replace({ name: 'esplora', query })
    explore()
  }, 250)
}, { deep: true })

watch(() => route.query, async () => {
  const rete = route.query.rete ? Number(route.query.rete) : null
  if (rete && rete !== saved.value?.id) return loadSaved(rete)
  if (applyRoute()) explore()
})

// ------------------------------------------------------------------ calcolo
let requestId = 0
async function explore() {
  const id = ++requestId
  loading.value = true; error.value = ''; missing.value = false
  try {
    const r = await get<Exploration>('esplora/', exploreParams(q))
    if (id !== requestId) return                       // è arrivata una risposta più recente
    result.value = r
    forseInferenze(r)
    if (selected.value && !r.nodes.some(n => String(n[0]) === selected.value)) selected.value = null
  } catch (e) {
    if (id !== requestId) return
    if (e instanceof NotPrecomputed) { missing.value = true; result.value = saved.value ? result.value : null }
    else error.value = (e as Error).message
  } finally { if (id === requestId) loading.value = false }
}

// ------------------------------------------------------------------ reti salvate
const versionSource = ref(new Map<number, number>())
function paramsOfRun(run: NetworkRun | NetworkRunSummary): Record<string, string> {
  const f = (run.params.filtri ?? {}) as Record<string, unknown>
  const ambito = (f.ambito ?? {}) as Record<string, unknown>
  const fonti = (ambito.fonti as number[] | undefined)
    ?? (Object.keys(ambito).length ? [] : run.versions.map(v => versionSource.value.get(v)).filter((x): x is number => x !== undefined))
  return exploreParams({
    fonti, portale: String(ambito.portale ?? ''), tipo_fonte: String(ambito.tipo_fonte ?? ''), raccolta: String(ambito.raccolta ?? ''),
    tipi: run.params.tipi ?? ['person'], unita: run.params.unita ?? 'sentence', inferenze: !!run.params.include_inferenze,
    dal: (f.dal as number) ?? null, al: (f.al as number) ?? null, raggio: (f.raggio as number) ?? 1,
    persone: f.persona == null ? [] : ([] as number[]).concat(f.persona as number | number[]),
    personale: !!f.decisioni,
  })
}

// Decisioni personali sulle schede (REQ-MOD-09): quante sono, per l'interruttore della vista
const mieDecisioni = ref(0)
async function contaDecisioni() {
  if (STATIC) return
  const s = await caricaSessione()
  if (!s.autenticato) { mieDecisioni.value = 0; return }
  try { mieDecisioni.value = (await get<Decisione[]>('decisioni/')).length } catch { mieDecisioni.value = 0 }
}
async function loadSaved(id: number) {
  error.value = ''
  try {
    saved.value = await get<NetworkRun>(`reti/${id}/`)
    selected.value = null
    assign(parseExplore(paramsOfRun(saved.value)))
    router.replace({ name: 'esplora', query: { ...exploreParams(q), rete: String(id) } })
    await explore()
  } catch (e) { error.value = (e as Error).message }
}
async function save() {
  saveStatus.value = 'Salvataggio…'; error.value = ''
  try {
    const res = await post<{ task: string; run?: number }>('esplora/salva/', { ...exploreParams(q), nome: saveName.value })
    runs.value = (await get<Page<NetworkRunSummary>>('reti/')).results
    if (res.run) { saveStatus.value = 'Rete salvata.'; await loadSaved(res.run) }
    else saveStatus.value = `Calcolo accodato (lavoro ${res.task}): la rete comparirà tra quelle salvate.`
  } catch (e) { error.value = (e as Error).message; saveStatus.value = '' }
}
const runNumber = computed({
  get: () => saved.value?.id ?? '',
  set: (v: number | '') => { if (v !== '') loadSaved(Number(v)); else { saved.value = null; router.replace({ name: 'esplora', query: exploreParams(q) }) } },
})

// ------------------------------------------------------------------ ciò che si vede
/** La rete salvata, se è aperta, è quella di riferimento; altrimenti il calcolo al volo. */
const graph = computed(() => saved.value ?? result.value)
const sameAsSaved = computed(() => !saved.value || !result.value || saved.value.sha256 === result.value.sha256)
type Row = { id: number; label: string; menzioni: number; tipo: string; inferite: number } & Record<string, number | string>
const rows = computed<Row[]>(() => graph.value
  ? graph.value.nodes.map(([id, label, menzioni, tipo, inferite]) =>
      ({ ...(graph.value!.measures[String(id)] ?? {}), id, label, menzioni, tipo, inferite }) as Row)
      .sort((a, b) => (Number(b[sortBy.value]) || 0) - (Number(a[sortBy.value]) || 0))
  : [])
// Filtri della sola vista (REQ-ANA-13): non cambiano la rete calcolata, solo ciò che si disegna
const vista = reactive({ pesoMinimo: 0, soloComponentePrincipale: false })
const massimoScelto = ref<number | null>(null)         // null: automatico, i più forti quando la rete è molto grande
const massimoNodi = computed(() => massimoScelto.value ?? ((graph.value?.nodes.length ?? 0) > NODI_MOLTI ? 1000 : 0))
const visibile = computed(() => graph.value ? filtra(graph.value, { ...vista, massimoNodi: massimoNodi.value }) : null)
const pesoMassimo = computed(() => (graph.value?.edges ?? []).reduce((m, e) => Math.max(m, e[2]), 1))
function mostraTutto() { vista.pesoMinimo = 0; vista.soloComponentePrincipale = false; massimoScelto.value = 0 }
// Riquadro «In evidenza» (REQ-ANA-14), calcolato nel browser sulla rete mostrata
const ev = computed(() => visibile.value?.nodes.length ? evidenze(visibile.value) : null)
const letture = computed(() => ev.value
  ? spiegazioni(ev.value, { unita: q.unita, modularita: visibile.value?.nascosti ? undefined : stats.value.modularita })
  : [])
const pct = (v: number) => `${(100 * v).toLocaleString('it-IT', { maximumFractionDigits: 0 })}%`
const selectedRow = computed(() => rows.value.find(r => String(r.id) === selected.value))
const stats = computed(() => graph.value?.stats ?? {})
const demoAlternatives = computed(() => {
  const scope = exploreParams({ ...EMPTY_QUERY, fonti: q.fonti, portale: q.portale, tipo_fonte: q.tipo_fonte, raccolta: q.raccolta })
  const prefix = Object.entries(scope)
  return demoIndex.value.filter(e => {
    const p = Object.fromEntries(new URLSearchParams(e.k))
    return prefix.every(([k, v]) => p[k] === v) && ['fonti', 'portale', 'tipo_fonte', 'raccolta'].every(k => k in scope || !(k in p))
  }).slice(0, 40)
})
function openDemo(key: string) {
  assign(parseExplore(Object.fromEntries(new URLSearchParams(key))))
  saved.value = null
  router.replace({ name: 'esplora', query: exploreParams(q) })
  explore()
}

onMounted(async () => {
  void contaDecisioni()
  try {
    const [o, r, v] = await Promise.all([
      get<ScopeOptions>('esplora/ambito/'), get<Page<NetworkRunSummary>>('reti/'), get<Page<SourceVersion>>('versioni/'),
      STATIC ? get<{ k: string; l: string }[]>('esplora/indice/').then(x => { demoIndex.value = x }) : Promise.resolve(),
    ])
    options.value = o
    runs.value = r.results.sort((a, b) => a.id - b.id)
    versionSource.value = new Map(v.results.map(x => [x.id, x.source]))
  } catch (e) { error.value = (e as Error).message }
  const rete = route.query.rete ? Number(route.query.rete) : null
  if (rete) return loadSaved(rete)
  applyRoute()
  await explore()
})
</script>

<template>
  <h1>Esplora</h1>
  <p class="muted lead">
    Scegli l'ambito — un'edizione, un tipo di fonte, un portale di provenienza, una raccolta o tutto il portale —
    poi restringi per periodo e persona. Grafo, misure, linea del tempo e mappa seguono ogni scelta.
  </p>

  <div class="esplora">
    <aside class="pannello">
      <details class="filtri" :open="filtersOpen" @toggle="filtersOpen = ($event.target as HTMLDetailsElement).open">
      <summary><span>Ambito e filtri</span> <small class="muted">{{ scopeLabel }}{{ q.persone.length ? ` · ${q.persone.map(nomeDi).join(', ')}` : '' }}{{ q.dal !== null || q.al !== null ? ` · ${q.dal ?? '…'}–${q.al ?? '…'}` : '' }}</small></summary>
      <section class="card">
        <h2>Ambito</h2>
        <label>Portale di provenienza
          <select v-model="q.portale"><option value="">tutti</option>
            <option v-for="p in options?.portali ?? []" :key="p.nome" :value="p.nome">{{ p.nome }} ({{ p.edizioni.length }})</option></select>
        </label>
        <label>Tipo di fonte
          <select v-model="q.tipo_fonte"><option value="">tutti</option>
            <option v-for="t in options?.tipi_fonte ?? []" :key="t.valore" :value="t.valore">{{ t.nome }} ({{ t.edizioni }})</option></select>
        </label>
        <label v-if="options?.raccolte.length">Raccolta
          <select v-model="q.raccolta"><option value="">tutte</option>
            <option v-for="r in options.raccolte" :key="r.slug" :value="r.slug">{{ r.nome }} ({{ r.edizioni }})</option></select>
        </label>
        <fieldset>
          <legend>Edizioni <span class="muted">(nessuna scelta: tutte quelle sopra)</span></legend>
          <label v-for="e in editions" :key="e.id" class="check">
            <input v-model="q.fonti" type="checkbox" :value="e.id" />
            <span>{{ e.titolo }} <small class="muted">· {{ kindName(e.tipo).toLowerCase() }} · {{ e.portale }}</small></span>
          </label>
          <p v-if="!editions.length" class="muted">Nessuna edizione con questi criteri.</p>
        </fieldset>
      </section>

      <section class="card">
        <h2>Rete</h2>
        <label>Legame: co-presenza nella stessa unità
          <select v-model="q.unita"><option value="sentence">frase</option><option value="paragraph">paragrafo</option><option value="document">documento (atto, lettera)</option></select>
        </label>
        <fieldset>
          <legend>Nodi</legend>
          <label v-for="k in ['person', 'place', 'group']" :key="k" class="check">
            <input v-model="q.tipi" type="checkbox" :value="k" :disabled="q.tipi.length === 1 && q.tipi[0] === k" />
            <span>{{ KIND_LABEL[k] }} <small v-if="avail?.tipi[k]" class="muted">({{ avail.tipi[k] }} menzioni)</small></span>
          </label>
        </fieldset>
        <label class="check"><input :checked="q.inferenze" type="checkbox" @change="scegliInferenze(($event.target as HTMLInputElement).checked)" />
          <span>includere le menzioni inferite</span></label>
        <label v-if="!STATIC && sessione.autenticato && (mieDecisioni || q.personale)" class="check">
          <input v-model="q.personale" type="checkbox" />
          <span>con le mie decisioni sulle schede <small class="muted">({{ mieDecisioni }})</small></span></label>
        <p v-if="q.personale && result?.vista?.tipo === 'comune'" class="avviso small">
          Non ci sono decisioni personali da applicare: la rete è quella della base comune.</p>
        <p v-if="avail && avail.menzioni.inferite && !q.inferenze" :class="inferredShare === 1 ? 'avviso forte' : 'avviso'">
          {{ avail.menzioni.inferite }} delle {{ avail.menzioni.totali }} menzioni nell'ambito sono inferenze
          (dichiarate dalla fonte o ricavate dal portale) e sono escluse.<template v-if="inferredShare === 1"> Senza di esse la rete è vuota.</template>
          <a href="#" @click.prevent="scegliInferenze(true)">Includile</a>.
        </p>
        <p v-if="inferenzeAutomatiche && q.inferenze" class="avviso automatico">
          Qui {{ pct(inferredShare) }} delle menzioni sono inferenze dichiarate dalla fonte (nei registri, le identificazioni
          delle persone fatte dalla conversione in TEI): senza di esse la rete delle persone sarebbe vuota, perciò sono incluse.
          <a href="#" @click.prevent="scegliInferenze(false)">Escludile</a>.
        </p>
      </section>

      <section class="card">
        <h2>Periodo</h2>
        <template v-if="avail?.anni">
          <div class="row">
            <label>dal<input :value="q.dal ?? ''" type="number" :min="avail.anni.min" :max="avail.anni.max" :placeholder="String(avail.anni.min)"
                   @change="q.dal = ($event.target as HTMLInputElement).value === '' ? null : Number(($event.target as HTMLInputElement).value)" /></label>
            <label>al<input :value="q.al ?? ''" type="number" :min="avail.anni.min" :max="avail.anni.max" :placeholder="String(avail.anni.max)"
                   @change="q.al = ($event.target as HTMLInputElement).value === '' ? null : Number(($event.target as HTMLInputElement).value)" /></label>
            <button v-if="q.dal !== null || q.al !== null" class="secondary" @click="setPeriod(null, null)">tutto</button>
          </div>
          <p class="muted small">{{ avail.documenti.datati }} documenti datati tra {{ avail.anni.min }} e {{ avail.anni.max }};
            {{ avail.documenti.non_datati }} senza data<template v-if="q.dal !== null || q.al !== null">, esclusi dal periodo</template>.</p>
        </template>
        <p v-else-if="avail" class="muted small">Nessun documento datato nell'ambito: il periodo non si può applicare.
          Le cronache di Textor non hanno date per capitolo.</p>
      </section>

      <section class="card">
        <h2>Persone</h2>
        <template v-if="avail">
          <ul v-if="q.persone.length" class="scelte" aria-label="Persone nella rete ego">
            <li v-for="id in q.persone" :key="id">
              <span>{{ nomeDi(id) }}</span>
              <button type="button" class="togli" :aria-label="`Togli ${nomeDi(id)}`" :title="`Togli ${nomeDi(id)}`" @click="togliPersona(id)">×</button>
            </li>
          </ul>
          <input v-model="personFilter" type="search" :placeholder="q.persone.length ? 'aggiungi un\'altra persona' : 'cerca una persona per nome'"
                 aria-label="Cerca una persona" autocomplete="off" @keydown.enter.prevent="primaTrovata" />
          <ul v-if="trovate.length" class="trovate" aria-label="Persone trovate">
            <li v-for="p in trovate" :key="p.id"><button type="button" class="link" @click="aggiungiPersona(p)">{{ p.label }} <small class="muted">({{ p.menzioni }})</small></button></li>
          </ul>
          <p v-else-if="personFilter.trim().length >= 2" class="muted small">Nessuna persona con questo nome nell'ambito{{ STATIC ? ' (la versione dimostrativa cerca tra le più citate)' : '' }}.</p>
          <p v-else-if="!q.persone.length" class="muted small">Scegliendo una persona la rete si riduce alla sua rete ego; aggiungendone altre, all'unione delle loro reti ego.
            Le persone nell'ambito sono {{ num(avail.persone_totali) }}.</p>
          <label v-if="q.persone.length">Rete ego: legami fino a
            <select v-model.number="q.raggio"><option :value="1">1 passo (vicini e legami tra loro)</option><option :value="2">2 passi</option></select>
          </label>
        </template>
      </section>

      <section class="card">
        <h2>Reti salvate</h2>
        <select v-model="runNumber" aria-label="Rete salvata">
          <option value="">— nessuna: esplorazione libera —</option>
          <option v-for="r in runs" :key="r.id" :value="r.id">{{ r.spec_name }} ({{ r.stats.nodi }} nodi)</option>
        </select>
        <template v-if="!saved">
          <label>Nome<input v-model="saveName" placeholder="es. Manfredi 1258-1266" /></label>
          <button :disabled="STATIC || !saveName.trim() || !result?.nodes.length" @click="save">Salva questa combinazione</button>
          <p class="muted small">{{ STATIC ? 'Disattivato nella versione dimostrativa.' : 'Per salvare serve l\'accesso come studioso: si registrano ambito, filtri, versioni delle fonti e impronta.' }}</p>
          <p v-if="saveStatus" class="small">{{ saveStatus }}</p>
        </template>
      </section>
      </details>
    </aside>

    <section class="vista" :aria-busy="loading">
      <p v-if="error" class="error">{{ error }}</p>
      <div v-if="missing" class="card avviso">
        <p><strong>Combinazione non precalcolata nella versione dimostrativa.</strong>
          La versione dimostrativa non ha il server che calcola al volo: contiene una selezione di combinazioni.
          Per quest'ambito sono disponibili:</p>
        <p class="chips"><button v-for="a in demoAlternatives" :key="a.k" class="secondary" @click="openDemo(a.k)">{{ a.l }}</button></p>
        <p v-if="!demoAlternatives.length" class="muted">nessuna per quest'ambito.</p>
      </div>

      <template v-if="graph">
        <div class="sintesi">
          <p><strong>{{ scopeLabel }}</strong> · co-presenza {{ UNIT_LABEL[q.unita] }} ·
            {{ q.tipi.map(t => KIND_LABEL[t]).join(' e ') }}{{ q.inferenze ? ' · con menzioni inferite' : '' }}
            <template v-if="result?.vista?.tipo === 'personale'"> · <span class="tag personale" title="Le tue decisioni sulle schede, sopra la base comune">con le mie {{ result.vista.decisioni }} decisioni</span></template>
            <template v-if="q.dal !== null || q.al !== null"> · {{ q.dal ?? '…' }}–{{ q.al ?? '…' }}</template>
            <template v-if="q.persone.length"> · rete ego di {{ q.persone.map(nomeDi).join(', ') }} ({{ q.raggio }} {{ q.raggio === 1 ? 'passo' : 'passi' }})</template>
            <span v-if="loading" class="muted"> · aggiornamento…</span>
          </p>
          <p class="muted small">
            {{ stats.nodi ?? 0 }} nodi, {{ stats.archi ?? 0 }} archi
            <template v-if="result?.esclusi.periodo"> · esclusi {{ result.esclusi.documenti_non_datati }} documenti senza data e
              {{ result.esclusi.documenti_fuori_periodo }} fuori periodo; gli atti datati a un intervallo pesano per la parte che cade nel periodo</template>
          </p>
          <p v-for="p in (result?.persone ?? []).filter(x => !x.nella_rete)" :key="p.id" class="avviso">{{ p.label }} non ha legami con questi filtri.</p>
          <p v-if="saved" class="small">
            Rete salvata «{{ saved.spec_name }}», calcolata il {{ new Date(saved.created_at).toLocaleString('it-IT') }} · impronta <code>{{ saved.sha256.slice(0, 16) }}…</code>
            <span v-if="!sameAsSaved" class="avviso"> · Con i dati attuali la stessa combinazione dà un risultato diverso (fonti aggiornate o revisioni intervenute): si mostra la rete salvata.</span>
            <template v-if="!STATIC"> · Esporta:
              <a v-for="f in EXPORTS" :key="f.code" :href="`/api/reti/${saved.id}/esporta/?formato=${f.code}`" class="export">{{ f.label }}</a></template>
          </p>
        </div>

        <div class="row">
          <label>Dimensione dei nodi<select v-model="sizeBy"><option v-for="m in MEASURES" :key="m">{{ m }}</option></select></label>
          <label>Colore dei nodi<select v-model="colorBy"><option value="comunita">comunità</option><option value="tipo">tipo</option><option value="inferenze">con menzioni inferite</option></select></label>
          <label>Legami con peso almeno<input v-model.number="vista.pesoMinimo" type="number" min="0" :max="pesoMassimo" step="1" aria-label="Peso minimo dei legami disegnati" /></label>
          <label>Nodi disegnati<select :value="massimoNodi" aria-label="Nodi disegnati" @change="massimoScelto = Number(($event.target as HTMLSelectElement).value)">
            <option :value="0">tutti</option><option v-for="n in [100, 250, 500, 1000, 2000]" :key="n" :value="n">i {{ n }} più forti</option></select></label>
          <label class="check vista-check"><input v-model="vista.soloComponentePrincipale" type="checkbox" /> <span>solo la componente principale</span></label>
        </div>
        <p v-if="visibile && visibile.nascosti" class="avviso small">
          Si disegnano {{ num(visibile.nodes.length) }} nodi su {{ num(graph.nodes.length) }}<template v-if="massimoScelto === null"> (la rete è grande:
          si parte dai più forti, per forza)</template>. Statistiche e misure restano quelle della rete intera.
          <a href="#" @click.prevent="mostraTutto">Disegna tutto</a>.
        </p>
        <div class="grafo">
          <GraphCanvas v-if="visibile?.nodes.length" :run="visibile" :size-by="sizeBy" :color-by="colorBy" :focus="q.persone" :selected="selected" @select="selected = $event" />
          <p v-else-if="graph.nodes.length" class="card muted">Nessun legame con il peso minimo scelto. <a href="#" @click.prevent="mostraTutto">Disegna tutto</a>.</p>
          <p v-else class="card muted">Nessun legame con questi filtri.</p>
          <aside class="card">
            <h2>Statistiche</h2>
            <table><tbody><tr v-for="(v, k) in stats" :key="k"><td>{{ String(k).replace(/_/g, ' ') }}</td><td class="num">{{ fmt(v) }}</td></tr></tbody></table>
            <template v-if="selectedRow">
              <h2>{{ selectedRow.label }}</h2>
              <table><tbody>
                <tr><td>tipo</td><td class="num">{{ KIND_ONE[selectedRow.tipo] ?? selectedRow.tipo }}</td></tr>
                <tr v-for="k in ['menzioni', 'inferite', ...MEASURES, 'comunita']" :key="k"><td>{{ k }}</td><td class="num">{{ fmt((selectedRow as Record<string, unknown>)[k]) }}</td></tr>
              </tbody></table>
              <p class="row">
                <button v-if="selectedRow.tipo === 'person' && !q.persone.includes(selectedRow.id)" class="secondary" @click="focusPerson(selectedRow.id, selectedRow.label)">{{ q.persone.length ? 'Aggiungi alla rete ego' : 'Rete ego' }}</button>
                <RouterLink :to="{ name: 'scheda', params: { id: selectedRow.id } }">Apri la scheda</RouterLink>
              </p>
            </template>
          </aside>
        </div>
      </template>

      <section v-if="ev" class="evidenza" aria-labelledby="evidenza-titolo">
        <h2 id="evidenza-titolo">In evidenza</h2>
        <p class="muted small">Calcolato nel tuo browser sulla rete disegnata, a ogni cambio di filtro; un clic su un nome lo porta al centro del grafo.
          <template v-if="visibile?.nascosti"> Le misure per nodo sono quelle della rete intera.</template></p>
        <div class="spiegazioni">
          <div v-for="sp in letture" :key="sp.tema" class="spiegazione">
            <h3>{{ sp.tema }}</h3>
            <p><template v-for="(pz, i) in sp.pezzi" :key="i"><template v-if="typeof pz === 'string'">{{ pz }}</template><TermineSpiegato v-else v-bind="pz" /></template></p>
          </div>
        </div>
        <p class="muted small">Frasi fisse con i valori di questa rete; le soglie sono indicative. Passa sopra le parole sottolineate,
          o toccale, per vedere il valore e che cosa misura.</p>
        <div class="evidenza-griglia">
          <div class="card">
            <h3>La rete</h3>
            <table><tbody>
              <tr><td>nodi · legami</td><td class="num">{{ num(ev.nodi) }} · {{ num(ev.archi) }}</td></tr>
              <tr><td><TermineSpiegato t="densità" :valore="fmt(ev.densita)" :spiega="DEFINIZIONI.densita" /></td><td class="num">{{ fmt(ev.densita) }}</td></tr>
              <tr><td><TermineSpiegato t="grado medio" :valore="num(ev.gradoMedio)" :spiega="DEFINIZIONI.gradoMedio" /></td><td class="num">{{ num(ev.gradoMedio) }}</td></tr>
              <tr><td><TermineSpiegato t="centralizzazione del grado" :valore="fmt(ev.centralizzazione)" :spiega="DEFINIZIONI.centralizzazione" /></td><td class="num">{{ fmt(ev.centralizzazione) }}</td></tr>
              <tr v-if="ev.transitivita !== null"><td><TermineSpiegato t="transitività" :valore="fmt(ev.transitivita)" :spiega="DEFINIZIONI.transitivita" /></td><td class="num">{{ fmt(ev.transitivita) }}</td></tr>
              <tr><td><TermineSpiegato t="componenti" :valore="String(ev.componenti)" :spiega="DEFINIZIONI.componenti" /></td><td class="num">{{ ev.componenti }}<template v-if="ev.componenti > 1"> · la maggiore ha il {{ pct(ev.quotaPrincipale) }}</template></td></tr>
              <tr v-if="ev.conInferenze"><td><TermineSpiegato t="nodi con menzioni inferite" :valore="num(ev.conInferenze)" :spiega="DEFINIZIONI.inferite" /></td><td class="num">{{ pct(ev.conInferenze / ev.nodi) }}</td></tr>
            </tbody></table>
          </div>
          <div v-for="m in MISURE_EVIDENZA" :key="m" class="card">
            <h3>Primi per <TermineSpiegato :t="m" :valore="m" :spiega="DEFINIZIONI[m]" /></h3>
            <ol v-if="ev.primi[m].length"><li v-for="v in ev.primi[m]" :key="v.id"><a href="#" @click.prevent="selected = String(v.id)">{{ v.label }}</a> <span class="muted">{{ fmt(v.valore) }}</span></li></ol>
            <p v-else class="muted small">tutti a zero</p>
          </div>
          <div v-if="ev.ponti.length" class="card">
            <h3>Ponti</h3>
            <p class="muted small">Molta intermediazione per pochi legami: collegano parti che altrimenti resterebbero lontane (Burt 1992).</p>
            <ol><li v-for="v in ev.ponti" :key="v.id"><a href="#" @click.prevent="selected = String(v.id)">{{ v.label }}</a></li></ol>
          </div>
          <div v-if="ev.legami.length" class="card">
            <h3>Legami più forti</h3>
            <ol><li v-for="l in ev.legami" :key="`${l.a.id}-${l.b.id}`">
              <a href="#" @click.prevent="selected = String(l.a.id)">{{ l.a.label }}</a> – <a href="#" @click.prevent="selected = String(l.b.id)">{{ l.b.label }}</a>
              <span class="muted">{{ num(l.peso) }}</span></li></ol>
          </div>
          <div class="card">
            <h3>Comunità</h3>
            <p class="small">{{ ev.comunita.numero }} comunità<template v-if="stats.modularita !== undefined">, modularità {{ fmt(stats.modularita) }}</template>.</p>
            <ol><li v-for="cm in ev.comunita.grandi" :key="cm.comunita">{{ cm.nodi }} nodi, attorno a
              <a href="#" @click.prevent="selected = String(cm.guida.id)">{{ cm.guida.label }}</a></li></ol>
          </div>
        </div>
      </section>

      <h2>Linea del tempo</h2>
      <TimeLine v-if="avail" :series="avail.linea_del_tempo" :persona="result?.persona_nel_tempo" :quante="q.persone.length" :dal="q.dal" :al="q.al" @period="setPeriod" />

      <details v-if="graph" class="misure" :open="misureAperte" @toggle="misureAperte = ($event.target as HTMLDetailsElement).open">
        <summary><h2>Misure per nodo</h2> <span class="muted small">{{ num(graph.nodes.length) }} nodi · {{ misureAperte ? 'chiudi' : 'apri la tabella' }}</span></summary>
        <template v-if="misureAperte">
        <p class="muted small">Betweenness e closeness sulla distanza 1/peso (Newman 2001; Opsahl et al. 2010); comunità con Louvain (Blondel et al. 2008).
          Nella rete ego le misure sono calcolate sulla sola rete ego (Crossley et al. 2015). Si mostrano i primi 100 per la misura scelta.</p>
        <div class="scorri"><table>
          <thead><tr><th>Nome</th><th>Tipo</th><th class="num">Menzioni</th><th class="num">di cui inferite</th>
            <th v-for="m in MEASURES" :key="m" class="num sortable" @click="sortBy = m">{{ m }}{{ sortBy === m ? ' ▾' : '' }}</th><th class="num">Comunità</th></tr></thead>
          <tbody>
            <tr v-for="r in rows.slice(0, 100)" :key="r.id" :class="{ scelta: String(r.id) === selected }" @click="selected = String(r.id)">
              <td>{{ r.label }}</td><td>{{ KIND_ONE[r.tipo] ?? r.tipo }}</td><td class="num">{{ r.menzioni }}</td><td class="num">{{ r.inferite || '' }}</td>
              <td v-for="m in MEASURES" :key="m" class="num">{{ fmt((r as Record<string, unknown>)[m]) }}</td>
              <td class="num">{{ (r as Record<string, unknown>).comunita }}</td>
            </tr>
          </tbody>
        </table></div>
        </template>
      </details>

      <NetworkChecks v-if="saved" :run="saved" @updated="loadSaved(saved.id)" />
      <p v-else-if="graph" class="muted small">Robustezza e modello nullo si calcolano sulle reti salvate.</p>

      <h2>Luoghi</h2>
      <PlacesMap v-if="result?.luoghi.length" :places="result.luoghi" />
      <p v-else class="muted small">
        Nessun luogo con coordinate nell'ambito{{ q.persone.length ? ` citato insieme ${q.persone.length === 1 ? 'alla persona' : 'alle persone scelte'}` : '' }}{{ q.dal !== null || q.al !== null ? ' nel periodo' : '' }}.
        <template v-if="avail?.tipi.place"> Le fonti dell'ambito hanno {{ num(avail.tipi.place) }} menzioni di luoghi, ma i luoghi non hanno ancora coordinate:
          arrivano dal repertorio dei luoghi dell'edizione (come <code>luoghi.xml</code> di Mezzogiorno medievale) o dall'arricchimento da Wikidata e GeoNames.</template>
      </p>
    </section>
  </div>
</template>

<style scoped>
.lead { margin-top: -.5rem; }
.esplora { display: grid; grid-template-columns: 290px minmax(0, 1fr); gap: 1.2rem; align-items: start; }
@media (max-width: 900px) { .esplora { grid-template-columns: minmax(0, 1fr); } }
.pannello { position: sticky; top: .5rem; max-height: calc(100vh - 1rem); overflow-y: auto; }
@media (max-width: 900px) { .pannello { position: static; max-height: none; overflow: visible; } }
.filtri > summary { cursor: pointer; padding: .5rem .2rem .7rem; font-family: var(--font-display); font-weight: var(--display-weight);
  letter-spacing: var(--display-spacing); list-style-position: inside; }
.filtri > summary small { display: block; font-family: var(--font-body); font-weight: 400; letter-spacing: 0; }
.pannello .card { padding: .8rem; margin-bottom: .7rem; }
.pannello h2 { margin: 0 0 .5rem; font-size: 1.05rem; }
.pannello label { margin-bottom: .5rem; }
.pannello select, .pannello input[type=search], .pannello input[type=number] { width: 100%; }
.pannello .row input[type=number] { width: 6rem; }
fieldset { border: 0; padding: 0; margin: .3rem 0 .5rem; }
legend { font-size: .85rem; color: var(--muted); margin-bottom: .2rem; padding: 0; }
.check { flex-direction: row; align-items: flex-start; gap: .45rem; color: var(--ink); font-size: .88rem; margin-bottom: .25rem; }
.check input { margin-top: .25rem; }
.small { font-size: .8rem; }
.avviso { background: var(--warn-bg); color: var(--warn); border-radius: 4px; padding: .4rem .6rem; font-size: .85rem; }
.avviso.forte { background: var(--crit-bg); color: var(--crit); }
.sintesi p { margin: .2rem 0; }
.grafo { display: grid; grid-template-columns: minmax(0, 3fr) minmax(0, 1fr); gap: 1rem; margin-top: .6rem; }
@media (max-width: 1100px) { .grafo { grid-template-columns: minmax(0, 1fr); } }
.chips { display: flex; flex-wrap: wrap; gap: .4rem; }
.chips button { font-size: .8rem; padding: .2rem .5rem; }
.sortable { cursor: pointer; }
tr.scelta { background: var(--highlight); }
tbody tr { cursor: pointer; }
.export { margin-left: .5rem; }
.scorri { overflow-x: auto; }
.scorri table { min-width: 640px; }
.grafo aside td:first-child { overflow-wrap: anywhere; }
.grafo aside td.num { white-space: nowrap; }
.tag.personale { background: var(--highlight); color: var(--ink); }
.scelte, .trovate { list-style: none; margin: 0 0 .45rem; padding: 0; display: flex; flex-wrap: wrap; gap: .3rem; }
.scelte li { display: inline-flex; align-items: center; gap: .15rem; background: var(--highlight); border: 1px solid var(--line);
  border-radius: 999px; padding: .1rem .2rem .1rem .6rem; font-size: .85rem; }
.togli { border: 0; background: transparent; color: var(--ink); font-size: 1rem; line-height: 1; padding: .1rem .35rem; min-width: 0; cursor: pointer; }
.togli:hover, .togli:focus-visible { color: var(--crit); }
.trovate { flex-direction: column; gap: 0; margin-top: .3rem; border: 1px solid var(--line); border-radius: 4px; max-height: 14rem; overflow-y: auto; }
.trovate li + li { border-top: 1px solid var(--line); }
.trovate .link { display: block; width: 100%; text-align: left; background: transparent; border: 0; color: var(--ink); padding: .3rem .5rem; font-size: .88rem; cursor: pointer; }
.trovate .link:hover, .trovate .link:focus-visible { background: var(--highlight); }
.row .vista-check { align-self: flex-end; margin-bottom: .45rem; }
.row input[type=number] { width: 6rem; }
.avviso.automatico { background: var(--highlight); color: var(--ink); }
.evidenza { margin-top: 1rem; }
.spiegazioni { display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: .4rem 1.4rem; margin-bottom: .3rem; }
.spiegazione h3 { margin: 0 0 .2rem; font-size: .95rem; }
.spiegazione p { margin: 0 0 .5rem; line-height: 1.5; }
.evidenza-griglia { display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: .7rem; }
.evidenza .card { padding: .7rem .8rem; margin: 0; }
.evidenza h3 { margin: 0 0 .4rem; font-size: .95rem; }
.evidenza ol { margin: 0; padding-left: 1.2rem; font-size: .88rem; }
.evidenza li { margin-bottom: .15rem; overflow-wrap: anywhere; }
.evidenza td:first-child { font-size: .85rem; }
details.misure { margin: 1.2rem 0 .6rem; }
details.misure > summary { cursor: pointer; display: flex; align-items: baseline; gap: .6rem; flex-wrap: wrap; list-style: none; }
details.misure > summary::-webkit-details-marker { display: none; }
details.misure > summary::before { content: '▸'; color: var(--muted); }
details.misure[open] > summary::before { content: '▾'; }
details.misure > summary h2 { display: inline; margin: 0; }
</style>
