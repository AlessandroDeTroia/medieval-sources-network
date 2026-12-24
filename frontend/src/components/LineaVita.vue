<!-- Linea del tempo di una persona (REQ-UI-11): le menzioni datate delle fonti e, sotto, date, cariche ed eventi degli
     archivi esterni, sulla stessa scala di anni. Le provenienze restano distinte: colore pieno per le menzioni marcate
     nella fonte, lo stesso più chiaro e a trama per quelle dedotte, grigio con il nome dell'archivio per i dati esterni,
     che non vengono da un passo. La fascia dietro è la vita secondo l'archivio che vale (REQ-ARR-35). Le incoerenze hanno
     un segno sulla linea e una spiegazione sotto: si segnalano, non si correggono.
     Dove c'è posto le voci stanno a sinistra e le barre a destra; in un riquadro stretto (telefono, finestra a metà
     schermo) ogni voce ha la barra subito sotto, su una corsia sua, e il testo non passa mai sopra il disegno.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later -->
<script setup lang="ts">
import { ArrowUpRight, TriangleAlert } from 'lucide-vue-next'
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import type { DocumentoLinea, EstremoVita, FattoLinea, Incoerenza, LineaPersona } from '../api'
import { NOMI_ARCHIVIO, periodoEsterno, urlArchivio } from '../etichette'
import { arco, righe, scriviAnni, senzaData, trattiFuori, type Riga } from '../linea'
import { formatoNumeri, tr } from '../lingua'
import { aperta } from '../sessione'
import { ampiezza, passoTacche } from '../tempo'
import Rotella from './Rotella.vue'

/** null: sta arrivando. La chiede la scheda, così passando da una sezione all'altra non si richiede (REQ-UI-38). */
const props = defineProps<{ linea: LineaPersona | null }>()

const n = formatoNumeri({ maximumFractionDigits: 1 })
const archivio = (a: string) => NOMI_ARCHIVIO[a] ?? a

// ------------------------------------------------------------------ la scala: larga quanto il riquadro, uguale per tutte le righe
const campo = ref<HTMLElement | null>(null)
const larghezza = ref(600)
let osserva: ResizeObserver | null = null
watch(campo, el => {
  osserva?.disconnect()
  if (!el || typeof ResizeObserver === 'undefined') return
  osserva = new ResizeObserver(([e]) => { if (e.contentRect.width > 0) larghezza.value = Math.round(e.contentRect.width) })
  osserva.observe(el)
})
onBeforeUnmount(() => osserva?.disconnect())
const anni = computed(() => props.linea && arco(props.linea))
const passo = computed(() => larghezza.value / Math.max(1, anni.value ? ampiezza(anni.value) : 1))
const x = (anno: number) => (anno - (anni.value?.da ?? 0)) * passo.value
const quota = (anno: number) => `${((anno - (anni.value?.da ?? 0)) / (anni.value ? ampiezza(anni.value) : 1)) * 100}%`
/** Posto di un tratto, anni compresi: comincia col primo e finisce con l'ultimo. */
const posto = (da: number, a: number) => ({ left: quota(da), width: `${((a - da + 1) / (anni.value ? ampiezza(anni.value) : 1)) * 100}%` })
const ogni = computed(() => passoTacche(passo.value, 48))
const tacche = computed(() => {
  if (!anni.value) return []
  const p = ogni.value, { da, a } = anni.value
  return Array.from({ length: ampiezza(anni.value) }, (_, i) => da + i).filter(y => y % p === 0 && x(y) > 14 && x(a + 1) - x(y) > 18)
})

/** Vita e tacche per le corsie del riquadro stretto, che le disegnano come sfondo. */
const corsia = computed(() => {
  if (!anni.value) return {}
  const { da } = anni.value, p = ogni.value, v = vita.value
  return { '--vita-da': v ? quota(v.da) : '0%', '--vita-a': v ? quota(v.a + 1) : '0%',
    '--tacca': quota(Math.ceil(da / p) * p), '--ogni': `${(p / ampiezza(anni.value)) * 100}%` }
})

// ------------------------------------------------------------------ menzioni
const ALTEZZA = 64
const SEGNO = 14                                             // lo spazio dei segni sopra le colonne
const serie = computed(() => props.linea?.menzioni.serie ?? [])
const massimo = computed(() => Math.max(1e-9, ...serie.value.map(s => s.marcate + s.inferite)))
const alta = (v: number) => (v / massimo.value) * (ALTEZZA - SEGNO)
const fuori = computed(() => trattiFuori(serie.value, Math.ceil(20 / passo.value)))
const inferite = computed(() => serie.value.some(s => s.inferite > 0))
function dettaglio(s: LineaPersona['menzioni']['serie'][number]): string {
  return [tr('{0}: {1} menzioni', { 0: s.anno, 1: n(s.marcate + s.inferite) }), ...(s.inferite ? [tr('{0} inferite', { 0: n(s.inferite) })] : []),
    ...(s.fuori ? [tr('{0} fuori dalla vita', { 0: n(s.fuori) })] : [])].join(' · ')
}

// ------------------------------------------------------------------ archivi esterni
const PRIME = 10
const tutte = ref(false)
watch(() => props.linea?.scheda, () => { tutte.value = false })
const elenco = computed(() => righe(props.linea?.fatti ?? []))
/** Chi è fuori dalla vita si vede sempre: un segno nascosto non segnala nulla. */
const inVista = computed(() => tutte.value ? elenco.value : elenco.value.filter((r, i) => i < PRIME || r.fatti.some(f => f.fuori)))
const mute = computed(() => senzaData(props.linea?.fatti ?? []))
const vita = computed(() => {
  const { nascita, morte } = props.linea?.vita ?? {}
  const da = nascita?.da ?? null, a = morte?.a ?? null
  return da !== null && a !== null && da <= a ? { da, a } : null
})
const fuoriPosto = (r: Riga) => r.fatti.some(f => f.fuori)
/** Il segno sulla riga: un fatto fuori dalla vita, oppure date che si contraddicono o su cui gli archivi non concordano. */
const segnata = (r: Riga) => fuoriPosto(r) || !!props.linea?.incoerenze.some(i => i.codice === 'date_impossibili' ? r.tipo === 'vita'
  : i.codice === 'archivi_discordi' && r.fatti.some(f => f.tipo === i.tipo))
/** La data intera come la dà l'archivio, con precisione, calendario e riferimenti. */
const intera = (r: Riga) => r.fatti.map(f => [r.tipo === 'vita' ? (f.tipo === 'nascita' ? tr('Nascita') : tr('Morte')) : '', periodoEsterno(f.tempo),
  f.archivio === 'wikidata' && !f.riferimenti ? tr('senza riferimenti') : ''].filter(Boolean).join(' · ')).join('\n')
const vale = (r: Riga) => r.tipo === 'vita' && r.fatti.some(f => f.prevale)
const stato = (f: FattoLinea) => f.stato === 'proposta' ? tr('proposta') : f.stato === 'accettato' ? tr('accettata') : ''

// ------------------------------------------------------------------ incoerenze
const fattoDi = (id: number) => props.linea?.fatti.find(f => f.id === id)
const conArchivio = (e: EstremoVita) => `${scriviAnni(e)} (${archivio(e.archivio)})`
function spiega(i: Incoerenza): string {
  switch (i.codice) {
    case 'menzioni_dopo': case 'menzioni_prima': {
      const v = { n: n(i.menzioni), anno: i.anno, archivio: archivio(i.archivio) }
      if (i.codice === 'menzioni_dopo') return i.menzioni === 1
        ? tr('Una menzione è in un documento datato dopo la morte ({anno}, {archivio}): può essere un omonimo, una data sbagliata o un defunto ancora nominato.', v)
        : tr('{n} menzioni sono in documenti datati dopo la morte ({anno}, {archivio}): può essere un omonimo, una data sbagliata o un defunto ancora nominato.', v)
      return i.menzioni === 1
        ? tr('Una menzione è in un documento datato prima della nascita ({anno}, {archivio}): può essere un omonimo o una data sbagliata.', v)
        : tr('{n} menzioni sono in documenti datati prima della nascita ({anno}, {archivio}): può essere un omonimo o una data sbagliata.', v)
    }
    case 'fatto_dopo': case 'fatto_prima': {
      const f = fattoDi(i.fatto), v = { nome: f?.etichetta, anno: i.anno, archivio: archivio(i.archivio) }
      return i.codice === 'fatto_dopo'
        ? tr('«{nome}» comincia dopo la morte ({anno}, {archivio}): può essere un fatto postumo o una data sbagliata.', v)
        : tr('«{nome}» finisce prima della nascita ({anno}, {archivio}): una delle date è sbagliata.', v)
    }
    case 'date_impossibili':
      return tr('Le date di vita non stanno insieme: nascita {nascita}, morte {morte}.', { nascita: conArchivio(i.nascita), morte: conArchivio(i.morte) })
    case 'archivi_discordi': {
      const v = { date: i.date.map(conArchivio).join(', ') }
      return i.tipo === 'nascita' ? tr('Gli archivi non concordano sulla nascita: {date}.', v)
        : i.tipo === 'morte' ? tr('Gli archivi non concordano sulla morte: {date}.', v) : tr('Gli archivi non concordano sugli anni di attività: {date}.', v)
    }
  }
}
const esempi = (i: Incoerenza): DocumentoLinea[] => 'esempi' in i ? i.esempi : []
const altri = (i: Incoerenza) => 'esempi' in i ? i.documenti - i.esempi.length : 0
const corto = (t: string) => t.length > 60 ? `${t.slice(0, 58)}…` : t
</script>

<template>
  <section class="card linea" :aria-busy="!linea">
    <h2>{{ tr('Linea del tempo') }}</h2>
    <p v-if="!linea"><Rotella :testo="tr('Preparo la linea del tempo…')" /></p>
    <template v-else>
      <p v-if="!anni" class="muted small">{{ tr('Nessuna data: né nei documenti che la citano né negli archivi esterni. Nelle cronache il tempo è l\'ordine del racconto.') }}</p>
      <template v-else>
        <ul class="legenda small" :aria-label="tr('Da dove vengono i dati')">
          <li v-if="serie.length"><span class="campione marcata" aria-hidden="true"></span>{{ tr('menzione nella fonte') }}</li>
          <li v-if="inferite"><span class="campione inferita" aria-hidden="true"></span>{{ tr('menzione inferita') }}</li>
          <li v-if="elenco.length"><span class="campione esterna" aria-hidden="true"></span>{{ tr('archivio esterno') }}</li>
          <li v-if="vita"><span class="campione vita" aria-hidden="true"></span>{{ tr('in vita, {0}–{1}', { 0: vita.da, 1: vita.a }) }}</li>
          <li v-if="linea.incoerenze.length" class="critica"><TriangleAlert :size="14" aria-hidden="true" />{{ tr('da controllare') }}</li>
        </ul>

        <div class="disegno" :style="corsia">
          <!-- dietro a tutte le righe: gli anni e la vita -->
          <div class="fondo" aria-hidden="true">
            <span v-if="vita" class="fascia" :style="posto(vita.da, vita.a)"></span>
            <span v-for="y in tacche" :key="y" class="tacca" :style="{ left: quota(y) }"></span>
          </div>

          <div v-if="serie.length" class="riga menzioni">
            <p class="nome"><strong>{{ tr('Menzioni nelle fonti') }}</strong> <span class="muted small">{{ tr('per anno') }}</span></p>
            <div class="campo">
              <svg :viewBox="`0 0 ${larghezza} ${ALTEZZA}`" :height="ALTEZZA" preserveAspectRatio="none" role="img"
                   :aria-label="tr('Menzioni per anno dal {0} al {1}', { 0: serie[0].anno, 1: serie[serie.length - 1].anno })">
                <defs><pattern id="trama-inferite" width="5" height="5" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
                  <rect width="5" height="5" class="chiara" /><line x1="0" y1="0" x2="0" y2="5" class="filo" /></pattern></defs>
                <g v-for="s in serie" :key="s.anno">
                  <title>{{ dettaglio(s) }}</title>
                  <rect class="marcata" :x="x(s.anno)" :width="Math.max(1.5, passo - 1)" :y="ALTEZZA - alta(s.marcate)" :height="alta(s.marcate)" />
                  <rect v-if="s.inferite" class="inferita" :x="x(s.anno)" :width="Math.max(1.5, passo - 1)" :y="ALTEZZA - alta(s.marcate + s.inferite)" :height="alta(s.inferite)" />
                </g>
              </svg>
              <span v-for="f in fuori" :key="f.da" class="segnale" :style="posto(f.da, f.a)" :title="tr('Menzioni fuori dalla vita: {0}', { 0: scriviAnni(f) })">
                <TriangleAlert :size="13" aria-hidden="true" /></span>
            </div>
          </div>

          <!-- in un riquadro stretto le voci sono alte: gli anni si leggono anche in cima -->
          <div v-if="elenco.length" class="riga asse incima" aria-hidden="true"><span></span><div class="campo"><span v-for="y in tacche" :key="y" :style="{ left: quota(y) }">{{ y }}</span></div></div>

          <ol v-if="elenco.length" class="fatti" :aria-label="tr('Date, cariche ed eventi da archivi esterni')">
            <li v-for="r in inVista" :key="r.chiave" class="riga" :class="[r.tipo, { fuori: fuoriPosto(r) }]">
              <p class="nome voce" :title="intera(r)">
                <span class="anni">{{ r.anni }}</span>{{ ' ' }}
                <span><TriangleAlert v-if="segnata(r)" class="critica" :size="13" :aria-label="tr('da controllare')" />
                  <strong v-if="r.tipo === 'vita'">{{ r.nome }}</strong><span v-else>{{ r.nome }}</span>{{ ' ' }}
                  <span class="origine"><a :href="urlArchivio(r.archivio, r.elemento)" rel="noopener" target="_blank">{{ archivio(r.archivio) }}</a>
                    <template v-if="vale(r)"> · {{ tr('vale questa') }}</template>
                    <template v-if="r.tipo !== 'vita' && r.fatti[0].stato === 'accettato'"> · {{ stato(r.fatti[0]) }}</template>{{ ' ' }}
                    <span v-if="r.tipo !== 'vita' && r.fatti[0].stato === 'proposta'" class="tag attenzione">{{ stato(r.fatti[0]) }}</span></span></span>
              </p>
              <div class="campo" aria-hidden="true">
                <span v-if="r.barra.daPrima && r.barra.tratti.length" class="sfuma prima" :style="{ right: `calc(100% - ${quota(r.barra.tratti[0].da)})` }"></span>
                <span v-for="t in r.barra.tratti" :key="t.da" class="tratto" :class="{ incerto: !t.certo }" :style="posto(t.da, t.a)"></span>
                <span v-if="r.barra.oltre && r.barra.tratti.length" class="sfuma dopo" :style="{ left: quota(r.barra.tratti[r.barra.tratti.length - 1].a + 1) }"></span>
              </div>
            </li>
          </ol>

          <div class="riga asse" aria-hidden="true"><span></span><div ref="campo" class="campo"><span v-for="y in tacche" :key="y" :style="{ left: quota(y) }">{{ y }}</span></div></div>
        </div>
        <button v-if="elenco.length > inVista.length" type="button" class="link small" @click="tutte = true">{{ tr('Mostra tutte le {0} voci', { 0: elenco.length }) }}</button>
      </template>

      <p v-if="mute.length" class="small">{{ tr('Senza data, quindi fuori dalla linea:') }}
        <template v-for="(f, i) in mute" :key="f.id">{{ i ? '; ' : '' }}{{ f.etichetta }} (<a :href="urlArchivio(f.archivio, f.elemento)" rel="noopener" target="_blank">{{ archivio(f.archivio) }}</a><template v-if="stato(f)">, {{ stato(f) }}</template>)</template>.</p>

      <div v-if="linea.incoerenze.length" class="incoerenze">
        <h3><TriangleAlert :size="15" aria-hidden="true" /> {{ tr('Da controllare') }}</h3>
        <ul>
          <li v-for="(i, k) in linea.incoerenze" :key="k">{{ spiega(i) }}
            <ul v-if="esempi(i).length" class="documenti small">
              <li v-for="d in esempi(i)" :key="d.documento">
                <RouterLink v-if="aperta('lettore')" :to="{ name: 'lettore', params: { version: d.versione }, query: { documento: String(d.documento) } }" :title="d.titolo">{{ corto(d.titolo) }} <ArrowUpRight :size="13" aria-hidden="true" /></RouterLink>
                <span v-else :title="d.titolo">{{ corto(d.titolo) }}</span>
                <span class="muted"> · {{ scriviAnni(d) }} · {{ d.fonte }}</span></li>
              <li v-if="altri(i) > 0" class="muted">{{ altri(i) === 1 ? tr('e un altro documento') : tr('e altri {0} documenti', { 0: altri(i) }) }}</li>
            </ul>
          </li>
        </ul>
      </div>

      <p class="muted small note">
        <template v-if="anni && !serie.length">{{ tr('Nessuna menzione in documenti datati.') }}{{ ' ' }}</template>
        <template v-if="serie.length">{{ tr('Le menzioni seguono le date proprie dei documenti; un atto datato a più anni pesa per la sua parte.') }}{{ ' ' }}</template>
        <template v-if="linea.menzioni.senza_data">{{ linea.menzioni.senza_data === 1 ? tr('Una menzione è in un documento senza data.') : tr('{0} menzioni sono in documenti senza data.', { 0: n(linea.menzioni.senza_data) }) }}{{ ' ' }}</template>
        <template v-if="linea.menzioni.di_un_defunto">{{ linea.menzioni.di_un_defunto === 1 ? tr('Una menzione dopo la morte parla già di un defunto («quondam», «bone memorie») e non è un\'incoerenza.') : tr('{0} menzioni dopo la morte parlano già di un defunto («quondam», «bone memorie») e non sono un\'incoerenza.', { 0: n(linea.menzioni.di_un_defunto) }) }}{{ ' ' }}</template>
        <template v-if="linea.fatti.length">{{ tr('I dati degli archivi esterni non vengono dalle fonti: servono al confronto.') }}</template></p>

      <details v-if="serie.length" class="small"><summary>{{ tr('Le menzioni anno per anno') }}</summary>
        <div class="tabella"><table>
          <thead><tr><th scope="col">{{ tr('anno') }}</th><th scope="col">{{ tr('nella fonte') }}</th><th scope="col">{{ tr('inferite') }}</th><th scope="col">{{ tr('fuori dalla vita') }}</th></tr></thead>
          <tbody><tr v-for="s in serie" :key="s.anno"><th scope="row">{{ s.anno }}</th><td>{{ n(s.marcate) }}</td><td>{{ n(s.inferite) }}</td><td>{{ n(s.fuori) }}</td></tr></tbody>
        </table></div></details>
    </template>
  </section>
</template>

<style scoped>
.linea { container-type: inline-size; }
.disegno { --nomi: 21rem; --stacco: .9rem; }
.linea p { max-width: none; }
h2 { font-size: 1.05rem; margin: 0 0 .4rem; }
.small { font-size: .82rem; }
.legenda { list-style: none; display: flex; flex-wrap: wrap; gap: .2rem 1rem; margin: 0 0 .5rem; padding: 0; color: var(--muted); }
.legenda li { display: inline-flex; align-items: center; gap: .35rem; margin: 0; }
.campione { width: 1.1rem; height: .7rem; border-radius: 2px; }
.campione.marcata { background: var(--accent); }
.campione.inferita { background: repeating-linear-gradient(135deg, var(--accent) 0 1.5px, color-mix(in srgb, var(--accent) 25%, var(--surface)) 1.5px 4px); }
.campione.esterna { background: var(--muted); height: .5rem; }
.campione.vita { background: var(--highlight); border: 1px solid var(--line); }
.critica { color: var(--crit); }
.disegno { position: relative; }
.riga { display: grid; grid-template-columns: var(--nomi) minmax(0, 1fr); gap: 0 var(--stacco); align-items: center; position: relative; margin: 0; max-width: none; }
.fondo { position: absolute; inset: 0 0 1.3rem calc(var(--nomi) + var(--stacco)); }
.fascia { position: absolute; top: 0; bottom: 0; background: var(--highlight); }
.tacca { position: absolute; top: 0; bottom: 0; border-left: 1px solid var(--line); }
.campo { position: relative; min-width: 0; }
.nome { margin: 0; font-size: .88rem; line-height: 1.3; overflow-wrap: anywhere; }
.nome svg { vertical-align: -2px; margin-right: .2rem; }
.voce { display: grid; grid-template-columns: 6rem minmax(0, 1fr); gap: 0 .6rem; align-items: baseline; }
.voce .anni { font-family: var(--font-data); font-size: .78rem; }
.origine { display: inline-block; color: var(--muted); font-size: .8rem; }
.origine a { color: inherit; }
.origine .tag { margin-left: .3rem; }
.menzioni { border-bottom: 1px solid var(--muted); }
.menzioni svg:not(.lucide) { display: block; width: 100%; }
.marcata { fill: var(--accent); }
.inferita { fill: url(#trama-inferite); }
.chiara { fill: color-mix(in srgb, var(--accent) 25%, var(--surface)); }
.filo { stroke: var(--accent); stroke-width: 1.6; }
.segnale { position: absolute; top: 0; bottom: -3px; min-width: 4px; border-bottom: 3px solid var(--crit); color: var(--crit); display: flex; justify-content: center; }
.segnale svg { flex: none; max-width: none; }
.fatti { list-style: none; margin: 0; padding: .3rem 0; }
.fatti .riga { padding: .22rem 0; }
.fatti .campo { height: 10px; }
.tratto { position: absolute; top: 0; bottom: 0; min-width: 4px; background: var(--muted); border-radius: 2px; }
.vita .tratto { top: 2px; bottom: 2px; }
.tratto.incerto { background: repeating-linear-gradient(135deg, var(--muted) 0 1.5px, color-mix(in srgb, var(--muted) 25%, var(--surface)) 1.5px 5px); }
.fuori .tratto { background: var(--crit); }
.sfuma { position: absolute; top: 3px; bottom: 3px; width: 26px; }
.sfuma.dopo { background: linear-gradient(to right, var(--muted), transparent); }
.sfuma.prima { background: linear-gradient(to left, var(--muted), transparent); }
.asse .campo { height: 1.3rem; border-top: 1px solid var(--line); }
.asse .campo span { position: absolute; transform: translateX(-50%); font-family: var(--font-data); font-size: .74rem; color: var(--muted); }
.incoerenze { border-left: 3px solid var(--crit); padding: .1rem 0 .1rem .8rem; margin: .8rem 0; }
.incoerenze h3 { font-size: .92rem; margin: 0 0 .3rem; color: var(--crit); font-family: var(--font-body); display: flex; align-items: center; gap: .3rem; }
.incoerenze ul { margin: 0; padding-left: 1.1rem; font-size: .9rem; }
.incoerenze li { margin: .2rem 0; max-width: none; }
.incoerenze .documenti { font-size: .82rem; }
.note { margin: .5rem 0 .2rem; }
.link { background: none; border: 0; padding: 0; color: var(--link); cursor: pointer; font: inherit; font-size: .85rem; }
.link:hover { text-decoration: underline; }
.tabella { max-height: 16rem; overflow: auto; width: fit-content; max-width: 100%; }
td { text-align: right; font-family: var(--font-data); }
.asse.incima { display: none; }
/* Riquadro stretto: conta la larghezza della scheda, non della finestra. Ogni voce ha la sua corsia, con la vita e gli
   anni come sfondo, e un filo la separa dalla successiva: così si vede a quale voce appartiene ogni barra. */
@container (max-width: 60rem) {
  .disegno { --nomi: 0rem; --stacco: 0rem; }
  .fondo { display: none; }
  .riga { grid-template-columns: minmax(0, 1fr); }
  .asse > span:first-child { display: none; }
  .asse.incima { display: grid; }
  .campo { --vita: linear-gradient(to right, transparent var(--vita-da), var(--highlight) var(--vita-da) var(--vita-a), transparent var(--vita-a)); }
  .menzioni .campo { background: var(--vita); margin-top: .2rem; }
  .fatti { padding: 0; }
  .fatti .riga { padding: .5rem 0 .6rem; border-bottom: 1px solid var(--line); }
  .fatti .riga:last-child { border-bottom: 0; }
  .fatti .campo { height: 14px; margin-top: .3rem; border-radius: 3px; overflow: hidden;
    background: repeating-linear-gradient(to right, transparent 0 var(--tacca), var(--line) var(--tacca) calc(var(--tacca) + 1px), transparent calc(var(--tacca) + 1px) var(--ogni)),
      var(--vita), color-mix(in srgb, var(--line) 35%, var(--surface)); }
  .tratto, .vita .tratto { top: 3px; bottom: 3px; }
  .sfuma { top: 5px; bottom: 5px; }
}
@container (min-width: 30rem) and (max-width: 60rem) { .voce { grid-template-columns: 8.4rem minmax(0, 1fr); } }
</style>
