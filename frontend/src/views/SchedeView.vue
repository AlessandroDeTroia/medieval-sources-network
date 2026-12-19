<!-- Schede di persone, luoghi e gruppi (REQ-UI-03, REQ-UI-24). Ogni scheda è una carta compatta che dice abbastanza
     per decidere se aprirla: iniziale e tipo, menzioni, fonti, anni, segni di identificazione e revisione
     (Pirolli e Card 1999, doi:10.1037/0033-295X.106.4.643). Sopra, ricerca anche nelle forme lette nelle fonti e
     filtri a faccette con i conteggi (Yee et al. 2003, doi:10.1145/642611.642681); le scelte stanno nell'indirizzo.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later -->
<script setup lang="ts">
import {
  ArrowDownAZ, ArrowDownWideNarrow, BadgeCheck, BookOpen, CircleDashed, EyeOff, GitMerge, Link2, MapPin, Network,
  Search, User, Users, X,
} from 'lucide-vue-next'
import { computed, onMounted, ref, watch, type Component } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { get, type Entity, type Page } from '../api'
import IconaAzione from '../components/IconaAzione.vue'
import { anniDi, identificata, iniziale, type FaccetteSchede, type FiltriSchede, type StatoScheda } from '../schede'

const route = useRoute()
const router = useRouter()
const s = (k: string) => (typeof route.query[k] === 'string' ? route.query[k] as string : '')
const f = ref<Required<FiltriSchede>>({
  q: s('q'), kind: s('tipo'), stato: s('stato') as StatoScheda, identificata: s('identificata') as '' | 'si' | 'no',
  fonte: s('fonte'), ordine: s('ordine') as '' | 'nome',
})
const testo = ref(f.value.q)
const schede = ref<Entity[]>([])
const totale = ref(0)
/** il totale dell'elenco di questa ricerca è arrivato */
const totaleNoto = ref(false)
const pagina = ref(1)
const altre = ref(false)
const faccette = ref<FaccetteSchede | null>(null)
const error = ref('')
const carico = ref(false)
/** i conteggi delle faccette di questa ricerca non sono ancora arrivati: si mostrano attenuati quelli di prima */
const contiInArrivo = ref(false)

type TipoVoce = { id: string; nome: string; icona: Component }
const TIPI: TipoVoce[] = [
  { id: '', nome: 'Tutte', icona: Users }, { id: 'person', nome: 'Persone', icona: User },
  { id: 'place', nome: 'Luoghi', icona: MapPin }, { id: 'group', nome: 'Gruppi', icona: Users },
]
const ICONA_TIPO: Record<string, Component> = { person: User, place: MapPin, group: Users }
const NOME_TIPO: Record<string, string> = { person: 'persona', place: 'luogo', group: 'gruppo' }
const STATI: { id: Exclude<StatoScheda, '' | 'tutte'>; nome: string; icona: Component; spiega: string }[] = [
  { id: 'rivista', nome: 'riviste', icona: BadgeCheck, spiega: 'Schede riviste da uno studioso' },
  { id: 'non-rivista', nome: 'da rivedere', icona: CircleDashed, spiega: 'Create da un\'importazione e non ancora riviste' },
  { id: 'esclusa', nome: 'escluse dalle reti', icona: EyeOff, spiega: 'Non entrano nelle reti di Esplora' },
  { id: 'ricondotta', nome: 'varianti ricondotte', icona: GitMerge, spiega: 'Varianti ricondotte a un\'altra scheda: le loro menzioni contano là' },
]

const parametri = computed(() => Object.fromEntries(Object.entries(f.value).filter(([, v]) => v !== '' && v !== undefined)))
const filtriAttivi = computed(() => !!(f.value.q || f.value.stato || f.value.identificata || f.value.fonte))
const n = (x: number) => x.toLocaleString('it-IT')

// ogni caricamento ha un numero: la risposta di una ricerca superata da un'altra non sovrascrive quella nuova
let ultima = 0

async function carica(aggiungi = false) {
  const mia = ++ultima
  carico.value = true; error.value = ''
  const p = aggiungi ? pagina.value + 1 : 1
  // elenco e faccette insieme, e ciascuno si mostra appena arriva: i conteggi non aspettano l'elenco né l'elenco
  // i conteggi. Scorrendo le pagine le faccette non cambiano
  if (!aggiungi) {
    totaleNoto.value = false
    contiInArrivo.value = true
    void get<FaccetteSchede>('entita/faccette/', parametri.value).catch(() => null).then(c => {
      if (mia !== ultima) return
      faccette.value = c; contiInArrivo.value = false
    })
  }
  try {
    const r = await get<Page<Entity>>('entita/', { ...parametri.value, page: p > 1 ? p : undefined })
    if (mia !== ultima) return
    schede.value = aggiungi ? [...schede.value, ...r.results] : r.results
    totale.value = r.count; totaleNoto.value = true; pagina.value = p; altre.value = !!r.next
  } catch (e) { if (mia === ultima) error.value = (e as Error).message }
  finally { if (mia === ultima) carico.value = false }
}

let attesa: ReturnType<typeof setTimeout> | undefined
watch(testo, t => { clearTimeout(attesa); attesa = setTimeout(() => { f.value.q = t.trim() }, 250) })
watch(f, () => {
  const query: Record<string, string> = {}
  for (const [k, v] of Object.entries(f.value)) if (v) query[k === 'kind' ? 'tipo' : k] = String(v)
  void router.replace({ query })
  void carica()
}, { deep: true })
onMounted(() => carica())

function alterna<K extends keyof FiltriSchede>(k: K, v: Required<FiltriSchede>[K]) {
  f.value[k] = (f.value[k] === v ? '' : v) as Required<FiltriSchede>[K]
}
function togliFiltri() { testo.value = ''; Object.assign(f.value, { q: '', stato: '', identificata: '', fonte: '' }) }
/** Il numero delle schede da chi arriva prima: l'elenco, o le faccette per tipo (calcolate con gli stessi filtri). */
const quante = computed<number | null>(() => totaleNoto.value ? totale.value
  : faccette.value && !contiInArrivo.value ? contaTipo(f.value.kind ?? '') : null)
const contaTipo = (id: string) => id ? faccette.value?.tipi[id] ?? 0 : Object.values(faccette.value?.tipi ?? {}).reduce((a, b) => a + b, 0)
const fonteScelta = computed(() => faccette.value?.fonti.find(x => String(x.id) === String(f.value.fonte)))
const wikidata = (e: Entity) => e.external_ids.find(x => x.scheme === 'wikidata' && !x.ignored)
const archivi = (e: Entity) => e.external_ids.filter(x => !x.ignored && x.scheme !== 'source').map(x => x.scheme).join(', ')
</script>

<template>
  <div class="testa">
    <h1>Schede</h1>
    <p class="muted conto" role="status"><template v-if="quante === null">Conto le schede…</template><template v-else>{{ n(quante) }}
      {{ quante === 1 ? 'scheda' : 'schede' }}<template v-if="filtriAttivi || f.kind"> con queste scelte</template></template></p>
  </div>

  <div class="cerca">
    <Search :size="20" aria-hidden="true" />
    <input v-model="testo" type="search" aria-label="Cerca un nome o una forma" placeholder="Cerca un nome o una forma letta nelle fonti (es. Manfredus)" />
    <IconaAzione v-if="testo" :icona="X" etichetta="Svuota la ricerca" variante="tenue" lato="destra" @click="testo = ''" />
  </div>

  <div class="barra" :class="{ 'in-arrivo': contiInArrivo }">
    <div class="tipi" role="group" aria-label="Tipo di scheda">
      <button v-for="t in TIPI" :key="t.id" type="button" :aria-pressed="f.kind === t.id" @click="f.kind = t.id">
        <component :is="t.icona" :size="16" aria-hidden="true" />{{ t.nome }} <span class="n">{{ n(contaTipo(t.id)) }}</span></button>
    </div>
    <div class="ordine" role="group" aria-label="Ordine">
      <IconaAzione :icona="ArrowDownWideNarrow" etichetta="Le più citate prima" :premuto="f.ordine !== 'nome'" lato="destra" @click="f.ordine = ''" />
      <IconaAzione :icona="ArrowDownAZ" etichetta="In ordine alfabetico" :premuto="f.ordine === 'nome'" lato="destra" @click="f.ordine = 'nome'" />
    </div>
  </div>

  <div class="filtri" :class="{ 'in-arrivo': contiInArrivo }" role="group" aria-label="Filtri" :aria-busy="contiInArrivo">
    <button v-for="st in STATI" :key="st.id" type="button" class="chip" :aria-pressed="f.stato === st.id" :title="st.spiega"
            :disabled="!faccette?.stati[st.id] && f.stato !== st.id" @click="alterna('stato', st.id)">
      <component :is="st.icona" :size="15" aria-hidden="true" />{{ st.nome }} <span class="n">{{ n(faccette?.stati[st.id] ?? 0) }}</span></button>
    <button type="button" class="chip" :aria-pressed="f.identificata === 'si'" title="Collegate ad almeno un archivio di autorità (Wikidata, VIAF, GeoNames, Pleiades, GND)"
            @click="alterna('identificata', 'si')"><Link2 :size="15" aria-hidden="true" />identificate <span class="n">{{ n(faccette?.identificata.si ?? 0) }}</span></button>
    <button type="button" class="chip" :aria-pressed="f.identificata === 'no'" title="Senza archivio di autorità: gli omonimi vanno distinti a mano"
            @click="alterna('identificata', 'no')">non identificate <span class="n">{{ n(faccette?.identificata.no ?? 0) }}</span></button>
    <label class="chip fonte" :class="{ scelta: !!f.fonte }">
      <BookOpen :size="15" aria-hidden="true" /><span class="sr-only">Fonte</span>
      <select v-model="f.fonte" aria-label="Fonte">
        <option value="">tutte le fonti</option>
        <option v-for="x in faccette?.fonti ?? []" :key="x.id" :value="String(x.id)">{{ x.titolo }} ({{ n(x.n) }})</option>
        <option v-if="f.fonte && !fonteScelta" :value="f.fonte">fonte {{ f.fonte }}</option>
      </select>
    </label>
    <button v-if="filtriAttivi" type="button" class="togli" @click="togliFiltri"><X :size="14" aria-hidden="true" /> Togli i filtri</button>
  </div>

  <p v-if="error" class="error" role="alert">{{ error }}</p>

  <ul class="carte" :aria-busy="carico">
    <li v-for="e in schede" :key="e.id" class="carta" :class="e.kind">
      <span class="avatar" aria-hidden="true">{{ iniziale(e.label) }}<component :is="ICONA_TIPO[e.kind] ?? User" class="tipo" :size="13" /></span>
      <div class="corpo">
        <h2><RouterLink :to="{ name: 'scheda', params: { id: e.id } }" class="nome">{{ e.label }}</RouterLink></h2>
        <p class="riga">
          <span class="sr-only">{{ NOME_TIPO[e.kind] ?? e.kind }} · </span>
          <strong>{{ n(e.mention_count ?? 0) }}</strong> {{ e.mention_count === 1 ? 'menzione' : 'menzioni' }}<template v-if="anniDi(e.anni)">{{ ` · ${anniDi(e.anni)}` }}</template>
        </p>
        <p v-if="e.fonti?.length" class="fonti">
          <span v-for="x in e.fonti.slice(0, 2)" :key="x.id" class="fonte-chip" :title="`${x.n} menzioni in ${x.titolo}`">{{ x.titolo }}</span>
          <span v-if="e.fonti.length > 2" class="muted">+{{ e.fonti.length - 2 }}</span>
        </p>
        <p class="segni">
          <span v-if="identificata(e)" class="segno ok" :title="`Identificata: ${archivi(e)}`"><BadgeCheck :size="15" aria-hidden="true" /><span class="sr-only">identificata ({{ archivi(e) }})</span><template v-if="wikidata(e)"> {{ wikidata(e)!.value.split('/').pop() }}</template></span>
          <span v-if="e.provisional && !e.merged_into" class="segno" title="Creata da un'importazione e non ancora rivista"><CircleDashed :size="15" aria-hidden="true" /><span class="sr-only">da rivedere</span></span>
          <span v-if="e.attrs?.escluso_dalle_reti" class="segno attenzione" title="Esclusa dalle reti"><EyeOff :size="15" aria-hidden="true" /><span class="sr-only">esclusa dalle reti</span></span>
          <RouterLink v-if="e.merged_into" class="segno" :to="{ name: 'scheda', params: { id: e.merged_into } }" title="Variante ricondotta a un'altra scheda">
            <GitMerge :size="15" aria-hidden="true" /> vai alla scheda principale</RouterLink>
        </p>
      </div>
      <div class="azioni">
        <IconaAzione v-if="e.kind === 'person' && !e.merged_into && !e.attrs?.escluso_dalle_reti" :icona="Network" variante="tenue" lato="destra"
                     :etichetta="`Rete intorno a ${e.label} in Esplora`" :to="{ name: 'esplora', query: { persona: String(e.id) } }" />
      </div>
    </li>
  </ul>
  <p v-if="!schede.length && !carico" class="vuoto">Nessuna scheda con queste scelte.
    <button v-if="filtriAttivi" type="button" class="link" @click="togliFiltri">Togli i filtri</button></p>
  <p v-if="altre" class="altre"><button type="button" class="secondary" :disabled="carico" @click="carica(true)">
    Mostra altre {{ n(Math.min(50, totale - schede.length)) }} <span class="muted">· ne restano {{ n(totale - schede.length) }}</span></button></p>
</template>

<style scoped>
.testa { display: flex; align-items: baseline; gap: .8rem; flex-wrap: wrap; }
.testa h1 { margin-bottom: .3rem; }
.conto { margin: 0; }
.cerca { display: flex; align-items: center; gap: .5rem; background: var(--surface); border: 1px solid var(--line); border-radius: 999px;
  padding: .2rem .4rem .2rem 1rem; margin: .4rem 0 .8rem; color: var(--muted); }
.cerca:focus-within { border-color: var(--accent); box-shadow: 0 0 0 2px color-mix(in srgb, var(--accent) 25%, transparent); }
.cerca input { flex: 1; border: 0; background: transparent; font-size: 1.05rem; padding: .45rem 0; min-width: 0; color: var(--ink); }
.cerca input:focus { outline: none; }
.barra { display: flex; flex-wrap: wrap; align-items: center; gap: .5rem; justify-content: space-between; }
.tipi { display: flex; flex-wrap: wrap; gap: .3rem; }
.tipi button, .chip { display: inline-flex; align-items: center; gap: .35rem; border: 1px solid var(--line); background: var(--surface);
  color: var(--ink); border-radius: 999px; padding: .3rem .75rem; font: inherit; font-size: .9rem; cursor: pointer; }
.tipi button[aria-pressed='true'], .chip[aria-pressed='true'], .chip.scelta { background: var(--accent); color: var(--accent-ink); border-color: var(--accent); }
.tipi button:hover, .chip:hover:not(:disabled) { border-color: var(--accent); }
.chip:disabled { opacity: .45; cursor: default; }
.n { font-family: var(--font-data); font-size: .78rem; opacity: .8; transition: opacity .15s; }
.in-arrivo .n { opacity: .35; }
.ordine { display: flex; gap: .25rem; }
.filtri { display: flex; flex-wrap: wrap; align-items: center; gap: .35rem; margin: .6rem 0 1rem; }
.chip { font-size: .82rem; padding: .2rem .6rem; }
.chip.fonte { padding-right: .2rem; flex-direction: row; margin: 0; }
.chip.fonte select { border: 0; background: transparent; color: inherit; font: inherit; max-width: 16rem; min-height: 0; padding: .1rem; }
.togli { display: inline-flex; align-items: center; gap: .2rem; border: 0; background: none; color: var(--link); cursor: pointer; font: inherit; font-size: .85rem; }
.carte { list-style: none; margin: 0; padding: 0; display: grid; grid-template-columns: repeat(auto-fill, minmax(270px, 1fr)); gap: .7rem; }
.carta { position: relative; display: flex; gap: .7rem; align-items: flex-start; background: var(--surface); border: 1px solid var(--line);
  border-radius: 10px; padding: .75rem .7rem .7rem .75rem; transition: border-color .15s, box-shadow .15s; }
.carta:hover, .carta:focus-within { border-color: var(--accent); box-shadow: 0 2px 10px rgb(0 0 0 / .07); }
.avatar { position: relative; flex: none; width: 2.8rem; height: 2.8rem; border-radius: 50%; display: grid; place-items: center;
  font-family: var(--font-display); font-weight: 700; font-size: 1.25rem; background: var(--pers-bg); color: var(--pers); }
.place .avatar { background: var(--place-bg); color: var(--place); }
.group .avatar { background: color-mix(in srgb, var(--group) 18%, var(--surface)); color: var(--group); }
.avatar .tipo { position: absolute; right: -3px; bottom: -3px; background: var(--surface); border-radius: 50%; padding: 2px; box-sizing: content-box; border: 1px solid var(--line); }
.corpo { flex: 1; min-width: 0; }
.corpo h2::before { content: none; }
.corpo h2 { margin: 0 0 .1rem; font-size: 1rem; line-height: 1.25; font-family: var(--font-body); font-weight: 700; }
/* tutta la carta apre la scheda; le azioni restano cliccabili sopra */
.nome { color: var(--ink); text-decoration: none; overflow-wrap: anywhere; }
.nome::after { content: ''; position: absolute; inset: 0; border-radius: 10px; }
.nome:focus-visible { outline: none; }
.carta:has(.nome:focus-visible) { outline: 3px solid var(--focus); outline-offset: 2px; }
.riga { margin: 0; font-size: .85rem; color: var(--muted); }
.riga strong { color: var(--ink); font-family: var(--font-data); }
.fonti { margin: .3rem 0 0; display: flex; flex-wrap: wrap; gap: .25rem; font-size: .75rem; align-items: center; }
.fonte-chip { background: var(--highlight); border-radius: 4px; padding: .05rem .4rem; max-width: 100%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.segni { margin: .35rem 0 0; display: flex; gap: .45rem; align-items: center; font-size: .78rem; color: var(--muted); position: relative; }
.segno { display: inline-flex; align-items: center; gap: .15rem; color: var(--muted); }
.segno.ok { color: var(--ok); }
.segno.attenzione { color: var(--warn); }
a.segno { position: relative; z-index: 1; color: var(--link); }
.azioni { position: relative; z-index: 1; }
.vuoto { color: var(--muted); }
.link { background: none; border: 0; color: var(--link); cursor: pointer; font: inherit; text-decoration: underline; }
.altre { text-align: center; margin: 1rem 0; }
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
@media (max-width: 640px) { .carte { grid-template-columns: minmax(0, 1fr); } .cerca input { font-size: 1rem; } }
</style>
