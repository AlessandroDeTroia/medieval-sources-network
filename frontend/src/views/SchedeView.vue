<!-- Schede di persone, luoghi e gruppi (REQ-UI-03, REQ-UI-24). Ogni scheda è una carta compatta che dice abbastanza
     per decidere se aprirla: iniziale e tipo, menzioni, fonti, anni, segni di identificazione e revisione
     (Pirolli e Card 1999, doi:10.1037/0033-295X.106.4.643). Sopra, ricerca anche nelle forme lette nelle fonti e
     filtri a faccette con i conteggi (Yee et al. 2003, doi:10.1145/642611.642681); le scelte stanno nell'indirizzo.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later -->
<script setup lang="ts">
import {
  ArrowDownAZ, ArrowDownWideNarrow, BadgeCheck, BookOpen, CircleDashed, EyeOff, GitMerge, Link2, MapPin, Network,
  Search, Unlink, User, Users, X,
} from 'lucide-vue-next'
import { computed, onBeforeUnmount, ref, watch, type Component } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { get, type Entity, type Page } from '../api'
import IconaAzione from '../components/IconaAzione.vue'
import Rotella from '../components/Rotella.vue'
import SigleArchivi from '../components/SigleArchivi.vue'
import { TIPO_ENTITA, identificativi } from '../etichette'
import { LOCALE, tr } from '../lingua'
import {
  PER_PAGINA, anniDi, elencoVisto, identificata, iniziale, ricordaElenco, ricordaIndirizzo, type FaccetteSchede, type FiltriSchede, type StatoScheda,
} from '../schede'
import { aperta, visitatore } from '../sessione'

const route = useRoute()
const router = useRouter()
const s = (k: string) => (typeof route.query[k] === 'string' ? route.query[k] as string : '')
const f = ref<Required<FiltriSchede>>({
  q: s('q'), kind: s('tipo'), stato: s('stato') as StatoScheda, identificata: s('identificata') as '' | 'si' | 'no',
  menzioni: s('menzioni') === 'senza' ? 'senza' : '', fonte: s('fonte'), ordine: s('ordine') as '' | 'nome',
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
/** si allunga l'elenco con altre schede: aspetta il pulsante, non l'elenco */
const allungo = ref(false)
/** l'elenco è quello già visto, e intanto lo si rilegge */
const rileggo = ref(false)

type TipoVoce = { id: string; nome: string; icona: Component }
const TIPI: TipoVoce[] = [
  { id: '', nome: tr('Tutte'), icona: Users }, { id: 'person', nome: tr('Persone'), icona: User },
  { id: 'place', nome: tr('Luoghi'), icona: MapPin }, { id: 'group', nome: tr('Gruppi'), icona: Users },
]
const ICONA_TIPO: Record<string, Component> = { person: User, place: MapPin, group: Users }
const STATI: { id: Exclude<StatoScheda, '' | 'tutte'>; nome: string; icona: Component; spiega: string }[] = [
  { id: 'rivista', nome: tr('riviste'), icona: BadgeCheck, spiega: tr('Schede riviste da uno studioso') },
  { id: 'non-rivista', nome: tr('da rivedere'), icona: CircleDashed, spiega: tr('Create da un\'importazione e non ancora riviste') },
  { id: 'esclusa', nome: tr('escluse dalle reti'), icona: EyeOff, spiega: tr('Non entrano nelle reti di Esplora') },
  { id: 'ricondotta', nome: tr('varianti ricondotte'), icona: GitMerge, spiega: tr('Varianti ricondotte a un\'altra scheda: le loro menzioni contano là') },
]

// si parte dalle schede con almeno una menzione nelle fonti in uso: le altre si chiedono (REQ-UI-38)
const parametri = computed(() => ({ ...Object.fromEntries(Object.entries(f.value).filter(([, v]) => v !== '' && v !== undefined)), menzioni: f.value.menzioni || 'con' }))
const chiave = computed(() => JSON.stringify(parametri.value))
const filtriAttivi = computed(() => !!(f.value.q || f.value.stato || f.value.identificata || f.value.menzioni || f.value.fonte))
const n = (x: number) => x.toLocaleString(LOCALE)
/** Il conteggio di una faccetta; finché non ne è arrivato nessuno non si scrive zero. */
const conto = (x: number | undefined) => (faccette.value ? n(x ?? 0) : contiInArrivo.value ? '…' : '')

// ogni caricamento ha un numero: la risposta di una ricerca superata da un'altra non sovrascrive quella nuova
let ultima = 0
let conti = 0                                              // le faccette a parte: «mostra altre» non le richiede

function ricorda(k: string) {
  if (k !== chiave.value || !totaleNoto.value) return
  ricordaElenco({ chiave: k, schede: schede.value, totale: totale.value, pagina: pagina.value, altre: altre.value, faccette: faccette.value })
}

async function carica(aggiungi = false) {
  const mia = ++ultima
  const questa = chiave.value
  carico.value = true; error.value = ''; allungo.value = aggiungi
  if (!aggiungi) {                                         // già visto: si mostra subito, e intanto si rilegge
    const v = elencoVisto(questa)
    rileggo.value = !!v
    if (v) { schede.value = v.schede; totale.value = v.totale; pagina.value = v.pagina; altre.value = v.altre; faccette.value = v.faccette }
  }
  const p = aggiungi ? pagina.value + 1 : 1
  // elenco e faccette insieme, e ciascuno si mostra appena arriva: i conteggi non aspettano l'elenco né l'elenco
  // i conteggi. Scorrendo le pagine le faccette non cambiano
  if (!aggiungi) {
    totaleNoto.value = rileggo.value
    contiInArrivo.value = !(rileggo.value && faccette.value)
    const mia = ++conti
    void get<FaccetteSchede>('entita/faccette/', parametri.value).catch(() => null).then(c => {
      if (mia !== conti) return
      faccette.value = c; contiInArrivo.value = false
      ricorda(questa)
    })
  }
  try {
    const r = await get<Page<Entity>>('entita/', { ...parametri.value, page: p > 1 ? p : undefined })
    if (mia !== ultima) return
    // riletto un elenco già allungato: se l'inizio è lo stesso si tengono anche le pagine dopo
    const uguale = rileggo.value && !aggiungi && pagina.value > 1 && r.count === totale.value
      && r.results.every((e, i) => e.id === schede.value[i]?.id)
    if (uguale) schede.value = [...r.results, ...schede.value.slice(r.results.length)]
    else {
      schede.value = aggiungi ? [...schede.value, ...r.results] : r.results
      totale.value = r.count; pagina.value = p; altre.value = !!r.next
    }
    totaleNoto.value = true
    ricorda(questa)
  } catch (e) { if (mia === ultima) error.value = (e as Error).message }
  finally { if (mia === ultima) { carico.value = false; allungo.value = false; rileggo.value = false } }
}

let attesa: ReturnType<typeof setTimeout> | undefined
watch(testo, t => { clearTimeout(attesa); attesa = setTimeout(() => { f.value.q = t.trim() }, 250) })
/** la ricerca scritta non è ancora partita, o l'elenco che le risponde non è arrivato */
const cerco = computed(() => testo.value.trim() !== f.value.q || (carico.value && !allungo.value && !rileggo.value && !!f.value.q))
function indirizzoDeiFiltri() {
  const query: Record<string, string> = {}
  for (const [k, v] of Object.entries(f.value)) if (v) query[k === 'kind' ? 'tipo' : k] = String(v)
  return query
}
ricordaIndirizzo(indirizzoDeiFiltri())
watch(f, () => {
  const query = indirizzoDeiFiltri()
  ricordaIndirizzo(query)
  void router.replace({ query })
  void carica()
}, { deep: true })
// subito, non al montaggio: l'elenco già visto c'è dal primo disegno e il browser ritrova il punto in cui si era
void carica()
// chi apre una scheda appena dopo aver scritto nella ricerca: la ricerca in attesa cambierebbe l'indirizzo e annullerebbe l'apertura
const smettiDiGuardare = router.beforeEach(to => { if (to.path !== route.path) clearTimeout(attesa) })
onBeforeUnmount(() => { smettiDiGuardare(); clearTimeout(attesa); ultima++; conti++ })

function alterna<K extends keyof FiltriSchede>(k: K, v: Required<FiltriSchede>[K]) {
  f.value[k] = (f.value[k] === v ? '' : v) as Required<FiltriSchede>[K]
}
function togliFiltri() { testo.value = ''; Object.assign(f.value, { q: '', stato: '', identificata: '', menzioni: '', fonte: '' }) }
/** Il numero delle schede da chi arriva prima: l'elenco, o le faccette per tipo (calcolate con gli stessi filtri). */
const quante = computed<number | null>(() => totaleNoto.value ? totale.value
  : faccette.value && !contiInArrivo.value ? contaTipo(f.value.kind ?? '') : null)
const contaTipo = (id: string) => id ? faccette.value?.tipi[id] ?? 0 : Object.values(faccette.value?.tipi ?? {}).reduce((a, b) => a + b, 0)
const fonteScelta = computed(() => faccette.value?.fonti.find(x => String(x.id) === String(f.value.fonte)))
const archivi = (e: Entity) => identificativi(e.external_ids).filter(x => !x.ignorato).map(x => x.nome).join(', ')
</script>

<template>
  <div class="testa">
    <h1>{{ tr('Schede') }}</h1>
    <p class="muted conto" role="status"><template v-if="quante === null">{{ tr('Conto le schede…') }}</template><template v-else>{{ n(quante) }}
      {{ quante === 1 ? tr('scheda') : tr('schede') }}<template v-if="filtriAttivi || f.kind">{{ ' ' }}{{ tr('con queste scelte') }}</template></template></p>
    <Rotella v-if="rileggo" class="small" :testo="tr('aggiorno')" />
  </div>

  <div class="cerca">
    <Search :size="20" aria-hidden="true" />
    <input v-model="testo" type="search" :aria-busy="cerco" :aria-label="tr('Cerca un nome o una forma')" :placeholder="tr('Cerca un nome o una forma letta nelle fonti (es. Manfredus)')" />
    <IconaAzione v-if="testo" :icona="X" :etichetta="tr('Svuota la ricerca')" variante="tenue" lato="destra" @click="testo = ''" />
  </div>

  <div class="barra" :class="{ 'in-arrivo': contiInArrivo }">
    <div class="tipi" role="group" :aria-label="tr('Tipo di scheda')">
      <button v-for="t in TIPI" :key="t.id" type="button" :aria-pressed="f.kind === t.id" @click="f.kind = t.id">
        <component :is="t.icona" :size="16" aria-hidden="true" />{{ t.nome }} <span class="n">{{ conto(contaTipo(t.id)) }}</span></button>
    </div>
    <div class="ordine" role="group" :aria-label="tr('Ordine')">
      <IconaAzione :icona="ArrowDownWideNarrow" :etichetta="tr('Le più citate prima')" :premuto="f.ordine !== 'nome'" lato="destra" @click="f.ordine = ''" />
      <IconaAzione :icona="ArrowDownAZ" :etichetta="tr('In ordine alfabetico')" :premuto="f.ordine === 'nome'" lato="destra" @click="f.ordine = 'nome'" />
    </div>
  </div>

  <div class="filtri" :class="{ 'in-arrivo': contiInArrivo }" role="group" :aria-label="tr('Filtri')" :aria-busy="contiInArrivo">
    <button v-for="st in STATI" :key="st.id" type="button" class="chip" :aria-pressed="f.stato === st.id" :title="st.spiega"
            :disabled="!faccette?.stati[st.id] && f.stato !== st.id" @click="alterna('stato', st.id)">
      <component :is="st.icona" :size="15" aria-hidden="true" />{{ st.nome }} <span class="n">{{ conto(faccette?.stati[st.id]) }}</span></button>
    <button type="button" class="chip" :aria-pressed="f.identificata === 'si'" :title="tr('Collegate ad almeno un archivio di autorità (Wikidata, Norman Sicily Project, VIAF, GeoNames, Pleiades, GND)')"
            @click="alterna('identificata', 'si')"><Link2 :size="15" aria-hidden="true" />{{ tr('identificate') }} <span class="n">{{ conto(faccette?.identificata.si) }}</span></button>
    <button type="button" class="chip" :aria-pressed="f.identificata === 'no'" :title="tr('Senza archivio di autorità: gli omonimi vanno distinti a mano')"
            @click="alterna('identificata', 'no')">{{ tr('non identificate') }} <span class="n">{{ conto(faccette?.identificata.no) }}</span></button>
    <button v-if="!visitatore && (faccette?.menzioni?.senza || f.menzioni === 'senza')" type="button" class="chip" :aria-pressed="f.menzioni === 'senza'"
            :title="tr('Restano nella base, ma nessuna fonte in uso le cita: la fonte è stata cancellata o aggiornata, oppure le elenca solo nell\'indice')"
            @click="alterna('menzioni', 'senza')"><Unlink :size="15" aria-hidden="true" />{{ tr('senza menzioni') }} <span class="n">{{ conto(faccette?.menzioni?.senza) }}</span></button>
    <label class="chip fonte" :class="{ scelta: !!f.fonte }">
      <BookOpen :size="15" aria-hidden="true" /><span class="sr-only">{{ tr('Fonte') }}</span>
      <select v-model="f.fonte" :aria-label="tr('Fonte')" :aria-busy="contiInArrivo">
        <option value="">{{ tr('tutte le fonti') }}</option>
        <option v-for="x in faccette?.fonti ?? []" :key="x.id" :value="String(x.id)">{{ x.titolo }} ({{ n(x.n) }})</option>
        <option v-if="f.fonte && !fonteScelta" :value="f.fonte">{{ tr('fonte {0}', { 0: f.fonte }) }}</option>
      </select>
    </label>
    <button v-if="filtriAttivi" type="button" class="togli" @click="togliFiltri"><X :size="14" aria-hidden="true" /> {{ tr('Togli i filtri') }}</button>
  </div>

  <p v-if="error" class="error" role="alert">{{ error }}</p>

  <p v-if="f.menzioni === 'senza' && !visitatore" class="muted small">{{ tr('Nessuna fonte in uso cita queste schede: la fonte è stata cancellata o aggiornata, oppure le elenca nell\'indice senza nominarle nel testo. Tornano nell\'elenco se una fonte in uso le cita. Ogni notte si eliminano quelle che nessuna versione cita e su cui nessuno ha lavorato.') }}</p>
  <p v-if="carico && !schede.length" class="primo"><Rotella :testo="tr('Carico le schede…')" /></p>
  <div class="attende" :aria-busy="carico && !allungo && !rileggo && !!schede.length">
  <ul class="carte">
    <li v-for="e in schede" :key="e.id" class="carta" :class="e.kind">
      <span class="avatar" aria-hidden="true">{{ iniziale(e.label) }}<component :is="ICONA_TIPO[e.kind] ?? User" class="tipo" :size="13" /></span>
      <div class="corpo">
        <h2><RouterLink :to="{ name: 'scheda', params: { id: e.id } }" class="nome">{{ e.label }}</RouterLink></h2>
        <p class="riga">
          <span class="sr-only">{{ TIPO_ENTITA[e.kind] ?? e.kind }} · </span>
          <strong>{{ n(e.mention_count ?? 0) }}</strong> {{ e.mention_count === 1 ? tr('menzione') : tr('menzioni') }}<template v-if="anniDi(e.anni)">{{ ` · ${anniDi(e.anni)}` }}</template>
        </p>
        <p v-if="e.fonti?.length" class="fonti">
          <span v-for="x in e.fonti.slice(0, 2)" :key="x.id" class="fonte-chip" :title="x.n === 1 ? tr('1 menzione in {0}', { 0: x.titolo }) : tr('{0} menzioni in {1}', { 0: n(x.n), 1: x.titolo })">{{ x.titolo }}</span>
          <span v-if="e.fonti.length > 2" class="muted">+{{ e.fonti.length - 2 }}</span>
        </p>
        <p class="segni">
          <span v-if="identificata(e)" class="segno ok" :title="tr('Identificata: {0}', { 0: archivi(e) })"><BadgeCheck :size="15" aria-hidden="true" /><span class="sr-only">{{ tr('identificata ({0})', { 0: archivi(e) }) }}</span></span>
          <SigleArchivi class="archivi" :ids="e.external_ids" />
          <span v-if="e.provisional && !e.merged_into" class="segno" :title="tr('Creata da un\'importazione e non ancora rivista')"><CircleDashed :size="15" aria-hidden="true" /><span class="sr-only">{{ tr('da rivedere') }}</span></span>
          <span v-if="e.attrs?.escluso_dalle_reti" class="segno attenzione" :title="tr('Esclusa dalle reti')"><EyeOff :size="15" aria-hidden="true" /><span class="sr-only">{{ tr('esclusa dalle reti') }}</span></span>
          <RouterLink v-if="e.merged_into" class="segno" :to="{ name: 'scheda', params: { id: e.merged_into } }" :title="tr('Variante ricondotta a un\'altra scheda')">
            <GitMerge :size="15" aria-hidden="true" /> {{ tr('vai alla scheda principale') }}</RouterLink>
        </p>
      </div>
      <div class="azioni">
        <IconaAzione v-if="aperta('esplora') && e.kind === 'person' && !e.merged_into && !e.attrs?.escluso_dalle_reti" :icona="Network" variante="tenue" lato="destra"
                     :etichetta="tr('Rete intorno a {0} in Esplora', { 0: e.label })" :to="{ name: 'esplora', query: { persona: String(e.id) } }" />
      </div>
    </li>
  </ul>
  </div>
  <p v-if="!schede.length && !carico && !error" class="vuoto">{{ tr('Nessuna scheda con queste scelte.') }}
    <button v-if="filtriAttivi" type="button" class="link" @click="togliFiltri">{{ tr('Togli i filtri') }}</button></p>
  <p v-if="altre" class="altre"><button type="button" class="secondary" :disabled="carico" :aria-busy="allungo" @click="carica(true)">
    {{ tr('Mostra altre {0}', { 0: n(Math.min(PER_PAGINA, totale - schede.length)) }) }} <span class="muted">{{ tr('· ne restano {0}', { 0: n(totale - schede.length) }) }}</span></button></p>
</template>

<style scoped>
/* mentre arriva l'elenco nuovo, le schede in vista restano apribili: un clic non deve cadere nel vuoto */
.attende[aria-busy='true'] > .carte { pointer-events: auto; }
.testa { display: flex; align-items: baseline; gap: .8rem; flex-wrap: wrap; }
.testa h1 { margin-bottom: .3rem; }
.conto { margin: 0; }
.cerca { display: flex; align-items: center; gap: .5rem; background: var(--surface); border: 1px solid var(--line); border-radius: 999px;
  padding: .2rem .4rem .2rem 1rem; margin: .4rem 0 .8rem; color: var(--muted); }
.cerca:focus-within { border-color: var(--accent); box-shadow: 0 0 0 2px color-mix(in srgb, var(--accent) 25%, transparent); }
.cerca input { flex: 1; border: 0; background-color: transparent; font-size: 1.05rem; padding: .45rem 0; min-width: 0; color: var(--ink); }
.cerca input:focus { outline: none; }
/* la × per svuotare c'è già accanto: quella del browser coprirebbe la rotellina */
.cerca input::-webkit-search-cancel-button { display: none; }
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
.chip.fonte select { border: 0; background-color: transparent; color: inherit; font: inherit; max-width: 16rem; min-height: 0; padding: .1rem; }
.chip.fonte select[aria-busy='true'] { padding-right: 2.6rem; background-position: right 1.4rem center; }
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
.segni { margin: .35rem 0 0; display: flex; flex-wrap: wrap; gap: .45rem; align-items: center; font-size: .78rem; color: var(--muted); position: relative; }
.segno { display: inline-flex; align-items: center; gap: .15rem; color: var(--muted); }
.segno.ok { color: var(--ok); }
.segno.attenzione { color: var(--warn); }
/* sopra il collegamento che copre tutta la carta */
.archivi { position: relative; z-index: 1; }
a.segno { position: relative; z-index: 1; color: var(--link); }
.azioni { position: relative; z-index: 1; }
.primo { max-width: none; text-align: center; margin: 2rem 0; }
.vuoto { color: var(--muted); }
.link { background: none; border: 0; color: var(--link); cursor: pointer; font: inherit; text-decoration: underline; }
.altre { text-align: center; margin: 1rem 0; }
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
@media (max-width: 640px) { .carte { grid-template-columns: minmax(0, 1fr); } .cerca input { font-size: 1rem; } }
</style>
