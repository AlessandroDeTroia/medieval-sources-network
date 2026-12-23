<!-- Catalogo delle edizioni dei portali: aggiornare l'elenco, importare, seguire ogni notte (REQ-CON-07, REQ-CON-08).
     Con oltre mille edizioni: panoramica per portale, filtri a faccette con i conteggi, ricerca, ordine e pagine da 25;
     le importate e le seguite vengono prima (REQ-UI-20, vedi src/catalogo.ts per la letteratura).
     Ogni edizione importata apre sotto di sé le versioni della sua fonte (FonteVersioni.vue): quale si usa, fissarne una,
     disattivare la fonte; le fonti che non vengono dal catalogo stanno in fondo (REQ-UI-39).
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later -->
<script setup lang="ts">
import { Bell, BellOff, ChevronDown, ChevronLeft, ChevronRight, Download, ExternalLink, RefreshCw, Search, X } from 'lucide-vue-next'
import { computed, nextTick, onMounted, reactive, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { get, post, type Attivita, type StatoVersioni } from '../api'
import { durata, segui as seguiLavoro, vivaPer } from '../attivita'
import { usaAttesa } from '../attesa'
import {
  NOMI_PORTALI, PER_PAGINA, STATI, conteggi, filtra, ordina, pagina, type Edizione, type Faccetta, type Filtri, type Ordine,
} from '../catalogo'
import { mostraRiga } from '../riga'
import Rotella from './Rotella.vue'
import FonteVersioni from './FonteVersioni.vue'
import VersioniInUso from './VersioniInUso.vue'

export type { Edizione }

const route = useRoute()
const edizioni = ref<Edizione[]>([])
const caricato = ref(false)
const errore = ref('')
const messaggio = ref('')
const inCorso = ref<Set<number | 'catalogo'>>(new Set())
/** Lavori messi in coda da questa pagina e non ancora finiti: il pulsante resta in attesa (REQ-UI-29). */
const attese = ref<Set<number | 'catalogo'>>(new Set())
const oggettoDi = (k: number | 'catalogo') => (k === 'catalogo' ? 'catalogo' : `edizione:${k}`)
/** Occupato: la richiesta parte, il lavoro aspetta in coda o gira (anche se l'ha avviato qualcun altro). */
const occupato = (k: number | 'catalogo') => inCorso.value.has(k) || attese.value.has(k) || !!vivaPer(oggettoDi(k))
const statoLavoro = (k: number | 'catalogo') => {
  const a = vivaPer(oggettoDi(k))
  return a ? (a.stato === 'in coda' ? 'in coda' : `in corso da ${durata(a)}`) : attese.value.has(k) ? 'in coda' : ''
}
/** Il lavoro è in coda: si aspetta la fine e se ne dice l'esito, senza tornare allo stato di prima in silenzio. */
function aspetta(k: number | 'catalogo', task: string, titolo: string) {
  attese.value = new Set([...attese.value, k])
  seguiLavoro(task, async (a: Attivita) => {
    const s = new Set(attese.value); s.delete(k); attese.value = s
    if (a.stato === 'errore') { errore.value = `${titolo}: ${a.esito || 'il lavoro non è riuscito'}`; messaggio.value = '' }
    else { messaggio.value = `${titolo}: ${a.esito || 'fatto'}.`; errore.value = '' }
    await carica()
  })
}
const filtri = reactive<Filtri>({ portale: '', gruppo: '', stato: '', tipo: '', secolo: '', q: String(route?.query.q ?? '') })
const ordine = ref<Ordine>('importate')
const n = ref(1)

async function carica() {
  const [c, v] = await Promise.allSettled([get<Edizione[]>('catalogo/'), get<StatoVersioni[]>('fonti/versioni-in-uso/')])
  if (c.status === 'fulfilled') edizioni.value = c.value
  if (v.status === 'fulfilled') fonti.value = v.value
  for (const f of fonti.value) segnaStato(f)
  const ko = [c, v].find(x => x.status === 'rejected') as PromiseRejectedResult | undefined
  if (ko) errore.value = (ko.reason as Error).message
  caricato.value = true
}

// ------------------------------------------------------------------ versioni della fonte, sotto la riga (REQ-UI-39)
const fonti = ref<StatoVersioni[]>([])
const perFonte = computed(() => new Map(fonti.value.map(f => [f.fonte, f])))
/** Fonti nella base che non corrispondono a nessuna edizione del catalogo: importate da file o non più elencate. */
const fuoriCatalogo = computed(() => {
  const nel = new Set(edizioni.value.map(e => e.fonte))
  return fonti.value.filter(f => !nel.has(f.fonte))
})
/** Edizioni con le versioni aperte (per edizione: una fonte può venire da più edizioni). */
const aperte = reactive(new Set<number>())
function alterna(id: number) { if (!aperte.delete(id)) aperte.add(id) }
/** Lo stato della fonte sulle righe del catalogo, per i filtri e le etichette. */
function segnaStato(f: StatoVersioni) {
  for (const e of edizioni.value) if (e.fonte === f.fonte) { e.versione_fissata = f.fissata; e.fonte_attiva = f.attiva !== false }
}
function fonteCambiata(nuova: StatoVersioni) {
  fonti.value = fonti.value.map(x => (x.fonte === nuova.fonte ? nuova : x))
  segnaStato(nuova)
}
const daAprire = computed(() => Number(route?.query.fonte) || null)
/** L'edizione nominata dall'indirizzo, dove portano le importazioni tra le attività (REQ-UI-44). */
const cercata = computed(() => Number(route?.query.edizione) || null)
async function mostraEdizione(id: number) {
  azzera()
  await nextTick()                                 // togliere i filtri riporta alla prima pagina: poi si va alla sua
  const i = visibili.value.findIndex(e => e.id === id)
  if (i < 0) return
  n.value = Math.floor(i / PER_PAGINA) + 1
  await mostraRiga(`edizione-${id}`)
}
/** Dall'indirizzo: ?edizione=… mostra la riga di quell'edizione, ?fonte=… apre le versioni di quella fonte (le notifiche), ?stato=… e ?q=… filtrano il catalogo. */
async function daIndirizzo() {
  if (cercata.value) return mostraEdizione(cercata.value)
  const id = daAprire.value
  const stato = String(route?.query.stato ?? '')
  if (id) {
    const e = edizioni.value.find(x => x.fonte === id)
    if (e) { azzera(); filtri.q = e.fonte_slug ?? e.codice; aperte.add(e.id) }
    else {
      await nextTick()
      document.querySelector(`[data-fonte="${id}"]`)?.scrollIntoView?.({ behavior: 'smooth', block: 'start' })
    }
  } else if (stato in STATI) filtri.stato = stato
}
onMounted(async () => { await carica(); await daIndirizzo() })
watch(() => [route?.query.fonte, route?.query.stato], () => { if (!cercata.value) void daIndirizzo() })
watch(() => route?.query, () => { if (cercata.value && caricato.value) void daIndirizzo() })
watch(filtri, () => { n.value = 1 })
watch(() => filtri.portale, () => { filtri.gruppo = '' })

const FACCETTE: { f: Faccetta; nome: string; etichetta?: (v: string) => string }[] = [
  { f: 'stato', nome: 'Stato', etichetta: v => STATI[v as keyof typeof STATI] ?? v },
  { f: 'portale', nome: 'Portale', etichetta: v => NOMI_PORTALI[v] ?? v },
  { f: 'gruppo', nome: 'Gruppo' },
  { f: 'tipo', nome: 'Tipo di fonte' },
  { f: 'secolo', nome: 'Secolo', etichetta: v => (v === 'non indicato' ? v : `sec. ${v}`) },
]
const conti = computed(() => Object.fromEntries(FACCETTE.map(x => [x.f, conteggi(edizioni.value, filtri, x.f)])))
const visibili = computed(() => ordina(filtra(edizioni.value, filtri), ordine.value))
const pag = computed(() => pagina(visibili.value, n.value))
const attivi = computed(() => FACCETTE.filter(x => filtri[x.f]).map(x => ({ ...x, valore: filtri[x.f] })))

/** Panoramica: per portale, quante edizioni, quante importate e seguite */
const panoramica = computed(() => Object.keys(NOMI_PORTALI).map(p => {
  const del = edizioni.value.filter(e => e.portale === p)
  return { p, nome: NOMI_PORTALI[p], tutte: del.length, importate: del.filter(e => e.fonte !== null).length,
    seguite: del.filter(e => e.segui).length }
}).filter(x => x.tutte))

function scegli(f: Faccetta, v: string) { filtri[f] = filtri[f] === v ? '' : v }
function azzera() { Object.assign(filtri, { portale: '', gruppo: '', stato: '', tipo: '', secolo: '', q: '' }) }

async function lavoro(chiave: number | 'catalogo', fn: () => Promise<string>) {
  errore.value = ''; messaggio.value = ''
  inCorso.value = new Set([...inCorso.value, chiave])
  try { messaggio.value = await fn() } catch (e) { errore.value = (e as Error).message } finally {
    const s = new Set(inCorso.value); s.delete(chiave); inCorso.value = s
  }
}

function aggiornaCatalogo() {
  return lavoro('catalogo', async () => {
    const r = await post<{ task?: string; esito?: Record<string, { edizioni: number; nuove: number; cambiate: number; non_piu_elencate: number; errore?: string }> }>('catalogo/aggiorna/', {})
    await carica()
    if (!r.esito) {
      if (r.task) aspetta('catalogo', r.task, 'Aggiornamento del catalogo')
      return 'Aggiornamento del catalogo in coda: l\'esito compare qui quando finisce; intanto puoi fare altro.'
    }
    return Object.entries(r.esito).map(([p, x]) => x.errore ? `${NOMI_PORTALI[p] ?? p}: non aggiornato, ${x.errore}`
      : `${NOMI_PORTALI[p] ?? p}: ${x.edizioni} edizioni, ${x.nuove} nuove, ${x.cambiate} cambiate, ${x.non_piu_elencate} non più elencate`).join(' · ')
  })
}

function importa(e: Edizione) {
  return lavoro(e.id, async () => {
    const r = await post<{ task?: string; esito?: { versione: number; nuova: boolean; riletta?: boolean } }>(`catalogo/${e.id}/importa/`, {})
    await carica()
    if (!r.esito) {
      if (r.task) aspetta(e.id, r.task, `«${e.titolo}»`)
      return `«${e.titolo}»: importazione in coda. Il pulsante resta in attesa finché non finisce; l'esito compare qui e tra le attività.`
    }
    if (r.esito.riletta) return `«${e.titolo}»: versione ${r.esito.versione} riletta con gli indici aggiornati di persone e luoghi.`
    return r.esito.nuova ? `«${e.titolo}»: importata la versione ${r.esito.versione}.` : `«${e.titolo}»: nessuna novità rispetto alla versione ${r.esito.versione}.`
  })
}

/** «Segui» ha un'attesa sua: gira la campanella, non l'importazione (REQ-UI-37). */
const attesa = usaAttesa()
function segui(e: Edizione, valore: boolean) {
  return attesa.durante(e.id, async () => {
    errore.value = ''; messaggio.value = ''
    try {
      Object.assign(e, await post<Edizione>(`catalogo/${e.id}/segui/`, { segui: valore }))
      messaggio.value = valore ? `«${e.titolo}» sarà controllata ogni notte.` : `«${e.titolo}» non sarà più controllata.`
    } catch (x) { errore.value = (x as Error).message }
  })
}
const quante = (e: Edizione) => `${e.versioni} ${e.versioni === 1 ? 'versione' : 'versioni'}`
const azione = (e: Edizione) => (e.fonte ? `Aggiorna «${e.titolo}» dal portale` : `Importa «${e.titolo}»`)
</script>

<template>
  <section class="card catalogo">
    <div class="testa">
      <h2>Catalogo delle edizioni</h2>
      <button type="button" class="aggiorna" :disabled="occupato('catalogo')" @click="aggiornaCatalogo">
        <RefreshCw :size="16" aria-hidden="true" :class="{ gira: occupato('catalogo') }" />
        {{ occupato('catalogo') ? `Aggiornamento ${statoLavoro('catalogo') || 'in corso'}…` : 'Aggiorna il catalogo dai portali' }}</button>
    </div>
    <p class="muted">Le edizioni elencate da Textor e da Mezzogiorno medievale. «Importa» scarica l'edizione con gli
      authority file aggiornati e crea una versione nuova solo se il contenuto è cambiato; le edizioni seguite si
      controllano ogni notte. Su quelle importate, «versioni» mostra che cosa è cambiato, quale versione si usa e permette
      di fissarne una precedente o di disattivare la fonte.</p>
    <p v-if="messaggio" class="ok" role="status">{{ messaggio }}</p>
    <p v-if="errore" class="error" role="alert">{{ errore }}</p>
    <p v-if="!caricato"><Rotella testo="Carico le edizioni…" /></p>
    <p v-if="caricato && !edizioni.length && !errore" class="muted">Il catalogo è vuoto: aggiornarlo dai portali.</p>

    <template v-if="edizioni.length">
      <div class="panoramica">
        <button v-for="x in panoramica" :key="x.p" type="button" class="riquadro" :class="{ scelto: filtri.portale === x.p }"
                :aria-pressed="filtri.portale === x.p" @click="scegli('portale', x.p)">
          <strong>{{ x.nome }}</strong>
          <span><b>{{ x.tutte.toLocaleString('it-IT') }}</b> edizioni</span>
          <span><b>{{ x.importate }}</b> importate · <b>{{ x.seguite }}</b> seguite</span>
        </button>
      </div>

      <div class="corpo">
        <aside class="faccette" aria-label="Filtri">
          <label class="cerca"><Search :size="16" aria-hidden="true" />
            <input v-model="filtri.q" type="search" placeholder="Titolo, sigla, curatore" aria-label="Cerca nel catalogo"></label>
          <details v-for="x in FACCETTE" :key="x.f" :open="x.f !== 'gruppo' || !!filtri.portale">
            <summary>{{ x.nome }}</summary>
            <ul>
              <li v-for="[v, c] in conti[x.f]" :key="v">
                <button type="button" :class="{ scelto: filtri[x.f] === v }" :aria-pressed="filtri[x.f] === v" @click="scegli(x.f, v)">
                  <span>{{ x.etichetta ? x.etichetta(v) : v }}</span><span class="conta">{{ c.toLocaleString('it-IT') }}</span></button>
              </li>
            </ul>
          </details>
        </aside>

        <div class="risultati">
          <div class="barra">
            <p class="muted" aria-live="polite">{{ visibili.length.toLocaleString('it-IT') }} edizioni su {{ edizioni.length.toLocaleString('it-IT') }}</p>
            <div v-if="attivi.length || filtri.q" class="etichette">
              <button v-for="a in attivi" :key="a.f" type="button" class="chip" :aria-label="`Togli il filtro ${a.nome}`" @click="filtri[a.f] = ''">
                {{ a.etichetta ? a.etichetta(a.valore) : a.valore }} <X :size="14" aria-hidden="true" /></button>
              <button v-if="filtri.q" type="button" class="chip" aria-label="Togli la ricerca" @click="filtri.q = ''">«{{ filtri.q }}» <X :size="14" aria-hidden="true" /></button>
              <button type="button" class="leggero" @click="azzera">Togli tutti i filtri</button>
            </div>
            <label class="ordine">Ordina <select v-model="ordine">
              <option value="importate">importate prima</option><option value="titolo">per titolo</option>
              <option value="periodo">per periodo</option></select></label>
          </div>

          <p v-if="!visibili.length" class="muted">Nessuna edizione con questi filtri.</p>
          <ul v-else class="righe">
            <li v-for="e in pag.righe" :id="`edizione-${e.id}`" :key="e.id" tabindex="-1" :class="{ 'riga-cercata': e.id === cercata, assente: !e.presente, importata: e.fonte !== null }">
              <div class="info">
                <div class="titolo"><a :href="e.url" target="_blank" rel="noopener">{{ e.titolo }}</a>
                  <ExternalLink :size="13" aria-hidden="true" class="muted" /> <code>{{ e.codice }}</code></div>
                <div class="muted">{{ NOMI_PORTALI[e.portale] }} · {{ e.gruppo }}<template v-if="e.periodo"> · {{ e.periodo }}</template>
                  <template v-if="e.consistenza"> · {{ e.consistenza }}</template><template v-if="e.dimensione"> · {{ e.dimensione }}</template>
                  <template v-if="e.curatori"> · {{ e.curatori }}</template>
                  <template v-if="e.doi"> · DOI <a :href="`https://doi.org/${e.doi}`">{{ e.doi }}</a></template>
                  <template v-if="e.note"> · {{ e.note }}</template><template v-if="!e.presente"> · non più elencata dal portale</template></div>
                <div v-if="e.fonte_slug" class="nel-portale"><span class="tag accettato">nel portale</span>
                  <code>{{ e.fonte_slug }}</code>, <button v-if="perFonte.has(e.fonte!)" type="button" class="leggero versioni" :aria-expanded="aperte.has(e.id)"
                    :aria-label="`${quante(e)} di «${e.titolo}»`" @click="alterna(e.id)">{{ quante(e) }}
                    <component :is="aperte.has(e.id) ? ChevronDown : ChevronRight" :size="14" aria-hidden="true" /></button><template v-else>{{ quante(e) }}</template>
                  <span v-if="e.versione_fissata" class="tag attenzione" title="Reti ed Esplora usano una versione precedente, scelta da un amministratore">versione fissata</span>
                  <span v-if="e.esito" class="muted esito"> · {{ e.esito }}</span>
                  <span v-if="e.fonte_attiva === false" class="tag rifiutato" title="Fonte disattivata da un amministratore: non conta e non si aggiorna di notte">
                    disattivata<template v-if="e.segui">: aggiornamento sospeso</template></span></div>
                <div v-else-if="e.esito" class="muted esito">{{ e.esito }}</div>
                <div v-if="statoLavoro(e.id)" class="lavoro" role="status">Importazione {{ statoLavoro(e.id) }}…</div>
              </div>
              <div class="azioni">
                <button type="button" class="icona" :class="{ acceso: e.segui }" :aria-pressed="e.segui" :disabled="attesa.di(e.id)" :aria-busy="attesa.di(e.id)"
                        :aria-label="`${e.segui ? 'Non seguire più' : 'Segui ogni notte'} «${e.titolo}»`"
                        :title="e.segui ? 'Seguita ogni notte: clic per smettere' : 'Segui ogni notte'" @click="segui(e, !e.segui)">
                  <Bell v-if="e.segui" :size="18" aria-hidden="true" /><BellOff v-else :size="18" aria-hidden="true" /></button>
                <button type="button" class="icona primaria" :disabled="occupato(e.id) || !e.presente"
                        :aria-label="occupato(e.id) ? `«${e.titolo}»: importazione ${statoLavoro(e.id) || 'in corso'}` : azione(e)"
                        :title="occupato(e.id) ? `Importazione ${statoLavoro(e.id) || 'in corso'}` : azione(e)" @click="importa(e)">
                  <RefreshCw v-if="occupato(e.id) || e.fonte" :size="18" aria-hidden="true" :class="{ gira: occupato(e.id) }" />
                  <Download v-else :size="18" aria-hidden="true" /></button>
              </div>
              <FonteVersioni v-if="aperte.has(e.id) && perFonte.has(e.fonte!)" class="dettaglio" :fonte="perFonte.get(e.fonte!)!" @cambiata="fonteCambiata" />
            </li>
          </ul>

          <nav v-if="pag.pagine > 1" class="pagine" aria-label="Pagine del catalogo">
            <button type="button" :disabled="pag.n === 1" aria-label="Pagina precedente" @click="n = pag.n - 1"><ChevronLeft :size="18" aria-hidden="true" /></button>
            <span>Pagina {{ pag.n }} di {{ pag.pagine }}</span>
            <button type="button" :disabled="pag.n === pag.pagine" aria-label="Pagina successiva" @click="n = pag.n + 1"><ChevronRight :size="18" aria-hidden="true" /></button>
          </nav>
        </div>
      </div>
    </template>
  </section>

  <VersioniInUso v-if="caricato && fuoriCatalogo.length" :fonti="fuoriCatalogo" :apri="daAprire"
                 :titolo="edizioni.length ? 'Fonti fuori dal catalogo' : 'Fonti importate'" @cambiata="fonteCambiata">
    <template v-if="edizioni.length">Fonti nella base che non corrispondono a un'edizione dei portali, per esempio importate da un file.</template>
    <template v-else>Le fonti già nella base, con le loro versioni.</template>
  </VersioniInUso>
</template>

<style scoped>
.testa { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: .5rem; }
.testa h2 { margin: 0; }
.aggiorna { display: inline-flex; align-items: center; gap: .4rem; }
.ok { color: var(--ok); background: var(--ok-bg); padding: .4rem .6rem; border-radius: var(--radius); }
.panoramica { display: flex; flex-wrap: wrap; gap: .6rem; margin: .8rem 0 1rem; }
.riquadro { display: flex; flex-direction: column; align-items: flex-start; gap: .1rem; padding: .6rem .9rem; min-width: 13rem;
  background: var(--surface); color: var(--ink); border: 1px solid var(--line); border-radius: 8px; cursor: pointer; text-align: left; font: inherit; }
.riquadro:hover { border-color: var(--accent); }
.riquadro.scelto { border-color: var(--accent); box-shadow: inset 0 0 0 1px var(--accent); background: var(--highlight); }
.riquadro span { color: var(--muted); font-size: .88rem; }
.riquadro b { color: var(--ink); }
.corpo { display: grid; grid-template-columns: 15rem minmax(0, 1fr); gap: 1.2rem; align-items: start; }
.faccette { position: sticky; top: 4.5rem; display: flex; flex-direction: column; gap: .5rem; }
.cerca { display: flex; flex-direction: row; align-items: center; gap: .35rem; border: 1px solid var(--line); border-radius: 999px; padding: .2rem .6rem; background: var(--surface); }
.cerca input { border: 0; background: transparent; padding: .2rem 0; width: 100%; outline-offset: 2px; }
details { border-top: 1px solid var(--line); padding-top: .35rem; }
summary { cursor: pointer; font-weight: 600; font-size: .92rem; padding: .15rem 0; }
details ul { list-style: none; margin: .2rem 0 0; padding: 0; max-height: 14rem; overflow: auto; }
details li button { display: flex; justify-content: space-between; gap: .5rem; width: 100%; padding: .2rem .4rem; background: none; border: 0;
  border-radius: 4px; color: inherit; font: inherit; font-size: .88rem; text-align: left; cursor: pointer; }
details li button:hover { background: var(--highlight); }
details li button.scelto { background: var(--accent); color: var(--accent-ink); }
.conta { font-variant-numeric: tabular-nums; opacity: .75; }
.barra { display: flex; flex-wrap: wrap; align-items: center; gap: .5rem 1rem; margin-bottom: .4rem; }
.barra p { margin: 0; }
.etichette { display: flex; flex-wrap: wrap; gap: .35rem; align-items: center; }
.chip { display: inline-flex; align-items: center; gap: .25rem; padding: .1rem .55rem; border-radius: 999px; border: 1px solid var(--accent);
  background: var(--highlight); color: var(--ink); font: inherit; font-size: .85rem; cursor: pointer; }
.leggero { background: none; border: 0; color: var(--link); cursor: pointer; font: inherit; font-size: .85rem; padding: 0; }
.ordine { margin-left: auto; flex-direction: row; align-items: center; gap: .35rem; font-size: .88rem; }
.righe { list-style: none; margin: 0; padding: 0; border-top: 1px solid var(--line); }
.righe > li { max-width: none; }
.righe li { display: flex; flex-wrap: wrap; gap: .4rem .8rem; align-items: flex-start; padding: .65rem .2rem; border-bottom: 1px solid var(--line); }
.lavoro { font-size: .85rem; color: var(--accent); }
.righe li.importata { background: color-mix(in srgb, var(--ok-bg) 45%, transparent); }
.righe li.riga-cercata { background: var(--highlight); }
.righe li.assente { opacity: .6; }
.info { flex: 1; min-width: 0; }
.titolo { font-weight: 600; }
.info .muted { font-size: .86rem; overflow-wrap: anywhere; }
.nel-portale { font-size: .86rem; margin-top: .2rem; }
.nel-portale .tag { margin-right: .3rem; }
.icona[aria-busy="true"]::before { margin: 0; }
.versioni { display: inline-flex; align-items: center; gap: .1rem; font-size: inherit; min-height: 0; }
.dettaglio { flex-basis: 100%; min-width: 0; padding: .6rem .8rem; background: var(--surface); border: 1px solid var(--line); border-radius: var(--radius); }
.esito { font-size: .85rem; }
.azioni { display: flex; gap: .3rem; flex: none; }
.icona { display: grid; place-items: center; width: 2.2rem; height: 2.2rem; padding: 0; border-radius: 50%; border: 1px solid var(--line);
  background: var(--surface); color: var(--muted); cursor: pointer; }
.icona:hover:not(:disabled) { border-color: var(--accent); color: var(--ink); }
.icona.acceso { color: var(--accent); border-color: var(--accent); }
.icona.primaria { background: var(--accent); color: var(--accent-ink); border-color: var(--accent); }
.icona:disabled { opacity: .45; cursor: not-allowed; }
.gira { animation: gira 1s linear infinite; }
@keyframes gira { to { transform: rotate(360deg); } }
.pagine { display: flex; justify-content: center; align-items: center; gap: .8rem; margin-top: .8rem; }
.pagine button { display: grid; place-items: center; padding: .3rem; }
@media (max-width: 860px) {
  .corpo { grid-template-columns: minmax(0, 1fr); }
  .faccette { position: static; }
  .riquadro { min-width: 0; flex: 1; }
}
</style>
