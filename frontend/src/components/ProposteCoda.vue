<!-- La casella delle proposte (REQ-UI-36): proposte e relazioni in un posto solo, usate come un'applicazione.
     - Elenco a sinistra e dettaglio a destra, come una casella di posta; sul telefono il dettaglio copre l'elenco e
       «← Elenco» torna indietro. La casella occupa l'altezza che resta nello schermo e i due lati scorrono da soli.
     - Filtri comuni: tipo (con i numeri), stato, testo, scheda (come proposta, come bersaglio o entrambe), fonte e,
       per le relazioni, livello, tipo (uno generale comprende i più specifici, REQ-MOD-05) e origine, per gli archivi esterni il tipo di dato. Un filtro che non vale per un tipo lo esclude, e il tipo si spegne.
       Tutto sta nell'indirizzo, così si torna e si condivide.
     - Tasti: J/K scorrono, X sceglie, A accetta, R rifiuta, C corregge (relazioni, partecipazioni, titoli e date), / cerca, ? mostra i tasti,
       Esc annulla. Dopo una decisione si passa da soli alla voce seguente.
     - Più voci, anche di tipi diversi (Maiuscolo per un intervallo), o «tutte quelle dei filtri»: prima l'anteprima
       per tipo di che cosa si decide e che cosa si salta, poi la conferma (come REQ-UI-35).
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later -->
<script setup lang="ts">
import { ArrowDownUp, ArrowLeft, Inbox, Keyboard, Search, X } from 'lucide-vue-next'
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  ORIGINI_RELAZIONE, elimina, get, post, type DataCorretta, type EsitoCoda, type EsitoVoce, type PaginaCoda, type SchedaBreve, type Source,
  type TipoVoce, type Vocabolario, type VoceCoda,
} from '../api'
import { DAL_PASSO, DATI_ESTERNI, EFFETTI, NOME_TIPO, TIPI_VOCE, aggiornaDaDecidere, fatto, motivazioneNecessaria, titoloVoce, verbi } from '../proposte'
import { sessione } from '../sessione'
import { inGerarchia, rientrato } from '../tipi-relazione'
import Rotella from './Rotella.vue'
import VoceProposta from './VoceProposta.vue'

const QUANTE = 40
const route = useRoute()
const router = useRouter()
const amministratore = computed(() => !!sessione.value.amministratore)

// ------------------------------------------------------------------ filtri, nell'indirizzo
const q = (k: string) => (typeof route.query[k] === 'string' ? (route.query[k] as string) : '')
const filtri = computed(() => ({
  tipi: q('tipi'), stato: route.query.stato === undefined ? (amministratore.value ? 'attesa' : 'tutte') : q('stato'),
  q: q('q'), scheda: q('entita'), ruolo: q('ruolo') || 'entrambe', fonte: q('fonte'), livello: q('livello'), tipoRelazione: q('tipo_relazione'),
  origine: q('origine'), dato: q('dato'), ordine: q('ordine') || 'vecchie',
}))
const tipiScelti = computed(() => new Set(filtri.value.tipi.split(',').filter(Boolean) as TipoVoce[]))
function imposta(cambi: Record<string, string | undefined>) {
  const query: Record<string, string> = {}
  for (const [k, v] of Object.entries(route.query)) if (typeof v === 'string') query[k] = v
  for (const [k, v] of Object.entries(cambi)) { if (v === undefined || v === '') delete query[k]; else query[k] = v }
  delete query.voce
  void router.replace({ query })
}
function alternaTipo(t: TipoVoce | null) {
  if (t === null) return imposta({ tipi: undefined })
  const s = new Set(tipiScelti.value)
  if (s.has(t)) s.delete(t); else s.add(t)
  imposta({ tipi: TIPI_VOCE.map(x => x.tipo).filter(x => s.has(x)).join(',') || undefined })
}
const schedaNome = computed(() => q('entita_nome') || `scheda ${filtri.value.scheda}`)
function scegliScheda(s: SchedaBreve) { imposta({ entita: String(s.id), entita_nome: s.label, ruolo: undefined }) }
const filtriAccesi = computed(() => !!(filtri.value.tipi || filtri.value.q || filtri.value.scheda || filtri.value.fonte
  || filtri.value.livello || filtri.value.tipoRelazione || filtri.value.origine || filtri.value.dato))
function azzera() {
  imposta({ tipi: undefined, q: undefined, entita: undefined, entita_nome: undefined, ruolo: undefined, fonte: undefined,
    livello: undefined, tipo_relazione: undefined, origine: undefined, dato: undefined })
  testo.value = ''
}
const conArchivi = computed(() => amministratore.value && (!tipiScelti.value.size || tipiScelti.value.has('wikidata')))
const conRelazioni = computed(() => amministratore.value && (!tipiScelti.value.size || tipiScelti.value.has('relazione')))

// la ricerca si scrive qui e va nell'indirizzo poco dopo
const testo = ref(filtri.value.q)
let attesa: ReturnType<typeof setTimeout> | null = null
watch(testo, t => { if (attesa) clearTimeout(attesa); attesa = setTimeout(() => imposta({ q: t.trim() || undefined }), 300) })
watch(() => filtri.value.q, t => { if (t !== testo.value.trim()) testo.value = t })

// ------------------------------------------------------------------ elenco
const voci = ref<VoceCoda[]>([])
const totale = ref(0)
const perTipo = ref<PaginaCoda['per_tipo']>({})
const caricando = ref(false)
/** l'elenco si rifà da capo (filtri cambiati): si vela; «Altre…» invece aggiunge in fondo */
const daCapo = ref(false)
const errore = ref('')
const parametri = computed(() => {
  const f = filtri.value
  return { tipi: f.tipi, stato: f.stato, q: f.q, scheda: f.scheda, ruolo: f.scheda ? f.ruolo : '', fonte: f.fonte,
    livello: f.livello, tipo_relazione: f.tipoRelazione, origine: f.origine, dato: f.dato, ordine: f.ordine }
})
let richiesta = 0
async function carica(da = 0) {
  const mia = ++richiesta
  caricando.value = true; daCapo.value = !da
  errore.value = ''
  try {
    const r = await get<PaginaCoda>('proposte/coda/', { ...parametri.value, inizio: da, quante: QUANTE })
    if (mia !== richiesta) return
    voci.value = da ? [...voci.value, ...r.risultati.filter(v => !voci.value.some(x => x.voce === v.voce))] : r.risultati
    totale.value = r.totale
    perTipo.value = r.per_tipo
    if (!da) apriPrimaSeLargo()
    void nextTick(misura)
  } catch (e) { if (mia === richiesta) errore.value = (e as Error).message } finally { if (mia === richiesta) caricando.value = false }
}
// solo quando i filtri cambiano davvero: aprire una voce cambia l'indirizzo ma non l'elenco
watch(() => JSON.stringify(parametri.value), () => { scelte.value = new Set(); tutteDeiFiltri.value = false; anteprima.value = null; void carica() })

const totaleTipi = computed(() => Object.values(perTipo.value).reduce((a, b) => a + (b ?? 0), 0))
const STATI = [['attesa', 'Da decidere'], ['accettata', 'Accettate'], ['rifiutata', 'Rifiutate'], ['tutte', 'Tutte']] as const

// ------------------------------------------------------------------ voce aperta
const apertaChiave = computed(() => q('voce'))
const aperta = computed(() => voci.value.find(v => v.voce === apertaChiave.value) ?? null)
const indiceAperta = computed(() => voci.value.findIndex(v => v.voce === apertaChiave.value))
const largo = ref(true)
function apri(v: VoceCoda | undefined, fuoco = false) {
  if (!v) return
  void router.replace({ query: { ...route.query, voce: v.voce } })
  erroreVoce.value = ''
  if (fuoco) void nextTick(() => document.getElementById(`riga-${v.voce}`)?.focus())
  void nextTick(() => {
    if (largo.value) document.getElementById(`riga-${v.voce}`)?.scrollIntoView?.({ block: 'nearest' })
    // sul telefono il dettaglio prende il posto dell'elenco: lo si porta in cima allo schermo
    else casella.value?.scrollIntoView?.({ block: 'start' })
  })
}
function chiudi() {
  const prima = apertaChiave.value
  const query = { ...route.query }; delete query.voce; void router.replace({ query })
  // tornando all'elenco si ritrova la riga da cui si era partiti
  if (prima) void nextTick(() => document.getElementById(`riga-${prima}`)?.scrollIntoView?.({ block: 'center' }))
}
function apriPrimaSeLargo() { if (largo.value && !aperta.value && voci.value.length) apri(voci.value[0]) }
function sposta(d: number, fuoco = false) {
  if (!voci.value.length) return
  const i = indiceAperta.value < 0 ? 0 : Math.min(voci.value.length - 1, Math.max(0, indiceAperta.value + d))
  apri(voci.value[i], fuoco)
  if (i >= voci.value.length - 3 && voci.value.length < totale.value && !caricando.value) void carica(voci.value.length)
}

// ------------------------------------------------------------------ decidere una voce
const dettaglio = ref<InstanceType<typeof VoceProposta> | null>(null)
/** che cosa si sta decidendo: l'esito di una voce, «ritira», «insieme-…» per molte, «conferma»; vuoto se nulla */
const inCorso = ref('')
const lavoro = computed(() => !!inCorso.value)
const erroreVoce = ref('')
const avviso = ref('')
async function decidiUna(v: VoceCoda, d: { esito: EsitoVoce; motivazione: string; tipo_relazione?: string; valore_corretto?: string; relazione_concordanza?: string; data_corretta?: DataCorretta }) {
  inCorso.value = d.esito
  erroreVoce.value = ''
  try {
    const r = await post<EsitoCoda>('proposte/coda/decidi/', { voci: [v.voce], ...d })
    if (r.errori.length) { erroreVoce.value = r.errori[0].errore; return }
    const titolo = titoloVoce(v)
    avviso.value = `${fatto(v.tipo, d.esito)}: ${titolo}`
    dopoDecisione([v.voce], v.voce, r.chiuse)
  } catch (e) { erroreVoce.value = (e as Error).message } finally { inCorso.value = '' }
}
/** Le voci decise escono dall'elenco «da decidere» e si apre la seguente; con gli altri stati si ricarica. */
function dopoDecisione(decise: string[], corrente?: string, chiuse: string[] = []) {
  void aggiornaDaDecidere()
  // i conflitti chiusi da sé escono con la voce decisa, se sono in questo elenco
  const via = new Set([...decise, ...chiuse.filter(k => voci.value.some(v => v.voce === k))])
  const i = corrente ? voci.value.findIndex(x => x.voce === corrente) : -1
  if (filtri.value.stato === 'attesa') {
    for (const v of voci.value) if (via.has(v.voce)) perTipo.value[v.tipo] = Math.max(0, (perTipo.value[v.tipo] ?? 1) - 1)
    voci.value = voci.value.filter(v => !via.has(v.voce))
    totale.value = Math.max(0, totale.value - via.size)
    const s = new Set(scelte.value); for (const k of via) s.delete(k); scelte.value = s
    if (corrente) {
      const seguente = voci.value[Math.min(Math.max(i, 0), voci.value.length - 1)]
      if (seguente) apri(seguente); else chiudi()
    }
    if (voci.value.length < 10 && voci.value.length < totale.value) void carica(voci.value.length)
  } else {
    const prossima = corrente && i >= 0 ? voci.value[i + 1] : undefined
    void carica().then(() => { if (prossima) apri(voci.value.find(x => x.voce === prossima.voce)) })
  }
}
/** Data del fatto salvata o tolta (REQ-MOD-06): se la voce era da decidere ora è convalidata, altrimenti si rilegge. */
function datata(v: VoceCoda) {
  avviso.value = `Data aggiornata: ${titoloVoce(v)}`
  if (v.stato === 'attesa') dopoDecisione([v.voce], v.voce)
  else void carica()
}
async function ritira(v: VoceCoda) {
  inCorso.value = 'ritira'
  try { await elimina(`proposte-citazioni/${v.id}/`); avviso.value = `Ritirata: ${titoloVoce(v)}`; dopoDecisione([v.voce], v.voce); void carica() }
  catch (e) { erroreVoce.value = (e as Error).message } finally { inCorso.value = '' }
}

// ------------------------------------------------------------------ più voci insieme
const scelte = ref<Set<string>>(new Set())
const tutteDeiFiltri = ref(false)
const ancora = ref<string | null>(null)
const sceglibili = computed(() => amministratore.value ? voci.value.filter(v => v.stato === 'attesa') : [])
function scegli(v: VoceCoda, ev?: MouseEvent | KeyboardEvent) {
  tutteDeiFiltri.value = false
  anteprima.value = null
  const s = new Set(scelte.value)
  const si = !s.has(v.voce)
  if (ev?.shiftKey && ancora.value) {
    const chiavi = sceglibili.value.map(x => x.voce)
    const [a, b] = [chiavi.indexOf(ancora.value), chiavi.indexOf(v.voce)].sort((x, y) => x - y)
    if (a >= 0) for (const k of chiavi.slice(a, b + 1)) { if (si) s.add(k); else s.delete(k) }
  } else if (si) s.add(v.voce); else s.delete(v.voce)
  ancora.value = v.voce
  scelte.value = s
}
const tutteMostrate = computed(() => sceglibili.value.length > 0 && sceglibili.value.every(v => scelte.value.has(v.voce)))
function scegliMostrate(si: boolean) {
  tutteDeiFiltri.value = false
  anteprima.value = null
  scelte.value = si ? new Set(sceglibili.value.map(v => v.voce)) : new Set()
}
function svuota() { scelte.value = new Set(); tutteDeiFiltri.value = false; anteprima.value = null; resoconto.value = null }
const nScelte = computed(() => (tutteDeiFiltri.value ? totale.value : scelte.value.size))
const tipiDelleScelte = computed<Partial<Record<TipoVoce, number>>>(() => {
  if (tutteDeiFiltri.value) return perTipo.value
  const out: Partial<Record<TipoVoce, number>> = {}
  for (const k of scelte.value) { const t = k.split(':')[0] as TipoVoce; out[t] = (out[t] ?? 0) + 1 }
  return Object.fromEntries(Object.entries(out).filter(([t]) => !tipiScelti.value.size || tipiScelti.value.has(t as TipoVoce)))
})
/** Il tipo delle voci scelte, se è uno solo tra quelli che si correggono insieme. */
const daCorreggere = computed(() => {
  const tipi = Object.entries(tipiDelleScelte.value).filter(([, n]) => n).map(([t]) => t as TipoVoce)
  return tipi.length === 1 && DAL_PASSO.has(tipi[0]) ? tipi[0] : null
})
/** Tra che cosa si corregge: tipi di relazione, ruoli o titoli; i ruoli e i titoli li porta ogni voce dell'elenco. */
const correzioni = computed(() => {
  if (!daCorreggere.value) return []
  if (daCorreggere.value === 'relazione') return tipiInOrdine.value.filter(x => x.assegnabile !== false)
  const v = voci.value.find(x => x.tipo === daCorreggere.value)
  if (v?.tipo !== 'partecipazione' && v?.tipo !== 'titolo') return []
  return [{ codice: v.dettaglio.valore, etichetta: v.dettaglio.valore_etichetta }, ...v.dettaglio.valori_possibili]
    .sort((a, b) => a.etichetta.localeCompare(b.etichetta, 'it'))
})
const CHE_COSA: Partial<Record<TipoVoce, [string, string]>> = { relazione: ['il tipo', 'Tipo giusto per le relazioni scelte'],
  partecipazione: ['il ruolo', 'Ruolo giusto per le partecipazioni scelte'], titolo: ['il titolo', 'Titolo giusto per le voci scelte'] }
watch(daCorreggere, () => { insieme.tipo = '' })
const soloConflitti = computed(() => Object.keys(tipiDelleScelte.value).every(t => t === 'conflitto')
  && (tipiDelleScelte.value.conflitto ?? 0) > 0)
const elencoTipi = (m: Partial<Record<TipoVoce, number>>) => TIPI_VOCE.filter(t => m[t.tipo])
  .map(t => `${m[t.tipo]} ${m[t.tipo] === 1 ? t.uno : t.nome.toLowerCase()}`).join(', ')

const insieme = reactive({ esito: null as EsitoVoce | null, motivazione: '', tipo: '' })
const anteprima = ref<EsitoCoda | null>(null)
const resoconto = ref<EsitoCoda | null>(null)
const erroreInsieme = ref('')
const corpo = (prova: boolean) => ({
  ...(tutteDeiFiltri.value ? { filtri: { ...parametri.value } } : { voci: [...scelte.value] }),
  esito: insieme.esito, motivazione: insieme.motivazione.trim(),
  ...(insieme.esito === 'correggi' ? { [daCorreggere.value === 'relazione' ? 'tipo_relazione' : 'valore_corretto']: insieme.tipo } : {}), anteprima: prova,
})
async function prepara(esito: EsitoVoce) {
  erroreInsieme.value = ''
  resoconto.value = null
  if (esito === 'correggi' && !insieme.tipo) { erroreInsieme.value = 'Scegli la correzione da applicare.'; return }
  insieme.esito = esito
  inCorso.value = `insieme-${esito}`
  try { anteprima.value = await post<EsitoCoda>('proposte/coda/decidi/', corpo(true)) }
  catch (e) { erroreInsieme.value = (e as Error).message } finally { inCorso.value = '' }
}
/** Le voci saltate, raggruppate per motivo: «per rifiutare serve una motivazione» × 12. */
const motiviSaltate = computed(() => {
  const m = new Map<string, number>()
  for (const e of anteprima.value?.errori ?? []) m.set(e.errore, (m.get(e.errore) ?? 0) + 1)
  return [...m]
})
const daDecidereInsieme = computed(() => anteprima.value?.decise.length ?? 0)
async function conferma() {
  if (!anteprima.value || !insieme.esito) return
  inCorso.value = 'conferma'
  erroreInsieme.value = ''
  try {
    const r = await post<EsitoCoda>('proposte/coda/decidi/', corpo(false))
    resoconto.value = r
    anteprima.value = null
    const rimaste = new Set(r.errori.map(e => e.voce))
    const tutte = tutteDeiFiltri.value
    tutteDeiFiltri.value = false
    scelte.value = new Set([...scelte.value].filter(k => rimaste.has(k)))   // restano scelte quelle non decise
    insieme.motivazione = ''
    if (tutte) { void aggiornaDaDecidere(); void carica() } else dopoDecisione(r.decise, r.decise.includes(apertaChiave.value) ? apertaChiave.value : undefined, r.chiuse)
  } catch (e) { erroreInsieme.value = (e as Error).message } finally { inCorso.value = '' }
}
const NOME_ESITO = computed<Record<EsitoVoce, string>>(() => soloConflitti.value
  ? { accetta: 'tieni la decisione', rifiuta: 'segui la fonte', correggi: 'correggi' } : { accetta: 'accetta', rifiuta: 'rifiuta', correggi: 'correggi' })
const motivoMancante = computed(() => !insieme.motivazione.trim()
  && Object.keys(tipiDelleScelte.value).some(t => motivazioneNecessaria(t as TipoVoce, 'accetta')))

// ------------------------------------------------------------------ vocabolario e fonti per i filtri
const voc = ref<Vocabolario | null>(null)
const tipiInOrdine = computed(() => inGerarchia(voc.value?.tipi ?? []))
const fonti = ref<Source[]>([])
onMounted(async () => {
  const [v, f] = await Promise.allSettled([amministratore.value ? get<Vocabolario>('livelli/') : Promise.resolve(null),
    get<{ results: Source[] } | Source[]>('fonti/')])
  if (v.status === 'fulfilled') voc.value = v.value
  if (f.status === 'fulfilled') fonti.value = (Array.isArray(f.value) ? f.value : f.value.results).filter(x => x.attiva !== false)
})

// ------------------------------------------------------------------ tasti
const radice = ref<HTMLElement | null>(null)
const cerca = ref<HTMLInputElement | null>(null)
const tasti = ref(false)
function premuto(e: KeyboardEvent) {
  if (e.defaultPrevented || e.altKey || e.ctrlKey || e.metaKey) return
  const t = e.target as HTMLElement | null
  if (t?.closest?.('[role=dialog], [role=menu], header, nav')) return      // menu e finestre hanno i loro tasti
  const campo = t?.closest?.('input, textarea, select, [contenteditable="true"]')
  if (e.key === 'Escape') {
    if (campo) (campo as HTMLElement).blur()
    else if (tasti.value) tasti.value = false
    else if (anteprima.value) anteprima.value = null
    else if (scelte.value.size || tutteDeiFiltri.value) svuota()
    else if (!largo.value && aperta.value) chiudi()
    return
  }
  if (campo) return
  const v = aperta.value
  const fatto = () => e.preventDefault()
  switch (e.key.length === 1 ? e.key.toLowerCase() : e.key) {
    case 'j': sposta(1); return fatto()
    case 'k': sposta(-1); return fatto()
    case 'x': if (v && v.stato === 'attesa' && amministratore.value) scegli(v, e); return fatto()
    case 'a': dettaglio.value?.decidi('accetta'); return fatto()
    case 'r': dettaglio.value?.decidi('rifiuta'); return fatto()
    case 'c': dettaglio.value?.correggi(); return fatto()
    case '/': cerca.value?.focus(); return fatto()
    case '?': tasti.value = !tasti.value; return fatto()
  }
}
function frecce(e: KeyboardEvent) {
  if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); sposta(e.key === 'ArrowDown' ? 1 : -1, true) }
  if (e.key === 'Home') { e.preventDefault(); apri(voci.value[0], true) }
  if (e.key === 'End') { e.preventDefault(); apri(voci.value[voci.value.length - 1], true) }
}

// ------------------------------------------------------------------ altezza: la casella sta nello schermo
const casella = ref<HTMLElement | null>(null)
const testa = ref<HTMLElement | null>(null)
const altezza = ref('')
function misura() {
  largo.value = window.matchMedia?.('(min-width: 900px)').matches ?? true
  const top = casella.value?.getBoundingClientRect().top ?? 0
  altezza.value = `max(24rem, calc(100dvh - ${Math.max(0, Math.round(top + window.scrollY))}px - 1rem))`
}
let osserva: ResizeObserver | null = null
onMounted(() => {
  misura()
  window.addEventListener('resize', misura)
  if (typeof ResizeObserver !== 'undefined' && testa.value) { osserva = new ResizeObserver(() => misura()); osserva.observe(testa.value) }
  document.addEventListener('keydown', premuto)
  void carica()
})
onBeforeUnmount(() => { window.removeEventListener('resize', misura); document.removeEventListener('keydown', premuto); osserva?.disconnect() })

const giorno = (s: string | null) => (s ? new Date(s).toLocaleDateString('it-IT', { day: 'numeric', month: 'short' }) : '')
/** Il colore di un tipo; «titolo» è già la classe del titolo della riga. */
const classeTipo = (t: TipoVoce) => (t === 'titolo' ? 'di-titolo' : t)
const ESITO_BREVE: Record<string, string> = { accettata: 'accettata', rifiutata: 'rifiutata' }
</script>

<template>
  <section ref="radice" class="coda" aria-labelledby="titolo-coda">
    <h2 id="titolo-coda" class="sr-only">{{ amministratore ? 'Proposte da decidere' : 'Le mie proposte' }}</h2>

    <div ref="testa" class="testa">
    <div class="tipi" role="group" aria-label="Tipi di proposta">
      <button type="button" class="tipo" :aria-pressed="!tipiScelti.size" @click="alternaTipo(null)">
        Tutte <span class="n">{{ caricando && !totaleTipi ? '…' : totaleTipi.toLocaleString('it-IT') }}</span></button>
      <template v-for="t in TIPI_VOCE" :key="t.tipo">
        <button v-if="amministratore || t.tipo === 'scheda' || t.tipo === 'citazione'" type="button" class="tipo" :class="classeTipo(t.tipo)"
                :aria-pressed="tipiScelti.has(t.tipo)" :disabled="perTipo[t.tipo] === undefined && !tipiScelti.has(t.tipo)"
                :title="perTipo[t.tipo] === undefined ? 'Non vale con questi filtri' : ''" @click="alternaTipo(t.tipo)">
          {{ t.nome }} <span class="n">{{ perTipo[t.tipo] === undefined ? '–' : perTipo[t.tipo]!.toLocaleString('it-IT') }}</span></button>
      </template>
      <span class="destra"><slot name="destra" />
        <button type="button" class="aiuto" :aria-expanded="tasti" title="Tasti rapidi (?)" @click="tasti = !tasti">
          <Keyboard :size="16" aria-hidden="true" /><span class="sr-only">Tasti rapidi</span></button></span>
    </div>

    <form class="filtri" role="search" aria-label="Filtra le proposte" @submit.prevent>
      <div class="stati" role="group" aria-label="Stato">
        <button v-for="[s, nome] in STATI" :key="s" type="button" :aria-pressed="filtri.stato === s" @click="imposta({ stato: s })">{{ nome }}</button>
      </div>
      <label class="cerca"><Search :size="15" aria-hidden="true" /><span class="sr-only">Cerca</span>
        <input ref="cerca" v-model="testo" type="search" :aria-busy="caricando && daCapo && !!testo" placeholder="Cerca nomi, testo, tipi… ( / )" /></label>
      <label v-if="fonti.length">Fonte <select :value="filtri.fonte" @change="imposta({ fonte: ($event.target as HTMLSelectElement).value })">
        <option value="">tutte</option><option v-for="f in fonti" :key="f.id" :value="String(f.id)">{{ f.title }}</option></select></label>
      <template v-if="conRelazioni">
        <label>Livello <select :value="filtri.livello" @change="imposta({ livello: ($event.target as HTMLSelectElement).value })">
          <option value="">tutti</option>
          <option v-for="l in (voc?.livelli ?? []).filter(x => x.codice !== 'copresenza')" :key="l.codice" :value="l.codice">{{ l.etichetta }}</option>
        </select></label>
        <label>Relazione <select :value="filtri.tipoRelazione" title="Un tipo generale comprende i più specifici, rientrati sotto di esso" @change="imposta({ tipo_relazione: ($event.target as HTMLSelectElement).value })">
          <option value="">tutte</option>
          <option v-for="t in tipiInOrdine" :key="t.codice" :value="t.codice">{{ rientrato(t.etichetta, t.profondita) }}</option>
        </select></label>
        <label>Origine <select :value="filtri.origine" @change="imposta({ origine: ($event.target as HTMLSelectElement).value })">
          <option value="">tutte</option><option value="fonte">{{ ORIGINI_RELAZIONE.fonte }}</option>
          <option value="modulo">{{ ORIGINI_RELAZIONE.modulo }}</option><option value="studioso">{{ ORIGINI_RELAZIONE.studioso }}</option>
        </select></label>
      </template>
      <label v-if="conArchivi">Dato <select :value="filtri.dato" title="Che cosa propone l'archivio esterno" @change="imposta({ dato: ($event.target as HTMLSelectElement).value })">
        <option value="">tutti</option><option v-for="[t, nome] in DATI_ESTERNI" :key="t" :value="t">{{ nome }}</option></select></label>
      <span v-if="filtri.scheda" class="chip-scheda">Scheda: <strong>{{ schedaNome }}</strong>
        <select :value="filtri.ruolo" aria-label="Come compare la scheda" @change="imposta({ ruolo: ($event.target as HTMLSelectElement).value })">
          <option value="entrambe">in ogni ruolo</option><option value="proposta">come proposta o soggetto</option>
          <option value="bersaglio">come bersaglio o oggetto</option></select>
        <button type="button" class="togli" aria-label="Togli il filtro sulla scheda" @click="imposta({ entita: undefined, entita_nome: undefined, ruolo: undefined })"><X :size="13" aria-hidden="true" /></button></span>
      <button type="button" class="secondary piccolo" :title="filtri.ordine === 'vecchie' ? 'Dalla più vecchia' : 'Dalla più recente'"
              @click="imposta({ ordine: filtri.ordine === 'vecchie' ? 'recenti' : undefined })">
        <ArrowDownUp :size="14" aria-hidden="true" /> {{ filtri.ordine === 'vecchie' ? 'più vecchie prima' : 'più recenti prima' }}</button>
      <button v-if="filtriAccesi" type="button" class="secondary piccolo" @click="azzera"><X :size="14" aria-hidden="true" /> Togli i filtri</button>
    </form>

    <div v-if="tasti" class="tasti card small" role="note" aria-label="Tasti rapidi">
      <p><kbd>J</kbd> <kbd>K</kbd> voce seguente e precedente (nell'elenco anche <kbd>↓</kbd> <kbd>↑</kbd>) · <kbd>/</kbd> cerca ·
        <kbd>Esc</kbd> annulla la scelta o chiude</p>
      <p v-if="amministratore"><kbd>X</kbd> sceglie la voce aperta (con <kbd>Maiuscolo</kbd> un intervallo) · <kbd>A</kbd> accetta ·
        <kbd>R</kbd> rifiuta · <kbd>C</kbd> corregge il tipo di una relazione, un ruolo o un titolo, o apre la correzione di una data · <kbd>Ctrl</kbd>+<kbd>Invio</kbd> nella motivazione accetta.
        Dopo una decisione si apre la voce seguente.</p>
    </div>

    <p v-if="avviso" class="avviso small" role="status">{{ avviso }}</p>
    <p v-if="errore" class="error" role="alert">{{ errore }}</p>
    </div>

    <div ref="casella" class="casella" :class="{ 'con-dettaglio': !!aperta }" :style="largo ? { height: altezza } : undefined">
      <div class="lato-elenco attende" :aria-busy="caricando && daCapo && !!voci.length">
        <div v-if="amministratore && (sceglibili.length || nScelte || resoconto || erroreInsieme)" class="barra" :class="{ attiva: nScelte }">
          <label class="tutte"><input type="checkbox" :checked="tutteMostrate || tutteDeiFiltri"
            :indeterminate="!!scelte.size && !tutteMostrate && !tutteDeiFiltri" @change="scegliMostrate(($event.target as HTMLInputElement).checked)" />
            <span v-if="!nScelte">Scegli le {{ sceglibili.length }} mostrate</span>
            <span v-else><strong>{{ nScelte.toLocaleString('it-IT') }}</strong> {{ nScelte === 1 ? 'scelta' : 'scelte' }}<template
              v-if="elencoTipi(tipiDelleScelte)">: {{ elencoTipi(tipiDelleScelte) }}</template></span></label>
          <button v-if="filtri.stato === 'attesa' && totale > sceglibili.length && !tutteDeiFiltri && (tutteMostrate || scelte.size)" type="button"
                  class="link" @click="tutteDeiFiltri = true; anteprima = null">Scegli tutte le {{ totale.toLocaleString('it-IT') }} dei filtri</button>
          <button v-if="nScelte" type="button" class="link" @click="svuota">Annulla la scelta</button>
          <template v-if="nScelte && !anteprima">
            <input v-model="insieme.motivazione" type="text" class="motivo" placeholder="motivazione (per rifiutare è obbligatoria)"
                   aria-label="Motivazione per le voci scelte" />
            <div class="azioni">
              <button type="button" :disabled="lavoro" :aria-busy="inCorso === 'insieme-accetta'" @click="prepara('accetta')">{{ verbi(soloConflitti ? 'conflitto' : 'scheda').accetta }}…</button>
              <button type="button" class="secondary" :disabled="lavoro" :aria-busy="inCorso === 'insieme-rifiuta'" @click="prepara('rifiuta')">{{ verbi(soloConflitti ? 'conflitto' : 'scheda').rifiuta }}…</button>
              <template v-if="daCorreggere && correzioni.length">
                <select v-model="insieme.tipo" :aria-label="CHE_COSA[daCorreggere]?.[1]">
                  <option value="">correggi {{ CHE_COSA[daCorreggere]?.[0] }}…</option><option v-for="t in correzioni" :key="t.codice" :value="t.codice">{{ t.etichetta }}</option></select>
                <button type="button" class="secondary" :disabled="lavoro || !insieme.tipo" :aria-busy="inCorso === 'insieme-correggi'" @click="prepara('correggi')">Correggi…</button>
              </template>
            </div>
            <p v-if="motivoMancante" class="muted small">Conflitti, date, concordanze e dati da archivi esterni si decidono solo con una motivazione: senza, si saltano.</p>
          </template>
          <div v-if="anteprima && insieme.esito" class="anteprima" role="alert">
            <p><strong>Prima di confermare</strong> ({{ NOME_ESITO[insieme.esito] }}):</p>
            <ul>
              <template v-for="t in TIPI_VOCE" :key="t.tipo">
                <li v-if="anteprima.per_tipo[t.tipo]">{{ t.nome }}: si {{ insieme.esito === 'correggi' ? 'correggono' : 'decidono' }}
                  <strong>{{ anteprima.per_tipo[t.tipo]!.decise }}</strong><template v-if="anteprima.per_tipo[t.tipo]!.saltate">, se ne saltano
                    {{ anteprima.per_tipo[t.tipo]!.saltate }}</template><template v-if="anteprima.per_tipo[t.tipo]!.decise && EFFETTI[t.tipo][insieme.esito]">
                    — {{ EFFETTI[t.tipo][insieme.esito] }}</template>.</li>
              </template>
            </ul>
            <ul v-if="motiviSaltate.length" class="saltate small"><li v-for="[m, n] in motiviSaltate" :key="m">saltate {{ n }}: {{ m }}</li></ul>
            <div class="azioni">
              <button type="button" :disabled="lavoro || !daDecidereInsieme" :aria-busy="inCorso === 'conferma'" @click="conferma">
                Conferma: {{ NOME_ESITO[insieme.esito] }} {{ daDecidereInsieme.toLocaleString('it-IT') }}</button>
              <button type="button" class="secondary" @click="anteprima = null">Indietro</button>
            </div>
          </div>
          <p v-if="erroreInsieme" class="error small" role="alert">{{ erroreInsieme }}</p>
          <div v-if="resoconto" class="resoconto small" role="status">
            {{ resoconto.decise.length === 1 ? 'Decisa 1 voce' : `Decise ${resoconto.decise.length.toLocaleString('it-IT')} voci` }}<template
              v-if="resoconto.errori.length">; {{ resoconto.errori.length }} non decise (restano scelte)</template>.
            <button type="button" class="link" @click="resoconto = null">Chiudi</button>
          </div>
        </div>

        <ul v-if="voci.length" class="elenco" :aria-label="`${totale} voci`" @keydown="frecce">
          <li v-for="v in voci" :key="v.voce" :class="{ aperta: v.voce === apertaChiave, scelta: scelte.has(v.voce) || (tutteDeiFiltri && v.stato === 'attesa') }">
            <input v-if="amministratore && v.stato === 'attesa'" type="checkbox" :checked="scelte.has(v.voce) || tutteDeiFiltri"
                   :aria-label="`Scegli: ${titoloVoce(v)}`" @click="scegli(v, $event)" />
            <span v-else class="vuoto" aria-hidden="true" />
            <button :id="`riga-${v.voce}`" type="button" class="riga" :aria-current="v.voce === apertaChiave ? 'true' : undefined" @click="apri(v)">
              <span class="prima-riga"><span class="tipo" :class="classeTipo(v.tipo)">{{ NOME_TIPO[v.tipo] }}</span>
                <span v-if="v.stato !== 'attesa'" class="esito" :class="v.stato">{{ v.tipo === 'conflitto' ? v.stato_proprio : ESITO_BREVE[v.stato] }}</span>
                <span v-if="v.avvisi.length" class="n-avvisi" :title="v.avvisi.join('; ')">{{ v.avvisi.length }} {{ v.avvisi.length === 1 ? 'avviso' : 'avvisi' }}</span>
                <span class="quando">{{ giorno(v.quando) }}</span></span>
              <span class="titolo">{{ titoloVoce(v) }}</span>
              <span class="sotto">{{ [v.fonte, v.autore].filter(Boolean).join(' · ') }}</span>
            </button>
          </li>
          <li v-if="voci.length < totale" class="altre">
            <button type="button" class="secondary" :disabled="caricando" :aria-busy="caricando && !daCapo" @click="carica(voci.length)">
              {{ caricando ? 'Carico…' : `Altre ${Math.min(QUANTE, totale - voci.length)} (di ${(totale - voci.length).toLocaleString('it-IT')})` }}</button></li>
        </ul>
        <div v-else-if="!caricando" class="vuota">
          <Inbox :size="32" aria-hidden="true" />
          <p>{{ filtri.stato === 'attesa' && !filtriAccesi ? 'Niente da decidere: la casella è vuota.' : 'Nessuna voce con questi filtri.' }}</p>
          <button v-if="filtriAccesi" type="button" class="secondary" @click="azzera">Togli i filtri</button>
        </div>
        <p v-else class="small caricando"><Rotella testo="Carico le proposte…" /></p>
      </div>

      <div class="lato-dettaglio" :aria-busy="lavoro">
        <button v-if="aperta" type="button" class="secondary indietro" @click="chiudi"><ArrowLeft :size="15" aria-hidden="true" /> Elenco</button>
        <VoceProposta v-if="aperta" ref="dettaglio" :voce="aperta" :amministratore="amministratore" :lavoro="lavoro" :in-corso="inCorso" :errore="erroreVoce"
                      @decidi="d => decidiUna(aperta!, d)" @ritira="ritira(aperta!)" @datata="datata(aperta!)" @scheda="scegliScheda" />
        <p v-else-if="voci.length" class="muted vuota">Scegli una voce dall'elenco<template v-if="amministratore">, o premi <kbd>J</kbd></template>.</p>
      </div>
    </div>
  </section>
</template>

<style scoped>
.coda, .testa { display: flex; flex-direction: column; gap: .5rem; }
.tipi { display: flex; flex-wrap: wrap; gap: .3rem; align-items: center; }
.tipo { display: inline-flex; align-items: center; gap: .35rem; padding: .25rem .65rem; min-height: 0; border-radius: 999px;
  border: 1px solid var(--line); background: var(--surface); color: var(--ink); font: inherit; font-size: .9rem; cursor: pointer; }
.tipo[aria-pressed=true] { background: var(--accent); color: var(--accent-ink); border-color: var(--accent); }
.tipo:disabled { opacity: .5; cursor: default; }
.tipo .n { font-family: var(--font-data); font-size: .78rem; opacity: .85; }
.destra { margin-left: auto; display: inline-flex; align-items: center; gap: .6rem; font-size: .88rem; }
.aiuto { background: none; border: 0; color: var(--muted); cursor: pointer; min-height: 0; padding: .2rem; }
.filtri { display: flex; flex-wrap: wrap; gap: .4rem .6rem; align-items: center; font-size: .85rem; }
.filtri label { display: inline-flex; flex-direction: row; align-items: center; gap: .3rem; }
.filtri select { font-size: .82rem; width: auto; max-width: 11rem; padding: .15rem .3rem; min-height: 0; }
.stati { display: inline-flex; border: 1px solid var(--line); border-radius: var(--radius); overflow: hidden; }
.stati button { border: 0; border-radius: 0; background: var(--surface); color: var(--ink); padding: .2rem .6rem; min-height: 0; font-size: .85rem; }
.stati button + button { border-left: 1px solid var(--line); }
.stati button[aria-pressed=true] { background: var(--highlight); font-weight: 600; }
.cerca { flex: 1 1 11rem; max-width: 20rem; border: 1px solid var(--line); border-radius: var(--radius); padding: 0 .4rem; background: var(--surface); }
.cerca input { border: 0; flex: 1; min-width: 0; background: none; padding: .25rem 0; outline: none; }
.cerca:focus-within { outline: 2px solid var(--focus); outline-offset: 1px; }
.chip-scheda { display: inline-flex; align-items: center; gap: .3rem; padding: .1rem .2rem .1rem .5rem; background: var(--highlight); border-radius: 999px; }
.chip-scheda select { font-size: .8rem; }
.togli { background: none; border: 0; color: var(--muted); cursor: pointer; min-height: 0; padding: .1rem; }
.piccolo { font-size: .82rem; padding: .2rem .5rem; min-height: 0; display: inline-flex; align-items: center; gap: .25rem; }
.tasti p { margin: .2rem 0; }
kbd { font-family: var(--font-data); font-size: .72rem; padding: 0 .28rem; border: 1px solid var(--line); border-radius: 3px; background: var(--surface); }
.avviso { margin: 0; color: var(--ok); }
.casella { display: grid; grid-template-columns: minmax(19rem, 2fr) minmax(0, 3fr); gap: .8rem; min-height: 0; }
.lato-elenco, .lato-dettaglio { min-height: 0; overflow-y: auto; border: 1px solid var(--line); border-radius: var(--radius); background: var(--surface); }
.lato-elenco { display: flex; flex-direction: column; }
.lato-dettaglio { padding: .8rem 1rem; }
.barra { position: sticky; top: 0; z-index: 2; display: flex; flex-wrap: wrap; gap: .35rem .6rem; align-items: center; padding: .4rem .6rem;
  border-bottom: 1px solid var(--line); background: var(--surface); font-size: .88rem; }
.barra.attiva { background: var(--highlight); }
.barra .tutte { display: inline-flex; flex-direction: row; align-items: center; gap: .35rem; }
.barra .motivo { flex: 1 1 100%; }
.barra .azioni { display: flex; flex-wrap: wrap; gap: .35rem; align-items: center; }
.barra .azioni button, .barra .azioni select { font-size: .82rem; padding: .2rem .55rem; min-height: 0; }
.anteprima { flex: 1 1 100%; border: 1px solid var(--accent); border-radius: var(--radius); padding: .4rem .6rem; background: var(--surface); }
.anteprima p, .anteprima ul { margin: .15rem 0; }
.anteprima ul { padding-left: 1.1rem; }
.saltate { color: var(--muted); }
.resoconto { flex: 1 1 100%; }
.elenco { list-style: none; margin: 0; padding: 0; }
.elenco li { display: flex; align-items: flex-start; gap: .4rem; padding: .1rem .5rem; border-bottom: 1px solid var(--line); }
.elenco li > input { margin-top: .7rem; }
.elenco li .vuoto { width: 13px; flex: none; }
.elenco li.aperta { background: var(--highlight); box-shadow: inset 3px 0 0 var(--accent); }
.elenco li.scelta:not(.aperta) { background: color-mix(in srgb, var(--highlight) 55%, transparent); }
.riga { all: unset; box-sizing: border-box; flex: 1; min-width: 0; cursor: pointer; display: flex; flex-direction: column; gap: .1rem; padding: .4rem 0; }
.riga:focus-visible { outline: 2px solid var(--focus); outline-offset: 1px; border-radius: 3px; }
.prima-riga { display: flex; gap: .35rem; align-items: center; font-size: .72rem; }
.prima-riga .tipo { font-size: .72rem; padding: 0 .4rem; cursor: inherit; }
.tipo.scheda { background: var(--pers-bg); } .tipo.citazione { background: var(--place-bg); } .tipo.data { background: var(--warn-bg); }
.tipo.wikidata { background: var(--ok-bg); } .tipo.relazione, .tipo.partecipazione { background: var(--surface); }
.tipo.di-titolo { background: var(--pers-bg); }
.tipo.concordanza { background: var(--crit-bg, var(--surface)); } .tipo.conflitto { background: var(--warn-bg); }
.tipi .tipo[aria-pressed=true] { background: var(--accent); }
.esito { padding: 0 .35rem; border-radius: 999px; border: 1px solid currentColor; }
.esito.accettata { color: var(--ok); } .esito.rifiutata { color: var(--crit); }
.n-avvisi { color: var(--warn); }
.quando { margin-left: auto; color: var(--muted); }
.titolo { font-size: .93rem; line-height: 1.3; overflow: hidden; text-overflow: ellipsis; display: -webkit-box; -webkit-line-clamp: 2; line-clamp: 2; -webkit-box-orient: vertical; }
.sotto { font-size: .78rem; color: var(--muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.altre { justify-content: center; padding: .6rem; }
.vuota { display: flex; flex-direction: column; align-items: center; gap: .4rem; padding: 2rem 1rem; color: var(--muted); text-align: center; }
.caricando { padding: 1rem; display: flex; gap: .3rem; align-items: center; }
.indietro { display: none; }
.link { background: none; border: 0; color: var(--link); cursor: pointer; font: inherit; padding: 0; text-decoration: underline; min-height: 0; }
@media (max-width: 899px) {
  .casella { grid-template-columns: minmax(0, 1fr); }
  .casella.con-dettaglio .lato-elenco { display: none; }
  .casella:not(.con-dettaglio) .lato-dettaglio { display: none; }
  .indietro { display: inline-flex; align-items: center; gap: .3rem; margin-bottom: .5rem; }
  /* sul telefono scorre la pagina, non la casella: niente barre di scorrimento annidate */
  .casella { scroll-margin-top: 4.5rem; }
  .lato-elenco, .lato-dettaglio { overflow: visible; }
  .barra { top: 3.4rem; }
}
</style>
