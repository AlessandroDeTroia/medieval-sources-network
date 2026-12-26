<!-- Scheda come profilo (REQ-UI-25). In alto chi è: nome, tipo, forme lette nelle fonti, segni e quattro numeri; poi le
     azioni come icone. Sotto, a schede: Panoramica, Menzioni, Relazioni, Archivi esterni, Decisioni.
     Segue il modello a fattoidi della prosopografia: ogni cosa detta della persona è l'affermazione di un passo, con
     il suo rimando (Bradley e Short 2005, doi:10.1093/llc/fqi022; Pasin e Bradley 2015, doi:10.1093/llc/fqt037).
     Le menzioni sono la parola chiave nel suo contesto (Luhn 1960, doi:10.1002/asi.5090110403). «Citata con» conta i
     passi in comune, non i rapporti: lo si dice accanto.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later -->
<script setup lang="ts">
import {
  ArrowLeft, ArrowUpRight, BadgeCheck, BookOpen, CircleDashed, Copy, ExternalLink, EyeOff, FileText, GitBranch, GitMerge,
  LayoutDashboard, Library, Link, MapPin, Network, Quote, Scale, Sparkles, Unlink, User, Users, X,
} from 'lucide-vue-next'
import { computed, ref, watch, type Component } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { CITAZIONE, VERSIONE_CITATA } from '../crediti'
import { STATIC, get, testoAzione, type Entity, type LineaPersona, type Menzione, type Page, type Passo, type ProfiloScheda, type VicinoScheda } from '../api'
import { usaAttesa } from '../attesa'
import AppartenenzeScheda from '../components/AppartenenzeScheda.vue'
import CambiaTipo from '../components/CambiaTipo.vue'
import CorreggiUnione from '../components/CorreggiUnione.vue'
import CosaPuoiFare from '../components/CosaPuoiFare.vue'
import DatiWikidata from '../components/DatiWikidata.vue'
import DecisioniScheda from '../components/DecisioniScheda.vue'
import EventiScheda from '../components/EventiScheda.vue'
import IconaAzione from '../components/IconaAzione.vue'
import LineaVita from '../components/LineaVita.vue'
import PresenzeRegesta from '../components/PresenzeRegesta.vue'
import ProponiCitazione from '../components/ProponiCitazione.vue'
import Rotella from '../components/Rotella.vue'
import SigleArchivi from '../components/SigleArchivi.vue'
import TreDate from '../components/TreDate.vue'
import { CERTEZZA, NOMI_ARCHIVIO, PROVENIENZA, TIPO_ENTITA, attributi, identificativi, periodoEsterno, urlArchivio } from '../etichette'
import { PERMESSI_SCHEDA } from '../permessi'
import { anniDi, evidenzia, iniziale, schedaVista, ultimoIndirizzo } from '../schede'
import { LOCALE, tr } from '../lingua'
import { aperta, caricaSessione, sessione, visitatore } from '../sessione'
import { impostaTesta } from '../seo'

const props = defineProps<{ id: string }>()
const route = useRoute()
const router = useRouter()
const entity = ref<Entity | null>(null)
const profilo = ref<ProfiloScheda | null>(null)
const principale = ref<Entity | null>(null)
const menzioni = ref<Menzione[]>([])
const contaMenzioni = ref(0)
const paginaMenzioni = ref(1)
const altreMenzioni = ref(false)
const error = ref('')
const esito = ref('')
/** Menzioni nella vista personale: comprendono quelle delle schede che ho ricondotto a questa. */
const personale = ref(false)
const fonte = ref('')
const forma = ref('')

type Vista = 'panoramica' | 'menzioni' | 'relazioni' | 'archivi' | 'decisioni'
const TUTTE: { id: Vista; nome: string; icona: Component }[] = [
  { id: 'panoramica', nome: tr('Panoramica'), icona: LayoutDashboard }, { id: 'menzioni', nome: tr('Menzioni'), icona: Quote },
  { id: 'relazioni', nome: tr('Relazioni'), icona: GitBranch }, { id: 'archivi', nome: tr('Archivi esterni'), icona: Library },
  { id: 'decisioni', nome: tr('Decisioni'), icona: Scale },
]
/** Chi visita legge la scheda; le decisioni sono di chi ha un account (REQ-NF-23). */
const VISTE = computed(() => TUTTE.filter(v => v.id !== 'decisioni' || !visitatore.value))
const vista = computed<Vista>(() => VISTE.value.some(v => v.id === route.query.vista) ? route.query.vista as Vista : 'panoramica')
function apri(v: Vista, extra: Record<string, string> = {}) {
  void router.replace({ query: { ...(v === 'panoramica' ? {} : { vista: v }), ...extra } })
}
function tasti(e: KeyboardEvent, i: number) {
  const k = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: VISTE.value.length - 1 }[e.key]
  if (k === undefined) return
  e.preventDefault()
  const v = VISTE.value[(k + VISTE.value.length) % VISTE.value.length]
  apri(v.id)
  requestAnimationFrame(() => document.getElementById(`scheda-${v.id}`)?.focus())
}

const ICONA_TIPO: Record<string, Component> = { person: User, place: MapPin, group: Users }
const n = (x: number) => x.toLocaleString(LOCALE, { maximumFractionDigits: 1 })
const forme = computed(() => (profilo.value?.forme ?? []).filter(f => f.forma !== entity.value?.label))
const archivi = computed(() => identificativi(entity.value?.external_ids))
const archiviValidi = computed(() => archivi.value.filter(x => !x.ignorato))
const chiaviFonte = computed(() => (entity.value?.external_ids ?? []).filter(x => x.scheme === 'source'))
const NASCOSTI = new Set(['forme', 'chiave', 'identita', 'documento'])
const attrs = computed(() => attributi(Object.fromEntries(Object.entries(entity.value?.attrs ?? {}).filter(([k]) => !NASCOSTI.has(k)))))
const vaInEsplora = computed(() => aperta('esplora') && entity.value?.kind === 'person' && !entity.value.merged_into && !entity.value.attrs.escluso_dalle_reti)
/** Correzione delle unioni della base comune: solo amministratori, non nella demo (REQ-MOD-11). */
const correggeUnioni = computed(() => !STATIC && sessione.value.amministratore)
function unioneCorretta(e: { azione: 'separa' | 'inverti'; scheda: Entity }) {
  esito.value = e.azione === 'separa' ? `«${e.scheda.label}» è di nuovo una scheda a sé.` : `«${e.scheda.label}» è ora la scheda principale.`
  if (String(e.scheda.id) === props.id) void carica()
  else void router.push({ name: 'scheda', params: { id: e.scheda.id } })
}
/** Cambio del tipo: solo amministratori, dalla scheda principale, tra persona, luogo e gruppo (REQ-MOD-12). */
const cambiaTipo = computed(() => correggeUnioni.value && !!entity.value && !entity.value.merged_into && entity.value.kind in TIPO_ENTITA)
function tipoCambiato(e: { scheda: Entity; avvisi: string[] }) {
  esito.value = [`«${e.scheda.label}» ora è ${TIPO_ENTITA[e.scheda.kind] === 'persona' ? 'una' : 'un'} ${TIPO_ENTITA[e.scheda.kind] ?? e.scheda.kind}.`, ...e.avvisi].join(' · ')
  void carica()
}
const quanteRelazioni = computed(() => { const p = profilo.value; return p ? (p.relazioni_totale ?? 0) + (p.atti_totale ?? 0) + (p.appartenenze?.filter(x => x.stato === 'attiva').length ?? 0) + (p.eventi?.length ?? 0) : 0 })
const vicini = computed(() => (profilo.value?.persone.length ?? 0) + (profilo.value?.luoghi.length ?? 0) + (profilo.value?.gruppi.length ?? 0))

// ------------------------------------------------------------------ dati
// Testata con il nome (REQ-NF-13); una scheda ricondotta a un'altra rimanda a quella come indirizzo canonico
function testataScheda(e: Entity, dest: Entity | null) {
  const tipo = TIPO_ENTITA[e.kind] ?? (e.kind === 'institution' ? tr('istituzione') : tr('scheda'))
  const chi = { nome: e.label, tipo }
  impostaTesta({
    titolo: `${e.label} (${tipo})`,
    descrizione: ['place', 'group'].includes(e.kind)
      ? tr('{nome}: {tipo} citato nelle fonti medievali. Testi, varianti del nome e legami.', chi)
      : tr('{nome}: {tipo} citata nelle fonti medievali. Testi, varianti del nome e legami.', chi),
    // le schede quasi vuote si leggono ma non si propongono ai motori: lo decide il server (REQ-NF-23)
    canonico: (dest ?? e).da_indicizzare === false ? null : dest && !dest.merged_into ? `/schede/${dest.id}` : `/schede/${e.id}`,
  })
}
/** Il riassunto della scheda sta arrivando. */
const caricoProfilo = ref(false)
const caricoMenzioni = ref(false)
const allungoMenzioni = ref(false)
// passando in fretta da una scheda all'altra, la risposta di quella lasciata non sovrascrive quella aperta
let giro = 0
let giroMenzioni = 0

/** Scheda e riassunto insieme, ciascuno mostrato appena arriva; nome e segni ci sono già se si viene dall'elenco. */
async function carica() {
  const mio = ++giro
  error.value = ''
  if (String(entity.value?.id) !== props.id) { entity.value = schedaVista(props.id); profilo.value = null; principale.value = null }
  caricoProfilo.value = true
  azzeraLinea()
  menzioniDi.value = ''
  void menzioniSeServono()
  const riassunto = get<ProfiloScheda>(`entita/${props.id}/profilo/`).catch(() => null).then(p => {
    if (mio !== giro) return
    profilo.value = p && Array.isArray(p.fonti) && p.menzioni ? p : null        // un server più vecchio non ha il profilo
    caricoProfilo.value = false
  })
  try {
    const e = await get<Entity>(`entita/${props.id}/`)
    if (mio !== giro) return
    entity.value = e
    const dest = e.merged_into ? await get<Entity>(`entita/${e.merged_into}/`).catch(() => null) : null
    if (mio !== giro) return
    principale.value = dest
    testataScheda(e, dest)
  } catch (e) {
    if (mio !== giro) return
    entity.value = null; error.value = (e as Error).message
    impostaTesta({ titolo: tr('Scheda non trovata'), canonico: null })
  }
  await riassunto
}
/** La linea del tempo di una persona (REQ-UI-11), chiesta quando si apre la panoramica e una volta sola. Se il server non
 *  la dà (uno più vecchio) la panoramica mostra le sole menzioni per anno. */
const linea = ref<LineaPersona | null>(null)
const senzaLinea = ref(false)
const conLinea = computed(() => entity.value?.kind === 'person' && !senzaLinea.value)
let giroLinea = 0
let lineaDi = ''
function azzeraLinea() { giroLinea++; lineaDi = ''; linea.value = null; senzaLinea.value = false }
async function lineaSeServe() {
  if (vista.value !== 'panoramica' || !profilo.value || entity.value?.kind !== 'person' || lineaDi === props.id) return
  const mio = ++giroLinea
  lineaDi = props.id
  const l = await get<LineaPersona>(`entita/${props.id}/linea/`).catch(() => null)
  if (mio !== giroLinea) return
  linea.value = l?.menzioni && Array.isArray(l.fatti) ? l : null
  senzaLinea.value = !linea.value
}
/** Le menzioni si chiedono quando si apre la loro sezione, e una volta sola per ogni scelta di filtri. */
const menzioniDi = ref('')
const sceltaMenzioni = computed(() => JSON.stringify([props.id, personale.value, fonte.value, forma.value]))
async function menzioniSeServono() {
  if (vista.value === 'menzioni' && menzioniDi.value !== sceltaMenzioni.value) await caricaMenzioni()
}
async function caricaMenzioni(aggiungi = false) {
  const mio = ++giroMenzioni
  menzioniDi.value = sceltaMenzioni.value
  caricoMenzioni.value = true; allungoMenzioni.value = aggiungi
  const p = aggiungi ? paginaMenzioni.value + 1 : 1
  const r = await get<Page<Menzione>>(`entita/${props.id}/menzioni/`, {
    ...(personale.value ? { vista: 'personale' } : {}), fonte: fonte.value || undefined, forma: forma.value || undefined, page: p > 1 ? p : undefined,
  }).catch(e => { if (mio === giroMenzioni) error.value = (e as Error).message; return null })
  if (mio !== giroMenzioni) return
  caricoMenzioni.value = false; allungoMenzioni.value = false
  if (!r) return
  const voci = r.results ?? []
  menzioni.value = aggiungi ? [...menzioni.value, ...voci] : voci
  contaMenzioni.value = r.count; paginaMenzioni.value = p; altreMenzioni.value = !!r.next
}
// ------------------------------------------------------------------ proporre una marcatura da una menzione (REQ-MOD-13)
// Lo stesso modulo del Lettore: si parte dal tratto marcato, lo si allarga o stringe e si sceglie la scheda giusta.
const puoProporre = computed(() => !STATIC && sessione.value.autenticato)
const proposta = ref<{ chiave: number; passo: Passo; start: number; end: number } | null>(null)
const erroreProposta = ref('')
const attesa = usaAttesa()
async function proponi(m: Menzione) {
  if (m.id === undefined || m.segmento === undefined) return
  erroreProposta.value = ''
  await attesa.durante(m.id, () => apriProposta(m))
}
async function apriProposta(m: Menzione) {
  if (m.id === undefined) return
  try {
    const passo = await get<Passo>(`segmenti/${m.segmento}/`)
    const dentro = passo.mentions.find(x => x.id === m.id)
    proposta.value = { chiave: m.id, passo, start: dentro?.start ?? m.start ?? 0, end: dentro?.end ?? m.end ?? 0 }
  } catch (e) { erroreProposta.value = (e as Error).message; proposta.value = null }
}
const menzioneDelPasso = computed(() => proposta.value?.passo.mentions.find(x => x.id === proposta.value?.chiave) ?? null)
watch(() => props.id, () => { proposta.value = null })

void caricaSessione()
void carica()
watch(() => props.id, () => {                              // un'altra scheda: i filtri e le menzioni erano della prima
  fonte.value = ''; forma.value = ''; menzioni.value = []; contaMenzioni.value = 0; altreMenzioni.value = false
  void carica()
})
watch([vista, personale, fonte, forma], () => { void menzioniSeServono() })
watch([vista, profilo, () => entity.value?.kind], () => { void lineaSeServe() })
function filtraMenzioni(campo: 'fonte' | 'forma', valore: string) {
  if (campo === 'fonte') { fonte.value = valore; forma.value = '' } else { forma.value = valore; fonte.value = '' }
  apri('menzioni')
}

// ------------------------------------------------------------------ tornare all'elenco (REQ-UI-38)
// con la ricerca e i filtri che si avevano; se l'elenco è la pagina prima di questa si torna indietro davvero, e il
// browser ritrova anche il punto in cui si era
const versoElenco = computed(() => ({ name: 'schede', query: ultimoIndirizzo() }))
function tornaAllElenco(e: MouseEvent) {
  if (e.metaKey || e.ctrlKey || e.shiftKey || e.button) return
  if (window.history.state?.back !== router.resolve(versoElenco.value).fullPath) return
  e.preventDefault()
  router.back()
}
/** Nessuna fonte in uso la cita, né lei né le sue varianti. */
const senzaMenzioni = computed(() => !!profilo.value && !profilo.value.menzioni.totale && !entity.value?.merged_into)

// ------------------------------------------------------------------ attività negli anni (date proprie dei documenti)
const serie = computed(() => {
  const s = profilo.value?.anni.serie ?? []
  if (!s.length) return []
  const mappa = new Map(s.map(x => [x.anno, x.menzioni]))
  const da = s[0].anno, a = s[s.length - 1].anno
  return Array.from({ length: a - da + 1 }, (_, i) => ({ anno: da + i, menzioni: mappa.get(da + i) ?? 0 }))
})
const massimo = computed(() => Math.max(1, ...serie.value.map(x => x.menzioni)))
const massimoFonte = computed(() => Math.max(1, ...(profilo.value?.fonti ?? []).map(x => x.n)))

// ------------------------------------------------------------------ citazione e indirizzo
const indirizzo = computed(() => { try { return window.location.href.split('?')[0] } catch { return '' } })
const citazione = computed(() => entity.value
  ? tr('«{nome}», scheda {id}, in Medieval Sources Network, a cura di {autori}, progetto CESURA, {versione}, {indirizzo} (consultata il {data}).', {
      nome: entity.value.label, id: entity.value.id, autori: CITAZIONE.autori, versione: VERSIONE_CITATA, indirizzo: indirizzo.value,
      data: new Date().toLocaleDateString(LOCALE),
    })
  : '')
async function copia(testo: string, cosa: string) {
  try { await navigator.clipboard.writeText(testo); esito.value = tr('{cosa} copiata.', { cosa }) } catch { esito.value = tr('Copia non riuscita: {0}', { 0: testo }) }
}
const inferita = (p: string) => p === 'prov-inference'
/** Il titolo del documento, se non ripete il passo (nei registri il titolo è il regesto stesso); accorciato. */
function titoloUtile(m: Menzione): string {
  const t = (m.titolo ?? '').trim()
  if (!t || m.testo.replace(/^\W+/, '').startsWith(t.slice(0, 30))) return ''
  return t.length > 70 ? `${t.slice(0, 68)}…` : t
}
const CATEGORIE: Record<string, string> = {
  parentela: tr('Parentela'), ufficio: tr('Uffici e signorie'), origine: tr('Origine'), politico: tr('politico-istituzionale'),
  feudale: tr('feudale e di dipendenza'), economico: tr('economico e patrimoniale'), ecclesiastico: tr('ecclesiastico'),
  militare: tr('militare'), conflitto: tr('giudiziario e conflittuale'), corrispondenza: tr('corrispondenza'),
  luoghi: tr('persone e luoghi'), influenza: tr('influenza (consigli, richieste, ordini)'),
  comunicazione: tr('comunicazione (lettere, ambascerie, parole)'), altro: tr('Altre'),
}
const maiuscola = (s: string) => s.charAt(0).toLocaleUpperCase(LOCALE) + s.slice(1)
const relazioniPerCategoria = computed(() => {
  const m = new Map<string, ProfiloScheda['relazioni']>()
  for (const r of profilo.value?.relazioni ?? []) m.set(r.categoria || 'altro', [...(m.get(r.categoria || 'altro') ?? []), r])
  return [...m.entries()]
})
const gruppiVicini = computed<{ titolo: string; voci: VicinoScheda[]; classe: string }[]>(() => [
  { titolo: tr('Persone'), voci: profilo.value?.persone ?? [], classe: 'person' },
  { titolo: tr('Luoghi'), voci: profilo.value?.luoghi ?? [], classe: 'place' },
  { titolo: tr('Gruppi'), voci: profilo.value?.gruppi ?? [], classe: 'group' },
].filter(g => g.voci.length))
</script>

<template>
  <p class="indietro"><RouterLink :to="versoElenco" @click.capture="tornaAllElenco"><ArrowLeft :size="16" aria-hidden="true" /> {{ tr('Schede') }}</RouterLink></p>
  <p v-if="error" class="error" role="alert">{{ error }}</p>
  <p v-if="!entity && !error" class="attesa-scheda"><Rotella :testo="tr('Carico la scheda…')" /></p>
  <template v-if="entity">
    <!-- testata del profilo -->
    <header class="profilo" :class="entity.kind">
      <span class="avatar" aria-hidden="true">{{ iniziale(entity.label) }}<component :is="ICONA_TIPO[entity.kind] ?? User" class="tipo" :size="16" /></span>
      <div class="chi">
        <h1>{{ entity.label }}</h1>
        <p class="sotto">
          <span class="tipo-chip"><component :is="ICONA_TIPO[entity.kind] ?? User" :size="14" aria-hidden="true" /> {{ TIPO_ENTITA[entity.kind] ?? entity.kind }}</span>
          <span v-if="archiviValidi.length" class="segno ok" :title="tr('Identificata in {0}', { 0: archiviValidi.map(x => x.nome).join(', ') })"><BadgeCheck :size="15" aria-hidden="true" /> {{ tr('identificata') }}</span>
          <span v-else class="segno" :title="tr('Nessun archivio di autorità: gli omonimi vanno distinti a mano')">{{ tr('non identificata') }}</span>
          <span v-if="entity.provisional" class="segno" :title="tr('Creata da un\'importazione e non ancora rivista')"><CircleDashed :size="15" aria-hidden="true" /> {{ tr('da rivedere') }}</span>
          <span v-else class="segno ok"><BadgeCheck :size="15" aria-hidden="true" /> {{ tr('rivista') }}</span>
          <span v-if="entity.attrs.escluso_dalle_reti" class="segno attenzione"><EyeOff :size="15" aria-hidden="true" /> {{ tr('esclusa dalle reti') }}</span>
          <span class="muted">{{ tr('scheda {0}', { 0: entity.id }) }}</span>
        </p>
        <SigleArchivi class="archivi" codici :ids="entity.external_ids" />
        <p v-if="forme.length" class="forme">{{ tr('Nelle fonti anche:') }}
          <button v-for="f in forme.slice(0, 6)" :key="f.forma" type="button" class="forma" :title="tr('{0} menzioni con questa forma: mostrale', { 0: f.n })"
                  @click="filtraMenzioni('forma', f.forma)">{{ f.forma }}</button><span v-if="forme.length > 6" class="muted">{{ ' ' }}{{ tr('e altre {0}', { 0: forme.length - 6 }) }}</span></p>
        <p v-if="entity.merged_into" class="avviso-blu"><GitMerge :size="15" aria-hidden="true" /> {{ tr('Variante ricondotta a') }}
          <RouterLink :to="{ name: 'scheda', params: { id: entity.merged_into } }">{{ principale?.label ?? tr('scheda {0}', { 0: entity.merged_into }) }}</RouterLink>{{ tr(': le sue menzioni contano là.') }}</p>
        <CorreggiUnione v-if="entity.merged_into && correggeUnioni" class="correggi" :variante="{ id: entity.id, label: entity.label }"
                        :principale="principale?.label ?? `scheda ${entity.merged_into}`" @fatto="unioneCorretta" />
        <CambiaTipo v-if="cambiaTipo" class="correggi" :scheda="{ id: entity.id, label: entity.label, kind: entity.kind }"
                    :varianti="profilo?.ricondotte.length ?? 0" @fatto="tipoCambiato" />
      </div>
      <div class="azioni">
        <IconaAzione v-if="vaInEsplora" :icona="Network" :testo="tr('Rete')" variante="primaria" lato="destra"
                     :etichetta="tr('Rete e cronologia intorno a {0} in Esplora', { 0: entity.label })" :to="{ name: 'esplora', query: { persona: String(entity.id) } }" />
        <IconaAzione :icona="Quote" :etichetta="tr('Copia la citazione della scheda')" lato="destra" @click="copia(citazione, tr('Citazione'))" />
        <IconaAzione :icona="Link" :etichetta="tr('Copia l\'indirizzo della scheda')" lato="destra" @click="copia(indirizzo, tr('Indirizzo'))" />
      </div>
    </header>
    <p v-if="esito" class="esito small" role="status">{{ esito }}</p>

    <p v-if="senzaMenzioni" class="avviso-blu senza"><Unlink :size="15" aria-hidden="true" /> {{ tr('Nessuna fonte in uso cita questa scheda: la fonte da cui viene è stata cancellata, scollegata o aggiornata, oppure la elenca solo nell\'indice. Non compare nell\'elenco. Se nessuna versione di nessuna fonte la cita e nessuno ci ha lavorato, la pulizia notturna la elimina.') }}</p>

    <!-- i quattro numeri -->
    <p v-if="!profilo && caricoProfilo" class="attesa-scheda"><Rotella :testo="tr('Conto menzioni, fonti e anni…')" /></p>
    <dl v-if="profilo" class="numeri">
      <div><dt>{{ tr('menzioni') }}</dt><dd>{{ n(profilo.menzioni.totale) }}</dd>
        <span v-if="profilo.menzioni.inferite" class="nota" :title="tr('Menzioni non lette nel testo ma dedotte (identificazioni della fonte o del portale)')">{{ tr('{0} inferite', { 0: n(profilo.menzioni.inferite) }) }}</span></div>
      <div><dt>{{ profilo.fonti.length === 1 ? tr('fonte') : tr('fonti') }}</dt><dd>{{ profilo.fonti.length }}</dd></div>
      <div><dt>{{ tr('anni') }}</dt><dd>{{ anniDi(profilo.anni) || '–' }}</dd>
        <span v-if="profilo.anni.senza_data" class="nota">{{ tr('{0} senza data', { 0: n(profilo.anni.senza_data) }) }}</span></div>
      <div><dt>{{ tr('citata con') }}</dt><dd>{{ vicini }}</dd><span class="nota">{{ tr('persone, luoghi, gruppi') }}</span></div>
    </dl>

    <!-- schede -->
    <div class="schede" role="tablist" :aria-label="tr('Sezioni della scheda')">
      <button v-for="(v, i) in VISTE" :id="`scheda-${v.id}`" :key="v.id" type="button" role="tab" :aria-selected="vista === v.id"
              :aria-controls="`pannello-${v.id}`" :tabindex="vista === v.id ? 0 : -1" :title="v.nome" @click="apri(v.id)" @keydown="tasti($event, i)">
        <component :is="v.icona" :size="17" aria-hidden="true" /><span class="etichetta">{{ v.nome }}</span>
        <span v-if="v.id === 'menzioni' && profilo" class="n">{{ n(profilo.menzioni.totale) }}</span>
        <span v-if="v.id === 'relazioni' && quanteRelazioni" class="n">{{ quanteRelazioni }}</span>
        <span v-if="v.id === 'archivi' && archiviValidi.length" class="n">{{ archiviValidi.length }}</span>
      </button>
    </div>

    <section :id="`pannello-${vista}`" role="tabpanel" :aria-labelledby="`scheda-${vista}`" class="pannello">
      <!-- Panoramica -->
      <template v-if="vista === 'panoramica'">
        <template v-if="!profilo && caricoProfilo" />
        <p v-else-if="!profilo" class="muted">{{ tr('Il riassunto della scheda non è disponibile.') }}</p>
        <div v-else class="griglia">
          <LineaVita v-if="conLinea" class="largo" :linea="linea" />
          <section v-else class="card">
            <h2>{{ tr('Negli anni') }}</h2>
            <template v-if="serie.length">
              <svg class="barre" :viewBox="`0 0 ${serie.length * 10} 40`" preserveAspectRatio="none" role="img"
                   :aria-label="tr('Menzioni per anno dal {0} al {1}', { 0: serie[0].anno, 1: serie[serie.length - 1].anno })">
                <rect v-for="(x, i) in serie" :key="x.anno" :x="i * 10 + 1" :width="8" :y="40 - (x.menzioni / massimo) * 38" :height="(x.menzioni / massimo) * 38">
                  <title>{{ tr('{0}: {1} menzioni', { 0: x.anno, 1: n(x.menzioni) }) }}</title></rect>
              </svg>
              <p class="asse"><span>{{ serie[0].anno }}</span><span>{{ serie[serie.length - 1].anno }}</span></p>
            </template>
            <p class="muted small">{{ serie.length ? tr('Menzioni per anno, dalle date proprie dei documenti; un atto datato a più anni pesa per la sua parte.') : tr('Nessuna menzione in documenti datati: nelle cronache il tempo è l\'ordine del racconto.') }}
              <template v-if="profilo.anni.senza_data && serie.length">{{ ' ' }}{{ tr('{0} menzioni sono in documenti senza data.', { 0: n(profilo.anni.senza_data) }) }}</template></p>
          </section>

          <section class="card" :class="{ largo: conLinea }">
            <h2>{{ tr('Nelle fonti') }}</h2>
            <ul class="fonti">
              <li v-for="x in profilo.fonti" :key="x.versione">
                <button type="button" class="link" :title="tr('Mostra le menzioni in {0}', { 0: x.titolo })" @click="filtraMenzioni('fonte', String(x.id))">{{ x.titolo }}</button>
                <span class="barra" aria-hidden="true"><span :style="{ width: `${(x.n / massimoFonte) * 100}%` }"></span></span>
                <span class="num">{{ n(x.n) }}</span>
              </li>
            </ul>
            <p v-if="!profilo.fonti.length" class="muted small">{{ tr('Nessuna menzione nelle versioni in uso.') }}</p>
          </section>

          <section class="card largo">
            <h2>{{ tr('Citata con') }}</h2>
            <p class="muted small">{{ tr('Nominati negli stessi passi, con il numero di passi in comune. Non vuol dire che si conoscessero: l\'autore può nominarli insieme per molte ragioni.') }}</p>
            <div v-for="g in gruppiVicini" :key="g.titolo" class="vicini">
              <h3>{{ g.titolo }}</h3>
              <ul>
                <li v-for="v in g.voci" :key="v.id"><RouterLink :to="{ name: 'scheda', params: { id: v.id } }" class="persona-chip" :class="g.classe">
                  <span class="mini" aria-hidden="true">{{ iniziale(v.label) }}</span>{{ v.label }} <span class="n">{{ v.n }}</span></RouterLink></li>
              </ul>
            </div>
            <p v-if="!gruppiVicini.length" class="muted small">{{ tr('Non compare mai con altri nello stesso passo.') }}</p>
          </section>

          <section v-if="profilo.relazioni.length" class="card">
            <h2>{{ tr('Relazioni') }}</h2>
            <ul class="relazioni">
              <li v-for="r in profilo.relazioni.slice(0, 5)" :key="r.id">{{ r.lettura }}
                <RouterLink v-if="r.altro" :to="{ name: 'scheda', params: { id: r.altro.id } }">{{ r.altro.label }}</RouterLink>
                <Sparkles v-if="inferita(r.provenienza)" :size="13" class="inferita" :aria-label="tr('inferita')" /></li>
            </ul>
            <button v-if="profilo.relazioni_totale > 5" type="button" class="link small" @click="apri('relazioni')">{{ tr('Tutte le {0} relazioni', { 0: profilo.relazioni_totale }) }}</button>
          </section>

          <section v-if="profilo.titoli?.length" class="card">
            <h2>{{ tr('Titoli e uffici nelle fonti') }}</h2>
            <p class="muted small">{{ tr('Come la chiamano i passi, senza dire dove. Quelli con') }} <Sparkles :size="13" :aria-label="tr('la stella')" /> {{ tr('sono inferenze da verificare.') }}</p>
            <ul class="relazioni titoli">
              <li v-for="t in profilo.titoli" :key="t.valore">{{ t.etichetta }}
                <span class="muted small">· {{ t.documenti === 1 ? tr('1 documento') : tr('{0} documenti', { 0: n(t.documenti) }) }}<template v-if="anniDi(t)"> · {{ anniDi(t) }}</template></span>
                <Sparkles v-if="!t.convalidato && inferita(t.provenienza)" :size="13" class="inferita" :aria-label="tr('inferita')" />
                <RouterLink v-if="aperta('lettore')" class="small" :to="{ name: 'lettore', params: { version: t.versione }, query: { documento: String(t.documento) } }">{{ t.fonte }}</RouterLink>
                <span v-else class="small muted">{{ t.fonte }}</span></li>
            </ul>
          </section>

          <section v-if="profilo.accettati?.length && !conLinea" class="card">
            <h2>{{ tr('Cariche ed eventi') }}</h2>
            <p class="muted small">{{ tr('Da archivi esterni, accettati da un amministratore: non vengono da un passo delle fonti del portale.') }}</p>
            <ul class="relazioni">
              <li v-for="d in profilo.accettati" :key="d.id">{{ d.etichetta }}<template v-if="periodoEsterno(d.tempo)"> · {{ periodoEsterno(d.tempo) }}</template>
                · <a class="small" :href="urlArchivio(d.archivio, d.elemento)" rel="noopener" target="_blank">{{ NOMI_ARCHIVIO[d.archivio] ?? d.archivio }}</a></li>
            </ul>
          </section>

          <section v-if="attrs.length || entity.latitude != null" class="card">
            <h2>{{ tr('Attributi') }}</h2>
            <dl class="attributi">
              <template v-for="[k, v] in attrs" :key="k"><dt>{{ k }}</dt><dd>{{ v }}</dd></template>
              <template v-if="entity.latitude != null && entity.longitude != null"><dt>{{ tr('coordinate') }}</dt><dd>{{ entity.latitude }}, {{ entity.longitude }}</dd></template>
            </dl>
          </section>
        </div>
      </template>

      <!-- Menzioni: parola chiave nel contesto -->
      <template v-else-if="vista === 'menzioni'">
        <div class="filtri">
          <label class="chip"><BookOpen :size="15" aria-hidden="true" /><span class="sr-only">{{ tr('Fonte') }}</span>
            <select v-model="fonte" :aria-label="tr('Fonte')" :aria-busy="caricoProfilo"><option value="">{{ tr('tutte le fonti') }}</option>
              <option v-for="x in profilo?.fonti ?? []" :key="x.versione" :value="String(x.id)">{{ x.titolo }} ({{ n(x.n) }})</option></select></label>
          <label class="chip"><Quote :size="15" aria-hidden="true" /><span class="sr-only">{{ tr('Forma') }}</span>
            <select v-model="forma" :aria-label="tr('Forma del nome')" :aria-busy="caricoProfilo"><option value="">{{ tr('tutte le forme') }}</option>
              <option v-for="x in profilo?.forme ?? []" :key="x.forma" :value="x.forma">{{ x.forma }} ({{ n(x.n) }})</option></select></label>
          <button v-if="fonte || forma" type="button" class="togli" @click="fonte = ''; forma = ''"><X :size="14" aria-hidden="true" /> {{ tr('Togli i filtri') }}</button>
          <label v-if="!STATIC && sessione.autenticato" class="check"><input v-model="personale" type="checkbox" /> <span>{{ tr('comprese le schede che ho ricondotto a questa') }}</span></label>
          <span v-if="!caricoMenzioni || menzioni.length" class="muted small conto" role="status">{{ n(contaMenzioni) }} {{ contaMenzioni === 1 ? tr('menzione') : tr('menzioni') }}</span>
        </div>
        <p v-if="caricoMenzioni && !menzioni.length" class="attesa-scheda"><Rotella :testo="tr('Carico le menzioni…')" /></p>
        <div class="attende" :aria-busy="caricoMenzioni && !allungoMenzioni && !!menzioni.length">
        <ol class="feed">
          <li v-for="(m, i) in menzioni" :key="i" class="voce">
            <p class="capo">
              <span class="fonte-chip"><BookOpen :size="13" aria-hidden="true" /> {{ m.fonte }}</span>
              <span v-if="titoloUtile(m)" class="muted">{{ titoloUtile(m) }}</span>
              <span v-if="m.data" class="muted">· {{ m.data.slice(0, 4) }}</span>
            </p>
            <blockquote class="kwic"><template v-for="(p, j) in evidenzia(m.testo, m.surface)" :key="j"><mark v-if="p.m">{{ p.t }}</mark><template v-else>{{ p.t }}</template></template></blockquote>
            <p class="piede">
              <span :class="{ inferita: inferita(m.provenance) }" :title="PROVENIENZA[m.provenance] ?? m.provenance">
                <component :is="inferita(m.provenance) ? Sparkles : FileText" :size="13" aria-hidden="true" /> {{ PROVENIENZA[m.provenance] ?? m.provenance }}</span>
              <span class="muted">{{ tr('forma «{0}»', { 0: m.surface }) }}</span>
              <button v-if="puoProporre && m.id !== undefined && proposta?.chiave !== m.id" type="button" class="link correggi" :aria-busy="attesa.di(m.id)" :disabled="attesa.di(m.id)"
                      @click="proponi(m)">{{ tr('Proponi una correzione') }}</button>
              <RouterLink v-if="aperta('lettore')" class="apri" :to="{ name: 'lettore', params: { version: m.versione }, query: m.documento ? { documento: String(m.documento) } : {} }">
                {{ tr('Apri nel testo') }} <ArrowUpRight :size="14" aria-hidden="true" /></RouterLink>
            </p>
            <ProponiCitazione v-if="proposta && proposta.chiave === m.id" :segmento="proposta.passo" :start="proposta.start"
                              :end="proposta.end" :menzione="menzioneDelPasso" @chiudi="proposta = null" />
          </li>
        </ol>
        </div>
        <p v-if="erroreProposta" class="error">{{ erroreProposta }}</p>
        <p v-if="!menzioni.length && !caricoMenzioni" class="muted">{{ tr('Nessuna menzione con queste scelte.') }}</p>
        <p v-if="altreMenzioni" class="altre"><button type="button" class="secondary" :disabled="caricoMenzioni" :aria-busy="allungoMenzioni" @click="caricaMenzioni(true)">{{ tr('Mostra altre') }}
          <span class="muted">{{ tr('· ne restano {0}', { 0: n(contaMenzioni - menzioni.length) }) }}</span></button></p>
      </template>

      <!-- Relazioni -->
      <template v-else-if="vista === 'relazioni'">
        <p class="muted small">{{ tr('Relazioni lette nelle formule dei testi («fratello di», «castellano di»…) dal modulo delle relazioni, oppure dichiarate dalla fonte. Quelle con') }}
          <Sparkles :size="13" :aria-label="tr('la stella')" /> {{ tr('sono inferenze da verificare.') }}</p>
        <AppartenenzeScheda v-if="profilo?.appartenenze && entity.kind !== 'place'" :scheda="entity" :voci="profilo.appartenenze" @cambiate="carica" />
        <EventiScheda v-if="profilo?.eventi" :scheda="entity" :voci="profilo.eventi" @cambiati="carica" />
        <section v-for="[cat, voci] in relazioniPerCategoria" :key="cat" class="card">
          <h2>{{ maiuscola(CATEGORIE[cat] ?? cat) }}</h2>
          <ul class="relazioni lunga">
            <li v-for="r in voci" :key="r.id">
              <span class="lettura">{{ r.lettura }}</span>
              <RouterLink v-if="r.altro" :to="{ name: 'scheda', params: { id: r.altro.id } }">{{ r.altro.label }}</RouterLink>
              <span v-if="r.azione" class="small">· {{ testoAzione(r.azione) }}</span>
              <span class="muted small">· {{ tr(r.stato) }}<template v-if="inferita(r.provenienza)"> · <Sparkles :size="13" class="inferita" aria-hidden="true" /> {{ tr('inferita') }}</template></span>
              <span v-if="!aperta('lettore')" class="small muted">{{ r.fonte }}</span>
              <RouterLink v-else class="apri small" :to="{ name: 'lettore', params: { version: r.versione }, query: { documento: String(r.documento) } }">{{ r.fonte }} <ArrowUpRight :size="13" aria-hidden="true" /></RouterLink>
              <TreDate v-if="r.date" :date="r.date" />
            </li>
          </ul>
        </section>
        <section v-if="profilo?.atti?.length" class="card">
          <h2>{{ tr('Partecipazione agli atti') }}</h2>
          <ul class="relazioni lunga">
            <li v-for="x in profilo.atti" :key="x.id">
              <span class="lettura">{{ x.etichetta }}</span>
              <RouterLink v-if="aperta('lettore')" :to="{ name: 'lettore', params: { version: x.versione }, query: { documento: String(x.documento) } }">{{ x.atto }}</RouterLink><span v-else>{{ x.atto }}</span>
              <span class="muted small"><template v-if="anniDi(x)">{{ `${anniDi(x)} · ` }}</template>{{ tr(x.stato) }}<template v-if="inferita(x.provenienza)"> · <Sparkles :size="13" class="inferita" aria-hidden="true" /> {{ tr('inferita') }}</template> · {{ x.fonte }}</span>
            </li>
          </ul>
          <p v-if="(profilo.atti_totale ?? 0) > profilo.atti.length" class="muted small">{{ tr('Si mostrano i primi {0} atti di {1}.', { 0: profilo.atti.length, 1: profilo.atti_totale ?? 0 }) }}</p>
        </section>
        <p v-if="!profilo && caricoProfilo"><Rotella :testo="tr('Carico le relazioni…')" /></p>
        <p v-else-if="!profilo?.relazioni.length" class="muted">{{ tr('Nessuna relazione letta nelle fonti per questa scheda.') }}</p>
        <p v-else-if="profilo.relazioni_totale > profilo.relazioni.length" class="muted small">{{ tr('Si mostrano le prime {0} di {1}.', { 0: profilo.relazioni.length, 1: profilo.relazioni_totale }) }}</p>
      </template>

      <!-- Archivi esterni -->
      <template v-else-if="vista === 'archivi'">
        <section class="card">
          <h2>{{ tr('Identificatori') }}</h2>
          <ul v-if="archivi.length" class="identificatori">
            <li v-for="x in archivi" :key="x.archivio + x.codice" :class="{ ignorato: x.ignorato }">
              <abbr class="sigla" :title="x.nome">{{ x.sigla }}</abbr>
              <strong>{{ x.nome }}</strong>
              <a v-if="x.url" :href="x.url" rel="noopener" target="_blank" :title="tr('Si apre in una nuova finestra')">{{ x.codice }} <ExternalLink :size="13" aria-hidden="true" /></a>
              <span v-else>{{ x.codice }}</span>
              <span class="muted small note"><template v-if="x.archivio === 'norman-sicily'">{{ tr('riconosciuta dall\'identificativo Wikidata') }}</template><template
                v-if="x.cert && x.cert !== 'high'"><template v-if="x.archivio === 'norman-sicily'"> · </template>{{ tr('certezza {0}', { 0: CERTEZZA[x.cert] ?? x.cert }) }}</template>
                <span v-if="x.ignorato" class="tag critico">{{ tr('ignorato dopo la validazione') }}</span></span>
            </li>
          </ul>
          <p v-else class="muted small">{{ tr('Nessun archivio di autorità collegato.') }}</p>
          <details v-if="chiaviFonte.length" class="small"><summary>{{ tr('Chiavi nella fonte ({0})', { 0: chiaviFonte.length }) }}</summary>
            <ul><li v-for="x in chiaviFonte" :key="x.value"><code>{{ x.value }}</code></li></ul></details>
        </section>
        <DatiWikidata v-if="entity.kind === 'person' || entity.kind === 'place'" :entita="entity.id" @deciso="azzeraLinea" />
        <PresenzeRegesta v-if="entity.kind === 'person'" :entita="entity.id" />
      </template>

      <!-- Decisioni -->
      <template v-else>
        <CosaPuoiFare sezione="scheda" :voci="PERMESSI_SCHEDA" />
        <section v-if="profilo?.ricondotte.length" class="card varianti">
          <h2>{{ tr('Varianti ricondotte a questa scheda ({0})', { 0: profilo.ricondotte.length }) }}</h2>
          <p class="muted small">{{ tr('Le loro menzioni contano qui.') }}<template v-if="correggeUnioni"> Se un'unione è sbagliata, o è nel verso sbagliato, si corregge da qui, con il motivo.</template></p>
          <ul>
            <li v-for="v in profilo.ricondotte" :key="v.id">
              <RouterLink :to="{ name: 'scheda', params: { id: v.id } }">{{ v.label }}</RouterLink>
              <CorreggiUnione v-if="correggeUnioni" :variante="v" :principale="entity.label" @fatto="unioneCorretta" />
            </li>
          </ul>
        </section>
        <DecisioniScheda :entity="entity" @cambiate="carica" />
      </template>
    </section>
  </template>
</template>

<style scoped>
.attesa-scheda { max-width: none; margin: 1.2rem 0; text-align: center; }
.avviso-blu.senza { margin: .8rem 0 0; max-width: none; flex-wrap: nowrap; }
.senza svg { flex: none; }
.indietro { margin: 0 0 .5rem; font-size: .9rem; }
.indietro a { display: inline-flex; align-items: center; gap: .25rem; text-decoration: none; }
.profilo { display: grid; grid-template-columns: auto minmax(0, 1fr) auto; gap: 1rem; align-items: start; background: var(--surface);
  border: 1px solid var(--line); border-radius: 12px; padding: 1.1rem 1.2rem; }
.avatar { position: relative; width: 4.6rem; height: 4.6rem; border-radius: 50%; display: grid; place-items: center;
  font-family: var(--font-display); font-weight: 700; font-size: 2.1rem; background: var(--pers-bg); color: var(--pers); }
.place .avatar { background: var(--place-bg); color: var(--place); }
.group .avatar { background: color-mix(in srgb, var(--group) 18%, var(--surface)); color: var(--group); }
.avatar .tipo { position: absolute; right: 0; bottom: 0; background: var(--surface); border: 1px solid var(--line); border-radius: 50%; padding: 3px; box-sizing: content-box; }
.chi h1 { margin: 0 0 .25rem; line-height: 1.15; overflow-wrap: anywhere; }
.sotto { display: flex; flex-wrap: wrap; align-items: center; gap: .3rem .7rem; margin: 0; font-size: .88rem; }
.tipo-chip { display: inline-flex; align-items: center; gap: .25rem; background: var(--highlight); border-radius: 999px; padding: .05rem .55rem; }
.segno { display: inline-flex; align-items: center; gap: .2rem; color: var(--muted); }
.segno.ok { color: var(--ok); }
.segno.attenzione { color: var(--warn); }
.forme { margin: .5rem 0 0; font-size: .88rem; color: var(--muted); display: flex; flex-wrap: wrap; gap: .3rem; align-items: center; }
.forma { border: 1px dashed var(--line); background: transparent; border-radius: 999px; padding: .05rem .55rem; font: inherit; font-style: italic; color: var(--ink); cursor: pointer; }
.forma:hover { border-color: var(--accent); color: var(--accent); }
.avviso-blu { display: flex; align-items: center; gap: .3rem; flex-wrap: wrap; background: var(--place-bg); border-radius: 6px; padding: .35rem .6rem; margin: .5rem 0 0; font-size: .88rem; }
.azioni { display: flex; gap: .3rem; align-items: center; flex-wrap: wrap; justify-content: flex-end; }
.esito { margin: .4rem 0 0; color: var(--ok); }
.numeri { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: .6rem; margin: .8rem 0; }
.numeri > div { background: var(--surface); border: 1px solid var(--line); border-radius: 10px; padding: .55rem .8rem; display: flex; flex-direction: column; }
.numeri dt { order: 2; color: var(--muted); font-size: .8rem; }
.numeri dd { order: 1; margin: 0; font-family: var(--font-data); font-size: 1.35rem; line-height: 1.2; }
.numeri .nota { order: 3; font-size: .72rem; color: var(--muted); }
.schede { display: flex; gap: .2rem; border-bottom: 1px solid var(--line); overflow-x: auto; }
.schede button { display: inline-flex; align-items: center; gap: .35rem; border: 0; border-bottom: 3px solid transparent; background: transparent;
  color: var(--muted); padding: .5rem .8rem; font: inherit; cursor: pointer; white-space: nowrap; }
.schede button[aria-selected='true'] { color: var(--ink); border-bottom-color: var(--rubric); font-weight: 700; }
.schede button:hover { color: var(--ink); }
.schede .n { font-family: var(--font-data); font-size: .75rem; background: var(--highlight); border-radius: 999px; padding: 0 .4rem; }
.pannello { padding-top: .9rem; }
.griglia { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: .8rem; }
.griglia .card { margin: 0; }
.griglia .largo { grid-column: 1 / -1; }
.card h2 { font-size: 1.05rem; margin: 0 0 .5rem; }
.vicini h3 { font-size: .85rem; color: var(--muted); margin: .6rem 0 .3rem; font-family: var(--font-body); }
.vicini ul { list-style: none; margin: 0; padding: 0; display: flex; flex-wrap: wrap; gap: .35rem; }
.persona-chip { display: inline-flex; align-items: center; gap: .35rem; border: 1px solid var(--line); border-radius: 999px; padding: .15rem .6rem .15rem .2rem;
  text-decoration: none; color: var(--ink); font-size: .88rem; background: var(--surface); }
.persona-chip:hover { border-color: var(--accent); }
.mini { width: 1.5rem; height: 1.5rem; border-radius: 50%; display: grid; place-items: center; font-size: .78rem; font-weight: 700; background: var(--pers-bg); color: var(--pers); }
.persona-chip.place .mini { background: var(--place-bg); color: var(--place); }
.persona-chip.group .mini { background: color-mix(in srgb, var(--group) 18%, var(--surface)); color: var(--group); }
.persona-chip .n, .num { font-family: var(--font-data); font-size: .75rem; color: var(--muted); }
.barre { width: 100%; height: 70px; display: block; }
.barre rect { fill: var(--accent); }
.asse { display: flex; justify-content: space-between; margin: .1rem 0 .3rem; font-size: .75rem; color: var(--muted); font-family: var(--font-data); }
.fonti { list-style: none; margin: 0; padding: 0; display: grid; gap: .35rem; }
.fonti li { display: grid; grid-template-columns: minmax(0, 1.4fr) minmax(0, 1fr) auto; gap: .5rem; align-items: center; font-size: .9rem; }
.fonti .barra { height: 6px; background: var(--highlight); border-radius: 3px; overflow: hidden; }
.fonti .barra span { display: block; height: 100%; background: var(--accent); }
.relazioni { margin: 0; padding-left: 1.1rem; font-size: .92rem; display: grid; gap: .2rem; }
.relazioni.titoli li > * + * { margin-left: .35rem; }
.relazioni.lunga { list-style: none; padding: 0; gap: .45rem; }
.relazioni.lunga li { display: flex; flex-wrap: wrap; gap: .4rem; align-items: baseline; }
.lettura { color: var(--muted); }
.inferita { color: var(--warn); }
.attributi { display: grid; grid-template-columns: max-content 1fr; gap: .2rem .8rem; margin: 0; font-size: .9rem; }
.attributi dt { color: var(--muted); }
.attributi dd { margin: 0; overflow-wrap: anywhere; }
.filtri { display: flex; flex-wrap: wrap; gap: .4rem; align-items: center; margin-bottom: .8rem; }
.chip { display: inline-flex; flex-direction: row; margin: 0; align-items: center; gap: .3rem; border: 1px solid var(--line); border-radius: 999px; padding: .1rem .3rem .1rem .6rem; background: var(--surface); font-size: .85rem; }
.chip select { border: 0; background-color: transparent; font: inherit; color: inherit; max-width: 15rem; min-height: 0; }
.chip select[aria-busy='true'] { padding-right: 2.6rem; background-position: right 1.4rem center; }
.togli { display: inline-flex; align-items: center; gap: .2rem; border: 0; background: none; color: var(--link); cursor: pointer; font: inherit; font-size: .85rem; }
.conto { margin-left: auto; }
.check { flex-direction: row; align-items: center; gap: .35rem; font-size: .85rem; }
.feed { list-style: none; margin: 0; padding: 0; display: grid; gap: .6rem; max-width: 62rem; }
.feed p, .feed blockquote { max-width: none; }
.voce { max-width: none; background: var(--surface); border: 1px solid var(--line); border-radius: 10px; padding: .65rem .85rem; }
.capo { margin: 0 0 .3rem; display: flex; flex-wrap: wrap; gap: .45rem; align-items: center; font-size: .82rem; }
.fonte-chip { display: inline-flex; align-items: center; gap: .25rem; background: var(--highlight); border-radius: 4px; padding: .05rem .45rem; }
.kwic { margin: 0; font-family: var(--font-text, var(--font-body)); line-height: 1.55; border-left: 3px solid var(--line); padding-left: .7rem; overflow-wrap: anywhere; }
.kwic mark { background: var(--pers-bg); color: inherit; border-bottom: 2px solid var(--pers); padding: 0 .1rem; }
.piede { margin: .4rem 0 0; display: flex; flex-wrap: wrap; gap: .3rem .8rem; align-items: center; font-size: .78rem; color: var(--muted); }
.piede > span { display: inline-flex; align-items: center; gap: .2rem; }
.apri { display: inline-flex; align-items: center; gap: .15rem; margin-left: auto; }
.correggi { margin-left: auto; font-size: inherit; }
.correggi + .apri { margin-left: 0; }
.voce > .proponi { margin-top: .6rem; }
.altre { text-align: center; }
.link { background: none; border: 0; padding: 0; color: var(--link); cursor: pointer; font: inherit; text-align: left; }
.link:hover { text-decoration: underline; }
.archivi { margin-top: .5rem; }
.identificatori { list-style: none; margin: 0 0 .6rem; padding: 0; }
.identificatori li { display: grid; grid-template-columns: 3rem 12rem 10rem minmax(0, 1fr); gap: .2rem .7rem; align-items: baseline; max-width: none;
  padding: .35rem 0; border-bottom: 1px solid var(--line); }
.identificatori li:last-child { border-bottom: 0; }
.identificatori a { display: inline-flex; align-items: center; gap: .25rem; font-family: var(--font-data); font-size: .9rem; }
.identificatori .sigla { font-family: var(--font-data); font-weight: 700; font-size: .78rem; color: var(--muted); text-decoration: none; }
.ignorato > :not(.note) { opacity: .6; }
.small { font-size: .82rem; }
.correggi { margin-top: .5rem; }
.varianti ul { list-style: none; margin: 0; padding: 0; display: grid; gap: .6rem; }
.varianti li { display: grid; gap: .3rem; max-width: none; }
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
@media (max-width: 760px) {
  .profilo { grid-template-columns: auto minmax(0, 1fr); }
  .profilo .azioni { grid-column: 1 / -1; justify-content: flex-start; }
  .avatar { width: 3.6rem; height: 3.6rem; font-size: 1.6rem; }
  .numeri { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .griglia { grid-template-columns: minmax(0, 1fr); }
  .identificatori li { grid-template-columns: 3rem minmax(0, 1fr) auto; }
  .identificatori .note { grid-column: 2 / -1; }
  .identificatori .note:empty { display: none; }
  .schede .etichetta { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
  .schede button { padding: .5rem .7rem; }
}
</style>
