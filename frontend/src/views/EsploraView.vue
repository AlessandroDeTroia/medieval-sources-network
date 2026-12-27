<!-- Esplora: il banco di lavoro per costruire e leggere le reti (REQ-ANA-09…14, 22, 25; REQ-UI-12…17; REQ-CMP-01).
     Due modalità sulla stessa rete e sullo stesso indirizzo (Shneiderman 2003, interfaccia a strati): la base, guidata
     da domande (Lee et al. 2006) che indirizzano senza imporre (Ceneda et al. 2017), con letture in parole ai livelli 2
     e 3 (Lundgard e Satyanarayan 2022); l'avanzata, con tutti i parametri, le misure e le verifiche. In alto la domanda,
     le scelte attive come etichette rimovibili, Indietro e Avanti sui passi di significato (Heer e Shneiderman 2012).
     Al centro grafo, mappa e matrice come viste della stessa selezione, collegate nei due sensi (Roberts 2007); la
     matrice nella base solo per i gruppi (Okoe et al. 2019; Ren et al. 2019). A destra Lettura, Selezione e Misure.
     Le persone si scelgono nel grafo (clic, o «trova un nodo», che cerca anche fuori dalla rete disegnata); un clic
     sullo sfondo toglie la scelta. La domanda «Relazioni» disegna sopra la co-presenza le relazioni dichiarate.
     Ogni combinazione sta nell'indirizzo, così si può citare. Le reti salvate in passato si riaprono solo dal loro
     indirizzo (?rete=N), con impronta, verifiche ed esportazioni.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). -->
<script setup lang="ts">
import { decimali, formatoNumeri, LOCALE, percento, tr } from '../lingua'
import {
  BookOpenText, ChevronDown, ChevronUp, CircleCheck, Columns2, Download, Grid3x3, Info, Layers, LoaderCircle, Map as IconaMappa, Maximize2, Minimize2, MousePointerClick, Network,
  PanelLeftClose, PanelLeftOpen, PanelRightClose, PanelRightOpen, Redo2, RotateCw, Shrink, Sigma, SlidersHorizontal, Table2, TriangleAlert, Undo2, X,
} from 'lucide-vue-next'
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch, type Component } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  testoAzione,
  EMPTY_QUERY, LIMITE_NODI, LIMITI_NODI, MIE_DECISIONI, NotPrecomputed, ORIGINI_RELAZIONE, STATIC, exploreKey, exploreParams, get, parseExplore,
  type Decisione, type Exploration, type ExploreQuery, type ModoVita, type NetworkRun, type Page,
  type ArcoStrati, type DurateScelte, type LegamiGuardati, type PassiInsieme, type Relazione, type ScopeOptions, type SourceVersion, type Vocabolario,
} from '../api'
import { CREDITI_TESTO } from '../crediti'
import { FORMATI, cita, type FormatoCitazione, type VistaCitata } from '../citazione'
import GraphCanvas from '../components/GraphCanvas.vue'
import SceltaDomanda from '../components/SceltaDomanda.vue'
import { cssVar, tema } from '../tema'
import { numero } from '../fonti'
import { PONTI_IN_VISTA, analisiPonti, descriviPonte } from '../ponti'
import { DEFINIZIONI, MISURE_EVIDENZA, NODI_MOLTI, coloriDeiLivelli, evidenze, filtra, spiegazioni } from '../rete'
import {
  Cronologia, DOMANDE, NOTE_MODO, VISTE, adiacenze, breve, connessioneComune, effettoSenza, esitoAggiornamento, improntaDi,
  COPRESENZA_LUOGO, descriviTipi, descriviVita, legamiPersonaLuogo, morteNelPeriodo, lettura, livelliDi, luoghiInVista, luoghiPerTipo, analisiAmmessa, matriceAmmessa, misuraDellaDomanda, personePerTipo,
  relazioniNellaRete, reteSuperata, senzaNodo, tipoPrincipale,
  vistaDaIndirizzo, vistaEffettiva, vistaInIndirizzo,
  type Domanda, type PerTipo, type RelazioniAmbito, type FaseAggiornamento, type Impronta, type Modo, type Mostra, type OrdineMatrice, type StatoVista, type LuoghiInLettura,
} from '../esplora'
import { ambitoDocumentato } from '../documentazione'
import { perche as perchePresenza } from '../ufficio'
import { ambitoDeiPassi, conBase, limitiLettura, passiInsieme as leggiPassiInsieme, relazioniTra } from '../prove'
import BaseFrase from '../components/BaseFrase.vue'
import { coppieDi, nomeRistretto } from '../tipi-relazione'
import { ARCHIVI_MODERNI, descriviDurata, regoleInParole } from '../durata'
import { NOMI_ARCHIVIO } from '../etichette'
import TermineSpiegato from '../components/TermineSpiegato.vue'
import ScegliFonti from '../components/ScegliFonti.vue'
import SceltaInFiltro from '../components/SceltaInFiltro.vue'
import IconaAzione from '../components/IconaAzione.vue'
import EsportaRete from '../components/EsportaRete.vue'
import Rotella from '../components/Rotella.vue'
import PlacesMap from '../components/PlacesMap.vue'
import { legamiDaDisegnare, legamiTraLuoghi, luoghiDellePersone, personeInComune, type LegameLL } from '../rete-luoghi'
import MatriceRete from '../components/MatriceRete.vue'
import NetworkChecks from '../components/NetworkChecks.vue'
import DocumentazioneRete from '../components/DocumentazioneRete.vue'
import PresenzeUfficio from '../components/PresenzeUfficio.vue'
import TimeLine from '../components/TimeLine.vue'
import LivelliRelazioni from '../components/LivelliRelazioni.vue'
import LivelliLegenda from '../components/LivelliLegenda.vue'
import BordoMobile from '../components/BordoMobile.vue'
import { altezzaTempo, entro, leggiSpazi, LIMITI, ricordaSpazi, TEMPO_INIZIALE } from '../spazi'
import { conEstremo, type Periodo } from '../tempo'
import DurataLegami from '../components/DurataLegami.vue'
import PerSaperneDiPiu from '../components/PerSaperneDiPiu.vue'
import ProfiloLivelli, { type GruppoProfilo, type VoceProfilo } from '../components/ProfiloLivelli.vue'
import { aperta, caricaSessione, sessione, visitatore } from '../sessione'
import { ESPORTARE_RETI, chiPuo, ruoloDi } from '../permessi'

const route = useRoute()
const router = useRouter()

const q = reactive<ExploreQuery>(structuredClone(EMPTY_QUERY))
const vs = reactive<StatoVista>(vistaDaIndirizzo(route.query as Record<string, unknown>))
const avanzata = computed(() => vs.modo === 'avanzata')
const options = ref<ScopeOptions | null>(null)
const result = ref<Exploration | null>(null)
const saved = ref<NetworkRun | null>(null)
const demoIndex = ref<{ k: string; l: string }[]>([])
const loading = ref(false)
/** Stato dell'aggiornamento (REQ-UI-21): in attesa, calcolo, esito. */
const fase = ref<FaseAggiornamento>('fermo')
const esitoAgg = ref('')
const appenaAggiornato = ref(false)
let primaDelCambio: Impronta | null = null
let annuncia = false
let spegni: ReturnType<typeof setTimeout> | undefined
function inAttesa() {
  clearTimeout(spegni)
  if (fase.value !== 'in-attesa' && fase.value !== 'calcolo') primaDelCambio = improntaDi(result.value)
  fase.value = 'in-attesa'; esitoAgg.value = ''
}
function chiudiEsito(fra: number) {
  clearTimeout(spegni)
  spegni = setTimeout(() => { if (fase.value === 'fatto' || fase.value === 'uguale') fase.value = 'fermo'; appenaAggiornato.value = false }, fra)
}
const error = ref('')
const missing = ref(false)                 // versione dimostrativa: combinazione non precalcolata
const personFilter = ref('')
const trovate = ref<{ id: number; label: string; menzioni: number }[]>([])
const cercando = ref(false)
const aprendoRete = ref(false)
/** ambito e versioni: finché non arrivano i menu dei filtri sono vuoti (REQ-UI-37) */
const ambitoInArrivo = ref(true)
const sizeBy = ref('forza')
const colorBy = ref('comunita')
const sortBy = ref('forza')
/** La tabella delle misure per nodo si apre solo a richiesta (e solo allora si ordina e si disegna). */
const misureAperte = ref(false)
const selected = ref<string | null>(null)
/** Luogo scelto sulla mappa (REQ-ANA-22). */
const luogo = ref<number | null>(null)
/** Legame tra due luoghi scelto sulla mappa (REQ-ANA-04). */
const coppiaLuoghi = ref<[number, number] | null>(null)
/** «Che cosa succede senza…»: esperimento sulla vista, i dati non cambiano. */
const senza = ref<number | null>(null)
const pannello = ref<'lettura' | 'nodo' | 'misure' | 'livelli'>('lettura')
const ordineMatrice = ref<OrdineMatrice>('gruppo')
const notaModo = ref('')
// su schermi stretti i filtri partono chiusi, così il grafo è subito visibile
// e anche al computer sotto i 1700 px, dove rete e mappa affiancate hanno bisogno della larghezza; poi vale la scelta di chi guarda (REQ-UI-60)
const spazi = reactive(leggiSpazi())
const schermo = (regola: string, altrimenti: boolean) => { try { return window.matchMedia(regola).matches } catch { return altrimenti } }
const filtersOpen = ref(schermo('(min-width: 901px)', true) && (spazi.filtriAperti ?? !schermo('(min-width: 1024px) and (max-width: 1699px)', false)))

// ------------------------------------------------------------------ telefono (REQ-UI-58)
// In verticale o in orizzontale: una colonna sola, con i filtri e la scheda di chi si sceglie in un foglio sopra il disegno.
const TELEFONO = '(max-width: 760px), (max-width: 1023px) and (max-height: 559px)'
const mediaTelefono = (() => { try { return window.matchMedia(TELEFONO) } catch { return null } })()
const telefono = ref(!!mediaTelefono?.matches)
const seTelefono = () => { telefono.value = !!mediaTelefono?.matches }
onMounted(() => mediaTelefono?.addEventListener?.('change', seTelefono))
onBeforeUnmount(() => mediaTelefono?.removeEventListener?.('change', seTelefono))
watch(telefono, si => { if (si) filtersOpen.value = false })          // girando il telefono i filtri non coprono il grafo da soli

const KIND_LABEL: Record<string, string> = { person: tr('persone'), place: tr('luoghi'), group: tr('gruppi') }
const KIND_ONE: Record<string, string> = { person: tr('persona'), place: tr('luogo'), group: tr('gruppo') }
const UNIT_LABEL: Record<string, string> = { sentence: tr('nella stessa frase'), paragraph: tr('nello stesso paragrafo'), document: tr('nello stesso documento') }
const UNIT_SHORT: Record<string, string> = { sentence: tr('frase'), paragraph: tr('paragrafo'), document: tr('documento') }
const MEASURES = ['grado', 'forza', 'betweenness', 'closeness', 'eigenvector']
/** Le misure del server più quella dei ponti, calcolata nel browser sulla rete disegnata (REQ-ANA-36). */
const MISURE_NODO = [...MEASURES, 'ponte']
const EXPORTS = [
  { code: 'graphml', label: 'GraphML' }, { code: 'gexf', label: 'GEXF (Gephi)' },
  { code: 'csv-nodi', label: tr('CSV nodi') }, { code: 'csv-archi', label: tr('CSV archi') },
]
/** Nomi leggibili delle statistiche della rete (le chiavi del server sono senza accenti). */
const NOMI_STATISTICHE: Record<string, string> = {
  densita: tr('densità'), componenti: tr('componenti'), nodi_componente_principale: tr('nella componente principale'),
  clustering_medio: tr('clustering medio'), comunita: tr('comunità'), modularita: tr('modularità'),
}
/** Quanti nodi e legami lo dice solo la testata: qui non si ripetono (REQ-UI-12). */
const statistiche = computed(() => Object.entries(stats.value).filter(([k]) => k !== 'nodi' && k !== 'archi'))
const nomeStatistica = (k: string) => NOMI_STATISTICHE[k] ?? k.replace(/_/g, ' ')
const fmt = (v: unknown) => typeof v === 'number' ? (Number.isInteger(v) ? String(v) : decimali(v, 4)) : String(v ?? '–')
const num = formatoNumeri({ maximumFractionDigits: 2 })
const volte = (w: number, s: string, p: string) => `${num(w)} ${w === 1 ? s : p}`

// ------------------------------------------------------------------ ambito
const tutteLeEdizioni = computed(() => (options.value?.portali ?? []).flatMap(p => p.edizioni.map(e => ({ ...e, portale: p.nome }))))
const editions = computed(() => tutteLeEdizioni.value
  .filter(e => !q.portale || e.portale === q.portale)
  .filter(e => !q.tipo_fonte || e.tipo === q.tipo_fonte))
const kindName = (v: string) => options.value?.tipi_fonte.find(t => t.valore === v)?.nome ?? v
const scopeLabel = computed(() => {
  const parts: string[] = []
  if (q.fonti.length) parts.push(q.fonti.map(id => tutteLeEdizioni.value.find(e => e.id === id)?.titolo ?? tr('edizione {id}', { id })).join(', '))
  if (q.portale) parts.push(tr('portale {0}', { 0: q.portale }))
  if (q.tipo_fonte) parts.push(tr('fonti {0}', { 0: kindName(q.tipo_fonte).toLowerCase() }))
  if (q.raccolta) parts.push(tr('raccolta {0}', { 0: options.value?.raccolte.find(r => r.slug === q.raccolta)?.nome ?? q.raccolta }))
  return parts.length ? parts.join(' · ') : tr('tutto il portale')
})
// cambiando portale o tipo, restano scelte solo le edizioni che vi appartengono
watch(() => [q.portale, q.tipo_fonte], () => {
  const ok = new Set(editions.value.map(e => e.id))
  if (q.fonti.some(id => !ok.has(id))) q.fonti = q.fonti.filter(id => ok.has(id))
})
function scegliFonte(id: number) {
  Object.assign(q, { fonti: id ? [id] : [], portale: '', tipo_fonte: '', raccolta: '' })
  selected.value = null; luogo.value = null; senza.value = null
}
function togliAmbito() { scegliFonte(0) }
/** Una fonte in più nell'ambito, cercata per nome (REQ-UI-26); si toglie con la ×. */
function aggiungiFonte(id: number) {
  if (!q.fonti.includes(id)) q.fonti = [...q.fonti, id]
  selected.value = null; luogo.value = null; senza.value = null
}
function togliFonte(id: number) { q.fonti = q.fonti.filter(x => x !== id) }

// ------------------------------------------------------------------ filtri dipendenti
const avail = computed(() => result.value?.disponibili)
// Persone: si scelgono nel grafo. Chi non è tra i nodi disegnati (la rete grande è ridotta ai più legati) si cerca con
// «trova un nodo»: il server cerca tra tutte le persone dell'ambito, la versione dimostrativa tra le più citate che
// conosce; scelta, la rete si stringe intorno a lei.
const nomi = ref(new Map<number, string>())
const nomeDi = (id: number) => nomi.value.get(id) ?? result.value?.persone?.find(p => p.id === id)?.label
  ?? graph.value?.nodes.find(n => n[0] === id)?.[1] ?? result.value?.legami_luoghi?.persone[String(id)] ?? tr('persona {id}', { id })
let cercaTimer: ReturnType<typeof setTimeout> | undefined
let cercaId = 0
watch(personFilter, testo => {
  clearTimeout(cercaTimer)
  const t = testo.trim()
  if (t.length < 2) { trovate.value = []; cercando.value = false; return }
  const id = ++cercaId
  cercando.value = true
  cercaTimer = setTimeout(async () => {
    let r: { id: number; label: string; menzioni: number }[]
    if (STATIC) {
      const f = t.toLowerCase()
      r = (avail.value?.persone ?? []).filter(p => p.label.toLowerCase().includes(f)).sort((a, b) => b.menzioni - a.menzioni).slice(0, 15)
    } else {
      const scope = exploreParams({ ...EMPTY_QUERY, fonti: q.fonti, portale: q.portale, tipo_fonte: q.tipo_fonte, raccolta: q.raccolta, inferenze: q.inferenze })
      try { r = await get<typeof r>('esplora/persone/', { ...scope, q: t }) } catch { r = [] }
    }
    if (id === cercaId) { trovate.value = r.filter(p => !q.persone.includes(p.id)); cercando.value = false }
  }, STATIC ? 0 : 200)
})
function aggiungiPersona(p: { id: number; label: string }) {
  nomi.value.set(p.id, p.label)
  if (!q.persone.includes(p.id)) q.persone = [...q.persone, p.id]
  personFilter.value = ''
  trovate.value = []
}
function togliPersona(id: number) { q.persone = q.persone.filter(x => x !== id) }
/** «trova un nodo» non l'ha trovato nel grafo: lo si cerca tra le persone dell'ambito. */
function cercaFuori(testo: string) { personFilter.value = testo }
const inferredShare = computed(() => {
  const m = avail.value?.menzioni
  return m && m.totali ? m.inferite / m.totali : 0
})
function setPeriod(dal: number | null, al: number | null) {
  q.dal = dal; q.al = al
  periodoDaQui = true
  forseEreditate(avail.value)
}
/** Gli anni che si stanno trascinando sulla linea del tempo: le caselle li scrivono prima del rilascio (REQ-UI-65). */
const anteprima = ref<Periodo | null>(null)
const nelleCaselle = computed<Periodo>(() => anteprima.value ?? { dal: q.dal, al: q.al })
/** L'anno scritto in una casella del periodo; vuota: nessun limite da quel lato. Ciò che non è un anno non cambia niente. */
function scriviAnno(quale: 'dal' | 'al', ev: Event) {
  const campo = ev.target as HTMLInputElement
  const anno = campo.value === '' ? null : Number(campo.value)
  if (!campo.validity?.badInput && (anno === null || (Number.isInteger(anno) && anno >= 1 && anno <= 9999))) {
    const p = conEstremo({ dal: q.dal, al: q.al }, quale, anno)
    if (p.dal !== q.dal || p.al !== q.al) setPeriod(p.dal, p.al)
  }
  campo.value = String(q[quale] ?? '')
}

// ------------------------------------------------------------------ date ereditate (REQ-ARR-26, REQ-ANA-26)
// Un documento senza data propria può prendere quella della fonte (periodo coperto dall'opera) o della raccolta.
// Riempie la linea del tempo, ma nel periodo entra solo se lo si chiede: i problemi sono scritti qui sotto e in
// docs/date-ereditate.md.
const riepilogoDate = computed(() => avail.value?.documenti.date_ereditate)
const conEreditate = computed(() => (riepilogoDate.value?.origini.fonte ?? 0) + (riepilogoDate.value?.origini.raccolta ?? 0))
/** Gli stessi anni della linea del tempo, che comprende sempre le date ereditate. */
const anniPeriodo = computed(() => avail.value?.anni_con_ereditate || avail.value?.anni || null)
/** Se quasi tutti i documenti con una data l'hanno ereditata, un periodo sulle sole date proprie svuota la rete: sul
    portale restava un nodo su 894. Allora entrano anche le ereditate, e lo si dice (REQ-UI-65). Vale per un periodo scelto
    qui, non per un indirizzo aperto, che deve dare la rete di chi l'ha condiviso; chi le toglie resta con la sua scelta. */
const ereditateToccate = ref(false)
const ereditateAutomatiche = ref(false)
let periodoDaQui = false
function scegliEreditate(v: boolean) { ereditateToccate.value = true; ereditateAutomatiche.value = false; q.ereditate = v }
function forseEreditate(d: Exploration['disponibili'] | undefined) {
  if (q.dal === null && q.al === null) {
    if (ereditateAutomatiche.value) { ereditateAutomatiche.value = false; q.ereditate = false }
    return
  }
  if (!periodoDaQui || q.ereditate || ereditateToccate.value || !d) return
  const o = d.documenti.date_ereditate?.origini
  if ((o?.fonte ?? 0) + (o?.raccolta ?? 0) > d.documenti.datati) { ereditateAutomatiche.value = true; q.ereditate = true }
}
watch(() => [q.fonti.join(), q.portale, q.tipo_fonte, q.raccolta], () => {
  ereditateToccate.value = false
  if (ereditateAutomatiche.value) { ereditateAutomatiche.value = false; q.ereditate = false }
})
const DEFINIZIONE_EREDITATE = tr('Un documento senza data propria prende quella del livello sopra: il periodo coperto dalla fonte (i fatti narrati o gli atti registrati, mai l\'anno di redazione o dell\'edizione moderna), altrimenti quello della raccolta. Vale per tutta l\'opera, non per il singolo passo.')
const PROBLEMI_EREDITATE = [
  tr('La data di un\'opera si spalma uniforme su tutti i suoi anni: una cronaca di cinquant\'anni mette le stesse persone in ogni anno e appiattisce i picchi.'),
  tr('Chi è citato insieme nell\'opera finisce nello stesso periodo anche se è vissuto in tempi diversi: nella rete compaiono legami fuori dal tempo.'),
  tr('È il tempo dei fatti secondo il curatore o il catalogo: un passo può raccontare anni prima o dopo (antefatti, ricordi), e l\'opera può essere stata scritta molto dopo.'),
  tr('Le date ereditate sono molte e larghe, quelle proprie poche e strette: quando si mescolano, le ereditate decidono la forma della rete.'),
  tr('Non servono a datare nulla: i controlli (menzioni fuori dalla vita, concordanze) usano solo le date proprie.'),
]

// ------------------------------------------------------------------ solo persone in vita (REQ-ANA-35)
// Le date vengono dagli archivi esterni e mancano a molti: di norma chi non ha date resta, e si dice quanti sono. Senza la modalità
// restano tutti, perché di una persona si continua a parlare, e la sua influenza dura, anche dopo la morte.
const conDateVita = computed(() => avail.value?.persone_con_date_di_vita ?? 0)
const vitaRete = computed(() => result.value?.vita ?? null)
/** Il riepilogo di chi è uscito, solo quando la risposta è quella della scelta attuale. */
const vitaAttiva = computed(() => q.vita && vitaRete.value?.modo === q.vita ? vitaRete.value : null)
/** Chi il filtro ha tolto: chi non era in vita e, se chiesto, chi non ha date. */
const tolteVita = computed(() => (vitaAttiva.value?.tolte_totale ?? 0) + (vitaAttiva.value?.tolte_senza_date ?? 0))
// Senza le presenze d'ufficio (REQ-RET-13): si accende solo a comando, e chi manca è sempre nominato
const ufficioRete = computed(() => q.ufficio && result.value?.ufficio?.attivo ? result.value.ufficio.persone : null)
const tolteUfficio = computed(() => (ufficioRete.value ?? []).filter(x => x.stato === 'tolta'))
const tolteInBreve = computed(() => {
  const nomi = tolteUfficio.value.map(x => x.label), resto = nomi.length - 3
  return nomi.slice(0, 3).join(', ') + (resto > 0 ? ` ${resto === 1 ? tr('e un\'altra') : tr('e altre {0}', { 0: num(resto) })}` : '')
})
function togliDUfficio(id: number) {
  const tenuta = q.ufficioTieni?.includes(id)
  if (tenuta) q.ufficioTieni = q.ufficioTieni!.filter(x => x !== id)
  else q.ufficioTogli = [...(q.ufficioTogli ?? []), id]
  sfondo()
}
const conPeriodo = computed(() => q.dal !== null || q.al !== null)
/** Senza periodo i testi senza data non si confrontano con le vite: chi vi è citato resta, anche se morto da tempo. */
const vitaSenzaTempo = computed(() => !!q.vita && !conPeriodo.value && (avail.value?.documenti.non_datati ?? 0) > 0)
/** Con un periodo i testi senza data restano fuori: le cronache si leggono nel tempo solo con le date ereditate. */
const periodoSenzaCronache = computed(() => conPeriodo.value && !q.ereditate && conEreditate.value > 0 && !!result.value?.esclusi.documenti_non_datati)
/** Chi muore dentro il periodo resta, perché vi è stato in vita per una parte, ma si segna nel grafo con l'anno. */
const mortiNelPeriodo = computed(() => {
  const out = new Map<number, string>()
  for (const [id, d] of Object.entries(vitaAttiva.value?.date ?? {})) {
    const anno = morteNelPeriodo(d, q.dal, q.al)
    if (anno) out.set(Number(id), anno)
  }
  return out
})
const elencoMorti = computed(() => (result.value?.nodes ?? []).filter(([id]) => mortiNelPeriodo.value.has(id))
  .map(([id, nome]) => `${nome} (${mortiNelPeriodo.value.get(id)})`))
const vitaScelta = computed(() => {
  const d = selectedRow.value && vitaRete.value?.date[String(selectedRow.value.id)]
  return d ? descriviVita(d) : ''
})
/** Da quali archivi vengono le date della persona scelta (REQ-ARR-35). */
const archiviVita = computed(() => {
  const d = selectedRow.value && vitaRete.value?.date[String(selectedRow.value.id)]
  return ((d && d.archivi) || []).map(a => NOMI_ARCHIVIO[a] ?? a).join(` ${tr('e')} `) || tr('gli archivi esterni')
})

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
/** L'indirizzo completo: parametri della rete, eventuale rete salvata, modalità, domanda e vista. */
function indirizzo(extra: Record<string, string> = {}): Record<string, string> {
  return { ...exploreParams(q), ...extra, ...vistaInIndirizzo(vs) }
}
/** L'ultimo indirizzo scritto da qui: quando il router lo riporta non va riapplicato (sarebbe più vecchio dello stato). */
let nostro = ''
function vai(extra: Record<string, string> = {}) {
  const query = indirizzo(extra)
  nostro = exploreKey(query)
  return router.replace({ name: 'esplora', query })
}
function assign(next: ExploreQuery) {
  inferenzeAutomatiche.value = false
  ereditateAutomatiche.value = false; ereditateToccate.value = false; periodoDaQui = false
  Object.assign(q, next)
  applied = keyOf(q)
}
function applyRoute() {
  const next = parseExplore(route.query as Record<string, unknown>)
  if (keyOf(next) === keyOf(q)) return false
  assign(next)
  return true
}
function applyVista() {
  const v = vistaDaIndirizzo(route.query as Record<string, unknown>)
  if (v.modo !== vs.modo || v.domanda !== vs.domanda || v.mostra !== vs.mostra || String(v.tipiLuogo) !== String(vs.tipiLuogo)
    || v.reteLuoghi !== vs.reteLuoghi) Object.assign(vs, v)
}

let timer: ReturnType<typeof setTimeout> | undefined
watch(q, () => {
  const key = keyOf(q)
  if (key === applied) return
  applied = key
  inAttesa()
  clearTimeout(timer)
  timer = setTimeout(() => {
    const extra: Record<string, string> = {}
    // si esce dalla rete salvata appena si cambia un filtro: la si riapre dal suo indirizzo
    if (saved.value && exploreKey(exploreParams(q)) === exploreKey(paramsOfRun(saved.value))) extra.rete = String(saved.value.id)
    else saved.value = null
    vai(extra)
    explore()
  }, 250)
}, { deep: true })
watch(vs, () => { vai(saved.value ? { rete: String(saved.value.id) } : {}) }, { deep: true })

watch(() => route.query, async () => {
  if (exploreKey(route.query as Record<string, string>) === nostro) return
  applyVista()
  const rete = route.query.rete ? Number(route.query.rete) : null
  if (rete && rete !== saved.value?.id) return loadSaved(rete)
  if (applyRoute()) explore()
})

// ------------------------------------------------------------------ modalità e domanda (REQ-UI-13, REQ-UI-16)
function scegliModo(m: Modo) {
  if (vs.modo === m) return
  vs.modo = m
  notaModo.value = NOTE_MODO[m]
  if (m === 'base') {
    if (pannello.value === 'misure' || pannello.value === 'livelli') pannello.value = 'lettura'
    vista.pesoMinimo = 0; vista.soloComponentePrincipale = false; massimoScelto.value = null
  }
}
// Ciò che una domanda ha acceso da sé, livelli delle relazioni o rete tra luoghi, si spegne passando a un'altra, se nel
// frattempo non lo si è cambiato: ogni domanda riparte dalla stessa rete (REQ-UI-63).
let livelliDellaDomanda = '', reteDellaDomanda = false
const statoDeiLivelli = () => JSON.stringify([[...(q.livelli ?? [])].sort(), q.copresenza !== false, q.pesi ?? {}, q.relazioni ?? {}])
function spegniDellaDomanda(d: Domanda) {
  if (d !== 'legami' && livelliDellaDomanda) {
    if (livelliDellaDomanda === statoDeiLivelli()) cambiaLivelli({ livelli: [], copresenza: true, pesi: q.pesi ?? {} })
    livelliDellaDomanda = ''
  }
  if (d !== 'dove' && reteDellaDomanda) {
    if (vs.reteLuoghi === 'auto') { vs.reteLuoghi = null; coppiaLuoghi.value = null }
    reteDellaDomanda = false
  }
}
function scegliDomanda(d: Domanda) {
  spegniDellaDomanda(d)
  if (d === 'dove' && vs.domanda !== 'dove' && !vs.reteLuoghi) { vs.reteLuoghi = 'auto'; reteDellaDomanda = true }
  vs.domanda = d
  // «Relazioni» accende i livelli che hanno relazioni nell'ambito, se nessuno è acceso; si spengono dalla legenda
  if (d === 'legami' && !STATIC && !q.livelli?.length) {
    const con = disponibili.value.filter(l => l.coppie > 0).map(l => l.codice)
    if (con.length) { cambiaLivelli({ livelli: con, copresenza: true, pesi: q.pesi ?? {} }); livelliDellaDomanda = statoDeiLivelli() }
  }
  pannello.value = 'lettura'
  if (d === 'tempo') tempoAperto.value = true
  if (d === 'dove' && !conMappa.value) vs.mostra = 'insieme'          // «Luoghi» senza la mappa non direbbe nulla
}
const vistaEff = computed<Mostra>(() => vistaEffettiva(vs.mostra, vs.modo, vs.domanda))
const visteDisponibili = computed(() => VISTE.filter(v => (v.id !== 'matrice' || matriceAmmessa(vs.modo, vs.domanda)) && (v.id !== 'analisi' || analisiAmmessa(vs.modo))))
const conGrafo = computed(() => vistaEff.value === 'grafo' || vistaEff.value === 'insieme')
const conMappa = computed(() => vistaEff.value === 'mappa' || vistaEff.value === 'insieme')

// ------------------------------------------------------------------ calcolo
let requestId = 0
async function explore() {
  const id = ++requestId
  if (fase.value !== 'in-attesa' && fase.value !== 'calcolo') primaDelCambio = improntaDi(result.value)
  loading.value = true; error.value = ''; missing.value = false; fase.value = 'calcolo'; clearTimeout(spegni)
  try {
    const params = exploreParams(q)
    const r = await get<Exploration>('esplora/', params)
    if (id !== requestId) return                       // è arrivata una risposta più recente
    const e = esitoAggiornamento(primaDelCambio, improntaDi(r), nomeNodi.value as [string, string])
    const base = senzaLivelli(params)
    fissa.value = base === baseDisegno
    baseDisegno = base
    result.value = r
    if (annuncia) {
      fase.value = e.fase; esitoAgg.value = e.testo; appenaAggiornato.value = e.fase === 'fatto'
      chiudiEsito(e.fase === 'uguale' ? 9000 : 6000)
    } else fase.value = 'fermo'
    forseInferenze(r)
    forseEreditate(r.disponibili)
    if (selected.value && !r.nodes.some(n => String(n[0]) === selected.value)) selected.value = null
    if (luogo.value !== null && !r.luoghi.some(l => l.id === luogo.value)) luogo.value = null
    if (senza.value !== null && !r.nodes.some(n => n[0] === senza.value)) senza.value = null
  } catch (e) {
    if (id !== requestId) return
    if (e instanceof NotPrecomputed) { missing.value = true; result.value = saved.value ? result.value : null; fase.value = 'mancante' }
    else { error.value = (e as Error).message; fase.value = 'errore' }
  } finally { if (id === requestId) loading.value = false }
}

// ------------------------------------------------------------------ persone e luoghi (REQ-ANA-22)
// I legami persona–luogo vengono dalla rete a due tipi di nodi dello stesso ambito, periodo e unità, senza la rete
// ego: servono i luoghi di ogni persona disegnata. Si chiedono solo quando servono (mappa, «Luoghi», un nodo scelto).
const collegamenti = ref<Exploration | null>(null)
const collegamentiSenzaPeriodo = ref(false)
let chiaveCollegamenti = ''
const caricandoCollegamenti = ref(false)
const servonoCollegamenti = computed(() => conMappa.value || vs.domanda === 'dove' || selected.value !== null || luogo.value !== null)
async function caricaCollegamenti() {
  if (!servonoCollegamenti.value || !result.value) return
  // senza i livelli delle relazioni: qui un peso è «citati insieme», e le relazioni accese nel grafo lo gonfierebbero
  const soloTesto = { livelli: [], copresenza: true, pesi: {}, relazioni: {} }
  if (q.tipi.includes('place') && q.tipi.includes('person') && !q.persone.length && !q.livelli?.length) {
    collegamenti.value = result.value; collegamentiSenzaPeriodo.value = false; caricandoCollegamenti.value = false
    chiaveCollegamenti = ''                            // una risposta ancora in arrivo sarebbe di altri filtri
    return
  }
  const p = exploreParams({ ...q, ...soloTesto, tipi: ['person', 'place'], persone: [], raggio: 1 })
  const chiave = exploreKey(p)
  if (chiave === chiaveCollegamenti) return
  chiaveCollegamenti = chiave
  caricandoCollegamenti.value = true
  collegamenti.value = null                            // quelli di prima valevano per altri filtri
  const ancora = () => chiave === chiaveCollegamenti   // intanto i filtri possono essere cambiati ancora
  try {
    const r = await get<Exploration>('esplora/', p)
    if (!ancora()) return
    collegamenti.value = r
    collegamentiSenzaPeriodo.value = false
  } catch (e) {
    if (!ancora()) return
    // versione dimostrativa: se manca il periodo si usano i legami di tutto l'ambito, e lo si dice
    if (e instanceof NotPrecomputed && (q.dal !== null || q.al !== null)) {
      try {
        const r = await get<Exploration>('esplora/', exploreParams({ ...q, ...soloTesto, tipi: ['person', 'place'], persone: [], raggio: 1, dal: null, al: null }))
        if (!ancora()) return
        collegamenti.value = r
        collegamentiSenzaPeriodo.value = true
        return
      } catch { /* si ricade sotto */ }
    }
    if (ancora()) collegamenti.value = null
  } finally { if (ancora()) caricandoCollegamenti.value = false }
}
watch([servonoCollegamenti, result], caricaCollegamenti)
// La mappa segue gli stessi filtri del grafo (REQ-ANA-33). Ambito, periodo, unità e inferenze li applica il server; qui
// si applicano quelli che il server non applica ai legami con i luoghi: la rete intorno alle persone scelte e i filtri del
// disegno (peso minimo, numero di nodi, componente principale, «senza…»). La riduzione automatica di una rete grande
// non è una scelta di chi guarda: da sola non toglie luoghi.
const disegnoFiltrato = computed(() => vista.pesoMinimo > 0 || vista.soloComponentePrincipale || (massimoScelto.value ?? 0) > 0 || senza.value !== null)
/** Le persone della rete in vista, se è ristretta; null quando vale tutto l'ambito. */
const personeInVista = computed<Set<number> | null>(() => {
  if (!q.persone.length && !(disegnoFiltrato.value && q.tipi.includes('person'))) return null
  return new Set([...(visibile.value?.nodes ?? []).filter(n => n[3] === 'person').map(n => n[0]), ...q.persone.filter(id => id !== senza.value)])
})
const legamiPL = computed(() => {
  const chi = personeInVista.value
  return legamiPersonaLuogo(collegamenti.value).filter(([p, , w]) => w >= vista.pesoMinimo && (!chi || chi.has(p)))
})
// Tipi di legame persona–luogo (REQ-ARR-23, REQ-UI-15): oltre ai «citati insieme», uffici, signorie, possessi, origine e presenze,
// ognuno con il suo colore e il suo significato scritto; si accendono e si spengono dalla legenda sopra la mappa.
const legamiTipizzati = computed(() => {
  const tutti = result.value?.legami_luoghi?.legami ?? [], chi = personeInVista.value
  return chi ? tutti.filter(([p]) => chi.has(p)) : tutti
})
const tipiLuogo = computed(() => [
  { codice: COPRESENZA_LUOGO, etichetta: tr('citati insieme {0}', { 0: UNIT_LABEL[q.unita] }), origine: 'fonte' as const, coppie: legamiPL.value.length,
    significato: tr('persona e luogo nominati {0}: non dice che la persona vi sia stata, l\'autore può nominarli insieme per molte ragioni', { 0: UNIT_LABEL[q.unita] }) },
  ...(result.value?.legami_luoghi?.tipi ?? []).map(t => personeInVista.value
    ? { ...t, coppie: legamiTipizzati.value.filter(l => l[2] === t.codice).length } : t),
])
const tipiLuogoAccesi = computed(() => new Set(vs.tipiLuogo ?? tipiLuogo.value.map(t => t.codice)))
const etichetteTipiLuogo = computed(() => Object.fromEntries(tipiLuogo.value.map(t => [t.codice, t.etichetta])))
const coloriTipiLuogo = computed<Record<string, string>>(() => {
  void tema.value
  const tavolozza = cssVar('--graph-palette', DEFAULT_PALETTE).split(',').map(x => x.trim())
  // «citati insieme» ha il blu dei luoghi: sono quasi tutti, e gli altri tipi, pochi, risaltano con tinte lontane dal blu
  return Object.fromEntries(tipiLuogo.value.map((t, i) => [t.codice, i === 0 ? cssVar('--place', '#1d5b7a') : tavolozza[TINTE_TIPI[(i - 1) % TINTE_TIPI.length] % tavolozza.length]]))
})
/** Posti nella tavolozza del tema: rosso, ocra, verde, viola, poi le altre; il secondo è il blu dei luoghi. */
const TINTE_TIPI = [3, 0, 2, 4, 6, 5, 7]
function alternaTipoLuogo(codice: string) {
  const accesi = new Set(tipiLuogoAccesi.value)
  if (accesi.has(codice)) accesi.delete(codice)
  else accesi.add(codice)
  const tutti = tipiLuogo.value.map(t => t.codice)
  vs.tipiLuogo = tutti.every(k => accesi.has(k)) ? null : tutti.filter(k => accesi.has(k))
  void vai()
}
const SIGNIFICATO_RETE_LUOGHI = tr('Due luoghi sono uniti se le stesse persone sono legate a entrambi, con i tipi di legame accesi: non dice che tra i luoghi ci fosse una strada, un viaggio o un rapporto.')
/** Il pannello dei legami dentro la mappa: aperto con la sola mappa, chiuso accanto al grafo (dove la mappa è stretta);
 *  chi lo apre o lo chiude decide per quella vista. */
const pannelloMappa = reactive<Record<string, boolean>>({})
const pannelloMappaAperto = computed(() => pannelloMappa[vistaEff.value] ?? (vistaEff.value === 'mappa' && !telefono.value))
const significatiAccesi = computed(() => tipiLuogo.value.filter(t => tipiLuogoAccesi.value.has(t.codice) && t.coppie > 0))
const descrivi = (t: PerTipo) => descriviTipi(t, etichetteTipiLuogo.value, w => tr('citati insieme in {0}', { 0: pesoUnita(w) }))
const coordinateNote = computed(() => [...(result.value?.legami_luoghi?.luoghi ?? []), ...(collegamenti.value?.luoghi ?? [])])
/** I cerchi contano le menzioni dei luoghi; con i filtri del disegno, o senza «citati insieme», contano i legami accesi. */
const contaMenzioni = computed(() => tipiLuogoAccesi.value.has(COPRESENZA_LUOGO) && !(disegnoFiltrato.value && !!collegamenti.value))
const luoghiMappa = computed(() => {
  let citati = result.value?.luoghi ?? []
  // rete senza persone (luoghi e gruppi): i filtri del disegno valgono per i luoghi stessi
  if (disegnoFiltrato.value && !q.tipi.includes('person')) {
    const visti = new Set((visibile.value?.nodes ?? []).map(n => n[0]))
    if (q.tipi.includes('place')) citati = citati.filter(l => visti.has(l.id))
    return citati
  }
  // chi porta i suoi luoghi sulla mappa: le persone della rete ego e quella scelta nel grafo, o tutte quelle disegnate
  const chi = q.persone.length ? new Set([...q.persone, ...(selected.value ? [Number(selected.value)] : [])].filter(id => id !== senza.value)) : personeInVista.value
  return luoghiInVista(citati, coordinateNote.value, legamiPL.value, legamiTipizzati.value, tipiLuogoAccesi.value, chi, contaMenzioni.value)
})
/** L'ambito ha luoghi con coordinate, anche se i filtri attivi non ne lasciano sulla mappa: la mappa e la sua legenda restano. */
const ambitoConLuoghi = computed(() => !!(result.value?.luoghi.length || result.value?.legami_luoghi?.luoghi.length))
const senzaCoordinate = computed(() => {
  if (!personeInVista.value) return result.value?.legami_luoghi?.senza_coordinate ?? 0
  const note = new Set(coordinateNote.value.map(l => l.id))
  return new Set(legamiTipizzati.value.map(l => l[1]).filter(id => !note.has(id))).size
})
const luogoScelto = computed(() => luoghiMappa.value.find(l => l.id === luogo.value)
  ?? (collegamenti.value?.luoghi ?? []).find(l => l.id === luogo.value) ?? null)
function scegliLuogo(id: number) { luogo.value = id; selected.value = null; legameScelto.value = null; coppiaLuoghi.value = null; pannello.value = 'nodo' }
function scegliNodo(id: string) {
  selected.value = id
  luogo.value = null
  legameScelto.value = null
  coppiaLuoghi.value = null
  pannello.value = 'nodo'
}
/** Una persona dagli elenchi di un luogo: se la rete, ridotta ai più legati, non la disegna, le si stringe intorno. */
function scegliPersona(id: number) {
  scegliNodo(String(id))
  if (!disegnato(id)) focusPerson(id, nomePersona(id))
}
function togliSelezione() { selected.value = null; luogo.value = null; legameScelto.value = null; coppiaLuoghi.value = null }
/** Clic sullo sfondo del grafo o della mappa, o Esc: via la scelta, e il riquadro torna alla lettura della domanda. */
function sfondo() {
  if (selected.value === null && luogo.value === null && legameScelto.value === null && coppiaLuoghi.value === null) return
  togliSelezione()
  if (pannello.value === 'nodo') pannello.value = 'lettura'
}

// ------------------------------------------------------------------ reti salvate, aperte dal loro indirizzo
const versionSource = ref(new Map<number, number>())
function paramsOfRun(run: NetworkRun): Record<string, string> {
  const f = (run.params.filtri ?? {}) as Record<string, unknown>
  const ambito = (f.ambito ?? {}) as Record<string, unknown>
  const fonti = (ambito.fonti as number[] | undefined)
    ?? (Object.keys(ambito).length ? [] : run.versions.map(v => versionSource.value.get(v)).filter((x): x is number => x !== undefined))
  return exploreParams({
    fonti, portale: String(ambito.portale ?? ''), tipo_fonte: String(ambito.tipo_fonte ?? ''), raccolta: String(ambito.raccolta ?? ''),
    tipi: run.params.tipi ?? ['person'], unita: run.params.unita ?? 'sentence', inferenze: !!run.params.include_inferenze,
    dal: (f.dal as number) ?? null, al: (f.al as number) ?? null, raggio: (f.raggio as number) ?? 1,
    persone: f.persona == null ? [] : ([] as number[]).concat(f.persona as number | number[]),
    vita: (f.vita as ModoVita) ?? '',
    ...durateDaFiltri(f.durate as FiltroDurate | undefined, (f.livelli as FiltriLivelli | undefined)?.legami),
    personale: !!f.decisioni, ereditate: f.date === 'ereditate', edizioniSeparate: f.concordanze === 'separate',
    ...(f.livelli ? livelliDaFiltri(f.livelli as FiltriLivelli) : {}),
    ...ufficioDaFiltri(f.ufficio as FiltroUfficio | undefined),
  })
}

interface FiltroUfficio { tenute?: number[]; a_mano?: number[] }
const ufficioDaFiltri = (u?: FiltroUfficio) => ({ ufficio: !!u, ufficioTieni: u?.tenute ?? [], ufficioTogli: u?.a_mano ?? [] })
interface FiltroDurate { interazioni?: number; scelte?: DurateScelte }
const durateDaFiltri = (d: FiltroDurate | undefined, legami?: LegamiGuardati) =>
  ({ durate: d?.scelte ?? {}, interazioni: d?.interazioni ?? 1, legami: legami ?? '' as LegamiGuardati })
interface FiltriLivelli { legami?: LegamiGuardati; accesi?: string[]; copresenza?: boolean; pesi?: Record<string, number>; relazioni?: Record<string, { tipo: string }> }
function livelliDaFiltri(l: FiltriLivelli) {
  return { livelli: l.accesi ?? [], copresenza: l.copresenza !== false, pesi: l.pesi ?? {},
    relazioni: Object.fromEntries(Object.entries(l.relazioni ?? {}).map(([k, v]) => [k, v.tipo])) }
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
  if (visitatore.value) return                       // le reti salvate non sono aperte ai visitatori (REQ-NF-14)
  error.value = ''; aprendoRete.value = true
  try {
    saved.value = await get<NetworkRun>(`reti/${id}/`)
    selected.value = null
    assign(parseExplore(paramsOfRun(saved.value)))
    vai({ rete: String(id) })
    aprendoRete.value = false                        // da qui il calcolo lo dice da sé
    await explore()
  } catch (e) { error.value = (e as Error).message } finally { aprendoRete.value = false }
}
/** Dalla rete salvata aperta con un indirizzo alla stessa combinazione sui dati attuali. */
function chiudiSalvata() { saved.value = null; vai() }

// ------------------------------------------------------------------ ciò che si vede
/** La rete salvata, se è aperta, è quella di riferimento; altrimenti il calcolo al volo. */
const graph = computed(() => saved.value ?? result.value)
/** Rete ridotta ai nodi più legati (REQ-NF-06): solo nell'esplorazione, non nelle reti salvate. */
const ridotta = computed(() => (saved.value ? null : result.value?.ridotta ?? null))
const sameAsSaved = computed(() => !saved.value || !result.value || saved.value.sha256 === result.value.sha256)
const soloPersone = computed(() => q.tipi.length === 1 && q.tipi[0] === 'person')
const nomeNodi = computed(() => soloPersone.value ? [tr('persona'), tr('persone')] : [tr('nodo'), tr('nodi')])
type Row = { id: number; label: string; menzioni: number; tipo: string; inferite: number } & Record<string, number | string>
const rows = computed<Row[]>(() => graph.value
  ? graph.value.nodes.map(([id, label, menzioni, tipo, inferite]) =>
      ({ ...(graph.value!.measures[String(id)] ?? {}), ponte: ponti.value?.valori.get(id) ?? 0, id, label, menzioni, tipo, inferite }) as Row)
      .sort((a, b) => (Number(b[sortBy.value]) || 0) - (Number(a[sortBy.value]) || 0))
  : [])
// Filtri della sola vista (REQ-ANA-13): non cambiano la rete calcolata, solo ciò che si disegna
const vista = reactive({ pesoMinimo: 0, soloComponentePrincipale: false })
const massimoScelto = ref<number | null>(null)         // null: automatico, i più forti quando la rete è molto grande
const massimoNodi = computed(() => massimoScelto.value ?? ((graph.value?.nodes.length ?? 0) > NODI_MOLTI ? 1000 : 0))
/** La rete disegnata prima dell'esperimento «senza…». */
const disegnabile = computed(() => graph.value ? filtra(graph.value, { ...vista, massimoNodi: massimoNodi.value }) : null)
const visibile = computed(() => disegnabile.value ? senzaNodo(disegnabile.value, senza.value) : null)
const pesoMassimo = computed(() => (graph.value?.edges ?? []).reduce((m, e) => Math.max(m, e[2]), 1))
/** I filtri della vista lasciano fuori nodi o legami: la rete calcolata è più grande di quella disegnata. */
const parziale = computed(() => !!graph.value && !!disegnabile.value
  && (disegnabile.value.nascosti > 0 || disegnabile.value.edges.length < graph.value.edges.length))
function mostraTutto() { vista.pesoMinimo = 0; vista.soloComponentePrincipale = false; massimoScelto.value = 0 }
const adj = computed(() => visibile.value ? adiacenze(visibile.value) : null)
// Riquadro «In evidenza» (REQ-ANA-14), calcolato nel browser sulla rete mostrata
const ponti = computed(() => visibile.value?.nodes.length ? analisiPonti(visibile.value) : null)
const pontiNelGrafo = computed(() => ponti.value ? {
  centri: ponti.value.centri.map(c => c.id), valori: ponti.value.valori,
  primi: (ponti.value.ponti.length ? ponti.value.ponti : ponti.value.porte).slice(0, PONTI_IN_VISTA).map(p => p.id),
} : null)
/** Il ruolo di ponte o di porta del nodo scelto, per il riquadro «Selezione». */
const ponteScelto = computed(() => {
  const id = Number(selected.value)
  return ponti.value && selected.value ? ponti.value.ponti.find(p => p.id === id) ?? ponti.value.porte.find(p => p.id === id) ?? null : null
})
const ev = computed(() => visibile.value?.nodes.length ? evidenze(visibile.value, 3, ponti.value!) : null)
const letture = computed(() => ev.value
  ? spiegazioni(ev.value, { unita: q.unita, modularita: modularitaDisegnata.value })
  : [])
const pct = percento
const selectedRow = computed(() => rows.value.find(r => String(r.id) === selected.value))
const stats = computed(() => graph.value?.stats ?? {})
const archiVisibili = computed(() => visibile.value?.edges.length ?? 0)
const nodiConLegami = computed(() => adj.value ? [...adj.value.vicini.values()].filter(m => m.size).length : 0)
/** Chi nell'unità scelta è citato da solo: nella rete c'è, ma senza legami. */
const nodiSenzaLegami = computed(() => (visibile.value?.nodes.length ?? 0) - nodiConLegami.value)

// Lettura della domanda (REQ-CMP-02, REQ-CMP-10) e ciò che mette in risalto nel grafo
const letturaDomanda = computed(() => visibile.value ? lettura(vs.domanda, visibile.value, {
  unita: q.unita, persone: soloPersone.value, esplorazione: result.value, dal: q.dal, al: q.al, scelte: q.persone, ponti: ponti.value,
  relazioni: relazioni.value, legami: !result.value?.livelli?.accesi.length ? 'testo' : result.value.livelli.copresenza ? 'entrambi' : 'relazioni',
  luoghi: luoghiInLettura.value, perPeriodi: centriPeriodi.value.length > 0, modularita: modularitaDisegnata.value,
}) : null)
/** La modularità è della rete calcolata: vale per le frasi solo se il disegno la mostra tutta. */
const modularitaDisegnata = computed(() => parziale.value || senza.value !== null ? undefined : stats.value.modularita)
/** Che cosa rende incerte tutte le frasi, scritto accanto a loro e non nelle note (REQ-CMP-10). */
const limitiFrasi = computed(() => visibile.value ? limitiLettura(visibile.value, {
  intera: parziale.value ? { nodi: graph.value!.nodes.length, legami: graph.value!.edges.length } : null,
  ridotta: ridotta.value ? { nodi: ridotta.value.nodi_totali, legami: ridotta.value.archi_totali } : null,
  senza: senza.value !== null ? nomeDi(senza.value) : null,
  periodo: !saved.value && result.value?.esclusi.periodo ? { senzaData: result.value.esclusi.documenti_non_datati, ereditate: q.ereditate ? result.value.date?.quota_peso_ereditato ?? 0 : 0 } : null,
}) : [])
/** Ciò che serve per leggere i passi sotto una frase. In «Luoghi» i legami possono venire da relazioni anche a livelli spenti. */
const perIPassi = computed(() => ({
  ambito: ambitoDeiPassi(q), relazioni: vs.domanda === 'dove' || !!q.livelli?.length,
  copresenza: vs.domanda === 'dove' ? tipiLuogoAccesi.value.has(COPRESENZA_LUOGO) : q.copresenza !== false,
  nome: (id: number) => adj.value?.etichetta.get(id) ?? (nomiCollegati.value.get(id) || nomeLuogoNoto(id) || nomeDi(id)),
}))
const voceDomanda = computed(() => DOMANDE.find(d => d.id === vs.domanda)!)
const guidaDomanda = computed(() => !avanzata.value || (vs.domanda === 'ponte' && colore.value === 'ponti') ? voceDomanda.value.guida : voceDomanda.value.guidaAvanzata ?? '')
/** «Tempo»: chi sta al centro nei diversi periodi, dal riquadro della documentazione; vale finché non cambia l'ambito. */
const centriPeriodi = ref<number[]>([])
watch(() => JSON.stringify([vs.domanda, ambitoDocumentato(exploreParams(q))]), () => { centriPeriodi.value = [] })
const primiDomanda = computed(() => vs.domanda === 'tempo' && centriPeriodi.value.length ? centriPeriodi.value
  : vs.domanda === 'dove' ? (luoghiInLettura.value?.chi ?? []).filter(x => x.luoghi > 0).slice(0, 3).map(x => x.id)
  : (letturaDomanda.value?.primi ?? []).filter(p => !p.luogo).slice(0, 3).map(p => p.id))
const misuraBase = computed(() => misuraDellaDomanda(vs.domanda))
const dimensione = computed(() => avanzata.value ? sizeBy.value : misuraBase.value)
/** Nella base la grandezza segue la domanda anche dove non è una misura della rete: relazioni dichiarate, luoghi (REQ-UI-63). */
const valoriDomanda = computed<Map<number, number> | null>(() => {
  if (avanzata.value) return null
  if (vs.domanda === 'legami' && relazioniDisegnate.value.length) {
    const out = new Map<number, number>()
    for (const l of relazioniDisegnate.value) for (const id of [l.a, l.b]) out.set(id, (out.get(id) ?? 0) + 1)
    return out
  }
  return vs.domanda === 'dove' && luoghiInLettura.value ? new Map(luoghiInLettura.value.chi.map(x => [x.id, x.luoghi])) : null
})
const colore = computed(() => avanzata.value ? colorBy.value : vs.domanda === 'gruppi' ? 'comunita' : vs.domanda === 'ponte' ? 'ponti' : 'evidenza')
// nell'avanzata «Ponti» propone il suo disegno; lasciando la domanda tornano le scelte di prima, se non sono state cambiate
let disegnoPrima: { size: string; color: string } | null = null
watch(() => avanzata.value && vs.domanda === 'ponte', con => {
  if (con) {
    disegnoPrima = { size: sizeBy.value, color: colorBy.value }
    sizeBy.value = 'ponte'; colorBy.value = 'ponti'
  } else if (disegnoPrima) {
    if (sizeBy.value === 'ponte') sizeBy.value = disegnoPrima.size
    if (colorBy.value === 'ponti') colorBy.value = disegnoPrima.color
    disegnoPrima = null
  }
}, { immediate: true })

// ------------------------------------------------------------------ livelli delle relazioni (REQ-ANA-15, REQ-ANA-16)
// I livelli accesi (parentela, politico, feudale…) entrano nella rete calcolata dal server con la co-presenza: misure,
// comunità, «In evidenza», colori e dimensioni li seguono. Ogni arco con relazioni arriva con il peso per livello, i
// tipi, le origini e la certezza; qui prende il colore del suo livello. La domanda «Relazioni» li accende tutti.
const statoLivelli = computed(() => result.value?.livelli ?? null)
const disponibili = computed(() => statoLivelli.value?.disponibili ?? [])
const etichetteLivelli = computed<Record<string, string>>(() => Object.fromEntries(disponibili.value.map(l => [l.codice, l.etichetta])))
/** I livelli calcolati sono quelli chiesti: finché la risposta non arriva, le relazioni sono «in arrivo». */
const livelliAggiornati = computed(() => !!statoLivelli.value
  && [...statoLivelli.value.accesi].sort().join() === [...(q.livelli ?? [])].sort().join()
  && statoLivelli.value.copresenza === (q.copresenza !== false || !q.livelli?.length)
  && (q.livelli ?? []).every(k => (statoLivelli.value?.relazioni?.[k] ?? '') === (q.relazioni?.[k] ?? '')))
const relazioni = computed<RelazioniAmbito | 'carico' | 'spenti' | 'assenti' | null>(() => {
  if (STATIC) return 'assenti'                        // la versione dimostrativa non ha le relazioni
  if (!q.livelli?.length) return 'spenti'
  const r = result.value
  if (!r?.livelli || !livelliAggiornati.value) return 'carico'
  return {
    archi: r.strati?.archi ?? [], livelli: etichetteLivelli.value, accesi: r.livelli.accesi, copresenza: r.livelli.copresenza,
    coppie: Object.fromEntries(r.livelli.disponibili.map(l => [l.codice, coppieDi(l, q.relazioni?.[l.codice])])),
  }
})
const DEFAULT_PALETTE = '#7a2e1d,#1d5b7a,#2f6b3a,#a06a00,#5b3d7a,#7a5b1d,#1d7a6b,#7a1d4f'
const coloriLivello = computed<Record<string, string>>(() => {
  void tema.value
  const tavolozza = cssVar('--graph-palette', DEFAULT_PALETTE).split(',').map(x => x.trim())
  return coloriDeiLivelli(disponibili.value.map(l => l.codice), tavolozza, cssVar('--graph-label', '#222222'))
})
const ordineLivelli = (k: string) => { const i = disponibili.value.findIndex(l => l.codice === k); return i < 0 ? 99 : i }
/** Il primo livello acceso di un arco, nell'ordine del vocabolario: ne dà il colore. */
const livelloDi = (l: ArcoStrati) => disponibili.value.map(x => x.codice).find(k => (l.strati[k] ?? 0) > 0) ?? livelliDi(l)[0]
const relazioniDisegnate = computed(() => visibile.value && relazioni.value && typeof relazioni.value === 'object'
  ? relazioniNellaRete(visibile.value, relazioni.value.archi) : [])
const archiRelazione = computed(() => relazioniDisegnate.value.length
  ? relazioniDisegnate.value.map(l => ({ a: l.a, b: l.b, colore: coloriLivello.value[livelloDi(l)] ?? '#888', inferita: !l.validato })) : null)
const conInferite = computed(() => relazioniDisegnate.value.some(l => !l.validato))
const nodiConRelazioni = computed(() => vs.domanda === 'legami' ? [...new Set(relazioniDisegnate.value.flatMap(l => [l.a, l.b]))] : [])
function cambiaLivelli(v: { livelli: string[]; copresenza: boolean; pesi: Record<string, number>; relazioni?: Record<string, string> }) {
  q.livelli = v.livelli
  q.copresenza = v.livelli.length ? v.copresenza : true
  q.pesi = v.pesi
  q.relazioni = v.relazioni ?? {}
  // riaccesa la co-presenza, o spenti i livelli, non si guardano più le sole parentele
  if (!v.livelli.length || (q.legami === 'potenziali' && v.copresenza)) q.legami = ''
}
// ------------------------------------------------------------------ durata dei legami (REQ-RET-10)
/** Guardare le sole parentele toglie la co-presenza, che è un'interazione; tornando indietro si riaccende. */
function cambiaLegami(v: LegamiGuardati) {
  if (v === 'potenziali') q.copresenza = false
  else if (q.legami === 'potenziali') q.copresenza = true
  q.legami = v
}
const durateCambiate = computed(() => q.durate === 'nessuna' || !!Object.keys(q.durate ?? {}).length)
/** La legenda dei legami dentro il riquadro della rete (REQ-UI-43): come sulla mappa, aperta con la sola rete e chiusa accanto
 *  alla mappa o su uno schermo stretto; chi la apre o la chiude decide per quella vista. */
const pannelloRete = reactive<Record<string, boolean>>({})
const legendaReteAperta = computed(() => pannelloRete[vistaEff.value] ?? (vistaEff.value === 'grafo' && !telefono.value))
function apriLegendaRete() { pannelloRete[vistaEff.value] = !legendaReteAperta.value }
const legendaRete = computed(() => !statoLivelli.value || !disponibili.value.length ? null : {
  disponibili: disponibili.value, accesi: q.livelli ?? [], copresenza: q.copresenza !== false, pesi: q.pesi ?? {}, relazioni: q.relazioni ?? {}, colori: coloriLivello.value,
  avanzata: avanzata.value, unita: UNIT_LABEL[q.unita], inferite: conInferite.value, aperta: legendaReteAperta.value,
})
/** Peso nel testo di un legame (unità in comune), anche con i livelli accesi: «compare con» parla solo del testo. */
const archiPerCoppia = computed(() => new Map((result.value?.strati?.archi ?? []).map(l => [`${l.a}-${l.b}`, l])))
function pesoTesto(a: number, b: number, w: number) {
  const l = archiPerCoppia.value.get(a < b ? `${a}-${b}` : `${b}-${a}`)
  if (l) return l.strati.copresenza ?? 0
  if (!q.livelli?.length) return w
  return q.copresenza === false ? 0 : w / (q.pesi?.copresenza ?? 1)
}
// Tipi di relazione del vocabolario, per dire «fratello di» invece di «fratello-di»
const tipiRelazione = ref<Record<string, string>>({})
async function caricaVocabolario() {
  if (STATIC || Object.keys(tipiRelazione.value).length) return
  try { tipiRelazione.value = Object.fromEntries((await get<Vocabolario>('livelli/')).tipi.map(t => [t.codice, t.etichetta])) } catch { /* resta il codice */ }
}
watch(() => (q.livelli ?? []).length, n => { if (n) void caricaVocabolario() }, { immediate: true })
const nomeTipo = (t: string) => tipiRelazione.value[t] ?? t.replace(/-/g, ' ')
/** Disposizione ferma quando cambiano solo i livelli: il confronto si legge sullo stesso disegno (REQ-ANA-17). */
const fissa = ref(false)
let baseDisegno = ''
const senzaLivelli = (p: Record<string, string>) => { const { livelli: _l, copresenza: _c, pesi: _p, relazioni: _t, legami: _g, ...resto } = p; return exploreKey(resto) }

// Relazioni della scheda scelta (persona, luogo o gruppo), come le registra la revisione
const relazioniScelta = ref<Relazione[]>([])
const relazioniSceltaTotale = ref(0)
const relazioniInArrivo = ref(false)
let sceltaId = 0
const sceltoId = computed(() => selected.value ?? (luogo.value === null ? null : String(luogo.value)))
watch(sceltoId, async id => {
  const mio = ++sceltaId
  relazioniScelta.value = []; relazioniSceltaTotale.value = 0
  relazioniInArrivo.value = !!id && !STATIC
  if (!id || STATIC) return
  try {
    // l'indirizzo di Esplora, aperto anche ai visitatori: senza le rifiutate e senza i dati della revisione
    const r = await get<Page<Relazione>>('esplora/relazioni/', { entita: id })
    if (mio !== sceltaId) return
    relazioniScelta.value = r.results.filter(x => x.status !== 'rifiutato' && x.status !== 'rinviato')
    relazioniSceltaTotale.value = r.count - (r.results.length - relazioniScelta.value.length)
  } catch { /* le relazioni sono un di più: la selezione resta utile anche senza */ }
  finally { if (mio === sceltaId) relazioniInArrivo.value = false }
})
/** Dall'altra scheda di una relazione: nel grafo se c'è; altrimenti una persona diventa il centro della rete, un luogo si
 *  sceglie sulla mappa. */
function apriRelazione(x: { id: number; label: string; kind: string }) {
  if (adj.value?.vicini.has(x.id)) scegliNodo(String(x.id))
  else if (x.kind === 'person') focusPerson(x.id, x.label)
  else scegliLuogo(x.id)
}
const STATO_BREVE: Record<string, string> = { 'non verificato': tr('da rivedere'), convalidato: tr('convalidata'), corretto: tr('corretta') }
const inferita = (r: Relazione) => r.origine === 'modulo' && r.status === 'non verificato'
/** Profilo per livello della scheda scelta (REQ-ANA-17): le relazioni dei passi, con il passo, e le parentele di
 *  Wikidata degli archi disegnati; un tipo che sta in due livelli (erede: parentela ed economico) compare in entrambi. */
const profilo = computed<GruppoProfilo[]>(() => {
  const io = sceltoId.value === null ? null : Number(sceltoId.value)
  if (io === null) return []
  const voci = new Map<string, VoceProfilo[]>()
  const metti = (k: string, v: VoceProfilo) => voci.set(k, [...(voci.get(k) ?? []), v])
  for (const r of relazioniScelta.value) {
    const v: VoceProfilo = { chiave: `f${r.id}`, soggetto: r.soggetto, oggetto: r.oggetto, tipo: r.tipo_etichetta, origine: r.origine,
      stato: r.status, inferita: inferita(r), contesto: r.contesto, fonte: r.fonte, versione: r.versione, documento_id: r.documento_id, date: r.date }
    for (const k of r.livelli.length ? r.livelli : ['altro']) metti(k, v)
  }
  for (const l of relazioniDisegnate.value) {
    if ((l.a !== io && l.b !== io) || !(l.origini.wikidata || l.origini['norman-sicily'])) continue
    const altro = l.a === io ? l.b : l.a
    const me = { id: io, label: nomeDi(io), kind: 'person' }
    const lui = { id: altro, label: adj.value?.etichetta.get(altro) ?? nomeDi(altro), kind: 'person' }
    for (const k of livelliDi(l)) metti(k, { chiave: `w${l.a}-${l.b}-${k}`, soggetto: me, oggetto: lui, tipo: `— ${l.tipi.map(nomeTipo).join(', ')} —`,
      origine: l.origini.wikidata ? 'wikidata' : 'norman-sicily', inferita: false })
  }
  const ordine = [...disponibili.value.map(l => l.codice), 'altro']
  return [...voci.entries()].sort((x, y) => ordine.indexOf(x[0]) - ordine.indexOf(y[0])).map(([k, v]) => ({
    codice: k, etichetta: etichetteLivelli.value[k] ?? (k === 'altro' ? tr('altre relazioni') : k), colore: coloriLivello.value[k] ?? '#888',
    acceso: (q.livelli ?? []).includes(k), voci: v,
  }))
})
const disegnato = (id: number) => !!adj.value?.vicini.has(id)

// ------------------------------------------------------------------ il legame scelto (REQ-ANA-17)
// Un clic su un legame del grafo: peso, livelli, tipi, origini e certezza, con le prove (i passi delle relazioni e
// quelli in cui le due schede sono citate insieme).
const legameScelto = ref<[number, number] | null>(null)
function scegliLegame(a: number, b: number) {
  legameScelto.value = a < b ? [a, b] : [b, a]
  selected.value = null; luogo.value = null; coppiaLuoghi.value = null
  pannello.value = 'nodo'
}
const CERTEZZA: Record<string, string> = { low: tr('bassa'), medium: tr('media'), high: tr('alta') }
const dettaglioLegame = computed(() => {
  const l = legameScelto.value
  const v = visibile.value
  if (!l || !v) return null
  const e = v.edges.find(([x, y]) => (x === l[0] && y === l[1]) || (x === l[1] && y === l[0]))
  if (!e) return null
  const arco = archiPerCoppia.value.get(`${l[0]}-${l[1]}`) ?? null
  const ordine = disponibili.value.map(x => x.codice)
  const nome = (id: number) => adj.value?.etichetta.get(id) ?? nomeDi(id)
  return {
    a: l[0], b: l[1], nomeA: nome(l[0]), nomeB: nome(l[1]), peso: e[2], testo: pesoTesto(l[0], l[1], e[2]),
    livelli: arco ? livelliDi(arco).sort((x, y) => ordine.indexOf(x) - ordine.indexOf(y)).map(k => ({
      codice: k, etichetta: etichetteLivelli.value[k] ?? k, colore: coloriLivello.value[k] ?? '#888', n: arco.strati[k], peso: q.pesi?.[k] ?? 1 })) : [],
    tipi: (arco?.tipi ?? []).map(nomeTipo),
    origini: Object.entries(arco?.origini ?? {}).map(([k, n]) => `${ORIGINI_RELAZIONE[k] ?? k}${n > 1 ? ` (${n})` : ''}`),
    certezze: (arco?.certezze ?? []).map(c => CERTEZZA[c] ?? c), validato: arco?.validato ?? true, conRelazioni: !!arco,
    durate: (arco?.durate ?? []).map(x => `${nomeTipo(x.tipo)}: ${descriviDurata(x)}`), potenziale: !!arco?.potenziale,
    soloArchivi: !!arco && Object.keys(arco.origini).length > 0 && Object.keys(arco.origini).every(k => ARCHIVI_MODERNI.has(k)),
  }
})
const passiInsieme = ref<PassiInsieme | 'carico' | 'errore' | null>(null)
const proveRelazioni = ref<Relazione[]>([])
const proveInArrivo = ref(false)
let legameId = 0
watch(() => [dettaglioLegame.value?.a, dettaglioLegame.value?.b, dettaglioLegame.value?.testo, dettaglioLegame.value?.conRelazioni], async () => {
  const d = dettaglioLegame.value
  const mio = ++legameId
  passiInsieme.value = null; proveRelazioni.value = []; proveInArrivo.value = false
  if (!d || STATIC) return
  if (d.testo > 0) {
    passiInsieme.value = 'carico'
    leggiPassiInsieme(ambitoDeiPassi(q), d.a, d.b)
      .then(r => { if (mio === legameId) passiInsieme.value = r }, () => { if (mio === legameId) passiInsieme.value = 'errore' })
  }
  if (d.conRelazioni) {
    proveInArrivo.value = true
    try {
      const r = await relazioniTra(d.a, d.b)
      if (mio === legameId) proveRelazioni.value = r
    } catch { /* le prove dei passi sono un di più */ }
    finally { if (mio === legameId) proveInArrivo.value = false }
  }
})

// Connessione comune (REQ-ANA-25)
const comuni = computed(() => visibile.value && luogo.value === null ? connessioneComune(visibile.value, q.persone) : [])
// Grafo ↔ mappa: chi resta acceso
const personeDelLuogo = computed(() => luogo.value === null ? new Map<number, PerTipo>()
  : personePerTipo(legamiPL.value, legamiTipizzati.value, luogo.value, tipiLuogoAccesi.value))
const accesiGrafo = computed<number[] | null>(() => {
  if (dettaglioLegame.value) return [dettaglioLegame.value.a, dettaglioLegame.value.b]
  if (dettaglioCoppia.value) return dettaglioCoppia.value.persone.map(p => p.id)
  if (luogo.value !== null) return [...personeDelLuogo.value.keys()]
  if (selected.value && adj.value?.vicini.has(Number(selected.value)))
    return [Number(selected.value), ...adj.value.vicini.get(Number(selected.value))!.keys()]
  if (nodiConRelazioni.value.length) return nodiConRelazioni.value     // «Relazioni»: accese le persone legate
  return null
})
const chiSullaMappa = computed<number[]>(() => selected.value && selectedRow.value?.tipo === 'person' ? [Number(selected.value)]
  : luogo.value === null ? q.persone : [])
const luoghiLegati = computed(() => luoghiPerTipo(legamiPL.value, legamiTipizzati.value, chiSullaMappa.value, tipiLuogoAccesi.value))
/** Senza una persona scelta, i legami di ogni luogo con tutte le persone in vista: i colori della legenda valgono sempre (REQ-ANA-37). */
const legamiDeiLuoghi = computed(() => chiSullaMappa.value.length ? luoghiLegati.value : luoghiPerTipo(legamiPL.value, legamiTipizzati.value, null, tipiLuogoAccesi.value))
const luoghiSenzaPersone = computed(() => chiSullaMappa.value.length || !collegamenti.value || !legamiDeiLuoghi.value.size ? []
  : luoghiMappa.value.filter(l => !legamiDeiLuoghi.value.has(l.id)).map(l => l.id))
const coloreSenzaPersone = computed(() => { void tema.value; return cssVar('--map-coast', '#a7b0ba') })
const coloriMappa = computed<Record<number, string>>(() => ({
  ...Object.fromEntries(luoghiSenzaPersone.value.map(id => [id, coloreSenzaPersone.value])),
  ...Object.fromEntries([...legamiDeiLuoghi.value.entries()].map(([id, t]) => [id, coloriTipiLuogo.value[tipoPrincipale(t)]])),
}))
const rilievoMappa = computed(() => [...legamiDeiLuoghi.value.entries()].filter(([, t]) => tipoPrincipale(t) !== COPRESENZA_LUOGO).map(([id]) => id))
// Rete tra luoghi (REQ-ANA-04): luoghi uniti dalle persone legate a entrambi, con gli stessi filtri e tipi di legame della mappa.
const conReteLuoghi = computed(() => !!vs.reteLuoghi)
const luoghiDiOgnuno = computed(() => luoghiDellePersone(legamiPL.value, legamiTipizzati.value, tipiLuogoAccesi.value, new Set(luoghiMappa.value.map(l => l.id))))
const legamiDiLuoghi = computed(() => legamiTraLuoghi(luoghiDiOgnuno.value))
const personeELuoghi = computed(() => conReteLuoghi.value && conMappa.value ? luoghiDiOgnuno.value : new Map<number, Set<number>>())
const tuttiLegamiLuoghi = computed(() => conReteLuoghi.value && conMappa.value ? legamiDiLuoghi.value : [])
/** Per la lettura di «Luoghi»: persone per luogo, luoghi uniti, chi è legato a più luoghi tra le persone disegnate. */
const luoghiInLettura = computed<LuoghiInLettura | null>(() => {
  if (vs.domanda !== 'dove' || !luoghiDiOgnuno.value.size) return null
  const persone = new Map<number, number>()
  for (const suoi of luoghiDiOgnuno.value.values()) for (const l of suoi) persone.set(l, (persone.get(l) ?? 0) + 1)
  const chi = (visibile.value?.nodes ?? []).flatMap(([id, label]) => { const n = luoghiDiOgnuno.value.get(id)?.size; return n ? [{ id, label, luoghi: n }] : [] })
    .sort((a, b) => b.luoghi - a.luoghi || a.label.localeCompare(b.label, LOCALE))
  return { persone, legami: legamiDiLuoghi.value, nome: nomeLuogo, chi, diOgnuno: luoghiDiOgnuno.value }
})
/** Quelli disegnati: di tutta la mappa, del luogo scelto, o tra i luoghi della persona scelta. */
const reteLuoghi = computed(() => legamiDaDisegnare(tuttiLegamiLuoghi.value, typeof vs.reteLuoghi === 'number' ? vs.reteLuoghi : null,
  luogo.value, chiSullaMappa.value.length ? new Set(luoghiLegati.value.keys()) : null))
const quantiLegamiLuoghi = computed(() => tr('{0} di {1}', { 0: num(reteLuoghi.value.legami.length), 1: volte(reteLuoghi.value.totale, tr('legame'), tr('legami')) }))
const sogliaInBreve = computed(() => `${tr('Persone in comune, almeno')} ${num(reteLuoghi.value.soglia)} · ${quantiLegamiLuoghi.value}`)
function alternaReteLuoghi() { vs.reteLuoghi = vs.reteLuoghi ? null : 'auto'; coppiaLuoghi.value = null; void vai() }
/** Un numero non valido, o il campo vuoto, riporta alla soglia automatica. */
function cambiaSoglia(e: Event) {
  const n = Math.round(Number((e.target as HTMLInputElement).value))
  vs.reteLuoghi = Number.isFinite(n) && n >= 1 ? Math.min(n, 99999) : 'auto'
  void vai()
}
/** I luoghi più uniti a quello scelto, con le persone in comune. */
const luoghiUniti = computed(() => luogo.value === null ? []
  : tuttiLegamiLuoghi.value.filter(([a, b]) => a === luogo.value || b === luogo.value).map(([a, b, n]) => [a === luogo.value ? b : a, n] as [number, number]))
/** Il legame tra due luoghi scelto, con chi li unisce; sparisce da sé se i filtri lo tolgono. */
const dettaglioCoppia = computed(() => {
  const c = coppiaLuoghi.value
  if (!c) return null
  const persone = personeInComune(personeELuoghi.value, c[0], c[1])
  return persone.length ? { a: c[0], b: c[1], persone } : null
})
function scegliCoppia(a: number, b: number) {
  togliSelezione()
  coppiaLuoghi.value = a < b ? [a, b] : [b, a]
  pannello.value = 'nodo'
}
/** Linee sulla mappa; scelto un legame resta visibile anche se la soglia, senza il luogo di prima, non lo mostrerebbe. */
const lineeMappa = computed<LegameLL[]>(() => {
  const d = dettaglioCoppia.value, l = reteLuoghi.value.legami
  return d && !l.some(([a, b]) => a === d.a && b === d.b) ? [...l, [d.a, d.b, d.persone.length]] : l
})
const accesiMappa = computed<number[] | null>(() => {
  if (chiSullaMappa.value.length && !dettaglioCoppia.value) return [...luoghiLegati.value.keys()]
  if (dettaglioCoppia.value) return [dettaglioCoppia.value.a, dettaglioCoppia.value.b]
  if (luogo.value !== null && reteLuoghi.value.legami.length) return [...new Set(reteLuoghi.value.legami.flatMap(([a, b]) => [a, b]))]
  return null
})
const unitaPlurale = computed(() => ({ sentence: tr('frasi'), paragraph: tr('paragrafi'), document: tr('documenti') } as Record<string, string>)[q.unita])
const pesoUnita = (w: number) => volte(w, UNIT_SHORT[q.unita], unitaPlurale.value)
/** Il suggerimento di un luogo. Si scrive per quello che si guarda: prepararli tutti a ogni scelta rallentava la risposta. */
const noteMappa = computed(() => {
  const legami = legamiDeiLuoghi.value
  if (!chiSullaMappa.value.length) return (id: number) => { const t = legami.get(id); return t ? tr('con le persone in vista: {0}', { 0: descrivi(t) }) : '' }
  const chi = chiSullaMappa.value.length === 1 ? breve(nomeDi(chiSullaMappa.value[0])) : tr('le persone scelte')
  return (id: number) => { const t = legami.get(id); return t ? `${chi}: ${descrivi(t)}` : '' }
})
const soloCopresenza = computed(() => [...tipiLuogoAccesi.value].every(k => k === COPRESENZA_LUOGO || !tipiLuogo.value.find(t => t.codice === k)?.coppie))
/** La mappa c'è se l'ambito ha luoghi con coordinate; altrimenti al suo posto si dice perché manca. */
const conCerchi = computed(() => ambitoConLuoghi.value || luoghiMappa.value.length > 0)
const inferenzeDaRivedere = computed(() => q.inferenze ? 0 : result.value?.legami_luoghi?.fuori?.inferenze_non_riviste ?? 0)
/** Qualcosa resta fuori dalla mappa: il segno delle note lo dice anche da chiuso. */
const limitiMappa = computed(() => disegnoFiltrato.value || senzaCoordinate.value > 0 || collegamentiSenzaPeriodo.value || inferenzeDaRivedere.value > 0)
const guidaMappa = computed(() => {
  if (dettaglioCoppia.value) return tr('{0} – {1}: nel grafo restano accese le persone legate a entrambi.', { 0: nomeLuogo(dettaglioCoppia.value.a), 1: nomeLuogo(dettaglioCoppia.value.b) })
  if (tipiLuogoAccesi.value.size && !luoghiMappa.value.length) return tr('Nessun luogo con i filtri e i tipi di legame accesi.')
  if (!tipiLuogoAccesi.value.size) return tr('Nessun tipo di legame acceso: accendine uno nella legenda per vedere i luoghi delle persone.')
  const uno = luoghiLegati.value.size === 1
  const come = soloCopresenza.value ? tr('{0} {1} con', { 0: uno ? tr('citato') : tr('citati'), 1: UNIT_LABEL[q.unita] }) : (uno ? tr('legato a') : tr('legati a'))
  if (chiSullaMappa.value.length && selected.value)
    return tr('{0} {come} {2}, {3} per tipo di legame.{4}', { 0: volte(luoghiLegati.value.size, tr('luogo'), tr('luoghi')), come, 2: nomeDi(chiSullaMappa.value[0]), 3: uno ? tr('colorato') : tr('colorati'), 4: (soloCopresenza.value ? ` ${tr('Non dice che la persona vi sia stata.')}` : '') })
  if (luogoScelto.value) return tr('{0}: nel grafo restano accese le {1} persone {2}.', { 0: luogoScelto.value.label, 1: [...personeDelLuogo.value.keys()].filter(disegnato).length, 2: soloCopresenza.value ? tr('citate con esso {0}', { 0: UNIT_LABEL[q.unita] }) : tr('legate al luogo') })
  if (chiSullaMappa.value.length) return tr('Colorati per tipo di legame i luoghi {0} le persone scelte.', { 0: soloCopresenza.value ? tr('citati {0} con', { 0: UNIT_LABEL[q.unita] }) : tr('legati a') })
  return tr('Tocca un luogo per vedere nel grafo chi gli è legato; tocca una persona per vedere qui solo i suoi luoghi. Il colore dice il tipo di legame.')
})
const avvisoGrafo = computed(() => {
  if (luogoScelto.value) return tr('{0} a {1}; le altre sono attenuate.', { 0: volte(personeDelLuogo.value.size, tr('persona legata'), tr('persone legate')), 1: luogoScelto.value.label })
  if (q.persone.length >= 2) return comuni.value.length
    ? tr('{0} con tutte le persone scelte, in evidenza nel grafo: {1}{2}.', { 0: comuni.value.length === 1 ? tr('1 persona compare') : tr('{0} persone compaiono', { 0: comuni.value.length }), 1: comuni.value.slice(0, 4).map(id => breve(nomeDi(id))).join(', '), 2: comuni.value.length > 4 ? ` ${tr('e altre {0}', { 0: comuni.value.length - 4 })}` : '' })
    : tr('Nessuno compare con tutte le persone scelte: le loro reti si toccano solo attraverso di loro.')
  return ''
})

// Selezione: il nodo o il luogo scelto
/** Con chi compare nel testo il nodo scelto (non le relazioni: quelle sono nel profilo per livello). */
const viciniTesto = computed(() => {
  if (!selected.value || !adj.value) return []
  const io = Number(selected.value)
  const m = adj.value.vicini.get(io)
  return m ? [...m.entries()].map(([id, w]) => [id, pesoTesto(io, id, w)] as [number, number]).filter(([, w]) => w > 0).sort((a, b) => b[1] - a[1]) : []
})
const viciniScelto = computed(() => viciniTesto.value.slice(0, 6))
const gradoScelto = computed(() => viciniTesto.value.length)
const luoghiScelto = computed(() => selected.value
  ? [...luoghiPerTipo(legamiPL.value, legamiTipizzati.value, [Number(selected.value)], tipiLuogoAccesi.value).entries()].slice(0, 8) : [])
const nomeLuogoNoto = (id: number) => (collegamenti.value?.luoghi ?? []).find(l => l.id === id)?.label
  ?? luoghiMappa.value.find(l => l.id === id)?.label
const nomeLuogo = (id: number) => nomeLuogoNoto(id)
  ?? nomiCollegati.value.get(id) ?? tr('luogo {id}', { id })
const nomiCollegati = computed(() => new Map((collegamenti.value?.nodes ?? []).map(n => [n[0], n[1]])))
const nomePersona = (id: number) => nomiCollegati.value.get(id) ?? nomeDi(id)
const effetto = computed(() => senza.value !== null && disegnabile.value ? effettoSenza(disegnabile.value, senza.value) : null)
function alternaSenza(id: number) { senza.value = senza.value === id ? null : id }

// Etichetta della rete: secondo chi (avvertenza sulla fonte)
const narrativa = computed(() => {
  const e = avail.value?.edizioni ?? []
  return e.length > 0 && e.every(x => x.tipo === 'narrativa')
})

// ------------------------------------------------------------------ etichette delle scelte attive (REQ-UI-12)
function nomeLivelloAcceso(k: string): string {
  const l = disponibili.value.find(x => x.codice === k)
  return l ? nomeRistretto(l, q.relazioni?.[k]) : k
}
interface Etichetta { testo: string; togli?: () => void; aria?: string; tipo?: string }
const etichette = computed<Etichetta[]>(() => {
  const out: Etichetta[] = [{ testo: scopeLabel.value, togli: scopeLabel.value === tr('tutto il portale') ? undefined : togliAmbito, aria: tr('Torna a tutte le fonti') }]
  if (q.dal !== null || q.al !== null) out.push({ testo: `${q.dal ?? '…'}–${q.al ?? '…'}`, togli: () => setPeriod(null, null), aria: tr('Togli il periodo') })
  if (q.unita !== 'sentence') out.push({ testo: tr('legame {0}', { 0: UNIT_LABEL[q.unita] }), togli: () => { q.unita = 'sentence' }, aria: tr('Torna alla frase') })
  if (!soloPersone.value) out.push({ testo: q.tipi.map(t => KIND_LABEL[t]).join(` ${tr('e')} `), togli: () => { q.tipi = ['person'] }, aria: tr('Solo persone') })
  for (const id of q.persone) out.push({ testo: tr('intorno a {0}', { 0: breve(nomeDi(id)) }), togli: () => togliPersona(id), aria: tr('Togli {0}', { 0: nomeDi(id) }), tipo: 'persona' })
  if (q.persone.length && q.raggio !== 1) out.push({ testo: tr('{0} passi', { 0: q.raggio }), togli: () => { q.raggio = 1 }, aria: tr('Un passo solo') })
  if (luogoScelto.value) out.push({ testo: tr('luogo: {0}', { 0: luogoScelto.value.label }), togli: () => { luogo.value = null }, aria: tr('Togli il luogo {0}', { 0: luogoScelto.value.label }), tipo: 'luogo' })
  if (senza.value !== null) out.push({ testo: tr('senza {0}', { 0: breve(nomeDi(senza.value)) }), togli: () => { senza.value = null }, aria: tr('Rimetti {0}', { 0: nomeDi(senza.value) }), tipo: 'senza' })
  if (q.inferenze) out.push({ testo: tr('con menzioni inferite'), togli: () => scegliInferenze(false), aria: tr('Togli le menzioni inferite'), tipo: 'inferite' })
  if (q.ereditate) out.push({ testo: tr('con date ereditate'), togli: () => { scegliEreditate(false) }, aria: tr('Solo date proprie'), tipo: 'ereditate' })
  if (q.vita) out.push({ testo: q.vita === 'note' ? tr('solo persone in vita, con date note') : tr('solo persone in vita'), togli: () => { q.vita = '' },
    aria: tr('Tieni anche chi non era in vita'), tipo: 'vita' })
  if (q.interazioni === 2) out.push({ testo: tr('interazioni valide anche l\'anno dopo'), togli: () => { q.interazioni = 1 },
    aria: tr('Conta le interazioni solo nel loro anno'), tipo: 'durata' })
  if (durateCambiate.value) out.push({ testo: q.durate === 'nessuna' ? tr('legami solo negli anni attestati') : tr('durata dei legami cambiata'), togli: () => { q.durate = {} },
    aria: tr('Torna alle durate di partenza'), tipo: 'durata' })
  if (q.legami) out.push({ testo: q.legami === 'attivi' ? tr('solo legami attivi') : tr('solo parentele'), togli: () => cambiaLegami(''),
    aria: tr('Mostra legami attivi e parentele'), tipo: 'legami' })
  if (q.ufficio) out.push({ testo: tr('senza presenze d\'ufficio'), togli: () => { q.ufficio = false }, aria: tr('Rimetti le presenze d\'ufficio'), tipo: 'ufficio' })
  if (q.edizioniSeparate) out.push({ testo: tr('edizioni contate da sé'), togli: () => { q.edizioniSeparate = false },
    aria: tr('Conta una volta lo stesso atto in più edizioni'), tipo: 'concordanze' })
  if (q.livelli?.length) out.push({
    testo: tr('con {0}{1}', { 0: [...q.livelli].sort((a, b) => ordineLivelli(a) - ordineLivelli(b)).map(nomeLivelloAcceso).join(', '), 1: q.copresenza === false ? tr(', senza co-presenza') : '' }),
    togli: () => cambiaLivelli({ livelli: [], copresenza: true, pesi: {} }), aria: tr('Spegni i livelli delle relazioni'), tipo: 'livelli' })
  if (vista.pesoMinimo > 0) out.push({ testo: tr('peso almeno {0}', { 0: num(vista.pesoMinimo) }), togli: () => { vista.pesoMinimo = 0 }, aria: tr('Togli il peso minimo'), tipo: 'disegno' })
  if (massimoScelto.value) out.push({ testo: tr('i {0} nodi più forti', { 0: num(massimoScelto.value) }), togli: () => { massimoScelto.value = null }, aria: tr('Togli il limite ai nodi disegnati'), tipo: 'disegno' })
  if (vista.soloComponentePrincipale) out.push({ testo: tr('solo la componente principale'), togli: () => { vista.soloComponentePrincipale = false }, aria: tr('Tutte le componenti'), tipo: 'disegno' })
  if (q.personale) out.push({ testo: result.value?.vista?.tipo === 'personale' ? tr('con le mie {0} decisioni', { 0: result.value.vista.decisioni }) : tr('con le mie decisioni'),
    togli: () => { q.personale = false }, aria: tr('Senza le mie decisioni'), tipo: 'personale' })
  return out
})

// ------------------------------------------------------------------ cronologia dei passi (REQ-UI-17)
interface Passo { q: Record<string, string>; vs: StatoVista; sel: string | null; luogo: number | null; senza: number | null; ordine: OrdineMatrice }
const cronologia = new Cronologia<Passo>()
const quantiIndietro = ref(0)
const quantiAvanti = ref(0)
let navigando = false
const passo = computed<Passo>(() => ({ q: exploreParams(q), vs: { ...vs }, sel: selected.value, luogo: luogo.value, senza: senza.value, ordine: ordineMatrice.value }))
watch(() => JSON.stringify(passo.value), (_nuovo, vecchio) => {
  if (navigando || !vecchio || !pronto) return
  cronologia.registra(JSON.parse(vecchio) as Passo)
  quantiIndietro.value = cronologia.storia.length; quantiAvanti.value = cronologia.futuro.length
})
async function ripristina(p: Passo | null) {
  if (!p) return
  navigando = true
  Object.assign(q, parseExplore(p.q))
  Object.assign(vs, p.vs)
  livelliDellaDomanda = ''; reteDellaDomanda = false
  selected.value = p.sel; luogo.value = p.luogo; senza.value = p.senza; ordineMatrice.value = p.ordine
  notaModo.value = ''
  quantiIndietro.value = cronologia.storia.length; quantiAvanti.value = cronologia.futuro.length
  await nextTick()
  navigando = false
}
const indietro = () => ripristina(cronologia.indietro(passo.value))
const avanti = () => ripristina(cronologia.avanti(passo.value))

// ------------------------------------------------------------------ esportare ciò che si vede (REQ-ESP-06…09)
const esporta = ref(false)
const esito = ref('')
const chiudiEsporta = ref<HTMLButtonElement | null>(null)
async function apriEsporta() { esporta.value = true; esito.value = ''; await nextTick(); chiudiEsporta.value?.focus() }
function tasto(e: KeyboardEvent) {
  if (e.key !== 'Escape' || e.defaultPrevented) return
  if (esporta.value) esporta.value = false
  else if (noteAperte.value) noteAperte.value = false
  else if (telefono.value && filtersOpen.value) filtersOpen.value = false
  else if (!document.fullscreenElement) lasciaTuttaPagina()
}
const indirizzoCompleto = computed(() => {
  const r = router.resolve({ name: 'esplora', query: indirizzo(saved.value ? { rete: String(saved.value.id) } : {}) })
  try { return new URL(r.href, window.location.href).href } catch { return r.href }
})
const descrizioneScelte = computed(() => [
  ...etichette.value.map(e => e.testo), tr('modalità {0}', { 0: tr(vs.modo === 'base' ? 'Base' : 'Avanzata').toLowerCase() }),
  q.persone.length >= 2 ? tr('connessione comune: {0} persone', { 0: comuni.value.length }) : '',
].filter(Boolean).join(' · '))
const fontiUsate = computed(() => (avail.value?.edizioni ?? [])
  .map(e => tr('{0} ({1}), versione {2}{3}', { 0: e.titolo, 1: e.portale, 2: e.versione, 3: e.etichetta ? ` «${e.etichetta}»` : '' })))
const vistaCitata = computed<VistaCitata>(() => ({
  titolo: letturaDomanda.value?.titolo ?? tr('Esplora'), scelte: descrizioneScelte.value, fonti: fontiUsate.value,
  impronta: graph.value?.sha256 ?? '', indirizzo: indirizzoCompleto.value, consultata: new Date(),
}))
const citazione = computed(() => cita(vistaCitata.value, 'testo'))
const formato = ref<FormatoCitazione>('testo')
const citazioneScelta = computed(() => cita(vistaCitata.value, formato.value))
const scheda = computed(() => [
  [tr('Domanda'), letturaDomanda.value?.titolo ?? ''],
  [tr('Esportata il'), new Date().toLocaleString(LOCALE, { dateStyle: 'long', timeStyle: 'short' })],
  [tr('Indirizzo'), indirizzoCompleto.value],
  [tr('Fonti'), fontiUsate.value.join('; ') || scopeLabel.value],
  [tr('Rete'), tr('{0}{1} citati {2}; {3} con legami, {4} legami disegnati; impronta {5}', { 0: KIND_LABEL[q.tipi[0]] ?? tr('nodi'), 1: q.tipi.length > 1 ? ` ${tr('e altri tipi')}` : '', 2: UNIT_LABEL[q.unita], 3: nodiConLegami.value, 4: archiVisibili.value, 5: graph.value?.sha256 ?? '–' })],
  [tr('Scelte'), descrizioneScelte.value],
  ...(conPeriodo.value && q.livelli?.length && result.value?.durate ? [[tr('Durata dei legami'), regoleInParole(result.value.durate)]] : []),
  ...(ufficioRete.value ? [[tr('Presenze d\'ufficio'), tolteUfficio.value.length
    ? tr('Tolte dalla rete: {0}.', { 0: tolteUfficio.value.map(x => `${x.label} (${perchePresenza(x)})`).join('; ') }) : tr('Nessuna presenza d\'ufficio da togliere: la rete non cambia.')]] : []),
  [tr('Lettura'), (letturaDomanda.value?.frasi ?? []).map(conBase).join(' ')],
  ...(limitiFrasi.value.length ? [[tr('Limiti della lettura'), limitiFrasi.value.join(' ')]] : []),
  ...(conMappa.value && significatiAccesi.value.length
    ? [[tr('Legami persona–luogo'), significatiAccesi.value.map(t => `${t.etichetta}${t.origine === 'esterno' ? ` ${tr('(dato esterno)')}` : ''}: ${t.significato}`).join('; ')]] : []),
  ...(conMappa.value && conReteLuoghi.value ? [[tr('Rete tra luoghi'), tr('{SIGNIFICATO_RETE_LUOGHI} Disegnati {1} su {2}, con almeno {3} in comune.', { SIGNIFICATO_RETE_LUOGHI, 1: volte(reteLuoghi.value.legami.length, tr('legame'), tr('legami')), 2: num(reteLuoghi.value.totale), 3: volte(reteLuoghi.value.soglia, tr('persona'), tr('persone')) })]] : []),
  [tr('Avvertenze'), tr('{0}La co-presenza dice chi è citato con chi, non che rapporto c\'era.{1}{2}{3}', { 0: narrativa.value ? `${tr('Rete secondo l\'autore della fonte narrativa.')} ` : '', 1: q.inferenze ? ` ${tr('Comprende menzioni inferite.')}` : '', 2: vitaAttiva.value ? ` ${tr('Solo persone in vita secondo le date degli archivi esterni: {0} tolte; {1} mostrate senza date note.', { 0: num(vitaAttiva.value.tolte_totale ?? 0), 1: num(vitaAttiva.value.senza_date) })}` : '', 3: q.ereditate && result.value?.date?.documenti_con_data_ereditata ? ` ${tr('Nel periodo il {0} del peso viene da date ereditate dalla fonte o dalla raccolta ({1} documenti): vale per tutta l\'opera, non per il passo, e può mettere insieme persone di tempi diversi.', { 0: pct(result.value.date.quota_peso_ereditato), 1: result.value.date.documenti_con_data_ereditata })}` : '' })],
  [tr('Licenze'), tr('dati derivati CC BY-NC-SA 4.0 · software AGPL-3.0-or-later')],
  [tr('Attribuzione'), CREDITI_TESTO],
  [tr('Citazione'), citazione.value],
] as [string, string][])
async function copia(testo: string, cosa: string) {
  try { await navigator.clipboard.writeText(testo); esito.value = tr('{cosa} copiata.', { cosa }) }
  catch { esito.value = tr('Non è stato possibile copiare: seleziona il testo della {0} qui sotto.', { 0: cosa.toLowerCase() }) }
}
function scarica(nome: string, contenuto: string | Blob, tipo = '') {
  try {
    const url = URL.createObjectURL(typeof contenuto === 'string' ? new Blob([contenuto], { type: tipo }) : contenuto)
    const a = document.createElement('a')
    a.href = url; a.download = nome; a.click()
    setTimeout(() => URL.revokeObjectURL(url), 1000)
    esito.value = tr('Scaricato {nome}.', { nome })
  } catch { esito.value = tr('Questo browser non permette di scaricare il file.') }
}
const nomeFile = computed(() => `msn-${(graph.value?.sha256 ?? 'rete').slice(0, 12)}`)
/** La rete com'è disegnata, per chi ha un account (REQ-ESP-01): la scrive il server, con i filtri della vista. */
function reteDaScaricare() {
  const v = visibile.value!, g = graph.value!
  const salvata = saved.value && !sameAsSaved.value ? saved.value.id : undefined
  return {
    ...(salvata ? { rete: salvata } : { parametri: exploreParams(q) }), impronta: g.sha256,
    ...(v.nodes.length < g.nodes.length ? { nodi: v.nodes.map(n => n[0]) } : {}),
    ...(vista.pesoMinimo > 0 ? { peso_minimo: vista.pesoMinimo } : {}),
    ponte: Object.fromEntries([...(ponti.value?.valori ?? [])].filter(([, x]) => x > 0)),
  }
}
function scaricaCitazione() {
  const f = FORMATI.find(x => x.id === formato.value)!
  scarica(`${nomeFile.value}-citazione.${f.estensione}`, citazioneScelta.value.trimEnd() + (f.id === 'ris' ? '\r\n' : '\n'), f.tipo)
}
function scaricaScheda() {
  scarica(`${nomeFile.value}-scheda.txt`, scheda.value.map(([k, v]) => `${k}: ${v}`).join('\n') + '\n', 'text/plain')
}

// ------------------------------------------------------------------ versione dimostrativa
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
  vai()
  explore()
}

let pronto = false
const superata = computed(() => reteSuperata(fase.value) && !!graph.value)
const ICONE_VISTE: Record<Mostra, Component> = { grafo: Network, insieme: Columns2, mappa: IconaMappa, matrice: Grid3x3, analisi: Table2 }
const SPIEGA_VISTE: Record<Mostra, string> = {
  grafo: tr('Grafo: chi è citato con chi'), insieme: tr('Grafo e mappa affiancati, collegati nei due sensi'),
  mappa: tr('Mappa dei luoghi citati'), matrice: tr('Matrice dei legami, per gruppi'),
  analisi: tr('Analisi: in evidenza e misure per nodo'),
}
/** Dall'analisi un clic su un nome lo sceglie e torna al grafo, dove lo si vede al centro. */
function dalLAnalisi(id: string) { scegliNodo(id); vs.mostra = 'grafo' }
onMounted(async () => {
  window.addEventListener('keydown', tasto)
  void contaDecisioni()
  try {
    // le versioni non sono aperte ai visitatori (REQ-NF-14): non si chiedono
    const vuota: Page<SourceVersion> = { count: 0, next: null, previous: null, results: [] }
    const [o, v] = await Promise.all([
      get<ScopeOptions>('esplora/ambito/'),
      visitatore.value ? vuota : get<Page<SourceVersion>>('versioni/'),
      STATIC ? get<{ k: string; l: string }[]>('esplora/indice/').then(x => { demoIndex.value = x }) : Promise.resolve(),
    ])
    options.value = o
    versionSource.value = new Map(v.results.map(x => [x.id, x.source]))
  } catch (e) { error.value = (e as Error).message } finally { ambitoInArrivo.value = false }
  const rete = route.query.rete ? Number(route.query.rete) : null
  if (rete && !visitatore.value) await loadSaved(rete)
  else { applyRoute(); await explore() }
  await nextTick()
  pronto = true
  annuncia = true
})
onBeforeUnmount(() => window.removeEventListener('keydown', tasto))

// ------------------------------------------------------------------ tutto nello schermo
// Su uno schermo abbastanza grande il banco (filtri, grafo o mappa, lettura) è alto quanto la finestra sotto la
// testata: niente da cercare scorrendo in basso. Ogni colonna scorre dentro di sé; grafo e mappa prendono lo spazio
// che avanza. Su schermi piccoli la pagina torna a scorrere, perché non ci starebbe nulla.
const A_SCHERMO = '(min-width: 1024px) and (min-height: 560px)'
const ALTEZZA_MINIMA = 480
const banco = ref<HTMLElement | null>(null)
const aSchermo = ref(false)
const altezzaBanco = ref<number | null>(null)
/** Il pannello di lettura si chiude come i filtri, per lasciare la larghezza a grafo e mappa. */
const letturaAperta = ref(spazi.letturaAperta ?? true)
/** La linea del tempo si può chiudere quando serve altezza: su un portatile parte chiusa, se non serve a ciò che si guarda. */
const tempoAperto = ref(!!route.query.dal || !!route.query.al || vs.domanda === 'tempo'
  || (spazi.tempoAperto ?? !schermo('(min-width: 1024px) and (min-height: 560px) and (max-height: 799px)', false)))
/** Le note sulla rete (rete ridotta, documenti esclusi, avvertenze): una voce sotto il grafo, che le apre sopra di esso. */
const noteAperte = ref(false)
const avvertenzeLivelli = computed(() => livelliAggiornati.value ? statoLivelli.value?.avvertenze ?? [] : [])
const note = computed(() => {
  const r = result.value, fuoriRete = (r?.persone ?? []).filter(x => !x.nella_rete).length
  const eredi = !!(r?.esclusi.periodo && q.ereditate && r.date?.documenti_con_data_ereditata)
  return {
    quante: [ridotta.value, r?.esclusi.periodo, eredi, vitaAttiva.value, stats.value.atti_concordanti, saved.value, parziale.value, avvisoGrafo.value, narrativa.value]
      .filter(Boolean).length + fuoriRete + avvertenzeLivelli.value.length,
    forti: !!ridotta.value || eredi || parziale.value || fuoriRete > 0 || !sameAsSaved.value,
  }
})

// ------------------------------------------------------------------ tutta pagina (REQ-UI-42)
// Solo il banco di lavoro, sopra il resto del portale: testata e pannelli laterali lasciano il posto a grafo e mappa.
// Dove il browser lo permette va anche a schermo intero, e su un telefono si gira in orizzontale.
const tuttaPagina = ref(false)
let pannelliPrima = { filtri: true, lettura: true, tempo: true }
/** Sotto quest'altezza (un telefono in orizzontale) la linea del tempo parte chiusa. */
const BASSA = 560
async function entraTuttaPagina() {
  pannelliPrima = { filtri: filtersOpen.value, lettura: letturaAperta.value, tempo: tempoAperto.value }
  filtersOpen.value = false; letturaAperta.value = false; tuttaPagina.value = true
  document.documentElement.style.overflow = 'hidden'
  if (Math.min(window.innerHeight, window.innerWidth) < BASSA) tempoAperto.value = false
  await nextTick(); misuraBanco()
  try {
    // tutta la pagina e non il solo banco: suggerimenti e finestre restano visibili
    await document.documentElement.requestFullscreen?.()
    await (screen.orientation as ScreenOrientation & { lock?: (o: string) => Promise<void> })?.lock?.('landscape')
  } catch { /* il browser può rifiutare: il banco copre comunque la finestra */ }
}
function lasciaTuttaPagina() {
  if (!tuttaPagina.value) return
  tuttaPagina.value = false
  filtersOpen.value = pannelliPrima.filtri; letturaAperta.value = pannelliPrima.lettura; tempoAperto.value = pannelliPrima.tempo
  document.documentElement.style.overflow = ''
  if (document.fullscreenElement) void document.exitFullscreen().catch(() => undefined)
  void nextTick(misuraBanco)
}
let eraIntero = false
function schermoCambiato() {
  if (eraIntero && !document.fullscreenElement) lasciaTuttaPagina()      // Esc esce dallo schermo intero del browser
  eraIntero = !!document.fullscreenElement
}
onMounted(() => document.addEventListener('fullscreenchange', schermoCambiato))
onBeforeUnmount(() => { document.removeEventListener('fullscreenchange', schermoCambiato); lasciaTuttaPagina() })
// ------------------------------------------------------------------ bordi da trascinare (REQ-UI-60)
// Mentre si trascina cambia solo una variabile CSS del banco, senza passare da Vue: la vista è grande e ridisegnarla a ogni
// movimento sarebbe lento. La misura entra nello stato, e nella memoria del browser, quando si lascia il bordo.
const conBordi = computed(() => aSchermo.value && !telefono.value)
/** Sul telefono in verticale la mappa sta sotto la rete, e il bordo tra le due è una riga. */
const BASSO = '(max-width: 1023px) and (max-height: 559px)'
const mediaBasso = (() => { try { return window.matchMedia(BASSO) } catch { return null } })()
const coricato = ref(!!mediaBasso?.matches)
const seCoricato = () => { coricato.value = !!mediaBasso?.matches }
onMounted(() => mediaBasso?.addEventListener?.('change', seCoricato))
onBeforeUnmount(() => mediaBasso?.removeEventListener?.('change', seCoricato))
const impilati = computed(() => telefono.value && !coricato.value)
const quota = computed(() => impilati.value ? 'reteSopra' as const : 'rete' as const)
const variabiliQuota = (v: number): Record<string, string> => ({ '--rete': String(v), '--rete-fr': `${v}fr`, '--mappa-fr': `${1 - v}fr` })
const stileBanco = computed<Record<string, string>>(() => ({
  ...(altezzaBanco.value ? { height: `${altezzaBanco.value}px` } : {}),
  ...(spazi.filtri ? { '--filtri-scelti': `${spazi.filtri}px` } : {}),
  ...(spazi.lettura ? { '--lettura-scelta': `${spazi.lettura}px` } : {}),
  ...(spazi[quota.value] ? variabiliQuota(spazi[quota.value]!) : {}),
}))
const scrivi = (v: Record<string, string>) => { for (const [k, x] of Object.entries(v)) banco.value?.style.setProperty(k, x) }
const cancella = (...nomi: string[]) => { for (const k of nomi) banco.value?.style.removeProperty(k) }
const misuraDi = (selettore: string) => banco.value?.querySelector(selettore)?.getBoundingClientRect() ?? null
const ricorda = () => ricordaSpazi({ ...spazi })
let partenza = 0, totale = 0, scelta = 0
/** Sotto questa parte della misura minima il pannello si chiude; si riapre dal suo pulsante o trascinando di nuovo il bordo. */
const CHIUDE = 0.6
/** Un lato non prende più di questa parte del banco, come nel CSS: al centro resta lo spazio per rete e mappa. */
const LATO_MASSIMO = 0.3
type Lato = 'filtri' | 'lettura'
const LATI = {
  filtri: { sel: '.pannello', segno: 1, css: '--filtri-scelti', aperto: filtersOpen, ricordo: 'filtriAperti', iniziale: 225 },
  lettura: { sel: '.riquadro-lettura', segno: -1, css: '--lettura-scelta', aperto: letturaAperta, ricordo: 'letturaAperta', iniziale: 260 },
} as const
/** A tutta pagina i pannelli si aprono e si chiudono per quella vista soltanto. */
function ricordaAperto(l: Lato) { if (conBordi.value && !tuttaPagina.value) { spazi[LATI[l].ricordo] = LATI[l].aperto.value; ricorda() } }
function alterna(l: Lato) { LATI[l].aperto.value = !LATI[l].aperto.value; ricordaAperto(l) }
function iniziaLato(l: Lato) { partenza = scelta = misuraDi(LATI[l].sel)?.width ?? 0; totale = banco.value?.clientWidth ?? 0 }
function spostaLato(l: Lato, px: number) {
  const { segno, css, aperto } = LATI[l]
  const v = partenza + segno * px
  aperto.value = v >= LIMITI[l][0] * CHIUDE
  if (!aperto.value) return
  scelta = Math.min(entro(l, v), totale ? totale * LATO_MASSIMO : Infinity)
  scrivi({ [css]: `${scelta}px` })
}
function fissaLato(l: Lato) {
  if (LATI[l].aperto.value) { spazi[l] = Math.round(scelta); ricorda() }
  ricordaAperto(l)
}
function ripristinaLato(l: Lato) { delete spazi[l]; cancella(LATI[l].css); LATI[l].aperto.value = true; ricorda(); ricordaAperto(l) }
/** Quanta parte della finestra prende un lato, per i lettori di schermo. */
const parteLato = (l: Lato) => LATI[l].aperto.value ? 100 * (spazi[l] ?? LATI[l].iniziale) / Math.max(1, window.innerWidth) : 0

const lunga = (r: DOMRect | null) => (impilati.value ? r?.height : r?.width) ?? 0
function iniziaQuota() { partenza = lunga(misuraDi('.riquadro-grafo')); totale = partenza + lunga(misuraDi('.riquadro-mappa')); scelta = 0 }
function spostaQuota(px: number) {
  if (!totale) return
  scelta = entro(quota.value, (partenza + px) / totale)
  scrivi(variabiliQuota(scelta))
}
function fissaQuota() { if (scelta) { spazi[quota.value] = Math.round(scelta * 1000) / 1000; ricorda() } }
function ripristinaQuota() { delete spazi[quota.value]; cancella(...Object.keys(variabiliQuota(0))); ricorda() }

altezzaTempo.value = spazi.tempo ?? TEMPO_INIZIALE
/** Rete e mappa non scendono sotto quest'altezza quando si alza la linea del tempo. */
const DISEGNO_MINIMO = 220
function ricordaTempo() { if (conBordi.value && !tuttaPagina.value) { spazi.tempoAperto = tempoAperto.value; ricorda() } }
function alternaTempo() { tempoAperto.value = !tempoAperto.value; ricordaTempo() }
function iniziaTempo() { partenza = altezzaTempo.value; totale = misuraDi('.scena')?.height ?? 0 }
function spostaTempo(px: number) {
  const v = Math.min(partenza - px, partenza + Math.max(0, totale - DISEGNO_MINIMO))
  tempoAperto.value = v >= LIMITI.tempo[0] * CHIUDE
  if (tempoAperto.value) altezzaTempo.value = entro('tempo', v)
}
function fissaTempo() {
  if (tempoAperto.value) { spazi.tempo = Math.round(altezzaTempo.value); ricorda() } else altezzaTempo.value = spazi.tempo ?? TEMPO_INIZIALE
  ricordaTempo()
}
function ripristinaTempo() { delete spazi.tempo; altezzaTempo.value = TEMPO_INIZIALE; ricorda() }
// ------------------------------------------------------------------ telefono: i fogli (REQ-UI-58)
const grafo = ref<InstanceType<typeof GraphCanvas> | null>(null)
const mappa = ref<InstanceType<typeof PlacesMap> | null>(null)
const riquadroLettura = ref<HTMLElement | null>(null)
const apriFiltri = ref<HTMLButtonElement | null>(null)
const chiudiFiltri = ref<HTMLButtonElement | null>(null)
const foglioRidotto = ref(false)
/** Chi si tocca si legge subito, in un foglio sopra il disegno: prima la sua scheda era più di mille punti sotto il grafo. */
const foglio = computed(() => telefono.value && !!(selectedRow.value || luogoScelto.value || dettaglioLegame.value || dettaglioCoppia.value))
let ritorno: { da: number; a: number } | null = null
/** Il disegno sale sotto la testata, e chi è scelto si sposta nella parte che il foglio lascia libera. */
async function mostraScelta(da: number) {
  await nextTick()
  // prima si accendono grafo e mappa, poi si misura e si scorre: misurare subito ritarderebbe la risposta (REQ-ANA-22)
  await new Promise(ok => requestAnimationFrame(() => setTimeout(ok, 0)))
  if (!foglio.value) return                                              // intanto la scelta è stata tolta
  // affiancati (uno sopra l'altro sul telefono) si porta in vista il disegno in cui si è scelto
  const corpo = banco.value?.querySelector(luogo.value !== null || coppiaLuoghi.value ? '.riquadro-mappa' : '.viste-corpo'), f = riquadroLettura.value
  if (!corpo?.getBoundingClientRect || !f) return
  if (!aSchermo.value) {
    const testata = tuttaPagina.value ? 0 : document.querySelector('header.site')?.getBoundingClientRect().height ?? 0
    const sopra = corpo.getBoundingClientRect().top
    if (sopra < testata || sopra > testata + 60) {
      window.scrollTo({ top: Math.max(0, window.scrollY + sopra - testata - 6), behavior: 'instant' })
      ritorno = { da, a: window.scrollY }
    }
  }
  const nodo = selected.value, posto = luogo.value
  const libero = (disegno: Element | null | undefined) => {
    const d = disegno?.getBoundingClientRect(), r = f.getBoundingClientRect()
    if (!d) return null
    const diLato = r.left > d.left + 40                                // in orizzontale il foglio sta a destra
    return { larghezza: diLato ? Math.min(d.width, r.left - d.left) : d.width, altezza: diLato ? d.height : Math.min(d.height, r.top - d.top) }
  }
  const nelGrafo = libero(banco.value?.querySelector('.grafo-canvas')), sullaMappa = libero(banco.value?.querySelector('.mappa-luoghi'))
  if (nodo && nelGrafo && nelGrafo.altezza > 80) grafo.value?.scopri?.(nodo, nelGrafo)
  if (posto !== null && sullaMappa && sullaMappa.altezza > 80) mappa.value?.scopri?.(posto, sullaMappa)
}
watch(foglio, si => {
  if (si) { foglioRidotto.value = false; return }
  // chiuso il foglio si torna dove si leggeva, se intanto non si è scorso altrove
  const r = ritorno
  ritorno = null
  if (r && telefono.value) void nextTick(() => { if (Math.abs(window.scrollY - r.a) < 40) window.scrollTo({ top: r.da, behavior: 'instant' }) })
})
watch([selected, luogo, legameScelto, coppiaLuoghi], scelte => { if (telefono.value && scelte.some(x => x !== null)) void mostraScelta(window.scrollY) })
watch(filtersOpen, si => { if (telefono.value) void nextTick(() => (si ? chiudiFiltri : apriFiltri).value?.focus()) })
let media: MediaQueryList | null = null
let osserva: ResizeObserver | null = null
function misuraBanco() {
  if (tuttaPagina.value && banco.value && (telefono.value || window.innerWidth >= 600)) {
    aSchermo.value = true
    altezzaBanco.value = Math.floor(window.innerHeight - banco.value.getBoundingClientRect().top - 6)
    return
  }
  aSchermo.value = !!media?.matches
  if (!aSchermo.value || !banco.value) { altezzaBanco.value = null; return }
  const sopra = banco.value.getBoundingClientRect().top + window.scrollY
  altezzaBanco.value = Math.max(ALTEZZA_MINIMA, Math.floor(window.innerHeight - sopra - 12))
}
onMounted(() => {
  media = window.matchMedia?.(A_SCHERMO) ?? null
  if (!media) return
  misuraBanco()
  media.addEventListener?.('change', misuraBanco)
  window.addEventListener('resize', misuraBanco)
  // la testata cambia altezza (un avviso, le etichette su due righe): il banco si rimisura
  if (typeof ResizeObserver !== 'undefined') {
    osserva = new ResizeObserver(misuraBanco)
    const testa = document.querySelector('.esplora-testa')
    if (testa) osserva.observe(testa)
  }
})
onBeforeUnmount(() => {
  media?.removeEventListener?.('change', misuraBanco)
  window.removeEventListener('resize', misuraBanco)
  osserva?.disconnect()
})
</script>

<template>
  <div class="esplora" :class="{ pagina: tuttaPagina, bassa: conBordi }">
  <!-- una sola riga: titolo, passi, conteggio, modalità, tutta pagina ed esportazione; le scelte attive stanno sotto il
       grafo, dove non gli tolgono altezza quando sono tante -->
  <div class="esplora-testa">
  <div class="testata">
    <h1>{{ tr('Esplora') }}</h1>
    <div class="passi">
      <IconaAzione :icona="Undo2" :etichetta="tr('Indietro: torna al passo precedente')" lato="sinistra" :disabilitato="!quantiIndietro" @click="indietro" />
      <IconaAzione :icona="Redo2" :etichetta="tr('Avanti: rifai il passo annullato')" lato="sinistra" :disabilitato="!quantiAvanti" @click="avanti" />
      <span v-if="graph" class="muted conteggio" :class="{ appena: appenaAggiornato, superato: superata }">{{ tr('{0} {1} con legami, {2} legami', { 0: num(nodiConLegami), 1: nodiConLegami === 1 ? nomeNodi[0] : nomeNodi[1], 2: num(archiVisibili) }) }}<template
        v-if="avanzata && nodiSenzaLegami">{{ tr(', {0} senza legami', { 0: num(nodiSenzaLegami) }) }}</template></span>
      <span v-if="loading" class="muted aggiorno"><LoaderCircle class="gira" :size="14" aria-hidden="true" /> {{ tr('aggiorno') }}</span>
    </div>
    <div class="destra">
      <div class="modo" role="group" :aria-label="tr('Modalità')">
        <button type="button" :class="{ scelto: !avanzata }" :aria-pressed="!avanzata" @click="scegliModo('base')">{{ tr('Base') }}</button>
        <button type="button" :class="{ scelto: avanzata }" :aria-pressed="avanzata" @click="scegliModo('avanzata')">{{ tr('Avanzata') }}</button>
      </div>
      <IconaAzione :icona="tuttaPagina ? Minimize2 : Maximize2" lato="destra" :premuto="tuttaPagina" class="tutta-pagina"
                   :etichetta="tuttaPagina ? tr('Esci da tutta pagina (Esc)') : tr('Tutta pagina: solo grafo e mappa, con i filtri a richiesta')"
                   @click="tuttaPagina ? lasciaTuttaPagina() : entraTuttaPagina()" />
      <IconaAzione :icona="Download" :etichetta="tr('Esporta ciò che vedi: citazione, indirizzo, nodi e legami')" lato="destra"
                   :disabilitato="!graph" @click="apriEsporta" />
    </div>
  </div>
  <p v-if="notaModo" class="nota-modo" role="status"><span>{{ notaModo }}</span>
    <button type="button" class="togli" :aria-label="tr('Chiudi l\'avviso')" @click="notaModo = ''">×</button></p>

  </div>
  <div v-if="telefono && filtersOpen" class="velo-filtri" @click="filtersOpen = false"></div>

  <div ref="banco" class="banco" :class="{ chiuso: !filtersOpen, 'senza-lettura': aSchermo && !letturaAperta, 'a-schermo': aSchermo, telefono }" :style="stileBanco">
    <aside class="pannello" :aria-label="tr('Filtri')">
      <div v-if="telefono && filtersOpen" class="testa-foglio"><h2>{{ tr('Filtri') }}</h2>
        <button ref="chiudiFiltri" type="button" class="secondary" @click="filtersOpen = false">{{ tr('Mostra la rete') }}</button></div>
      <button v-if="!telefono" type="button" class="apri-filtri" :aria-expanded="filtersOpen" :aria-label="filtersOpen ? tr('Chiudi i filtri') : tr('Apri i filtri')"
              :title="filtersOpen ? tr('Chiudi i filtri') : tr('Apri i filtri')" @click="alterna('filtri')">
        <component :is="filtersOpen ? PanelLeftClose : PanelLeftOpen" :size="18" aria-hidden="true" /><span v-if="filtersOpen || conBordi" aria-hidden="true">{{ tr('Filtri') }}</span></button>
      <template v-if="filtersOpen">
      <!-- fonti: un campo che cerca tra le edizioni, le scelte come etichette con la × (REQ-UI-26) -->
      <section class="card">
        <h2>{{ avanzata ? tr('Ambito') : tr('Fonti') }}</h2>
        <template v-if="avanzata">
          <label>{{ tr('Portale di provenienza') }}
            <select v-model="q.portale" :aria-busy="ambitoInArrivo"><option value="">{{ tr('tutti') }}</option>
              <option v-for="p in options?.portali ?? []" :key="p.nome" :value="p.nome">{{ p.nome }} ({{ p.edizioni.length }})</option></select>
          </label>
          <label>{{ tr('Tipo di fonte') }}
            <select v-model="q.tipo_fonte" :aria-busy="ambitoInArrivo"><option value="">{{ tr('tutti') }}</option>
              <option v-for="t in options?.tipi_fonte ?? []" :key="t.valore" :value="t.valore">{{ t.nome }} ({{ t.edizioni }})</option></select>
          </label>
          <label v-if="options?.raccolte.length">{{ tr('Raccolta') }}
            <select v-model="q.raccolta"><option value="">{{ tr('tutte') }}</option>
              <option v-for="r in options.raccolte" :key="r.slug" :value="r.slug">{{ r.nome }} ({{ r.edizioni }})</option></select>
          </label>
          <p class="etichetta-campo">{{ tr('Edizioni') }} <span class="muted">{{ tr('(nessuna scelta: tutte quelle sopra)') }}</span></p>
        </template>
        <ScegliFonti :in-arrivo="ambitoInArrivo" :edizioni="editions" :scelte="q.fonti" :gruppi="options?.gruppi" :nome-tipo="kindName" @aggiungi="aggiungiFonte" @togli="togliFonte" />
        <p v-if="!avanzata && (q.portale || q.tipo_fonte || q.raccolta)" class="muted small">{{ tr('Ambito scelto nella modalità avanzata: {scopeLabel}.', { scopeLabel }) }}
          <a href="#" @click.prevent="togliAmbito">{{ tr('Tutte le fonti') }}</a>.</p>
      </section>

      <section v-if="avanzata" class="card">
        <h2>{{ tr('Che cosa collegare') }}</h2>
        <label>{{ tr('Legame: co-presenza nella stessa unità') }}
          <select v-model="q.unita"><option value="sentence">{{ tr('frase') }}</option><option value="paragraph">{{ tr('paragrafo') }}</option><option value="document">{{ tr('documento (atto, lettera)') }}</option></select>
        </label>
        <fieldset>
          <legend>{{ tr('Nodi') }}</legend>
          <label v-for="k in ['person', 'place', 'group']" :key="k" class="check">
            <input v-model="q.tipi" type="checkbox" :value="k" :disabled="q.tipi.length === 1 && q.tipi[0] === k" />
            <span>{{ KIND_LABEL[k] }} <small v-if="avail?.tipi[k]" class="muted">{{ tr('({0} menzioni)', { 0: avail.tipi[k] }) }}</small></span>
          </label>
        </fieldset>
      </section>

      <div class="avvisi">
        <label v-if="!STATIC && sessione.autenticato && (mieDecisioni || q.personale)" class="check">
          <input v-model="q.personale" type="checkbox" />
          <span>{{ tr('con le mie decisioni sulle schede') }} <small class="muted">({{ mieDecisioni }})</small></span></label>
        <p v-if="!STATIC && sessione.autenticato && mieDecisioni" class="mie-decisioni small">
          <RouterLink :to="MIE_DECISIONI">{{ tr('Vedi le mie decisioni e proponile') }}</RouterLink></p>
        <p v-if="q.personale && result?.vista?.tipo === 'comune'" class="avviso small">
          {{ tr('Non ci sono decisioni personali da applicare: la rete è quella della base comune.') }}</p>
        <div v-if="!STATIC && avail && (q.ufficio || !narrativa)" class="gruppo-ufficio">
          <SceltaInFiltro class="senza-ufficio" :attiva="!!q.ufficio" :testo="tr('senza presenze d\'ufficio')" :aggiungi="tr('senza presenze d\'ufficio')"
                          :togli="tr('Rimetti le presenze d\'ufficio')" @cambia="q.ufficio = $event" />
          <PerSaperneDiPiu class="spiega-ufficio" solo-icona :testo="tr('Che cosa sono le presenze d\'ufficio')">
            <p>{{ tr('Sovrani, notai, giudici e cancellieri compaiono in molti atti per la loro funzione. Possono occupare il centro della rete anche senza un rapporto personale con chi vi è nominato.') }}</p>
            <p>{{ tr('Il portale li riconosce dal ruolo e dalla frequenza negli atti. Restano nella rete finché non chiedi di toglierli. Motivi e confronto sono nella modalità avanzata.') }}</p>
          </PerSaperneDiPiu>
        </div>
        <SceltaInFiltro v-if="(avail && avail.menzioni.inferite) || q.inferenze" :attiva="q.inferenze" :testo="tr('con menzioni inferite')"
                        :aggiungi="tr('menzioni inferite')" :togli="tr('Togli le menzioni inferite')" @cambia="scegliInferenze" />
        <div v-if="avail && avail.menzioni.inferite && !q.inferenze" :class="inferredShare === 1 ? tr('avviso forte') : 'breve'">
          <template v-if="inferredShare === 1">{{ tr('Tutte le menzioni nell\'ambito sono inferenze, escluse: senza di esse la rete è vuota.') }}</template>
          <template v-else>{{ tr('{0} menzioni inferite escluse.', { 0: num(avail.menzioni.inferite) }) }}</template>
          {{ ' ' }}<PerSaperneDiPiu :testo="tr('Perché')">{{ tr('{0} delle {1} menzioni nell\'ambito sono inferenze, dichiarate dalla fonte o ricavate dal portale: non entrano nella rete finché non si aggiungono con «+ menzioni inferite» o uno studioso non le convalida.', { 0: num(avail.menzioni.inferite), 1: num(avail.menzioni.totali) }) }}</PerSaperneDiPiu>
        </div>
        <div v-if="inferenzeAutomatiche && q.inferenze && avail" class="avviso automatico">
          {{ tr('Menzioni inferite incluse: senza di esse la rete delle persone sarebbe vuota.') }}
          <PerSaperneDiPiu :testo="tr('Perché')">{{ tr('Qui {0} delle menzioni sono inferenze dichiarate dalla fonte (nei registri, le identificazioni delle persone fatte dalla conversione in TEI), perciò sono incluse.', { 0: pct(inferredShare) }) }}</PerSaperneDiPiu>
        </div>
      </div>

      <p v-if="!avanzata" class="small altro">{{ tr('Misure per nodo e analisi:') }}
        <a href="#" @click.prevent="scegliModo('avanzata')">{{ tr('modalità avanzata') }}</a>.</p>
      </template>
    </aside>
    <BordoMobile v-if="conBordi" class="bordo-filtri" :etichetta="tr('Larghezza dei filtri')" :valore="parteLato('filtri')"
                 @inizia="iniziaLato('filtri')" @sposta="spostaLato('filtri', $event)" @fissa="fissaLato('filtri')" @ripristina="ripristinaLato('filtri')" />

    <section class="lavoro" :aria-busy="loading">
      <div class="comandi">
        <!-- le domande stanno sopra il grafo e la mappa a cui rispondono -->
        <SceltaDomanda class="domande" :model-value="vs.domanda" @update:model-value="scegliDomanda" />
        <button v-if="telefono" ref="apriFiltri" type="button" class="secondary filtri-telefono" :aria-expanded="filtersOpen" @click="filtersOpen = true">
          <SlidersHorizontal :size="17" aria-hidden="true" />{{ tr('Filtri') }}</button>
        <div class="viste" role="tablist" :aria-label="tr('Vista')">
          <IconaAzione v-for="v in visteDisponibili" :key="v.id" ruolo="tab" :icona="ICONE_VISTE[v.id]" :etichetta="SPIEGA_VISTE[v.id]"
                       :premuto="vistaEff === v.id" lato="destra" @click="vs.mostra = v.id" />
        </div>
      </div>

      <div class="scena">
      <div class="stato-calcolo" :class="fase" role="status" aria-live="polite">
        <template v-if="fase === 'in-attesa' || fase === 'calcolo'">
          <LoaderCircle class="gira" :size="18" aria-hidden="true" />
          <span><strong>{{ tr('Ricalcolo la rete') }}</strong><template v-if="graph">{{ ` ${tr('· grafo, mappa e lettura mostrano ancora quella di prima')}` }}</template>.</span>
          <span class="barra" aria-hidden="true"></span>
        </template>
        <template v-else-if="fase === 'fatto'"><CircleCheck :size="18" aria-hidden="true" /><span>{{ esitoAgg }}</span></template>
        <template v-else-if="fase === 'uguale'"><Info :size="18" aria-hidden="true" /><span>{{ esitoAgg }}</span></template>
        <template v-else-if="fase === 'errore'"><TriangleAlert :size="18" aria-hidden="true" />
          <span><strong>{{ tr('Rete non aggiornata') }}</strong>: {{ error }}<template v-if="graph">{{ ` ${tr('Si vede ancora quella di prima.')}` }}</template></span>
          <IconaAzione :icona="RotateCw" :testo="tr('Riprova')" :etichetta="tr('Ricalcola la rete con le scelte attuali')" lato="destra" @click="explore" />
        </template>
      </div>
      <p v-if="aprendoRete || (ambitoInArrivo && !graph && fase === 'fermo')"><Rotella :testo="aprendoRete ? tr('Apro la rete salvata…') : tr('Preparo le fonti e i filtri…')" /></p>
      <p v-if="error && fase !== 'errore'" class="error" role="alert">{{ error }}</p>
      <div v-if="missing" class="card avviso">
        <p><strong>{{ tr('Combinazione non precalcolata nella versione dimostrativa.') }}</strong>
          {{ tr('La versione dimostrativa non ha il server che calcola al volo: contiene una selezione di combinazioni. Per quest\'ambito sono disponibili:') }}</p>
        <p class="chips"><button v-for="a in demoAlternatives" :key="a.k" class="secondary" @click="openDemo(a.k)">{{ a.l }}</button></p>
        <p v-if="!demoAlternatives.length" class="muted">{{ tr('nessuna per quest\'ambito.') }}</p>
      </div>

      <template v-if="graph">
        <div class="viste-corpo" :class="[vistaEff, { superata }]" :inert="superata || undefined">
          <div v-if="conGrafo" class="riquadro-grafo">
            <GraphCanvas v-if="visibile?.nodes.length" ref="grafo" :riempi="aSchermo || telefono" :tocco="telefono" senza-schermo :run="visibile" :size-by="dimensione" :valori="valoriDomanda" :color-by="colore" :focus="q.persone" :selected="selected"
                         :accesi="accesiGrafo" :anelli="comuni" :primi="primiDomanda" :ponti="pontiNelGrafo" :relazioni="archiRelazione"
                         :fissa="fissa" :legame="legameScelto" :morti="mortiNelPeriodo" @select="scegliNodo" @deselect="sfondo" @non-trovato="cercaFuori" @select-edge="scegliLegame">
              <!-- i tipi di legame si accendono e si spengono sul disegno, come sulla mappa -->
              <template #sopra><LivelliLegenda v-if="legendaRete" v-bind="legendaRete" @cambia="cambiaLivelli" @apri="apriLegendaRete" />
                <p v-if="mortiNelPeriodo.size" class="legenda-morti small"><span class="cerchio" aria-hidden="true"></span>{{ tr('† morte nel periodo') }}</p></template>
              <template #trovati>
                <div class="fuori-rete small" role="status">
                  <template v-if="cercando"><LoaderCircle class="gira" :size="14" aria-hidden="true" /> {{ tr('Non è tra i nodi disegnati: cerco nell\'ambito…') }}</template>
                  <template v-else-if="trovate.length">
                    <span>{{ tr('Non è tra i nodi disegnati. Nell\'ambito{0}:', { 0: STATIC ? ` ${tr('(tra i più citati)')}` : '' }) }}</span>
                    <ul :aria-label="tr('Persone trovate nell\'ambito')">
                      <li v-for="p in trovate.slice(0, 6)" :key="p.id">
                        <button type="button" class="link" :title="tr('Stringi la rete intorno a {0}', { 0: p.label })" @click="aggiungiPersona(p)">{{ p.label }}</button> <small class="muted">{{ volte(p.menzioni, tr('menzione'), tr('menzioni')) }}</small></li>
                    </ul>
                    <span class="muted">{{ tr('Scegline una: la rete si stringe intorno a lei.') }}</span>
                  </template>
                  <template v-else>{{ tr('Nessuna persona con questo nome nell\'ambito.') }}</template>
                </div>
              </template>
            </GraphCanvas>
            <p v-else-if="graph.nodes.length" class="card muted">{{ tr('Nessun legame con il peso minimo scelto.') }} <a href="#" @click.prevent="mostraTutto">{{ tr('Disegna tutto') }}</a>.</p>
            <p v-else class="card muted">{{ tr('Nessun legame con questi filtri.') }}</p>
            <!-- senza disegno la legenda resta: da qui si riaccende ciò che si è spento -->
            <LivelliLegenda v-if="!visibile?.nodes.length && legendaRete" v-bind="legendaRete" @cambia="cambiaLivelli" @apri="apriLegendaRete" />
          </div>
          <BordoMobile v-if="vistaEff === 'insieme' && (conBordi || telefono)" class="bordo-mappa" :orizzontale="impilati" :etichetta="tr('Spazio tra rete e mappa')"
                       :valore="100 * (spazi[quota] ?? .5)" @inizia="iniziaQuota" @sposta="spostaQuota" @fissa="fissaQuota" @ripristina="ripristinaQuota" />
          <div v-if="conMappa" class="riquadro-mappa">
            <!-- legenda e tipi di legame stanno in un pannello dentro la mappa: fuori la schiacciavano -->
            <div v-if="conCerchi" class="mappa-con-pannello">
              <PlacesMap ref="mappa" class="mappa-luoghi" :places="luoghiMappa" :accesi="accesiMappa" :scelto="luogo" :note="noteMappa" :colori="coloriMappa"
                         :rilievo="rilievoMappa" :legami="lineeMappa" :legame-scelto="dettaglioCoppia ? [dettaglioCoppia.a, dettaglioCoppia.b] : null"
                         @select="scegliLuogo" @select-legame="scegliCoppia" @deselect="sfondo" />
              <!-- un pulsante e non <details>: lo stato aperto/chiuso è solo quello della vista, senza dipendere
                   da come ogni browser fa scattare l'evento «toggle» quando la vista cambia -->
              <div class="pannello-mappa" :class="{ aperto: pannelloMappaAperto }">
                <button type="button" class="testa-pannello" :aria-expanded="pannelloMappaAperto" aria-controls="pannello-mappa-corpo"
                        @click="pannelloMappa[vistaEff] = !pannelloMappaAperto">
                  <span class="freccia" aria-hidden="true">{{ pannelloMappaAperto ? '▾' : '▸' }}</span><span class="pallini" aria-hidden="true"><span
                    v-for="t in tipiLuogo.filter(x => tipiLuogoAccesi.has(x.codice) && x.coppie)" :key="t.codice"
                    class="campione" :style="{ background: coloriTipiLuogo[t.codice] }"></span></span>{{ tr('Legami') }}
                  <small class="muted">{{ tr('{0} di {1}', { 0: tipiLuogo.filter(x => tipiLuogoAccesi.has(x.codice) && x.coppie).length, 1: tipiLuogo.filter(x => x.coppie).length }) }}</small></button>
                <!-- sempre visibile, anche a pannello chiuso: accende le linee tra i luoghi (REQ-ANA-04) -->
                <div class="rete-luoghi">
                  <button type="button" class="accendi-rete" :aria-pressed="conReteLuoghi" :title="SIGNIFICATO_RETE_LUOGHI" @click="alternaReteLuoghi">
                    <span class="linea" aria-hidden="true"></span>{{ tr('Rete tra luoghi') }}</button>
                  <!-- a pannello chiuso solo il numero: soglia e conteggio per esteso coprivano la mappa -->
                  <button v-if="conReteLuoghi && !pannelloMappaAperto" type="button" class="link soglia-breve" aria-expanded="false" aria-controls="pannello-mappa-corpo"
                          :title="sogliaInBreve" :aria-label="sogliaInBreve"
                          @click="pannelloMappa[vistaEff] = true">≥ {{ num(reteLuoghi.soglia) }}</button>
                </div>
                <div v-show="pannelloMappaAperto" id="pannello-mappa-corpo" class="corpo-pannello">
                <div v-if="conReteLuoghi" class="rete-luoghi">
                  <label class="soglia">{{ tr('almeno') }} <input type="number" min="1" :max="tuttiLegamiLuoghi[0]?.[2] ?? 1" :value="reteLuoghi.soglia"
                    :aria-label="tr('Persone in comune, almeno')" @change="cambiaSoglia" /> {{ tr('{0} in comune', { 0: reteLuoghi.soglia === 1 ? tr('persona') : tr('persone') }) }}</label>
                  <small class="muted conta-luoghi" role="status">{{ quantiLegamiLuoghi }}<template
                    v-if="reteLuoghi.tagliati">{{ tr(', i più forti') }}</template><template v-if="typeof vs.reteLuoghi === 'number'"> · <button type="button" class="link"
                    @click="vs.reteLuoghi = 'auto'; vai()">{{ tr('soglia automatica') }}</button></template></small>
                </div>
                <p class="guida-mappa">{{ guidaMappa }}</p>
                <div v-if="tipiLuogo.length > 1" class="tipi-luogo" role="group" :aria-label="tr('Tipi di legame tra persone e luoghi')">
                  <button v-for="t in tipiLuogo" :key="t.codice" type="button" class="tipo-luogo" :aria-pressed="tipiLuogoAccesi.has(t.codice)"
                          :disabled="!t.coppie" :title="t.coppie ? t.significato : tr('Nessun legame di questo tipo nelle fonti e nel periodo scelti')"
                          @click="alternaTipoLuogo(t.codice)">
                    <span class="campione" :style="{ background: coloriTipiLuogo[t.codice] }" aria-hidden="true"></span>{{ t.etichetta }}
                    <small class="muted">{{ num(t.coppie) }}</small>
                  </button>
                </div>
                <p v-if="luoghiSenzaPersone.length" class="senza-persone"><span class="campione" :style="{ background: coloreSenzaPersone }" aria-hidden="true"></span>{{ tr('{0} senza persone {1}', { 0: volte(luoghiSenzaPersone.length, tr('luogo citato'), tr('luoghi citati')), 1: UNIT_LABEL[q.unita] }) }}</p>
                <PerSaperneDiPiu v-if="significatiAccesi.length" class="significati-mappa">
                  <p v-if="conReteLuoghi" class="significato-rete-luoghi"><strong>{{ tr('Rete tra luoghi') }}</strong>{{ tr('. {SIGNIFICATO_RETE_LUOGHI} Chi è legato a molti luoghi li unisce tutti tra loro: per questo si parte dai legami con più persone in comune. Una regione è disegnata come un punto.', { SIGNIFICATO_RETE_LUOGHI }) }}</p>
                  <p>{{ tr('Un luogo legato in più modi ha il colore del legame che dice di più: presenza, ufficio, signoria, possesso, origine, poi la citazione.') }}</p>
                  <ul class="significati">
                    <li v-for="t in significatiAccesi" :key="t.codice"><strong>{{ t.etichetta }}</strong>: {{ t.significato }}<template
                      v-if="t.origine === 'esterno'">{{ ' ' }}<span class="esterno">{{ tr('dato esterno') }}</span></template></li>
                  </ul>
                </PerSaperneDiPiu>
                </div>
              </div>
              <p v-if="caricandoCollegamenti" class="muted small aggiorno caricando-mappa"><LoaderCircle class="gira" :size="14" aria-hidden="true" /> {{ tr('Carico i legami tra persone e luoghi…') }}</p>
            </div>
            <p v-else-if="caricandoCollegamenti" class="small"><Rotella :testo="tr('Carico i legami tra persone e luoghi…')" /></p>
            <p v-else class="muted small">
              {{ tr('Nessun luogo con coordinate nell\'ambito{0}{1}.', { 0: q.persone.length ? ` ${tr('citato insieme {0}', { 0: q.persone.length === 1 ? tr('alla persona') : tr('alle persone scelte') })}` : '', 1: q.dal !== null || q.al !== null ? ` ${tr('nel periodo')}` : '' }) }}
              <template v-if="avail?.tipi.place">{{ ` ${tr('Le fonti dell\'ambito hanno {0} menzioni di luoghi, ma i luoghi non hanno ancora coordinate: arrivano dal repertorio dei luoghi dell\'edizione (come', { 0: num(avail.tipi.place) })}` }} <code>luoghi.xml</code> {{ tr('di Mezzogiorno medievale) o dall\'arricchimento da Wikidata e GeoNames.') }}</template>
            </p>
            <!-- le note stanno a richiesta sotto lo zoom, non in fondo: lo spazio va alla mappa (REQ-UI-42) -->
            <PerSaperneDiPiu v-if="conCerchi || inferenzeDaRivedere" solo-icona :testo="tr('Note sulla mappa')" class="note-mappa"
                             :class="{ sopra: conCerchi, limiti: limitiMappa }">
              <p v-if="conCerchi" class="nota-mappa">{{ tr('Cerchi proporzionali {0}, adattati allo zoom', { 0: contaMenzioni ? tr('alle menzioni') : tr('ai legami accesi delle persone in vista') }) }}<template v-if="rilievoMappa.length && rilievoMappa.length < luoghiMappa.length">{{ tr('; quelli con una relazione si riconoscono dal colore e restano piccoli') }}</template>.</p>
              <p v-if="conCerchi && disegnoFiltrato" class="nota-mappa">{{ tr('Solo i luoghi della rete disegnata.') }}</p>
              <p v-if="conCerchi && senzaCoordinate" class="nota-mappa">{{ tr('{0} coordinate e non {1} sulla mappa.', { 0: volte(senzaCoordinate, tr('luogo legato non ha'), tr('luoghi legati non hanno')), 1: senzaCoordinate === 1 ? tr('è') : tr('sono') }) }}</p>
              <p v-if="conCerchi && collegamentiSenzaPeriodo" class="nota-mappa">{{ tr('Nella versione dimostrativa i legami persona–luogo sono quelli di tutto il periodo.') }}</p>
              <p v-if="inferenzeDaRivedere" class="nota-inferenze">
                {{ tr('{0} dal modulo delle relazioni {1} ancora una revisione.', { 0: volte(inferenzeDaRivedere, tr('legame persona–luogo trovato'), tr('legami persona–luogo trovati')), 1: inferenzeDaRivedere === 1 ? tr('aspetta') : tr('aspettano') }) }}
                <button type="button" class="link" @click="scegliInferenze(true)">{{ tr('Includi le menzioni inferite') }}</button></p>
            </PerSaperneDiPiu>
          </div>
          <MatriceRete v-if="vistaEff === 'matrice' && visibile" :run="visibile" :ordine="ordineMatrice" :scegli-ordine="avanzata" :selected="selected"
                       @ordine="ordineMatrice = $event" @select="scegliNodo" />
          <!-- analisi (solo avanzata): ciò che prima stava sotto il banco, qui scorre dentro il riquadro -->
          <div v-if="vistaEff === 'analisi'" class="riquadro-analisi">
            <section v-if="ev" class="evidenza" aria-labelledby="evidenza-titolo">
              <h2 id="evidenza-titolo">{{ tr('In evidenza') }}</h2>
              <p class="muted small">{{ tr('Calcolato nel tuo browser sulla rete disegnata, a ogni cambio di filtro; un clic su un nome lo porta al centro del grafo.') }}
                <template v-if="parziale">{{ ` ${tr('Le misure per nodo sono quelle della rete intera.')}` }}</template></p>
              <div class="spiegazioni">
                <div v-for="sp in letture" :key="sp.tema" class="spiegazione">
                  <h3>{{ sp.tema }}</h3>
                  <p><template v-for="(pz, i) in sp.pezzi" :key="i"><template v-if="typeof pz === 'string'">{{ pz }}</template><TermineSpiegato v-else v-bind="pz" /></template></p>
                  <BaseFrase :base="sp" v-bind="perIPassi" :relazioni="!!q.livelli?.length" :copresenza="q.copresenza !== false" />
                </div>
              </div>
              <ul v-if="limitiFrasi.length" class="limiti-lettura small" :aria-label="tr('Limiti della lettura')"><li v-for="t in limitiFrasi" :key="t">{{ t }}</li></ul>
              <p class="muted small">{{ tr('Frasi fisse con i valori di questa rete. Le soglie le sceglie il portale e non sono test statistici. L\'interpretazione storica spetta a chi legge. Passa sopra le parole sottolineate, o toccale, per vedere il valore e che cosa misura.') }}</p>
              <div class="evidenza-griglia">
                <div class="card">
                  <h3>{{ tr('La rete') }}</h3>
                  <table><tbody>
                    <tr><td><TermineSpiegato :t="tr('densità')" :valore="fmt(ev.densita)" :spiega="DEFINIZIONI.densita" /></td><td class="num">{{ fmt(ev.densita) }}</td></tr>
                    <tr><td><TermineSpiegato :t="tr('grado medio')" :valore="num(ev.gradoMedio)" :spiega="DEFINIZIONI.gradoMedio" /></td><td class="num">{{ num(ev.gradoMedio) }}</td></tr>
                    <tr><td><TermineSpiegato :t="tr('centralizzazione del grado')" :valore="fmt(ev.centralizzazione)" :spiega="DEFINIZIONI.centralizzazione" /></td><td class="num">{{ fmt(ev.centralizzazione) }}</td></tr>
                    <tr v-if="ev.transitivita !== null"><td><TermineSpiegato :t="tr('transitività')" :valore="fmt(ev.transitivita)" :spiega="DEFINIZIONI.transitivita" /></td><td class="num">{{ fmt(ev.transitivita) }}</td></tr>
                    <tr><td><TermineSpiegato :t="tr('componenti')" :valore="String(ev.componenti)" :spiega="DEFINIZIONI.componenti" /></td><td class="num">{{ ev.componenti }}<template v-if="ev.componenti > 1">{{ ` ${tr('· la maggiore ha il {0}', { 0: pct(ev.quotaPrincipale) })}` }}</template></td></tr>
                    <tr v-if="ev.conInferenze"><td><TermineSpiegato :t="tr('nodi con menzioni inferite')" :valore="num(ev.conInferenze)" :spiega="DEFINIZIONI.inferite" /></td><td class="num">{{ pct(ev.conInferenze / ev.nodi) }}</td></tr>
                  </tbody></table>
                </div>
                <div v-for="m in MISURE_EVIDENZA" :key="m" class="card">
                  <h3>{{ tr('Primi per') }} <TermineSpiegato :t="tr(m)" :valore="tr(m)" :spiega="DEFINIZIONI[m]" /></h3>
                  <ol v-if="ev.primi[m].length"><li v-for="v in ev.primi[m]" :key="v.id"><a href="#" @click.prevent="dalLAnalisi(String(v.id))">{{ v.label }}</a> <span class="muted">{{ fmt(v.valore) }}</span></li></ol>
                  <p v-else class="muted small">{{ tr('tutti a zero') }}</p>
                </div>
                <div v-if="ev.ponti.ponti.length" class="card ponti-gruppi">
                  <h3><TermineSpiegato :t="tr('Ponti tra gruppi')" :valore="tr('ponte')" :spiega="DEFINIZIONI.ponte" /></h3>
                  <p class="muted small">{{ tr('Uniscono gruppi diversi senza essere tra i') }} <TermineSpiegato :t="tr('nodi centrali')" :valore="String(ev.ponti.centri.length)" :spiega="DEFINIZIONI.centrali" />.</p>
                  <ol><li v-for="v in ev.ponti.ponti.slice(0, 5)" :key="v.id"><a href="#" @click.prevent="dalLAnalisi(String(v.id))">{{ v.label }}</a> <span class="muted">{{ descriviPonte(ev.ponti, v) }}</span></li></ol>
                </div>
                <div v-if="ev.ponti.porte.length" class="card porte-centro">
                  <h3><TermineSpiegato :t="tr('A un passo dal centro')" :valore="tr('porta')" :spiega="DEFINIZIONI.porta" /></h3>
                  <p class="muted small">{{ tr('Portano ai nodi centrali chi non è legato direttamente a nessuno di loro.') }}</p>
                  <ol><li v-for="v in ev.ponti.porte.slice(0, 5)" :key="v.id"><a href="#" @click.prevent="dalLAnalisi(String(v.id))">{{ v.label }}</a>{{ ' ' }}
                    <span class="muted">{{ v.soli ? tr('{0} solo da qui', { 0: volte(v.soli, tr('nodo'), tr('nodi')) }) : tr('insieme ad altri') }}</span></li></ol>
                </div>
                <div v-if="ev.legami.length" class="card">
                  <h3>{{ tr('Legami più forti') }}</h3>
                  <ol><li v-for="l in ev.legami" :key="`${l.a.id}-${l.b.id}`">
                    <a href="#" @click.prevent="dalLAnalisi(String(l.a.id))">{{ l.a.label }}</a> – <a href="#" @click.prevent="dalLAnalisi(String(l.b.id))">{{ l.b.label }}</a>
                    <span class="muted">{{ num(l.peso) }}</span></li></ol>
                </div>
                <div class="card">
                  <h3>{{ tr('Comunità') }}</h3>
                  <p class="small">{{ tr('{0} comunità', { 0: ev.comunita.numero }) }}<template v-if="stats.modularita !== undefined">{{ tr(', modularità {0}', { 0: fmt(stats.modularita) }) }}</template>.</p>
                  <ol><li v-for="cm in ev.comunita.grandi" :key="cm.comunita">{{ tr('{0} nodi, attorno a', { 0: cm.nodi }) }}
                    <a href="#" @click.prevent="dalLAnalisi(String(cm.guida.id))">{{ cm.guida.label }}</a></li></ol>
                </div>
              </div>
            </section>

            <details v-if="graph" class="misure" :open="misureAperte" @toggle="misureAperte = ($event.target as HTMLDetailsElement).open">
              <summary><h2>{{ tr('Misure per nodo') }}</h2> <span class="muted small">{{ misureAperte ? tr('chiudi') : tr('apri la tabella') }}</span></summary>
              <template v-if="misureAperte">
              <p class="muted small">{{ tr('Betweenness e closeness sulla distanza 1/peso (Newman 2001; Opsahl et al. 2010); comunità con Louvain (Blondel et al. 2008). «Ponte» conta le coppie di gruppi diversi messe in contatto nella rete disegnata (Gould e Fernandez 1989). Nella rete ego le misure sono calcolate sulla sola rete ego (Crossley et al. 2015). Si mostrano i primi 100 per la misura scelta.') }}</p>
              <div class="scorri"><table>
                <thead><tr><th>{{ tr('Nome') }}</th><th>{{ tr('Tipo') }}</th><th class="num">{{ tr('Menzioni') }}</th><th class="num">{{ tr('di cui inferite') }}</th>
                  <th v-for="m in MISURE_NODO" :key="m" class="num sortable" @click="sortBy = m">{{ tr(m) }}{{ sortBy === m ? ' ▾' : '' }}</th><th class="num">{{ tr('Comunità') }}</th></tr></thead>
                <tbody>
                  <tr v-for="r in rows.slice(0, 100)" :key="r.id" :class="{ scelta: String(r.id) === selected }" @click="dalLAnalisi(String(r.id))">
                    <td>{{ r.label }}</td><td>{{ KIND_ONE[r.tipo] ?? r.tipo }}</td><td class="num">{{ r.menzioni }}</td><td class="num">{{ r.inferite || '' }}</td>
                    <td v-for="m in MISURE_NODO" :key="m" class="num">{{ fmt((r as Record<string, unknown>)[m]) }}</td>
                    <td class="num">{{ (r as Record<string, unknown>).comunita }}</td>
                  </tr>
                </tbody>
              </table></div>
              </template>
            </details>

            <NetworkChecks v-if="saved" :run="saved" @updated="loadSaved(saved.id)" />
          </div>
        </div>

      </template>

      </div>

      <!-- tutto ciò che cresce con i filtri sta qui sotto, in righe di altezza fissa: grafo e mappa non si stringono -->
      <!-- resta montato anche a linea chiusa: trascinandolo in giù la si chiude, e il gesto non deve interrompersi -->
      <BordoMobile v-if="conBordi" class="bordo-tempo" orizzontale :etichetta="tr('Altezza della linea del tempo')"
                   :valore="tempoAperto ? 100 * (spazi.tempo ?? TEMPO_INIZIALE) / LIMITI.tempo[1] : 0" @inizia="iniziaTempo" @sposta="spostaTempo" @fissa="fissaTempo" @ripristina="ripristinaTempo" />
      <div class="piede">
        <div class="riga-scelte">
          <span class="muted">{{ tr('Filtri attivi') }}</span>
          <ul class="etichette" :aria-label="tr('Scelte attive')">
        <li v-for="e in etichette" :key="e.testo" :class="e.tipo">
          <span>{{ e.testo }}</span>
          <button v-if="e.togli" type="button" class="togli" :aria-label="e.aria" :title="e.aria" @click="e.togli">×</button>
        </li>
      </ul>
          <button v-if="(aSchermo || telefono) && graph && note.quante" type="button" class="apri-note" :class="{ forti: note.forti }" :aria-expanded="noteAperte" aria-controls="note-rete"
                  @click="noteAperte = !noteAperte"><component :is="note.forti ? TriangleAlert : Info" :size="14" aria-hidden="true" />
            {{ note.quante === 1 ? tr('1 nota sulla rete') : tr('{0} note sulla rete', { 0: note.quante }) }}</button>
          <button v-if="aSchermo" type="button" class="apri-tempo" :aria-expanded="tempoAperto" @click="alternaTempo">{{ tr('{0} Periodo e linea del tempo', { 0: tempoAperto ? '▾' : '▸' }) }}</button>
        </div>
        <div v-if="graph" v-show="!(aSchermo || telefono) || (noteAperte && note.quante)" id="note-rete" class="sintesi">
          <div v-if="ridotta" class="ridotta" role="note">
            <Shrink :size="18" aria-hidden="true" />
            <p><strong>{{ tr('Rete ridotta') }}</strong>{{ tr(': si vedono i {0} nodi più legati su {1} · mostrane', { 0: numero(ridotta.nodi), 1: numero(ridotta.nodi_totali) }) }}
              <template v-for="(l, i) in LIMITI_NODI" :key="l"><button type="button" class="link limite" :aria-pressed="(q.limite ?? LIMITE_NODI) === l"
                :disabled="(q.limite ?? LIMITE_NODI) === l" @click="q.limite = l === LIMITE_NODI ? undefined : l">{{ numero(l) }}</button>{{ i < LIMITI_NODI.length - 1 ? ' · ' : '' }}</template>
              <details class="perche"><summary>{{ tr('perché?') }}</summary>
                {{ tr('{0} archi su {1}; le misure sono calcolate su quelli mostrati. Per il resto restringi le fonti o il periodo, oppure cerca una persona con «trova un nodo» e stringi la rete intorno a lei.', { 0: numero(ridotta.archi), 1: numero(ridotta.archi_totali) }) }}</details></p>
          </div>
          <p v-for="a in avvertenzeLivelli" :key="a" class="small avvertenza-livelli">{{ a }}</p>
          <p v-if="result?.esclusi.periodo" class="muted small">{{ tr('Esclusi {0} documenti senza data e {1} fuori periodo; gli atti datati a un intervallo pesano per la parte che cade nel periodo.', { 0: result.esclusi.documenti_non_datati, 1: result.esclusi.documenti_fuori_periodo }) }}<template
              v-if="!q.ereditate && conEreditate && result.esclusi.documenti_non_datati">{{ ` ${tr('Con le date ereditate ne entrerebbero alcuni, con le avvertenze del periodo.')}` }}</template></p>
          <p v-if="result?.esclusi.periodo && q.ereditate && result.date?.documenti_con_data_ereditata"
             :class="result.date.quota_peso_ereditato >= 0.5 ? tr('avviso forte') : 'avviso'">
            {{ tr('Il {0} del peso nel periodo viene da date ereditate ({1} documenti, dalla {2}):', { 0: pct(result.date.quota_peso_ereditato), 1: result.date.documenti_con_data_ereditata, 2: Object.keys(result.date.origini).map(o => o === 'fonte' ? tr('fonte') : tr('raccolta')).join(` ${tr('e dalla')} `) }) }}
            <template v-if="result.date.quota_peso_ereditato >= 0.5">{{ tr('è soprattutto la forma delle opere, non del periodo.') }}</template>
            <template v-else>{{ tr('legami e misure ne dipendono in parte.') }}</template></p>
          <div v-if="vitaAttiva" class="muted small nota-vita">{{ tr('Solo persone in vita, secondo le date degli archivi esterni: {0}', { 0: volte(vitaAttiva.tolte_totale ?? 0, tr('persona tolta'), tr('persone tolte')) }) }}<template
              v-if="vitaAttiva.tolte_senza_date">{{ tr(', più {0} senza date note', { 0: num(vitaAttiva.tolte_senza_date) }) }}</template><template
              v-if="vitaAttiva.tolte_in_parte">{{ tr('; {0} solo nei documenti degli anni in cui {1} in vita', { 0: volte(vitaAttiva.tolte_in_parte, tr('persona conta'), tr('persone contano')), 1: vitaAttiva.tolte_in_parte === 1 ? tr('era') : tr('erano') }) }}</template><template
              v-if="vitaAttiva.senza_date">{{ tr('; {0} date note', { 0: vitaAttiva.senza_date === 1 ? tr('1 persona mostrata non ha') : tr('{0} persone mostrate non hanno', { 0: num(vitaAttiva.senza_date) }) }) }}</template>.
            <details v-if="vitaAttiva.tolte?.length" class="perche"><summary>{{ tr('chi è stato tolto?') }}</summary>
              {{ vitaAttiva.tolte.map(x => `${x.label} (${descriviVita(x)})`).join('; ') }}<template
                v-if="(vitaAttiva.tolte_totale ?? 0) > vitaAttiva.tolte.length">{{ ` ${tr('e altre {0}', { 0: num((vitaAttiva.tolte_totale ?? 0) - vitaAttiva.tolte.length) })}` }}</template>.</details>
            <details v-if="elencoMorti.length" class="perche morti-nel-periodo"><summary>{{ tr('chi muore nel periodo? ({0})', { 0: num(elencoMorti.length) }) }}</summary>
              {{ tr('{0}. Restano perché in quegli anni sono stati in vita; nel grafo hanno un cerchio tratteggiato e l\'anno della morte.', { 0: elencoMorti.join('; ') }) }}</details></div>
          <div v-if="ufficioRete" class="muted small nota-ufficio"><template v-if="tolteUfficio.length">{{ tr('Senza presenze d\'ufficio: {0} dalla rete.', { 0: volte(tolteUfficio.length, tr('persona tolta'), tr('persone tolte')) }) }}
            <details class="perche"><summary>{{ tr('chi è stato tolto?') }}</summary>
              {{ tolteUfficio.map(x => avanzata ? `${x.label} (${perchePresenza(x)})` : x.label).join('; ') }}.</details></template>
            <template v-else>{{ tr('Nessuna presenza d\'ufficio da togliere: la rete non cambia.') }}</template></div>
          <p v-if="stats.atti_concordanti" class="muted small concordanti">
            {{ tr('{0} documenti di edizioni diverse sono {1} {2} secondo le concordanze accettate: la co-presenza che attestano conta una volta.', { 0: stats.documenti_concordanti, 1: stats.atti_concordanti, 2: stats.atti_concordanti === 1 ? tr('atto') : tr('atti') }) }}
            <button type="button" class="link" @click="q.edizioniSeparate = true">{{ tr('Conta ogni edizione da sé') }}</button></p>
          <p v-for="p in (result?.persone ?? []).filter(x => !x.nella_rete)" :key="p.id" class="avviso">{{ tr('{0} non ha legami con questi filtri.', { 0: p.label }) }}</p>
          <p v-if="saved" class="small">
            {{ tr('Rete salvata «{0}», calcolata il {1} · impronta', { 0: saved.spec_name, 1: new Date(saved.created_at).toLocaleString(LOCALE) }) }} <code>{{ saved.sha256.slice(0, 16) }}…</code>
            <span v-if="!sameAsSaved" class="avviso">{{ ` ${tr('· Con i dati attuali la stessa combinazione dà un risultato diverso (fonti aggiornate o revisioni intervenute): si mostra la rete salvata.')}` }}</span>
            <template v-if="chiPuo(ESPORTARE_RETI, ruoloDi(sessione, STATIC)).puoi">{{ ` ${tr('· Esporta:')}` }}
              <a v-for="f in EXPORTS" :key="f.code" :href="`/api/reti/${saved.id}/esporta/?formato=${f.code}`" class="export">{{ f.label }}</a></template>
            · <button type="button" class="link" @click="chiudiSalvata">{{ tr('Passa ai dati attuali') }}</button>
          </p>
          <p v-if="parziale" class="avviso small">
            {{ tr('Si disegna solo una parte della rete, che intera ha {0} e {1}', { 0: volte(graph.nodes.length, tr('nodo'), tr('nodi')), 1: volte(graph.edges.length, tr('legame'), tr('legami')) }) }}<template v-if="massimoScelto === null && massimoNodi">{{ ` ${tr('(la rete è grande: si parte dai più forti, per forza)')}` }}</template>{{ tr('. Statistiche e misure restano quelle della rete intera.') }}
            <a href="#" @click.prevent="mostraTutto">{{ tr('Disegna tutto') }}</a>.
          </p>
          <p v-if="avvisoGrafo" class="avviso-blu small">{{ avvisoGrafo }}</p>
          <p v-if="narrativa" class="small"><span class="tag secondo">{{ tr('rete secondo l\'autore della fonte') }}</span></p>
        </div>
        <div v-if="avanzata && graph" class="riga-disegno" role="group" :aria-label="tr('Disegno della rete')">
          <label>{{ tr('Dimensione') }}<select v-model="sizeBy" :aria-label="tr('Dimensione dei nodi')"><option v-for="m in MISURE_NODO" :key="m" :value="m">{{ tr(m) }}</option></select></label>
          <label>{{ tr('Colore') }}<select v-model="colorBy" :aria-label="tr('Colore dei nodi')"><option value="comunita">{{ tr('comunità') }}</option><option value="tipo">{{ tr('tipo') }}</option>
            <option value="inferenze">{{ tr('con menzioni inferite') }}</option><option value="ponti">{{ tr('ponti tra gruppi') }}</option><option value="evidenza">{{ tr('primi per la domanda') }}</option></select></label>
          <label>{{ tr('Peso almeno') }}<input v-model.number="vista.pesoMinimo" type="number" min="0" :max="pesoMassimo" step="1" :aria-label="tr('Peso minimo dei legami disegnati')" /></label>
          <label>{{ tr('Nodi') }}<select :value="massimoNodi" :aria-label="tr('Nodi disegnati')" @change="massimoScelto = Number(($event.target as HTMLSelectElement).value)">
            <option :value="0">{{ tr('tutti') }}</option><option v-for="n in [100, 250, 500, 1000, 2000]" :key="n" :value="n">{{ tr('i {n} più forti', { n }) }}</option></select></label>
          <label v-if="q.persone.length" :title="tr('Rete ego: 1 passo, chi compare con le persone scelte e i legami tra loro; 2 passi, anche chi compare con questi')">{{ tr('Intorno') }}
            <select v-model.number="q.raggio" :aria-label="tr('Rete ego: quanti passi')"><option :value="1">{{ tr('1 passo') }}</option><option :value="2">{{ tr('2 passi') }}</option></select></label>
          <label class="check vista-check"><input v-model="vista.soloComponentePrincipale" type="checkbox" /> <span>{{ tr('solo la componente principale') }}</span></label>
        </div>
        <div v-show="!aSchermo || tempoAperto" class="striscia-tempo" :class="{ superata }">
          <!-- periodo, date ereditate e persone in vita stanno con la linea del tempo su cui agiscono (REQ-UI-50): i campi servono
               a scrivere anni precisi, che su un arco lungo o da tastiera non si scelgono dalle colonne -->
          <div v-if="avail" class="comandi-tempo" role="group" :aria-label="tr('Periodo e date')">
            <template v-if="anniPeriodo">
              <span class="campi-periodo"><strong>{{ tr('Periodo') }}</strong>
                <input :value="nelleCaselle.dal ?? ''" type="number" :aria-label="tr('Periodo: dal')" :min="anniPeriodo.min" :max="anniPeriodo.max" :placeholder="String(anniPeriodo.min)"
                       @change="scriviAnno('dal', $event)" /><span aria-hidden="true">–</span><input :value="nelleCaselle.al ?? ''" type="number" :aria-label="tr('Periodo: al')"
                       :min="anniPeriodo.min" :max="anniPeriodo.max" :placeholder="String(anniPeriodo.max)" @change="scriviAnno('al', $event)" />
                <button v-if="conPeriodo" type="button" class="link" :title="tr('Togli il periodo: tutti gli anni')" @click="setPeriod(null, null)">{{ tr('tutto') }}</button></span>
            </template>
            <PerSaperneDiPiu class="spiega-documenti" solo-icona :testo="avail.anni ? tr('{0} documenti datati su {1}', { 0: num(avail.documenti.datati), 1: num(avail.documenti.totale) }) : tr('Nessun documento datato')">
              <template v-if="avail.anni">{{ tr('{0} documenti datati tra {1} e {2}; {3} senza data', { 0: num(avail.documenti.datati), 1: avail.anni.min, 2: avail.anni.max, 3: num(avail.documenti.non_datati) }) }}<template v-if="conPeriodo && !q.ereditate">{{ tr(', esclusi dal periodo') }}</template>.</template>
              <template v-else>{{ tr('Nessun documento con data propria nell\'ambito') }}<template v-if="!conEreditate">{{ tr(': il periodo non si può applicare. Le cronache di Textor non hanno date per capitolo') }}</template>.</template></PerSaperneDiPiu>
            <span v-if="conEreditate" class="gruppo-tempo">
              <SceltaInFiltro class="periodo-ereditate" :attiva="!!q.ereditate" :testo="tr('con date ereditate')" :aggiungi="tr('date ereditate')" :togli="tr('Togli le date ereditate: solo date proprie')"
                              @cambia="scegliEreditate">{{ tr('con') }} <TermineSpiegato :t="tr('date ereditate')" :valore="tr('{conEreditate} documenti', { conEreditate })" :spiega="DEFINIZIONE_EREDITATE" /></SceltaInFiltro>
              <PerSaperneDiPiu class="spiega-ereditate" solo-icona :testo="q.ereditate ? tr('Che cosa cambia con le date ereditate') : tr('Che cosa sono le date ereditate')">
                <p>{{ tr('{conEreditate} documenti senza data propria hanno la data della fonte o della raccolta', { conEreditate }) }}<template
                  v-if="riepilogoDate?.ampiezza_media_ereditate_anni">{{ tr(', larga in media {0} anni', { 0: riepilogoDate.ampiezza_media_ereditate_anni.toLocaleString(LOCALE) }) }}</template>.
                  <template v-if="!q.ereditate">{{ tr('Nella linea del tempo sono in chiaro; nel periodo non entrano.') }}</template></p>
                <ul v-if="q.ereditate" class="problemi-date"><li v-for="(t, i) in PROBLEMI_EREDITATE" :key="i">{{ t }}</li></ul>
                <p><a href="https://github.com/AlessandroDeTroia/medieval-sources-network/blob/main/docs/date-ereditate.md" rel="noopener" target="_blank">{{ tr('Perché, con gli esempi') }}</a></p>
              </PerSaperneDiPiu>
            </span>
            <span v-if="ereditateAutomatiche && q.ereditate && conPeriodo" class="avviso ereditate-automatiche"><PerSaperneDiPiu :testo="tr('Date ereditate incluse')">{{ tr('Nell\'ambito solo {0} documenti hanno una data propria; altri {1} la ereditano dalla fonte o dalla raccolta. Senza questi il periodo lascerebbe fuori quasi tutto.', { 0: num(avail.documenti.datati), 1: num(conEreditate) }) }} <button type="button" class="link" @click="scegliEreditate(false)">{{ tr('Usa solo le date proprie') }}</button></PerSaperneDiPiu></span>
            <span v-if="periodoSenzaCronache" class="avviso periodo-cronache"><PerSaperneDiPiu :testo="tr('{0} testi fuori', { 0: num(result!.esclusi.documenti_non_datati) })">{{ tr('Documenti senza data, fuori dal periodo con le persone che citano.') }} <button type="button" class="link" @click="scegliEreditate(true)">{{ tr('Aggiungi le date ereditate') }}</button> {{ tr('per far entrare quelli che ne hanno una.') }}</PerSaperneDiPiu></span>
            <!-- solo persone in vita (REQ-ANA-35): le date sono degli archivi esterni, chi non le ha resta finché non si chiede altro -->
            <span v-if="!STATIC && (conDateVita || q.vita)" class="gruppo-tempo">
              <SceltaInFiltro class="solo-in-vita" :attiva="!!q.vita" :testo="tr('solo persone in vita')" :aggiungi="tr('solo persone in vita')"
                              :togli="tr('Tieni anche chi non era in vita')" @cambia="q.vita = $event ? 'possibili' : ''" />
              <label v-if="q.vita" class="check"><input type="checkbox" :checked="q.vita === 'possibili'"
                     @change="q.vita = ($event.target as HTMLInputElement).checked ? 'possibili' : 'note'" />
                <span>{{ tr('anche senza date') }}<template v-if="vitaAttiva?.senza_date"> ({{ num(vitaAttiva.senza_date) }})</template></span></label>
              <span v-if="vitaAttiva && (conPeriodo || avail.anni)" class="muted esito-vita" :title="tr('Persone tolte dalla rete')">{{ tolteVita === 1 ? tr('1 tolta') : tr('{0} tolte', { 0: num(tolteVita) }) }}</span>
              <PerSaperneDiPiu class="spiega-vita" solo-icona :testo="tr('Come si decide chi è in vita')">
                <p>{{ tr('{0} persone su {1} dell\'ambito hanno nascita, morte o periodo di attività letti da Wikidata o dal Norman Sicily Project, che sono archivi di confronto e non fonti. Se non concordano vale il primo nell\'ordine scelto dagli amministratori.', { 0: num(conDateVita), 1: num(avail.persone_totali) }) }}</p>
                <p>{{ tr('Una persona conta in un documento solo se poteva essere in vita negli anni del documento che cadono nel periodo. Gli anni di nascita e di morte sono compresi e le date incerte valgono per tutta la loro ampiezza. Se si conosce una sola data, la vita si considera lunga al massimo {0} anni.', { 0: vitaRete?.durata_massima ?? 100 }) }}</p>
                <p>{{ tr('Chi muore dentro il periodo resta, con un cerchio tratteggiato nel grafo e l\'anno della morte: contano gli atti datati fino a quell\'anno. Una cronaca con data ereditata conta per intero, perché non si sa a quale anno si riferisca ogni passo.') }}</p>
                <p>{{ tr('Senza questa scelta restano tutti: di una persona si parla, e la sua influenza dura, anche dopo la morte.') }}</p>
              </PerSaperneDiPiu>
              <span v-if="vitaSenzaTempo" class="avviso"><PerSaperneDiPiu :testo="tr('Scegli un periodo')">{{ tr('Senza un periodo, chi è citato nei {0} documenti senza data resta sempre, anche se è morto da tempo. Stringere gli anni in vista sulla linea del tempo non basta.', { 0: num(avail.documenti.non_datati) }) }}</PerSaperneDiPiu></span>
            </span>
            <DurataLegami v-if="!STATIC && result?.durate && (conPeriodo || q.livelli?.length)" :stato="result.durate" :con-periodo="conPeriodo" :con-livelli="!!q.livelli?.length"
                          :durate="q.durate ?? {}" :interazioni="q.interazioni ?? 1" :legami="q.legami ?? ''"
                          @durate="q.durate = $event" @interazioni="q.interazioni = $event" @legami="cambiaLegami" />
          </div>
        <TimeLine v-if="avail?.anni || avail?.anni_con_ereditate" :series="avail.linea_del_tempo" :persona="result?.persona_nel_tempo" :quante="q.persone.length" :dal="q.dal" :al="q.al" :ereditate="q.ereditate" :compatta="aSchermo && !telefono" :tocco="telefono" :fonti="avail.edizioni?.length" @period="setPeriod" @anteprima="anteprima = $event" />
        <p v-else-if="avail" class="muted small">{{ tr('Linea del tempo: le fonti scelte non hanno documenti datati. Nelle cronache il tempo è l\'ordine del racconto.') }}</p>
        </div>
      </div>
    </section>

    <BordoMobile v-if="conBordi" class="bordo-lettura" :etichetta="tr('Larghezza della lettura')" :valore="parteLato('lettura')"
                 @inizia="iniziaLato('lettura')" @sposta="spostaLato('lettura', $event)" @fissa="fissaLato('lettura')" @ripristina="ripristinaLato('lettura')" />
    <aside ref="riquadroLettura" class="riquadro-lettura" :class="{ foglio, ridotto: foglio && foglioRidotto, 'dalla-mappa': foglio && vistaEff === 'insieme' && (luogoScelto || dettaglioCoppia) }" :aria-label="tr('Lettura')">
      <div v-if="foglio" class="comandi-foglio">
        <button type="button" :aria-expanded="!foglioRidotto" :aria-label="foglioRidotto ? tr('Allarga il riquadro') : tr('Riduci il riquadro')" @click="foglioRidotto = !foglioRidotto">
          <component :is="foglioRidotto ? ChevronUp : ChevronDown" :size="20" aria-hidden="true" /></button>
        <button type="button" :aria-label="tr('Chiudi e togli la selezione')" @click="sfondo"><X :size="20" aria-hidden="true" /></button>
      </div>
      <button v-if="aSchermo && !telefono" type="button" class="apri-lettura" :aria-expanded="letturaAperta" :class="{ 'con-scelta': !letturaAperta && (selectedRow || luogoScelto || dettaglioLegame) }"
              :aria-label="letturaAperta ? tr('Chiudi la lettura') : tr('Apri la lettura')"
              :title="letturaAperta ? tr('Chiudi la lettura') : tr('Apri la lettura{0}', { 0: selectedRow ? `: ${selectedRow.label}` : luogoScelto ? `: ${luogoScelto.label}` : '' })"
              @click="alterna('lettura')"><component :is="letturaAperta ? PanelRightClose : PanelRightOpen" :size="18" aria-hidden="true" /></button>
      <template v-if="!aSchermo || letturaAperta || foglio">
      <div class="schede" role="tablist" :aria-label="tr('Pannello')">
        <button type="button" role="tab" :aria-selected="pannello === 'lettura'" :class="{ scelto: pannello === 'lettura' }" :title="tr('Lettura in parole della rete')" @click="pannello = 'lettura'"><BookOpenText :size="16" aria-hidden="true" /> {{ tr('Lettura') }}</button>
        <button type="button" role="tab" :aria-selected="pannello === 'nodo'" :class="{ scelto: pannello === 'nodo' }" :title="tr('La persona o il luogo scelto')" @click="pannello = 'nodo'"><MousePointerClick :size="16" aria-hidden="true" /> {{ tr('Selezione') }}</button>
        <button v-if="avanzata" type="button" role="tab" :aria-selected="pannello === 'misure'" :class="{ scelto: pannello === 'misure' }" :title="tr('Statistiche e primi per misura')" @click="pannello = 'misure'"><Sigma :size="16" aria-hidden="true" /> {{ tr('Misure') }}</button>
        <button v-if="avanzata" type="button" role="tab" :aria-selected="pannello === 'livelli'" :class="{ scelto: pannello === 'livelli' }" :title="tr('Relazioni per livello: parentela, uffici, signorie, co-presenza')" @click="pannello = 'livelli'"><Layers :size="16" aria-hidden="true" /> {{ tr('Livelli') }}</button>
      </div>
      <div class="corpo" :class="{ superata }" :inert="superata || undefined">
        <template v-if="pannello === 'lettura'">
          <template v-if="letturaDomanda">
            <h2 class="rubrica">{{ letturaDomanda.titolo }}</h2>
            <p v-if="guidaDomanda" class="guida-domanda small">{{ guidaDomanda }}</p>
            <DocumentazioneRete v-if="(vs.domanda === 'tempo' || vs.domanda === 'centro') && !saved" :parametri="exploreParams(q)" :periodi="vs.domanda === 'tempo'"
                                @scegli="scegliNodo(String($event))" @periodo="setPeriod" @centri="centriPeriodi = $event" />
            <!-- nella base solo chi manca, in una riga; elenco, motivi e confronto sono dell'avanzata (scelta di chi cura il portale) -->
            <p v-if="!avanzata && ufficioRete" class="small ufficio-in-breve"><template v-if="tolteUfficio.length">{{ tr('Fuori dalla rete per la loro funzione: {0}.', { 0: tolteInBreve }) }}
              <a href="#" @click.prevent="scegliModo('avanzata')">{{ tr('Motivi e confronto') }}</a></template>
              <template v-else>{{ tr('Nessuna presenza d\'ufficio da togliere: la rete non cambia.') }}</template></p>
            <PresenzeUfficio v-if="avanzata && !STATIC && !saved && (q.ufficio || (vs.domanda === 'centro' && !narrativa))" :parametri="exploreParams(q)" :attivo="!!q.ufficio"
                             :tieni="q.ufficioTieni ?? []" :togli="q.ufficioTogli ?? []" @scegli="scegliNodo(String($event))"
                             @comando="q.ufficio = $event" @tieni="q.ufficioTieni = $event" @togli="q.ufficioTogli = $event" />
            <template v-for="(f, i) in letturaDomanda.frasi" :key="`${vs.domanda}-${i}`">
              <p class="frase">{{ f.testo }}</p>
              <BaseFrase :base="f" v-bind="perIPassi" />
            </template>
            <ul v-if="limitiFrasi.length" class="limiti-lettura small" :aria-label="tr('Limiti della lettura')"><li v-for="t in limitiFrasi" :key="t">{{ t }}</li></ul>
            <template v-if="letturaDomanda.primi.length">
              <p class="muted small titolo-primi">{{ letturaDomanda.titoloPrimi }}</p>
              <ol class="primi">
                <li v-for="p in letturaDomanda.primi" :key="`${p.luogo ? 'l' : 'n'}${p.id}`">
                  <button type="button" class="link" @click="p.luogo ? scegliLuogo(p.id) : scegliNodo(String(p.id))">{{ p.label }}</button>
                  <small class="muted"> {{ p.valore }}</small></li>
              </ol>
            </template>
            <p class="muted small">{{ tr('Frasi fisse riempite con i numeri della rete disegnata. Le soglie le sceglie il portale e non sono test statistici. L\'interpretazione storica spetta a chi legge.') }}<template v-if="STATIC">{{ ` ${tr('I passi si leggono nel portale.')}` }}</template></p>
          </template>
          <p v-else-if="ambitoInArrivo || aprendoRete || loading"><Rotella :testo="tr('Aspetto la rete…')" /></p>
          <p v-else class="muted">{{ tr('Nessuna rete da leggere con queste scelte.') }}</p>
        </template>

        <template v-else-if="pannello === 'nodo'">
          <template v-if="dettaglioLegame">
            <h2 class="legame-titolo"><button type="button" class="link" @click="scegliNodo(String(dettaglioLegame.a))">{{ dettaglioLegame.nomeA }}</button>
              <span class="muted">{{ ' — ' }}</span><button type="button" class="link" @click="scegliNodo(String(dettaglioLegame.b))">{{ dettaglioLegame.nomeB }}</button></h2>
            <p>{{ tr('Peso del legame nella rete: {0}', { 0: num(dettaglioLegame.peso) }) }}<template v-if="dettaglioLegame.livelli.length && dettaglioLegame.testo > 0">{{ tr(', somma dei livelli') }}<template v-if="avanzata">{{ ` ${tr('per il loro peso')}` }}</template></template>.</p>
            <ul class="strati-legame">
              <li v-if="dettaglioLegame.testo > 0"><span class="campione" aria-hidden="true"></span> {{ tr('co-presenza: citati insieme in {0}', { 0: pesoUnita(dettaglioLegame.testo) }) }}</li>
              <li v-for="l in dettaglioLegame.livelli" :key="l.codice"><span class="campione forte" :style="{ background: l.colore }" aria-hidden="true"></span>
                {{ l.etichetta }}: {{ volte(l.n, tr('attestazione'), tr('attestazioni')) }}<small v-if="avanzata && l.peso !== 1" class="muted">{{ ` ${tr('· peso {0}', { 0: num(l.peso) })}` }}</small></li>
            </ul>
            <dl v-if="dettaglioLegame.conRelazioni" class="prove-legame small">
              <dt>{{ tr('Tipi') }}</dt><dd>{{ dettaglioLegame.tipi.join(', ') }}</dd>
              <dt>{{ tr('Origine') }}</dt><dd>{{ dettaglioLegame.origini.join(', ') }}<template v-if="!dettaglioLegame.validato">{{ ` ${tr('· inferita, da rivedere')}` }}</template></dd>
              <template v-if="dettaglioLegame.durate.length"><dt>{{ tr('Durata') }}</dt><dd class="durate-legame"><span v-for="x in dettaglioLegame.durate" :key="x">{{ x }}</span></dd></template>
              <dt>{{ tr('Certezza') }}</dt><dd>{{ dettaglioLegame.certezze.join(', ') || '–' }}</dd>
            </dl>
            <p v-if="dettaglioLegame.potenziale" class="avviso-blu small">{{ tr('Legame potenziale: una parentela, che da sola non prova un incontro o un rapporto attivo.') }}</p>
            <p v-if="dettaglioLegame.soloArchivi" class="muted small">{{ tr('Non viene da un passo delle fonti scelte, ma da un archivio moderno.') }}</p>
            <p v-if="dettaglioLegame.conRelazioni && dettaglioLegame.testo === 0 && q.copresenza !== false" class="avviso-blu small">
              {{ tr('Mai citati insieme {0}: la sola co-presenza non vedrebbe questo legame.', { 0: UNIT_LABEL[q.unita] }) }}</p>
            <p v-if="proveInArrivo" class="small"><Rotella :testo="tr('Cerco i passi delle relazioni…')" /></p>
            <template v-if="proveRelazioni.length">
              <p class="muted small titolo-primi">{{ tr('Passi delle relazioni') }}</p>
              <ul class="primi passi-legame"><li v-for="r in proveRelazioni" :key="r.id">
                <strong>{{ r.soggetto.label }}</strong>{{ ` ${r.tipo_etichetta} ` }}<strong>{{ r.oggetto.label }}</strong>
                <small v-if="r.azione">{{ ` · ${testoAzione(r.azione)}` }}</small>
                <small class="muted">{{ ` · ${ORIGINI_RELAZIONE[r.origine] ?? r.origine}, ${STATO_BREVE[r.status] ?? r.status}` }}</small>
                <span v-if="inferita(r)" class="inferita">{{ tr('inferita') }}</span>
                <p class="passo">«{{ r.contesto }}»</p>
                <span v-if="!aperta('lettore')" class="apri small muted">{{ r.fonte }}</span>
                <RouterLink v-else-if="r.versione && r.documento_id" class="apri small" :to="{ name: 'lettore', params: { version: r.versione }, query: { documento: String(r.documento_id) } }">{{ r.fonte }}</RouterLink>
              </li></ul>
            </template>
            <template v-if="dettaglioLegame.testo > 0">
              <p class="muted small titolo-primi">{{ tr('Citati insieme {0}', { 0: UNIT_LABEL[q.unita] }) }}</p>
              <p v-if="passiInsieme === 'carico'" class="muted small aggiorno"><LoaderCircle class="gira" :size="14" aria-hidden="true" /> {{ tr('Cerco i passi…') }}</p>
              <p v-else-if="passiInsieme === 'errore'" class="muted small">{{ tr('I passi non si possono leggere ora.') }}</p>
              <template v-else-if="passiInsieme && typeof passiInsieme === 'object'">
                <ul class="primi passi-legame"><li v-for="x in passiInsieme.passi" :key="x.segmento">
                  <p class="passo">«{{ x.testo }}»</p>
                  <span v-if="!aperta('lettore')" class="apri small muted">{{ x.fonte }} · {{ x.documento }}</span>
                  <RouterLink v-else class="apri small" :to="{ name: 'lettore', params: { version: x.versione }, query: { documento: String(x.documento_id) } }">{{ x.fonte }} · {{ x.documento }}</RouterLink>
                </li></ul>
                <p v-if="passiInsieme.totale > passiInsieme.passi.length" class="muted small">{{ tr('E altri {0} passi.', { 0: passiInsieme.totale - passiInsieme.passi.length }) }}</p>
              </template>
              <p v-else-if="STATIC" class="muted small">{{ tr('I passi si leggono nel portale.') }}</p>
            </template>
          </template>
          <template v-else-if="selectedRow">
            <h2>{{ selectedRow.label }}</h2>
            <p>{{ tr('{0} · citata {1}', { 0: KIND_ONE[selectedRow.tipo] ?? selectedRow.tipo, 1: volte(selectedRow.menzioni, tr('volta'), tr('volte')) }) }}<template v-if="selectedRow.inferite">{{ ` ${tr('({0} inferite)', { 0: selectedRow.inferite })}` }}</template>.
              <template v-if="gradoScelto">{{ ` ${tr('Compare {0} con {1}.', { 0: UNIT_LABEL[q.unita], 1: volte(gradoScelto, nomeNodi[0], nomeNodi[1]) })}` }}</template>
              <template v-else>{{ ` ${tr('Con le scelte attuali non ha legami disegnati.')}` }}</template></p>
            <p v-if="vitaScelta" class="small date-vita">{{ vitaScelta }} <span class="muted">{{ tr('secondo {archiviVita}', { archiviVita }) }}<template v-if="mortiNelPeriodo.has(selectedRow.id)">{{ tr('; muore nel periodo scelto') }}</template></span></p>
            <p v-else-if="q.vita && selectedRow.tipo === 'person'" class="muted small date-vita">{{ tr('Date di vita non note: resta in ogni periodo.') }}</p>
            <template v-if="viciniScelto.length">
              <p class="muted small titolo-primi">{{ tr('Compare più spesso con') }}</p>
              <ul class="primi"><li v-for="[id, w] in viciniScelto" :key="id">
                <button type="button" class="link" @click="scegliNodo(String(id))">{{ adj?.etichetta.get(id) }}</button> <small class="muted">{{ pesoUnita(w) }}</small></li></ul>
            </template>
            <template v-if="luoghiScelto.length">
              <p class="muted small titolo-primi">{{ tr('Luoghi legati') }}</p>
              <ul class="primi"><li v-for="[id, t] in luoghiScelto" :key="id">
                <span class="campione" :style="{ background: coloriTipiLuogo[tipoPrincipale(t)] }" aria-hidden="true"></span>
                <button type="button" class="link" @click="scegliLuogo(id)">{{ nomeLuogo(id) }}</button> <small class="muted">{{ descrivi(t) }}</small></li></ul>
            </template>
            <p v-if="relazioniInArrivo" class="small"><Rotella :testo="tr('Cerco le relazioni…')" /></p>
            <ProfiloLivelli v-if="profilo.length" :gruppi="profilo" :io="sceltoId" :disegnato="disegnato"
                            :altre="Math.max(0, relazioniSceltaTotale - relazioniScelta.length)" @apri="apriRelazione" />
            <div class="azioni">
              <button v-if="selectedRow.tipo === 'person' && !q.persone.includes(selectedRow.id)" type="button" class="secondary"
                      :title="q.persone.length ? tr('Unisci la sua rete a quella delle persone già scelte: chi compare con tutte è messo in evidenza')
                        : tr('Stringi la rete a questa persona, a chi compare con lei e ai legami tra loro')"
                      @click="focusPerson(selectedRow.id, selectedRow.label)">{{ q.persone.length ? tr('Aggiungi {0}', { 0: breve(selectedRow.label) }) : tr('Intorno a {0}', { 0: breve(selectedRow.label) }) }}</button>
              <button v-else-if="q.persone.includes(selectedRow.id)" type="button" class="secondary"
                      @click="togliPersona(selectedRow.id)">{{ tr('Allarga: togli {0}', { 0: breve(selectedRow.label) }) }}</button>
              <button type="button" class="secondary" @click="alternaSenza(selectedRow.id)">{{ senza === selectedRow.id ? tr('Rimetti {0}', { 0: breve(selectedRow.label) }) : tr('Che cosa succede senza {0}', { 0: breve(selectedRow.label) }) }}</button>
              <button v-if="avanzata && q.ufficio && !saved && selectedRow.tipo === 'person' && !q.persone.includes(selectedRow.id)" type="button" class="secondary togli-ufficio"
                      :title="tr('Compare per la sua funzione, ma le regole non lo riconoscono: esce dalla rete con le altre presenze d\'ufficio')"
                      @click="togliDUfficio(selectedRow.id)">{{ tr('Togli come presenza d\'ufficio') }}</button>
            </div>
            <p v-if="effetto && senza === selectedRow.id" class="avviso">{{ tr('Senza {0} la rete passa da {1} a {2} parti separate; la parte maggiore da {3} a {4} {5}', { 0: selectedRow.label, 1: effetto.prima.parti, 2: effetto.dopo.parti, 3: effetto.prima.maggiore, 4: effetto.dopo.maggiore, 5: nomeNodi[1] }) }}<template v-if="effetto.isolati">{{ tr(', e {0} restano senza legami', { 0: volte(effetto.isolati, nomeNodi[0], nomeNodi[1]) }) }}</template>{{ tr('. Esperimento sulla vista: i dati non cambiano.') }}</p>
            <p v-if="ponti && ponteScelto" class="ruolo-ponte">{{ ponteScelto.valore > 0 ? tr('Fa da ponte') : tr('Fa da porta verso il centro') }}: {{ descriviPonte(ponti, ponteScelto) }}.</p>
            <table v-if="avanzata" class="misure-nodo"><tbody>
              <tr v-for="k in ['menzioni', 'inferite', ...MISURE_NODO, 'comunita']" :key="k"><td>{{ tr(k) }}</td><td class="num">{{ fmt((selectedRow as Record<string, unknown>)[k]) }}</td></tr>
            </tbody></table>
            <RouterLink v-if="aperta('scheda')" :to="{ name: 'scheda', params: { id: selectedRow.id } }">{{ tr('Apri la scheda') }}</RouterLink>
          </template>
          <template v-else-if="dettaglioCoppia">
            <h2 class="luogo legame-titolo"><button type="button" class="link" @click="scegliLuogo(dettaglioCoppia.a)">{{ nomeLuogo(dettaglioCoppia.a) }}</button> –
              <button type="button" class="link" @click="scegliLuogo(dettaglioCoppia.b)">{{ nomeLuogo(dettaglioCoppia.b) }}</button></h2>
            <p>{{ tr('{0} a entrambi i luoghi con i tipi di legame accesi.', { 0: volte(dettaglioCoppia.persone.length, tr('persona legata'), tr('persone legate')) }) }}</p>
            <p class="muted small titolo-primi">{{ tr('Chi li unisce, da chi è legato a meno luoghi') }}</p>
            <ul class="primi persone-coppia"><li v-for="p in dettaglioCoppia.persone.slice(0, 20)" :key="p.id">
              <button type="button" class="link" @click="scegliPersona(p.id)">{{ nomePersona(p.id) }}</button>{{ ' ' }}<small class="muted">{{ volte(p.luoghi, tr('luogo'), tr('luoghi')) }}</small></li></ul>
            <p v-if="dettaglioCoppia.persone.length > 20" class="muted small">{{ tr('E altre {0}.', { 0: dettaglioCoppia.persone.length - 20 }) }}</p>
            <p class="avviso small">{{ SIGNIFICATO_RETE_LUOGHI }}</p>
          </template>
          <template v-else-if="luogoScelto">
            <h2 class="luogo">{{ luogoScelto.label }}</h2>
            <p><template v-if="contaMenzioni && 'weight' in luogoScelto && luogoScelto.weight">{{ `${tr('Citato {0} {1};', { 0: volte(luogoScelto.weight, tr('volta'), tr('volte')), 1: q.persone.length ? tr('con le persone scelte') : tr('nell\'ambito') })} ` }}</template>{{ tr('{0} con i tipi di legame accesi.', { 0: volte(personeDelLuogo.size, tr('persona legata'), tr('persone legate')) }) }}</p>
            <template v-if="personeDelLuogo.size">
              <p class="muted small titolo-primi">{{ tr('Persone legate') }}</p>
              <ul class="primi"><li v-for="[id, t] in [...personeDelLuogo.entries()].slice(0, 10)" :key="id">
                <span class="campione" :style="{ background: coloriTipiLuogo[tipoPrincipale(t)] }" aria-hidden="true"></span>
                <button type="button" class="link" @click="scegliPersona(id)">{{ nomePersona(id) }}</button>{{ ' ' }}<small class="muted">{{ descrivi(t) }}</small></li></ul>
            </template>
            <template v-if="luoghiUniti.length">
              <p class="muted small titolo-primi">{{ tr('Luoghi con più persone in comune') }}</p>
              <ul class="primi luoghi-uniti"><li v-for="[id, n] in luoghiUniti.slice(0, 8)" :key="id">
                <button type="button" class="link" @click="scegliCoppia(luogoScelto.id, id)">{{ nomeLuogo(id) }}</button>{{ ' ' }}<small class="muted">{{ volte(n, tr('persona'), tr('persone')) }}</small></li></ul>
            </template>
            <p v-if="relazioniInArrivo" class="small"><Rotella :testo="tr('Cerco le relazioni…')" /></p>
            <ProfiloLivelli v-if="profilo.length" :gruppi="profilo" :io="sceltoId" :disegnato="disegnato"
                            :altre="Math.max(0, relazioniSceltaTotale - relazioniScelta.length)" @apri="apriRelazione" />
            <p v-if="tipiLuogoAccesi.has(COPRESENZA_LUOGO)" class="avviso small">{{ tr('Citati {0} non vuol dire presenti nel luogo: l\'autore può nominarli insieme per molte ragioni.', { 0: UNIT_LABEL[q.unita] }) }}</p>
            <RouterLink v-if="aperta('scheda')" :to="{ name: 'scheda', params: { id: luogoScelto.id } }">{{ tr('Apri la scheda del luogo') }}</RouterLink>
          </template>
          <p v-else class="muted">{{ tr('Tocca una persona nel grafo o un luogo sulla mappa, o un legame per vederne tipi e prove; un clic sullo sfondo toglie la scelta. Grafo e mappa si rispondono: chi scegli da una parte si accende dall\'altra. Chi non è disegnato si cerca con «trova un nodo».') }}</p>
          <button v-if="selectedRow || luogoScelto || dettaglioLegame || dettaglioCoppia" type="button" class="link togli-sel" @click="togliSelezione">{{ tr('Togli la selezione') }}</button>
        </template>

        <template v-else-if="pannello === 'misure' && avanzata">
          <p v-if="parziale" class="muted small">{{ tr('Statistiche e misure della rete intera, non della sola parte disegnata.') }}</p>
          <table class="statistiche"><caption class="sr-only">{{ tr('Statistiche della rete') }}</caption>
            <tbody><tr v-for="[k, v] in statistiche" :key="k"><td>{{ nomeStatistica(k) }}</td><td class="num">{{ fmt(v) }}</td></tr></tbody></table>
          <table class="primi-misure">
            <thead><tr><th>{{ soloPersone ? tr('Persona') : tr('Nodo') }}</th><th class="num">{{ tr('grado') }}</th><th class="num">{{ tr('forza') }}</th><th class="num">{{ tr('betw.') }}</th></tr></thead>
            <tbody><tr v-for="r in rows.slice(0, 15)" :key="r.id">
              <td><button type="button" class="link" @click="scegliNodo(String(r.id))">{{ r.label }}</button></td>
              <td class="num">{{ fmt(r.grado) }}</td><td class="num">{{ fmt(r.forza) }}</td><td class="num">{{ decimali(Number(r.betweenness ?? 0), 3) }}</td></tr></tbody>
          </table>
          <template v-if="ponti?.ponti.length">
            <p class="muted small titolo-primi">{{ tr('Ponti tra gruppi') }}</p>
            <ol class="primi ponti-gruppi"><li v-for="p in ponti.ponti.slice(0, 5)" :key="p.id">
              <button type="button" class="link" @click="scegliNodo(String(p.id))">{{ p.label }}</button>
              <small class="muted"> {{ descriviPonte(ponti, p) }}</small></li></ol>
          </template>
          <p class="muted small">{{ tr('I primi 15 per {0}; la tabella completa è nella vista', { 0: tr(sortBy) }) }}
            <button type="button" class="link" @click="vs.mostra = 'analisi'">{{ tr('«Analisi»') }}</button>.</p>
        </template>
        <LivelliRelazioni v-else-if="pannello === 'livelli' && avanzata" :parametri="exploreParams(q)" @scegli="scegliNodo(String($event))" />
      </div>
      </template>
    </aside>
  </div>


  <div v-if="esporta" class="velo" @click.self="esporta = false">
    <div class="dialogo" role="dialog" aria-modal="true" aria-labelledby="titolo-esporta">
      <div class="testa-dialogo"><h2 id="titolo-esporta">{{ tr('Esporta ciò che vedi') }}</h2>
        <button ref="chiudiEsporta" type="button" class="togli" :aria-label="tr('Chiudi')" @click="esporta = false">×</button></div>
      <section class="citazione" aria-labelledby="titolo-citazione">
        <h3 id="titolo-citazione">{{ tr('Citazione') }}</h3>
        <div class="azioni">
          <label>{{ tr('Formato') }} <select v-model="formato"><option v-for="f in FORMATI" :key="f.id" :value="f.id">{{ f.nome }}</option></select></label>
          <button type="button" @click="copia(citazioneScelta, tr('Citazione'))">{{ tr('Copia la citazione') }}</button>
          <button type="button" class="secondary" @click="scaricaCitazione">{{ tr('Scarica la citazione') }}</button>
        </div>
        <pre tabindex="0" :aria-label="tr('Testo della citazione')">{{ citazioneScelta }}</pre>
        <p v-if="formato !== 'testo'" class="muted small">{{ tr('Si importa in Zotero e negli altri programmi di bibliografia che leggono {0}.', { 0: FORMATI.find(f => f.id === formato)?.nome }) }}</p>
      </section>
      <EsportaRete v-if="visibile" :richiesta="reteDaScaricare" :livelli="!!result?.livelli?.accesi.length && sameAsSaved" @inizio="esito = ''"
                   @scaricato="(dati, nome) => scarica(nome, dati)" @errore="m => { esito = m }" />
      <div class="azioni">
        <button type="button" @click="copia(indirizzoCompleto, tr('Indirizzo'))">{{ tr('Copia l\'indirizzo') }}</button>
        <RouterLink v-if="!STATIC && aperta('qualita')" :to="{ name: 'qualita', query: { tipo: 'rete', ...exploreParams(q) } }" class="export">{{ tr('Scheda di qualità') }}</RouterLink>
        <button type="button" class="secondary" @click="scaricaScheda">{{ tr('Scheda (testo)') }}</button>
      </div>
      <p v-if="esito" class="small" role="status">{{ esito }}</p>
      <p class="muted small">{{ tr('Si esporta la rete disegnata, con le scelte attive. L\'indirizzo riapre questa vista; versioni delle fonti e impronta dicono su quali dati è stata calcolata.') }}</p>
      <dl class="scheda">
        <template v-for="[k, v] in scheda" :key="k"><dt>{{ k }}</dt><dd>{{ v }}</dd></template>
      </dl>
    </div>
  </div>
  </div>
</template>

<style scoped>
/* ---- stato dell'aggiornamento (REQ-UI-21) */
.stato-calcolo { position: relative; display: flex; align-items: center; gap: .5rem; min-height: 0; border-radius: 4px; font-size: .88rem;
  margin-bottom: 0; overflow: hidden; }
.stato-calcolo:not(.fermo):not(.mancante) { padding: .4rem .6rem; margin-bottom: .5rem; }
.stato-calcolo span { flex: 1; }
.ridotta { display: flex; gap: .5rem; align-items: flex-start; background: var(--highlight); border-radius: 4px; padding: .45rem .6rem;
  margin-bottom: .5rem; font-size: .88rem; }
.ridotta p { margin: 0; max-width: none; }
.ridotta .limite { background: none; border: 0; padding: 0; color: var(--link); text-decoration: underline; cursor: pointer; font: inherit; min-height: 0; }
.ridotta .limite:disabled { color: var(--ink); font-weight: 700; text-decoration: none; cursor: default; opacity: 1; }
.stato-calcolo.in-attesa, .stato-calcolo.calcolo { background: var(--highlight); color: var(--ink); }
.stato-calcolo.fatto { background: var(--ok-bg); color: var(--ok); }
.stato-calcolo.uguale { background: var(--place-bg); color: var(--ink); }
.stato-calcolo.errore { background: var(--crit-bg); color: var(--crit); }
.stato-calcolo .barra { position: absolute; left: 0; bottom: 0; height: 3px; width: 35%; flex: none; background: var(--accent); animation: scorre 1.1s ease-in-out infinite; }
@keyframes scorre { from { transform: translateX(-100%); } to { transform: translateX(300%); } }
.gira { animation: gira 1s linear infinite; flex: none; }
@keyframes gira { to { transform: rotate(360deg); } }
.aggiorno { display: inline-flex; align-items: center; gap: .25rem; }
/* la rete superata si vela solo se il calcolo dura più di un istante, così le risposte rapide non lampeggiano */
.viste-corpo, .corpo, .striscia-tempo { transition: opacity .15s ease, filter .15s ease; }
.viste-corpo.superata, .corpo.superata, .striscia-tempo.superata { opacity: .35; filter: grayscale(.8); transition: opacity .2s ease .15s, filter .2s ease .15s; }
.conteggio.appena { background: var(--ok-bg); color: var(--ok); border-radius: 4px; padding: 0 .3rem; }
.conteggio.superato { text-decoration: line-through; }
@media (prefers-reduced-motion: reduce) {
  .gira, .stato-calcolo .barra { animation: none; }
  .stato-calcolo .barra { width: 100%; opacity: .5; }
  .superata, .viste-corpo, .corpo, .striscia-tempo { transition: none; }
}
/* ---- testata: domanda, modalità, esporta */
.testata { display: flex; flex-wrap: wrap; align-items: center; gap: .5rem 1rem; margin-bottom: .4rem; }
.testata h1 { margin: 0; font-size: 1.5rem; }
.destra { margin-left: auto; display: flex; gap: .5rem; align-items: center; }
.modo { display: flex; }
.modo button:first-child { border-radius: var(--radius) 0 0 var(--radius); }
.modo button:last-child { border-radius: 0 var(--radius) var(--radius) 0; margin-left: -1px; }
.testata button, .schede button { background: var(--surface); color: var(--ink); border: 1px solid var(--line); cursor: pointer; }
.testata button:hover { border-color: var(--accent); color: var(--accent); }
button.scelto, .testata button.scelto:hover { background: var(--accent); color: var(--accent-ink); border-color: var(--accent); }
/* ---- scelte attive */
.passi { display: flex; flex-wrap: wrap; align-items: center; gap: .35rem .5rem; font-size: .9rem; flex: 1 1 auto; min-width: 0; }
.riga-scelte { display: flex; flex-wrap: wrap; align-items: center; gap: .3rem .6rem; font-size: .82rem; }
.riga-scelte > .muted { flex: none; }
.etichette { list-style: none; margin: 0; padding: 0; display: flex; flex-wrap: wrap; gap: .3rem; }
.etichette li { display: inline-flex; align-items: center; gap: .1rem; background: var(--place-bg); color: var(--ink); border-radius: var(--radius); padding: .1rem .25rem .1rem .55rem; }
.etichette li.persona, .etichette li.senza { background: var(--pers-bg); }
.etichette li:not(:has(button)) { padding-right: .55rem; }
.nota-modo { display: flex; align-items: flex-start; gap: .5rem; background: var(--place-bg); border-radius: var(--radius); padding: .3rem .3rem .3rem .7rem; font-size: .85rem; margin: .4rem 0 0; max-width: none; }
.nota-modo span { flex: 1; }
.togli { border: 0; background: transparent; color: var(--ink); font-size: 1rem; line-height: 1; padding: .1rem .35rem; min-width: 0; cursor: pointer; }
.togli:hover, .togli:focus-visible { color: var(--crit); }
/* ---- banco a tre zone */
.banco { display: grid; grid-template-columns: 270px minmax(0, 1fr) minmax(250px, 330px); gap: .9rem; align-items: start; margin-top: .7rem; }
.banco.chiuso { grid-template-columns: 2.6rem minmax(0, 1fr) minmax(250px, 330px); }
@media (max-width: 1200px) { .banco, .banco.chiuso { grid-template-columns: 250px minmax(0, 1fr); } .riquadro-lettura { grid-column: 1 / -1; } .banco.chiuso { grid-template-columns: 2.6rem minmax(0, 1fr); } }
@media (max-width: 900px) { .banco, .banco.chiuso { grid-template-columns: minmax(0, 1fr); } }
.pannello { position: sticky; top: .5rem; max-height: calc(100vh - 1rem); overflow-y: auto; }
/* con la lettura sotto (fino a 1200 px), la colonna dei filtri non resta appiccicata: scorrendo copriva il pannello */
@media (max-width: 1200px) { .pannello { position: static; max-height: none; overflow: visible; } }
.apri-filtri { display: inline-flex; align-items: center; gap: .35rem; background: transparent; border: 0; color: var(--ink); font-family: var(--font-display); font-weight: var(--display-weight); padding: .2rem .1rem .5rem; cursor: pointer; }
.pannello .card { padding: .8rem; margin-bottom: .7rem; }
.pannello h2 { margin: 0 0 .5rem; font-size: 1.05rem; }
.pannello legend h2 { margin: 0; }
.pannello label { margin-bottom: .5rem; }
.pannello select, .pannello input[type=search], .pannello input[type=number] { width: 100%; }
fieldset { border: 0; padding: 0; margin: .3rem 0 .5rem; }
legend { font-size: .85rem; color: var(--muted); margin-bottom: .2rem; padding: 0; }
.check { flex-direction: row; align-items: flex-start; gap: .45rem; color: var(--ink); font-size: .88rem; margin-bottom: .25rem; }
.check input { margin-top: .25rem; }
.etichetta-campo { font-size: .85rem; color: var(--muted); margin: .3rem 0 .25rem; }
.small { font-size: .8rem; }
.altro { margin: 0 .2rem; }
.avvisi { margin-bottom: .7rem; }
.mie-decisioni { margin: .1rem 0 .5rem; }
.avviso { background: var(--warn-bg); color: var(--warn); border-radius: 4px; padding: .4rem .6rem; font-size: .85rem; }
.avviso.forte { background: var(--crit-bg); color: var(--crit); }
.avviso.automatico { background: var(--highlight); color: var(--ink); }
.avvisi .breve { font-size: .85rem; color: var(--muted); margin: .35rem 0; }
.avvisi .avviso.forte, .avvisi .avviso.automatico { margin: .35rem 0; }
.avviso-blu { background: var(--place-bg); color: var(--ink); border-radius: 4px; padding: .35rem .6rem; margin: .3rem 0; max-width: none; }
/* ---- zona di lavoro */
.lavoro { min-width: 0; background: var(--surface); border: 1px solid var(--line); border-radius: var(--radius); padding: .6rem .7rem; }
.comandi { display: flex; flex-wrap: wrap; align-items: flex-end; gap: .4rem .7rem; padding-bottom: .5rem; border-bottom: 1px solid var(--line); margin-bottom: .5rem; }
.riga-disegno label { font-size: .8rem; color: var(--muted); }
.riga-disegno input[type=number] { width: 3.6rem; }
.riga-disegno { display: flex; flex-wrap: wrap; align-items: center; gap: .3rem .8rem; }
.riga-disegno label { flex-direction: row; align-items: center; gap: .3rem; }
.riga-disegno select, .riga-disegno input[type=number] { min-height: 0; padding: .12rem .35rem; font-size: .8rem; }
.riga-disegno .check { margin: 0; }
.riga-disegno .check input { margin: 0; }
.viste { margin-left: auto; display: flex; gap: .2rem; }
.comandi .domande { align-self: center; min-width: 0; max-width: 100%; overflow-x: auto; }
.ridotta details { display: inline; }
.ridotta summary { display: inline; cursor: pointer; color: var(--link); margin-left: .3rem; }
.ridotta details[open] summary { margin-right: .3rem; }
.sintesi p { margin: .2rem 0; }
.viste-corpo { display: grid; grid-template-columns: minmax(0, 1fr); gap: .7rem; margin-top: .4rem; }
.viste-corpo.insieme { grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); --altezza-mappa: clamp(320px, 62vh, 560px); }
@media (max-width: 1100px) { .viste-corpo.insieme { grid-template-columns: minmax(0, 1fr); } }
.viste-corpo.mappa { --altezza-mappa: clamp(320px, 62vh, 600px); }
.riquadro-grafo { position: relative; }
.mappa-con-pannello { position: relative; }
.pannello-mappa { position: absolute; top: .5rem; right: .5rem; z-index: 1001; max-width: min(17rem, calc(100% - 4.5rem));
  max-height: calc(100% - 2.6rem); overflow-y: auto; background: color-mix(in srgb, var(--surface) 94%, transparent);
  border: 1px solid var(--line); border-radius: var(--radius); box-shadow: 0 1px 6px rgb(0 0 0 / .15); padding: .25rem .5rem; font-size: .8rem; }
.pannello-mappa .testa-pannello { all: unset; box-sizing: border-box; cursor: pointer; font-weight: 600; display: flex; align-items: center;
  gap: .35rem; padding: .1rem 0; width: 100%; color: var(--ink); }
.pannello-mappa .testa-pannello:focus-visible { outline: 2px solid var(--link); outline-offset: 2px; border-radius: 3px; }
.pannello-mappa .freccia { color: var(--muted); width: .7rem; }
.pannello-mappa.aperto .testa-pannello { margin-bottom: .2rem; }
.pannello-mappa .pallini { display: inline-flex; }
.pannello-mappa .pallini .campione { width: .55rem; height: .55rem; margin-right: -.15rem; border: 1px solid var(--surface); }
.pannello-mappa .tipi-luogo { flex-direction: column; align-items: stretch; flex-wrap: nowrap; }
.pannello-mappa .tipo-luogo { justify-content: flex-start; text-align: left; }
.pannello-mappa .tipo-luogo small { margin-left: auto; }
.rete-luoghi { display: flex; flex-wrap: wrap; align-items: center; gap: .15rem .4rem; margin: .1rem 0 .3rem; }
.rete-luoghi .linea { width: .9rem; border-top: 2px solid var(--map-link); flex: none; }
.accendi-rete[aria-pressed=false] .linea { opacity: .4; }
.rete-luoghi .soglia { display: inline-flex; flex-direction: row; align-items: center; white-space: nowrap; color: var(--muted); gap: .25rem; font-size: .8rem; margin: 0; }
.rete-luoghi input { width: 3.2rem; min-height: 0; padding: .05rem .25rem; font-size: .8rem; }
.rete-luoghi .link { font-size: inherit; }
.rete-luoghi .soglia-breve { font-size: .8rem; white-space: nowrap; padding: .15rem .1rem; }
.significati-mappa { margin: .2rem 0; }
.caricando-mappa { position: absolute; left: 3rem; top: .5rem; z-index: 1001; margin: 0; background: var(--surface); padding: .1rem .4rem; border-radius: 4px; }
.guida-mappa { color: var(--muted); margin: 0 0 .35rem; max-width: none; line-height: 1.35; }
.senza-persone { margin: 0 0 .3rem; padding-left: .5rem; color: var(--muted); }
.tipi-luogo { display: flex; flex-wrap: wrap; gap: .3rem; margin: 0 0 .3rem; }
.tipo-luogo, .accendi-rete { display: inline-flex; align-items: center; gap: .3rem; min-height: 0; padding: .15rem .5rem; font-size: .8rem;
  background: var(--surface); color: var(--muted); border: 1px solid var(--line); border-radius: 999px; }
.tipo-luogo[aria-pressed=true], .accendi-rete[aria-pressed=true] { color: var(--ink); border-color: var(--ink); }
.tipo-luogo[aria-pressed=false] .campione { opacity: .25; }
.tipo-luogo:disabled { opacity: .45; cursor: default; }
.campione { display: inline-block; width: .7rem; height: .7rem; border-radius: 50%; flex: none; vertical-align: -.05rem; margin-right: .25rem; }
.significati { list-style: none; padding: 0; margin: 0; max-width: none; }
.significati li { margin: .1rem 0; }
.significati strong { font-weight: 600; }
.esterno { font-size: .7rem; border: 1px dashed currentColor; border-radius: 3px; padding: 0 .25rem; }
.note-mappa :deep(.spiegazione .link) { color: inherit; text-decoration: underline; font-size: inherit; min-height: 0; }
/* un quadrato come quelli dello zoom, subito sotto; il punto dice che qualcosa resta fuori dalla mappa */
.riquadro-mappa { position: relative; }
.note-mappa.sopra { position: absolute; z-index: 1001; top: 82px; left: 10px; }
.note-mappa.sopra :deep(> button) { width: 34px; height: 34px; justify-content: center; background: var(--surface); color: var(--ink);
  border: 1px solid var(--line); border-radius: 4px; box-shadow: 0 1px 4px rgb(0 0 0 / .2); }
.note-mappa.limiti :deep(> button)::after { content: ''; position: absolute; top: 3px; right: 3px; width: 7px; height: 7px; border-radius: 50%; background: var(--accent); }
.campione { display: inline-block; width: 1.2rem; border-top: 2px solid var(--graph-edge, #d6cfc2); vertical-align: middle; margin-right: .2rem; }
.pannello-mappa .corpo-pannello .campione { width: .7rem; height: .7rem; border: 0; }
.campione.forte { border-top: 0; height: 4px; border-radius: 2px; }
.legame-titolo .link { font-size: inherit; font-weight: inherit; }
.durate-legame span { display: block; }
.strati-legame { list-style: none; padding: 0; margin: .3rem 0; }
.strati-legame li { margin: .15rem 0; }
.prove-legame { display: grid; grid-template-columns: auto 1fr; gap: .1rem .6rem; margin: .4rem 0; }
.prove-legame dt { color: var(--muted); }
.prove-legame dd { margin: 0; }
.limiti-lettura { margin: .2rem 0 .8rem; padding: .4rem .6rem .4rem 1.5rem; background: var(--highlight); border-radius: 4px; max-width: none; }
.limiti-lettura li + li { margin-top: .2rem; }
.passi-legame { list-style: none; padding-left: 0; }
.passi-legame li { margin: .2rem 0 .45rem; }
.passo { font-size: .8rem; margin: .15rem 0 0; padding-left: .45rem; border-left: 2px solid var(--line); max-width: none;
  display: -webkit-box; -webkit-line-clamp: 4; line-clamp: 4; -webkit-box-orient: vertical; overflow: hidden; }
.inferita { font-size: .72rem; border: 1px dashed currentColor; border-radius: 3px; padding: 0 .25rem; margin-left: .3rem; color: var(--warn, #8a5a00); }
.fuori-rete { background: var(--highlight); border-radius: 4px; padding: .35rem .6rem; display: flex; flex-wrap: wrap; gap: .2rem .6rem; align-items: baseline; }
.fuori-rete ul { display: contents; list-style: none; }
.fuori-rete li { white-space: nowrap; }
.guida-domanda { margin-top: -.4rem !important; color: var(--muted); }
.relazioni-scelta .io { font-weight: 600; }
.tag.secondo { background: var(--warn-bg); color: var(--warn); margin-left: .3rem; }
.scena { min-width: 0; }
.piede { display: flex; flex-direction: column; gap: .4rem; margin-top: .6rem; }
.apri-note, .apri-tempo { flex: none; display: inline-flex; align-items: center; gap: .3rem; min-height: 0; padding: .12rem .5rem; font-size: .8rem;
  background: transparent; color: var(--ink); border: 1px solid var(--line); border-radius: 999px; cursor: pointer; }
.apri-note.forti { background: var(--warn-bg); color: var(--warn); border-color: transparent; }
.apri-tempo { border-color: transparent; color: var(--muted); }
.apri-note:hover, .apri-tempo:hover { border-color: var(--accent); }
.apri-lettura { flex: none; display: inline-flex; justify-content: center; align-items: center; background: transparent; border: 0; color: var(--ink); padding: .4rem .3rem; cursor: pointer; }
.apri-lettura.con-scelta { background: var(--highlight); color: var(--accent); }
/* tutta pagina: il banco copre il portale; sta sotto suggerimenti e finestre (60 e oltre) */
.esplora.pagina { position: fixed; inset: 0; z-index: 45; overflow: auto; background: var(--bg); padding: .4rem .6rem; }
.pagina .testata { margin-bottom: 0; }
.pagina .testata h1 { font-size: 1.1rem; }
.pagina .banco { margin-top: .3rem; }
@media (max-height: 560px) { .pagina .scena { min-height: 120px; } .pagina .mappa-con-pannello { min-height: 90px !important; } }
.chips { display: flex; flex-wrap: wrap; gap: .4rem; }
.chips button { font-size: .8rem; padding: .2rem .5rem; }
.export { margin-left: .5rem; }
/* ---- pannello di lettura */
.riquadro-lettura { background: var(--surface); border: 1px solid var(--line); border-radius: var(--radius); min-width: 0;
  position: sticky; top: .5rem; max-height: calc(100vh - 1rem); display: flex; flex-direction: column; }
.riquadro-lettura .corpo { overflow-y: auto; }
@media (max-width: 1200px) { .riquadro-lettura { position: static; max-height: none; } }
.schede { display: flex; border-bottom: 1px solid var(--line); }
.schede button { display: inline-flex; align-items: center; justify-content: center; gap: .3rem; flex: 1; border: 0; border-bottom: 3px solid transparent; border-radius: 0; background: transparent; color: var(--ink); padding: .45rem .3rem; }
.schede button.scelto { border-bottom-color: var(--rubric); background: transparent; color: var(--ink); font-weight: 700; }
.corpo { padding: .8rem; display: flex; flex-direction: column; gap: .55rem; }
.corpo h2 { margin: 0; font-size: 1.15rem; }
.corpo h2.rubrica { color: var(--rubric); }
.corpo h2.rubrica::before { content: var(--rubric-mark); }
.corpo h2.luogo { color: var(--place); }
.corpo p { margin: 0; }
.titolo-primi { margin-bottom: -.3rem !important; }
.primi { margin: 0; padding-left: 1.3rem; font-size: .92rem; }
.primi li { margin-bottom: .1rem; overflow-wrap: anywhere; }
.primi small { margin-left: .3rem; }
.link { background: transparent; border: 0; padding: 0; color: var(--link); cursor: pointer; text-align: left; font: inherit; }
.link:hover, .link:focus-visible { text-decoration: underline; }
.azioni { display: flex; flex-wrap: wrap; gap: .4rem; }
.azioni button, .azioni a { font-size: .85rem; }
.togli-sel { font-size: .85rem; align-self: flex-start; }
.misure-nodo, .statistiche, .primi-misure { font-size: .82rem; width: 100%; border-collapse: collapse; }
.misure-nodo td, .statistiche td, .primi-misure td, .primi-misure th { padding: .22rem .3rem; line-height: 1.3; vertical-align: top; }
.primi-misure th { font-size: .72rem; }
.primi-misure td:first-child { width: 100%; }
.primi-misure .link { font-size: .82rem; }
.statistiche td:first-child, .misure-nodo td:first-child { overflow-wrap: anywhere; }
.num { text-align: right; font-family: var(--font-data); white-space: nowrap; }
/* ---- sotto il banco, solo avanzata */
.scelte, .trovate { list-style: none; margin: 0 0 .45rem; padding: 0; display: flex; flex-wrap: wrap; gap: .3rem; }
.scelte li { display: inline-flex; align-items: center; gap: .15rem; background: var(--highlight); border: 1px solid var(--line);
  border-radius: 999px; padding: .1rem .2rem .1rem .6rem; font-size: .85rem; }
.trovate { flex-direction: column; gap: 0; margin-top: .3rem; border: 1px solid var(--line); border-radius: 4px; max-height: 14rem; overflow-y: auto; }
.trovate li + li { border-top: 1px solid var(--line); }
.trovate .link { display: block; width: 100%; padding: .3rem .5rem; font-size: .88rem; color: var(--ink); }
.trovate .link:hover, .trovate .link:focus-visible { background: var(--highlight); }
.evidenza { margin-top: 0; }
.riquadro-analisi { min-width: 0; }
.riquadro-analisi > * + * { margin-top: 1rem; }
.a-schermo .riquadro-analisi { height: 100%; overflow-y: auto; overscroll-behavior: contain; padding-right: .3rem; }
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
.sortable { cursor: pointer; }
tr.scelta { background: var(--highlight); }
.scorri tbody tr { cursor: pointer; }
.scorri { overflow-x: auto; }
.scorri table { min-width: 640px; }
/* ---- dialogo di esportazione */
.velo { position: fixed; inset: 0; background: rgb(0 0 0 / .45); display: flex; align-items: flex-start; justify-content: center; padding-top: 6vh; z-index: 50; overflow-y: auto; }
.dialogo { background: var(--surface); color: var(--ink); border-radius: 6px; width: 760px; max-width: calc(100% - 2rem); padding: 1.2rem 1.4rem; display: flex; flex-direction: column; gap: .7rem; margin-bottom: 4vh; }
.citazione h3 { margin: 0 0 .4rem; font-size: 1rem; }
.citazione .azioni { align-items: center; }
.citazione label { display: inline-flex; flex-direction: row; margin: 0; align-items: center; gap: .4rem; font-size: .85rem; }
.citazione pre { margin: .5rem 0 0; padding: .6rem .8rem; border: 1px solid var(--line); border-radius: 4px; max-height: 14rem; overflow: auto;
  white-space: pre-wrap; overflow-wrap: anywhere; font-family: var(--font-data); font-size: .8rem; }
.citazione p { margin: .4rem 0 0; }
.testa-dialogo { display: flex; align-items: center; }
.testa-dialogo h2 { margin: 0; }
.testa-dialogo .togli { margin-left: auto; font-size: 1.4rem; }
.scheda { display: grid; grid-template-columns: 9rem minmax(0, 1fr); gap: .3rem .9rem; border: 1px solid var(--line); border-radius: 4px; padding: .8rem 1rem; font-size: .85rem; margin: 0; }
.scheda dt { color: var(--muted); }
.scheda dd { margin: 0; overflow-wrap: anywhere; }
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
.problemi-date li { margin: .2rem 0; }
/* ---- tutto nello schermo (schermi da 1024×560 in su): il banco è alto quanto la finestra sotto la testata;
   filtri e lettura scorrono dentro di sé, grafo e mappa prendono l'altezza che avanza, la linea del tempo resta in fondo */
.banco.a-schermo { align-items: stretch; grid-template-rows: minmax(0, 1fr); gap: .55rem;
  --filtri: min(var(--filtri-scelti, clamp(185px, 15vw, 225px)), 30%); --lettura: min(var(--lettura-scelta, clamp(200px, 17vw, 260px)), 30%); grid-template-columns: var(--filtri) minmax(0, 1fr) var(--lettura); }
.banco.a-schermo.chiuso { --filtri: 2.1rem; }
.banco.a-schermo.senza-lettura { --lettura: 2.1rem; }
/* i bordi da trascinare stanno nello spazio tra le colonne (REQ-UI-60) */
.a-schermo:not(.telefono) > .pannello { grid-area: 1 / 1; }
.a-schermo:not(.telefono) > .lavoro { grid-area: 1 / 2; }
.a-schermo:not(.telefono) > .riquadro-lettura { grid-area: 1 / 3; }
.bordo-filtri { grid-area: 1 / 2; justify-self: start; width: .55rem; margin-left: -.55rem; }
.bordo-lettura { grid-area: 1 / 3; justify-self: start; width: .55rem; margin-left: -.55rem; }
.a-schermo .viste-corpo.insieme > .riquadro-grafo { grid-area: 1 / 1; }
.a-schermo .viste-corpo.insieme > .riquadro-mappa { grid-area: 1 / 2; }
.bordo-mappa { grid-area: 1 / 2; justify-self: start; width: .7rem; margin-left: -.7rem; }
.a-schermo .lavoro > .bordo-tempo { flex: none; height: .5rem; margin-top: .1rem; }
.a-schermo .bordo-tempo + .piede { margin-top: .1rem; }
/* chiusi, i filtri restano una colonnina con il loro nome */
.a-schermo.chiuso:not(.telefono) .apri-filtri { flex-direction: column; gap: .5rem; padding: .3rem .2rem; }
.a-schermo.chiuso:not(.telefono) .apri-filtri span { writing-mode: vertical-rl; }
/* testata più bassa: l'altezza serve a rete e mappa */
.bassa .testata { margin: -.5rem 0 0; }
.bassa .testata h1 { font-size: 1.35rem; }
.bassa .testata :deep(.pulsante) { min-width: 34px; min-height: 34px; padding-block: .2rem; }
.bassa .testata .modo button { padding-block: .28rem; min-height: 0; }
.bassa .banco { margin-top: .35rem; }
.a-schermo .pannello { position: static; height: 100%; max-height: none; overflow-y: auto; overscroll-behavior: contain; padding-right: .2rem; }
.a-schermo .riquadro-lettura { grid-column: auto; height: 100%; max-height: none; min-height: 0; }
.a-schermo .riquadro-lettura .corpo { flex: 1 1 auto; min-height: 0; overscroll-behavior: contain; }
/* se proprio non ci sta (finestra bassa), scorre la sola colonna centrale e il grafo non si schiaccia sotto i 200 px */
.a-schermo .lavoro { display: flex; flex-direction: column; min-height: 0; overflow-y: auto; container-type: inline-size; }
.a-schermo .comandi { align-items: center; flex-wrap: nowrap; padding-bottom: .3rem; margin-bottom: .3rem; }
.a-schermo .viste { flex: none; }
.a-schermo .lavoro { padding: .35rem .5rem; }
.a-schermo .comandi .domande { flex: 0 1 auto; min-width: 0; }
.a-schermo .viste-corpo > * { min-height: 0; }
/* colonna centrale stretta: il titolo delle domande resta per i lettori di schermo, i segmenti solo con l'icona */
@container (max-width: 1000px) { .comandi .domande :deep(.titolo) { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; } }
@container (max-width: 640px) { .comandi .domande :deep(.segmenti button > span:not(.sr-only)) { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); } }
.a-schermo .lavoro > * { flex: none; }
.a-schermo .viste-corpo { flex: 1 1 auto; margin-top: 0; grid-template-rows: minmax(0, 1fr); --altezza-mappa: 100%; }
.a-schermo .viste-corpo.matrice { overflow: auto; }
.a-schermo .viste-corpo.analisi { min-height: 0; }   /* scorre nel riquadro: altrimenti finisce sopra filtri e linea del tempo */
.a-schermo .viste-corpo.insieme { grid-template-columns: minmax(0, var(--rete-fr, 1fr)) minmax(0, var(--mappa-fr, 1fr)); }
.a-schermo .riquadro-grafo, .a-schermo .riquadro-mappa { min-height: 0; height: 100%; display: flex; flex-direction: column; }
.a-schermo .riquadro-grafo > :not(.grafo-wrap) { flex: none; }
.a-schermo .riquadro-mappa > * { flex: none; }
.a-schermo .riquadro-mappa > .mappa-con-pannello { flex: 1 1 auto; min-height: 180px; display: flex; flex-direction: column; }
.a-schermo .mappa-con-pannello > .mappa-luoghi { flex: 1 1 auto; min-height: 0; }
/* la scena prende tutta l'altezza che avanza; l'avviso del calcolo le sta sopra, così il disegno non cambia misura a ogni filtro */
.a-schermo .lavoro > .scena { flex: 1 1 auto; min-height: 200px; position: relative; display: flex; flex-direction: column; }
.a-schermo .scena > :not(.viste-corpo) { flex: none; }
.a-schermo .scena > .stato-calcolo { position: absolute; z-index: 6; top: .2rem; left: 50%; transform: translateX(-50%); max-width: 95%; margin: 0;
  box-shadow: 0 2px 10px rgb(0 0 0 / .15); }
.a-schermo .scena > .stato-calcolo.fermo, .a-schermo .scena > .stato-calcolo.mancante { display: none; }
/* leaflet usa piani alti: restano dentro la scena, sotto le note e le finestre */
.viste-corpo { isolation: isolate; }
.a-schermo .piede { position: relative; gap: .25rem; margin-top: .35rem; }
.a-schermo .riga-scelte, .a-schermo .riga-disegno { flex-wrap: nowrap; min-width: 0; }
.a-schermo .riga-scelte .etichette { flex: 1 1 auto; min-width: 0; flex-wrap: nowrap; overflow-x: auto; scrollbar-width: thin; }
.a-schermo .riga-scelte .etichette li { flex: none; max-width: 22rem; }
.a-schermo .riga-scelte .etichette li > span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.a-schermo .riga-disegno { gap: .55rem; overflow-x: auto; scrollbar-width: thin; }
.a-schermo .riga-disegno label { flex: none; white-space: nowrap; }
.a-schermo .sintesi { position: absolute; z-index: 30; right: 0; bottom: 100%; width: min(44rem, 100%); max-height: min(50vh, 22rem); overflow-y: auto;
  background: var(--surface); border: 1px solid var(--line); border-radius: var(--radius); box-shadow: 0 4px 18px rgb(0 0 0 / .18); padding: .6rem .8rem; }
.a-schermo .striscia-tempo { margin-top: 0; }
/* pannelli laterali: testo più piccolo e colonne più strette, perché la larghezza vada al centro */
.a-schermo .pannello .card { padding: .5rem .6rem; margin-bottom: .45rem; }
.a-schermo .pannello h2 { font-size: .92rem; margin-bottom: .3rem; }
.a-schermo .pannello :deep(:is(label, legend, p, li, button, summary, .check, .etichetta-campo, .breve, .avviso)) { font-size: .78rem; line-height: 1.35; }
.a-schermo .pannello :deep(:is(select, input:not([type=checkbox]))) { font-size: .8rem; padding: .2rem .35rem; min-height: 0; }
.a-schermo .corpo { padding: .55rem .65rem; gap: .4rem; font-size: .82rem; line-height: 1.4; }
.a-schermo .corpo h2 { font-size: .98rem; }
.a-schermo .corpo :deep(:is(p, li, dd, dt, .primi, .small, .azioni button, .azioni a)) { font-size: .8rem; }
.a-schermo .corpo :deep(:is(small, .passo)) { font-size: .74rem; }
.a-schermo .schede button { font-size: .78rem; padding: .3rem .1rem; gap: .2rem; }
.a-schermo .schede button:nth-last-child(n+4) svg, .a-schermo .schede button:nth-last-child(n+4) ~ button svg { display: none; }   /* quattro schede: solo il nome */
.a-schermo .riquadro-lettura { position: relative; top: 0; }
.a-schermo:not(.senza-lettura) .apri-lettura { position: absolute; top: .1rem; right: .1rem; z-index: 1; padding: .3rem .25rem; }
.a-schermo:not(.senza-lettura) .schede { padding-right: 1.7rem; }
.senza-lettura .riquadro-lettura { background: transparent; border-color: transparent; align-items: center; }
.legenda-morti { position: absolute; z-index: 3; right: .5rem; bottom: .5rem; margin: 0; padding: .15rem .5rem; display: flex; align-items: center; gap: .35rem;
  background: color-mix(in srgb, var(--surface) 94%, transparent); border: 1px solid var(--line); border-radius: var(--radius); pointer-events: none; }
.legenda-morti .cerchio { width: .8rem; height: .8rem; border: 1.5px dashed var(--ink); border-radius: 50%; }
/* periodo e date sopra la linea del tempo: brevi, perché stiano su una riga e grafo e mappa non si stringano */
.comandi-tempo { display: flex; flex-wrap: wrap; align-items: center; gap: .25rem .8rem; margin-bottom: .3rem; font-size: .82rem; }
.campi-periodo, .gruppo-tempo { display: inline-flex; flex-wrap: wrap; align-items: center; gap: .2rem .4rem; }
.campi-periodo input { width: 4rem; min-height: 0; padding: .12rem .3rem; font-size: .82rem; }
.comandi-tempo :deep(.scelta-filtro) { margin: 0; font-size: .8rem; }
.comandi-tempo :deep(.sapere) { display: inline-flex; }
.comandi-tempo .check { margin: 0; font-size: .8rem; }
.comandi-tempo .avviso { margin: 0; padding: .1rem .5rem; display: inline-flex; align-items: center; gap: .4rem; }
.comandi-tempo .link { font-size: inherit; min-height: 0; }
.comandi-tempo .avviso :deep(.sapere > button) { color: inherit; font-size: inherit; }
.comandi-tempo .spiegazione .link, .comandi-tempo :deep(.spiegazione .link) { color: inherit; text-decoration: underline; }
.a-schermo .campi-periodo, .a-schermo .gruppo-tempo { flex-wrap: nowrap; }
/* ---- telefono (REQ-UI-58): le domande e le viste in due righe, poi subito il disegno; filtri e scheda di chi si sceglie
   sono fogli sopra il disegno. L'altezza del disegno lascia sempre un bordo da cui far scorrere la pagina col dito. */
.telefono { --disegno: clamp(240px, calc(100svh - 14.5rem), 620px); }
.banco.telefono, .banco.telefono.a-schermo { grid-template-columns: minmax(0, 1fr); gap: .7rem; margin-top: .4rem; }
.telefono .lavoro { padding: .5rem; }
.telefono .comandi { flex-wrap: wrap; align-items: center; gap: .4rem; padding-bottom: .4rem; margin-bottom: .4rem; }
.telefono .comandi .domande { flex: 1 1 100%; }
.filtri-telefono { display: inline-flex; align-items: center; gap: .4rem; min-height: 44px; padding: .3rem .8rem; }
.telefono .viste :deep(.pulsante) { min-width: 44px; min-height: 44px; }
.telefono .riquadro-grafo { height: var(--disegno); }
.telefono .viste-corpo.mappa { --altezza-mappa: var(--disegno); }
.telefono .viste-corpo.insieme { grid-template-columns: minmax(0, 1fr); gap: 1.5rem; --due: calc(2 * clamp(215px, calc(50svh - 6rem), 410px)); --disegno: calc(var(--due) * var(--rete, .52)); --altezza-mappa: calc(var(--due) * (1 - var(--rete, .52))); }
.telefono .viste-corpo.insieme > .riquadro-grafo { grid-area: 1 / 1; }
.telefono .viste-corpo.insieme > .riquadro-mappa { grid-area: 2 / 1; }
/* il bordo per il dito occupa lo spazio tra i due disegni: non toglie tocchi né alla rete né alla mappa */
.telefono .bordo-mappa { grid-area: 2 / 1; justify-self: stretch; align-self: start; width: auto; height: 1.5rem; margin: -1.5rem 0 0; }
.telefono.a-schermo .riquadro-grafo { height: 100%; }
.telefono.a-schermo .viste-corpo.insieme { grid-template-columns: minmax(0, 1fr); grid-template-rows: minmax(0, var(--rete-fr, 1fr)) minmax(0, var(--mappa-fr, 1fr)); --altezza-mappa: 100%; }
.telefono.a-schermo .riquadro-mappa > .mappa-con-pannello { min-height: 0; }
.telefono.a-schermo .riquadro-lettura:not(.foglio) { display: none; }
.telefono .apri-note, .telefono .apri-tempo, .telefono .campi-periodo input, .telefono .comandi-tempo :deep(.scelta-filtro) { min-height: 40px; }
.telefono .comandi-tempo :deep(.sapere > button) { min-width: 32px; min-height: 40px; justify-content: center; }
.telefono .etichette .togli, .telefono .comandi-tempo :deep(.togli) { min-width: 36px; min-height: 36px; }
.telefono .tipo-luogo, .telefono .accendi-rete, .telefono .testa-pannello, .telefono :deep(.livelli-legenda :is(.testa, .livello, .tipi-livello)) { min-height: 36px; }
.telefono .primi li { margin-bottom: 0; }
.telefono .primi .link { padding: .35rem 0; }
/* sotto i 16 px iOS ingrandisce la pagina quando si tocca un campo, e la vista resta spostata */
.telefono :deep(:is(input:not([type=checkbox], [type=radio]), select)) { font-size: 16px; }
.telefono .campi-periodo input { width: 4.8rem; }
/* i filtri */
.telefono .pannello { display: none; }
.telefono:not(.chiuso) .pannello { display: block; position: fixed; z-index: 48; inset: auto 0 0 0; height: auto; max-height: 85svh; overflow-y: auto; overscroll-behavior: contain;
  background: var(--bg); border-top: 1px solid var(--line); border-radius: 12px 12px 0 0; box-shadow: 0 -4px 24px rgb(0 0 0 / .22);
  padding: 0 .9rem calc(.9rem + env(safe-area-inset-bottom)); }
.velo-filtri { position: fixed; inset: 0; z-index: 47; background: rgb(0 0 0 / .4); touch-action: none; }
.testa-foglio { position: sticky; top: 0; z-index: 2; display: flex; align-items: center; justify-content: space-between; gap: 1rem; padding: .6rem 0; background: var(--bg); }
.pannello .testa-foglio h2 { margin: 0; font-size: 1.1rem; }
/* chi si è toccato */
.telefono .riquadro-lettura.foglio { position: fixed; z-index: 46; left: .4rem; right: .4rem; top: auto; bottom: calc(var(--sotto, 0px) + .4rem); height: auto; max-height: 44svh;
  border-radius: 12px; box-shadow: 0 -4px 24px rgb(0 0 0 / .22); }
.pagina .telefono .riquadro-lettura.foglio { bottom: calc(env(safe-area-inset-bottom) + .4rem); background: var(--surface); border-color: var(--line); align-items: stretch; }
.pagina .telefono .riquadro-lettura.foglio.dalla-mappa { bottom: auto; top: .4rem; }   /* a tutta pagina la mappa sta sotto: il foglio le lascia il posto */
.telefono .comandi .domande :deep(.segmenti button > span:not(.sr-only)) { position: static; width: auto; height: auto; overflow: visible; clip: auto; }
.telefono .foglio .schede { padding-right: 5.8rem; }
.telefono .foglio .corpo { flex: 1 1 auto; min-height: 0; overflow-y: auto; overscroll-behavior: contain; }
.telefono .foglio.ridotto .schede { display: none; }
.telefono .foglio.ridotto .corpo { overflow: hidden; padding-right: 6rem; }
.telefono .foglio.ridotto .corpo > :not(h2) { display: none; }
.comandi-foglio { position: absolute; z-index: 1; top: .15rem; right: .3rem; display: flex; }
.comandi-foglio button { display: inline-flex; align-items: center; justify-content: center; width: 44px; min-height: 44px; padding: 0; background: transparent; border: 0; color: var(--ink); }
@media (max-width: 640px) {
  .testata { gap: .35rem .5rem; margin-bottom: .2rem; }
  .testata h1 { font-size: 1.3rem; }
  .testata .destra { order: 1; gap: .35rem; }
  .testata .passi { order: 2; flex-basis: 100%; font-size: .82rem; flex-wrap: nowrap; }
  .testata .modo button { padding: .35rem .6rem; }
  .testata :deep(.pulsante) { min-width: 40px; min-height: 40px; }
  .pagina .testata .passi { display: none; }
  .scheda { grid-template-columns: minmax(0, 1fr); gap: 0; }
  .scheda dd { margin-bottom: .5rem; }
  .dialogo { padding: 1rem; max-width: calc(100% - 1rem); }
}
@media (max-width: 360px) { .testata h1 { font-size: 1.1rem; } .testata .modo button { padding: .35rem .3rem; font-size: .8rem; } .testata .passi { font-size: .75rem; } }
@media (max-width: 1023px) and (max-height: 559px) {   /* in orizzontale il foglio sta a destra: il disegno resta alto */
  .telefono { --disegno: clamp(220px, calc(100svh - 7rem), 420px); }
  .telefono .comandi .domande { flex: 0 1 auto; }
  .telefono .comandi .domande :deep(.titolo) { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); }
  .telefono .comandi .domande :deep(.segmenti button) { padding: .28rem .4rem; font-size: .8rem; }
  .filtri-telefono { padding: .3rem .5rem; font-size: .85rem; }
  .telefono .viste-corpo.insieme { grid-template-columns: minmax(0, var(--rete-fr, 1fr)) minmax(0, var(--mappa-fr, 1fr)); --disegno: clamp(220px, calc(100svh - 7rem), 420px); --altezza-mappa: var(--disegno); }
  .telefono.a-schermo .viste-corpo.insieme { grid-template-columns: minmax(0, var(--rete-fr, 1fr)) minmax(0, var(--mappa-fr, 1fr)); grid-template-rows: minmax(0, 1fr); --altezza-mappa: 100%; }
  .telefono .viste-corpo.insieme > .riquadro-mappa { grid-area: 1 / 2; }
  .telefono .bordo-mappa { grid-area: 1 / 2; justify-self: start; align-self: stretch; width: 1.5rem; height: auto; margin: 0 0 0 -1.5rem; }
  .telefono .riquadro-lettura.foglio { left: auto; width: min(21rem, 46vw); top: .4rem; bottom: .4rem; max-height: none; }
  .telefono .riquadro-lettura.foglio.dalla-mappa { left: .4rem; right: auto; }   /* la mappa sta a destra: il foglio passa dall'altra parte */
  .pagina .telefono .riquadro-lettura.foglio, .pagina .telefono .riquadro-lettura.foglio.dalla-mappa { bottom: .4rem; }
  .telefono .riquadro-lettura.foglio.ridotto, .pagina .telefono .riquadro-lettura.foglio.ridotto { bottom: auto; }
}
</style>
