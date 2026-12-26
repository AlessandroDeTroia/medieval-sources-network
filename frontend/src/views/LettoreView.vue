<!-- Lettore del testo: segmenti con le menzioni evidenziate e la loro provenienza.
     I documenti arrivano per pagine di 50; l'indice permette di cercare un documento per segnatura,
     titolo o anno e di aprirlo. ?documento=<id> apre la pagina del documento e lo porta in vista.
     Chi ha un account può proporre una marcatura (REQ-MOD-13): selezionando un tratto del testo, o partendo da una
     menzione, e scegliendo la scheda; decide un amministratore.
     Sotto il titolo di un documento, gli altri documenti che una concordanza dice essere lo stesso atto, una copia,
     un regesto o un rinvio (REQ-VAL-32): le accettate per tutti, le proposte in attesa per chi amministra; e l'atto,
     con il luogo e chi vi partecipa, ruolo per ruolo (REQ-ARR-14). -->
<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { X } from 'lucide-vue-next'
import { useRoute, useRouter } from 'vue-router'
import { STATIC, get, type DocIndexEntry, type Mention, type TextPage } from '../api'
import AttoPartecipanti from '../components/AttoPartecipanti.vue'
import NuovaAppartenenza from '../components/NuovaAppartenenza.vue'
import NuovaRelazione from '../components/NuovaRelazione.vue'
import NuovoEvento from '../components/NuovoEvento.vue'
import ProponiCitazione from '../components/ProponiCitazione.vue'
import Rotella from '../components/Rotella.vue'
import TreDate from '../components/TreDate.vue'
import { CERTEZZA, PROVENIENZA } from '../etichette'
import { licenza } from '../fonti'
import { tr } from '../lingua'
import { impostaTesta } from '../seo'
import type { DataConCertezza, TreDate as DateDelPasso } from '../tre-date'
import { aperta, caricaSessione, sessione, visitatore } from '../sessione'

const props = defineProps<{ version: string }>()
const route = useRoute()
const router = useRouter()
const data = ref<TextPage | null>(null)
const index = ref<DocIndexEntry[]>([])
const active = ref<Mention | null>(null)
type Seg = { id: number; text: string; mentions: Mention[]; data?: DataConCertezza }
const activeSeg = ref<Seg | null>(null)
const error = ref('')
const search = ref('')
const focus = ref<number | null>(null)

type Piece = { text: string; m?: Mention }
function pieces(text: string, mentions: Mention[]): Piece[] {
  const out: Piece[] = []
  let pos = 0
  for (const m of mentions) {
    if (m.start < pos) continue                       // menzioni annidate: si mostra la più esterna
    if (m.start > pos) out.push({ text: text.slice(pos, m.start) })
    out.push({ text: text.slice(m.start, m.end), m })
    pos = m.end
  }
  if (pos < text.length) out.push({ text: text.slice(pos) })
  return out
}

const diritti = computed(() => licenza(data.value?.fonte?.licenza ?? ''))
const fmtDate = (a?: string | null, b?: string | null) => !a && !b ? '' : a === b || !b ? (a ?? '') : !a ? b : `${a} – ${b}`
/** Le tre date di ciò che dice il passo scelto (REQ-MOD-06): sua, se ne ha una, o del documento; e quella dell'opera. */
const datePasso = computed<DateDelPasso | null>(() => {
  const s = activeSeg.value, d = data.value?.documents.find(x => x.segments.some(y => y.id === s?.id))
  const redazione = data.value?.fonte?.redazione
  if (!s || !d || !redazione) return null
  const documento = { da: d.date_not_before ?? null, a: d.date_not_after ?? null, certezza: d.date_cert ?? '' }
  return { fatto: s.data ? { ...s.data, origine: 'passo' } : { ...documento, origine: 'documento' }, documento, redazione }
})
const results = computed(() => {
  const q = search.value.trim().toLowerCase()
  if (!q) return []
  return index.value.filter(d => d.xml_id.toLowerCase().includes(q) || (d.title ?? '').toLowerCase().includes(q)
    || (d.date_not_before ?? '').startsWith(q) || (d.date_not_after ?? '').startsWith(q)).slice(0, 30)
})

/** la pagina di testo e l'indice dei documenti arrivano da due richieste (REQ-UI-37) */
const caricando = ref(false)
const indiceInArrivo = ref(false)
/** il pulsante premuto per cambiare pagina */
const verso = ref<'' | 'prima' | 'dopo'>('')
let richiesta = 0, richiestaIndice = 0
async function load() {
  const mia = ++richiesta
  error.value = ''; caricando.value = true
  const doc = route.query.documento ? String(route.query.documento) : ''
  const page = route.query.pagina ? String(route.query.pagina) : ''
  try {
    const r = await get<TextPage>(`versioni/${props.version}/testo/`, doc ? { documento: doc } : page ? { pagina: page } : {})
    if (mia !== richiesta) return
    data.value = r
    if (r.fonte) impostaTesta({ titolo: `${r.fonte.titolo} – ${tr('lettore del testo')}`, canonico: `/lettore/${props.version}`,
      descrizione: r.fonte.curatori
        ? tr('Testo di {titolo}, a cura di {curatori}, con persone e luoghi citati evidenziati e collegati alle schede.', { titolo: r.fonte.titolo, curatori: r.fonte.curatori })
        : tr('Testo di {titolo}, con persone e luoghi citati evidenziati e collegati alle schede.', { titolo: r.fonte.titolo }) })
    focus.value = doc ? Number(doc) : null
    if (focus.value) { await nextTick(); document.getElementById(`doc-${focus.value}`)?.scrollIntoView?.({ block: 'start' }) }
  } catch (e) {
    if (mia === richiesta) { error.value = (e as Error).message; if (!data.value) impostaTesta({ titolo: tr('Testo non disponibile'), canonico: null }) }
  } finally { if (mia === richiesta) { caricando.value = false; verso.value = '' } }
}
async function loadIndex() {
  const mia = ++richiestaIndice
  indiceInArrivo.value = true
  let documenti: DocIndexEntry[] = []
  try { documenti = (await get<{ documents: DocIndexEntry[] }>(`versioni/${props.version}/indice/`)).documents }
  catch { /* vuoto */ }                              // senza indice resta la navigazione per pagine
  if (mia === richiestaIndice) { index.value = documenti; indiceInArrivo.value = false }
}
function goPage(p: number) { verso.value = p < (data.value?.pagina ?? 0) ? 'prima' : 'dopo'; router.push({ name: 'lettore', params: { version: props.version }, query: { pagina: String(p) } }) }
function openDoc(d: DocIndexEntry) { search.value = ''; router.push({ name: 'lettore', params: { version: props.version }, query: { documento: String(d.id) } }) }

// ------------------------------------------------------------------ proporre una marcatura (REQ-MOD-13)
const puoProporre = computed(() => !STATIC && sessione.value.autenticato)
/** il tratto selezionato nel testo, in caratteri dal principio del passo */
const selezione = ref<{ seg: Seg; start: number; end: number } | null>(null)
const proposta = ref<{ seg: Seg; start: number; end: number; menzione: Mention | null } | null>(null)
function segmenti(): Seg[] { return (data.value?.documents ?? []).flatMap(d => d.segments) }
function leggiSelezione() {
  const sel = window.getSelection?.()
  if (!sel || sel.isCollapsed || !sel.rangeCount) { selezione.value = null; return }
  const r = sel.getRangeAt(0)
  const el = (n: Node) => (n.nodeType === 1 ? n as Element : n.parentElement)?.closest<HTMLElement>('[data-segmento]')
  const p = el(r.startContainer)
  if (!p || p !== el(r.endContainer)) { selezione.value = null; return }   // un tratto sta in un solo passo
  const seg = segmenti().find(x => x.id === Number(p.dataset.segmento))
  if (!seg) { selezione.value = null; return }
  const a = document.createRange()
  a.setStart(p, 0)
  a.setEnd(r.startContainer, r.startOffset)
  let start = a.toString().length
  let end = start + r.toString().length
  while (start < end && /\s/.test(seg.text[start])) start++
  while (end > start && /\s/.test(seg.text[end - 1])) end--
  const lettera = (c: string | undefined) => !!c && /[\p{L}\p{N}'’-]/u.test(c)
  while (start > 0 && lettera(seg.text[start - 1]) && lettera(seg.text[start])) start--     // parole intere
  while (end < seg.text.length && lettera(seg.text[end]) && lettera(seg.text[end - 1])) end++
  selezione.value = end > start ? { seg, start, end } : null
}
// Sul telefono il pannello starebbe sotto tutto il testo: quando c'è qualcosa da mostrare (una menzione, un tratto
// selezionato, una proposta) diventa un foglio fisso in basso, e chi legge non perde il punto in cui era.
const foglio = computed(() => !!(active.value || selezione.value || proposta.value))
function chiudiFoglio() {
  proposta.value = null; active.value = null; activeSeg.value = null; selezione.value = null
  window.getSelection?.()?.removeAllRanges()
}
function daSelezione() {
  if (!selezione.value) return
  const { seg, start, end } = selezione.value
  const dentro = seg.mentions.find(m => m.start >= start && m.end <= end) ?? seg.mentions.find(m => m.start < end && m.end > start)
  proposta.value = { seg, start, end, menzione: dentro && dentro.start >= start && dentro.end <= end ? dentro : null }
}
function daMenzione() {
  if (active.value && activeSeg.value) proposta.value = { seg: activeSeg.value, start: active.value.start, end: active.value.end, menzione: active.value }
}

onMounted(() => {
  load(); loadIndex()
  if (!STATIC) { void caricaSessione(); document.addEventListener('selectionchange', leggiSelezione) }
})
onBeforeUnmount(() => document.removeEventListener('selectionchange', leggiSelezione))
watch(() => props.version, () => { load(); loadIndex() })
watch(() => [route.query.pagina, route.query.documento], load)
</script>

<template>
  <h1>{{ tr('Lettore del testo') }}</h1>
  <!-- di chi è il testo: titolo, curatori, licenza e rimando all'edizione stanno sempre in testa (REQ-NF-23) -->
  <p v-if="data?.fonte" class="edizione">
    <strong>{{ data.fonte.titolo }}</strong><template v-if="data.fonte.curatori">{{ tr(', a cura di {0}', { 0: data.fonte.curatori }) }}</template><template v-if="data.fonte.portale">.
      {{ tr('Edizione digitale:') }} <a v-if="data.fonte.indirizzo" :href="data.fonte.indirizzo" target="_blank" rel="noopener">{{ data.fonte.portale }}</a><template v-else>{{ data.fonte.portale }}</template></template><template v-if="diritti.nome">.
      {{ tr('Licenza:') }} <a v-if="diritti.url" :href="diritti.url" target="_blank" rel="noopener license">{{ diritti.nome }}</a><template v-else>{{ diritti.nome }}</template></template>.
    <span class="muted">{{ tr('Le evidenziazioni di persone e luoghi sono in parte aggiunte dal portale.') }}</span>
  </p>
  <p class="muted">
    <span class="m-person">{{ tr('persona') }}</span> · <span class="m-place">{{ tr('luogo') }}</span> ·
    <span class="m-person m-inferred">{{ tr('inferenza') }}</span> {{ tr('– clic su una menzione per i dettagli.') }}
    <template v-if="puoProporre">{{ ' ' }}{{ tr('Per proporre una marcatura diversa seleziona il tratto nel testo, o parti da una menzione.') }}</template>
  </p>
  <p v-if="error" class="error">{{ error }}</p>
  <div v-if="data" class="naviga">
    <p class="muted">{{ tr('Documenti {0}–{1} di {2}', { 0: (data.pagina - 1) * 50 + 1, 1: (data.pagina - 1) * 50 + data.documents.length, 2: data.totale_documenti }) }}
      <template v-if="data.pagine > 1">{{ ' ' }}{{ tr('· pagina {0} di {1}', { 0: data.pagina, 1: data.pagine }) }}</template></p>
    <div v-if="data.pagine > 1" class="row">
      <button class="secondary" :disabled="data.pagina <= 1 || caricando" :aria-busy="verso === 'prima'" @click="goPage(data.pagina - 1)">{{ tr('Precedenti') }}</button>
      <button class="secondary" :disabled="data.pagina >= data.pagine || caricando" :aria-busy="verso === 'dopo'" @click="goPage(data.pagina + 1)">{{ tr('Successivi') }}</button>
    </div>
    <p v-if="indiceInArrivo && data.totale_documenti > 1" class="small"><Rotella :testo="tr('Carico l\'indice dei documenti…')" /></p>
    <label v-else-if="index.length > 1" class="cerca">{{ tr('Cerca un documento') }}
      <input v-model="search" type="search" :placeholder="tr('segnatura, titolo o anno (es. 1270)')" />
    </label>
    <ul v-if="results.length" class="risultati card">
      <li v-for="d in results" :key="d.id"><a href="#" @click.prevent="openDoc(d)">{{ d.xml_id }}</a>
        <span class="muted"> {{ d.title }} {{ fmtDate(d.date_not_before, d.date_not_after) }}</span></li>
    </ul>
    <p v-else-if="search.trim()" class="muted">{{ tr('Nessun documento trovato.') }}</p>
  </div>
  <p v-if="caricando && !data"><Rotella :testo="tr('Carico il testo…')" /></p>
  <div class="lettura">
    <div class="attende" :aria-busy="caricando && !!data">
      <article v-for="d in data?.documents ?? []" :id="`doc-${d.id}`" :key="d.id" class="card" :class="{ cercato: d.id === focus }">
        <h2>{{ d.title || d.xml_id }}</h2>
        <p v-if="d.date_not_before || d.date_not_after" class="muted">{{ d.xml_id }} · {{ fmtDate(d.date_not_before, d.date_not_after) }}</p>
        <p v-else-if="d.datazione?.ereditata" class="muted small data-ereditata" :title="d.datazione.nota">
          {{ d.xml_id }} · {{ tr('senza data propria') }} · {{ d.datazione.origine === 'fonte' ? tr('data ereditata dalla fonte:') : tr('data ereditata dalla raccolta:') }}
          {{ fmtDate(d.datazione.da, d.datazione.a) }}. {{ tr('Vale per tutta l\'opera, non per questo passo.') }}</p>
        <ul v-if="d.concordanze?.length" class="gemelli small" :aria-label="tr('Lo stesso atto in altre edizioni')">
          <li v-for="g in d.concordanze" :key="g.id" :class="g.stato">
            <span class="relazione">{{ tr(g.relazione_etichetta) }}:</span> <RouterLink
              :to="{ name: 'lettore', params: { version: g.versione }, query: { documento: String(g.documento) } }">{{ g.titolo }}</RouterLink>
            <span class="muted"> · {{ g.fonte }}<template v-if="g.origine === 'tavola'"> · {{ g.tavola }}</template></span>
            <RouterLink v-if="g.stato === 'proposta'" class="da-decidere" title="Proposta del portale: da decidere nella casella delle proposte"
                        :to="{ name: 'amministrazione', query: { scheda: 'proposte', tipi: 'concordanza' } }">da decidere</RouterLink>
          </li>
        </ul>
        <AttoPartecipanti v-if="d.atto" :atto="d.atto" />
        <p v-for="s in d.segments" :key="s.id" class="testo-fonte" :data-segmento="s.id">
          <template v-for="(p, i) in pieces(s.text, s.mentions)" :key="i">
            <span v-if="p.m" :class="[p.m.kind === 'place' ? 'm-place' : 'm-person', p.m.provenance === 'prov-inference' && 'm-inferred']"
                  :title="p.m.label" @click="active = p.m; activeSeg = s; proposta = null">{{ p.text }}</span>
            <template v-else>{{ p.text }}</template>
          </template>
        </p>
      </article>
    </div>
    <aside class="card" :class="{ foglio }">
      <button v-if="foglio" type="button" class="chiudi-foglio" :aria-label="tr('Chiudi il pannello')" :title="tr('Chiudi il pannello')" @click="chiudiFoglio"><X :size="18" aria-hidden="true" /></button>
      <!-- mentre si propone una marcatura il pannello mostra solo il modulo: il resto torna chiudendolo -->
      <template v-if="proposta" />
      <template v-else-if="active">
        <h2>{{ active.surface }}</h2>
        <p>{{ tr('Entità:') }} <template v-if="!aperta('scheda')">{{ active.label }}</template><RouterLink v-else :to="{ name: 'scheda', params: { id: active.entity } }">{{ active.label }}</RouterLink></p>
        <p>{{ tr('Provenienza:') }} {{ PROVENIENZA[active.provenance] ?? active.provenance }}<br>{{ tr('Certezza:') }} {{ CERTEZZA[active.cert] ?? active.cert }}
          <template v-if="active.resp"><br>{{ tr('Responsabile:') }} {{ active.resp }}</template></p>
        <TreDate v-if="datePasso" class="date-passo" :date="datePasso" />
        <button v-if="puoProporre" type="button" class="secondary proponi-da" @click="daMenzione">{{ tr('Proponi una correzione') }}</button>
        <template v-if="!STATIC && sessione.amministratore && activeSeg">
          <NuovaRelazione :segmento="activeSeg.id" :soggetto="active" :menzioni="activeSeg.mentions" />
          <NuovaAppartenenza v-if="active.kind !== 'place'" :segmento="activeSeg.id" :soggetto="active" :menzioni="activeSeg.mentions" />
          <NuovoEvento :segmento="activeSeg.id" :menzioni="activeSeg.mentions" />
        </template>
      </template>
      <p v-else class="muted">{{ tr('Nessuna menzione selezionata.') }}</p>
      <div v-if="puoProporre && selezione && !proposta" class="selezionato">
        <p class="small">{{ tr('Selezionato: «{0}»', { 0: selezione.seg.text.slice(selezione.start, selezione.end) }) }}</p>
        <button type="button" @mousedown.prevent @click="daSelezione">{{ tr('Proponi una marcatura') }}</button>
      </div>
      <ProponiCitazione v-if="proposta" :segmento="proposta.seg" :start="proposta.start" :end="proposta.end" :menzione="proposta.menzione"
                        @chiudi="proposta = null" />
      <p v-if="!STATIC && !sessione.autenticato && !visitatore" class="muted small">
        <RouterLink :to="{ name: 'accedi', query: { dopo: route.fullPath } }">{{ tr('Accedi') }}</RouterLink> {{ tr('per proporre una marcatura diversa.') }}</p>
    </aside>
  </div>
</template>

<style scoped>
.gemelli { list-style: none; margin: -.2rem 0 .5rem; padding: .3rem .55rem; border-left: 3px solid var(--line); background: var(--surface); }
.gemelli li.proposta { opacity: .85; }
.gemelli .relazione { color: var(--muted); }
.gemelli .da-decidere { margin-left: .4rem; font-size: .72rem; padding: 0 .4rem; border-radius: 999px; border: 1px solid var(--warn); color: var(--warn); }
/* nel pannello il modulo delle proposte sta da solo: niente filetto sopra */
aside .proponi { border-top: 0; margin-top: 0; padding-top: 0; }
.edizione { max-width: none; margin: 0 0 .5rem; }
.naviga { margin-bottom: 1rem; }
.cerca { max-width: 28rem; margin-top: .6rem; }
.risultati { list-style: none; padding: .6rem 1rem; max-width: 40rem; }
.risultati li { padding: .15rem 0; }
article.cercato { outline: 2px solid var(--accent); outline-offset: 2px; }
.proponi-da { margin-top: .3rem; }
.selezionato { border-top: 1px solid var(--line); margin-top: .6rem; padding-top: .4rem; }
.selezionato p { margin: 0 0 .3rem; overflow-wrap: anywhere; }
</style>
