<!-- Proposte verso Textor (REQ-CON-11) e il loro esito (REQ-CON-13), solo per gli amministratori.
     Si sceglie che cosa inviare: una voce, alcune, tutte quelle di una fonte o di un tipo (i filtri), poi si vede
     l'anteprima con le richieste esatte per edizione, i controlli sul testo che Textor pubblica (DTS) e le voci escluse
     con il perché. Nulla parte senza una conferma esplicita, chiesta ogni volta, anche per un nuovo tentativo.
     Sotto, gli invii con l'esito di ogni voce, letto da Textor ogni notte o a richiesta.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later -->
<script setup lang="ts">
import { Send } from 'lucide-vue-next'
import { computed, onMounted, onUnmounted, reactive, ref, watch } from 'vue'
import {
  elimina, get, post, type AnteprimaTextor, type CandidataTextor, type CandidateTextor, type InvioTextor,
  type OrigineTextor, type SenzaRiferimentoTextor, type StatoLettoTextor,
} from '../api'
import Rotella from './Rotella.vue'

const ORIGINI: Record<OrigineTextor, { nome: string; spiega: string }> = {
  citazione: { nome: 'Citazioni', spiega: 'marcature proposte su una citazione e accettate' },
  menzione: { nome: 'Nomi non marcati', spiega: 'nomi trovati dall\'arricchitore e convalidati' },
  data: { nome: 'Date nel testo', spiega: 'date lette nel testo e accettate' },
  unione: { nome: 'Unioni', spiega: 'due voci dello standOff riconosciute come la stessa persona, luogo o gruppo' },
  wikidata: { nome: 'Wikidata', spiega: 'identificazioni con Wikidata che l\'edizione non riporta' },
  marcatura: { nome: 'Nomi da correggere', spiega: 'nomi che l\'edizione marca, da ricondurre a un\'altra voce o da non marcare' },
  voce: { nome: 'Voci dell\'indice', spiega: 'voci unite in Revisione e nomi ricondotti a una voce dell\'indice' },
  tipo: { nome: 'Tipi sbagliati', spiega: 'per esempio un luogo marcato come persona' },
  relazione: { nome: 'Relazioni', spiega: 'relazioni marcate dall\'edizione, corrette o rifiutate' },
  anomalia: { nome: 'Segnalazioni', spiega: 'date, marcature e difetti del file segnalati dai controlli e rivisti' },
}
const TIPO: Record<string, string> = { markup: 'marcatura', suggestion: 'suggerimento', correction: 'correzione' }
const ESITO_DTS: Record<string, string> = { confermato: 'ok', diverso: 'critico', 'non verificabile': 'attenzione', 'non verificato': 'attenzione' }
const STATO_INVIO: Record<string, string> = { inviato: 'ok', rifiutato: 'critico', non_inviato: 'attenzione' }
const ESITO_VOCE: Record<string, string> = { applied: 'ok', accepted: 'ok', already_applied: 'ok', already_present: 'ok', rejected: 'critico', duplicate: '' }
const PAGINA = 30

const filtri = reactive({ origini: [] as OrigineTextor[], fonte: '' as number | '', q: '' })
const dati = ref<CandidateTextor | null>(null)
const righe = ref<CandidataTextor[]>([])
const scelte = ref<Set<string>>(new Set())
const carico = ref(false)
const altreInArrivo = ref(false)
const inviiCaricati = ref(false)
/** la fonte di cui si aggiornano i riferimenti */
const riferimentiDi = ref('')
const errore = ref('')
/** Che cosa si sta per inviare: le voci scelte o tutte quelle dei filtri; l'anteprima che il server ha calcolato. */
const scelta = ref<{ voci?: string[]; filtri?: Record<string, string> } | null>(null)
const anteprima = ref<AnteprimaTextor | null>(null)
const controllato = ref(false)
const lavoro = ref<'' | 'anteprima' | 'invio' | 'stato' | 'riferimenti' | number>('')
const fatto = ref('')
const invii = ref<InvioTextor[]>([])
/** La conferma di un nuovo tentativo o di un annullamento, chiesta ogni volta. */
const chiedi = ref<{ azione: 'riprova' | 'annulla'; invio: InvioTextor } | null>(null)

const parametri = () => ({ origine: filtri.origini.join(','), fonte: filtri.fonte === '' ? '' : String(filtri.fonte), q: filtri.q.trim() })
const data = (s?: string | null) => s ? new Date(s).toLocaleString('it-IT', { dateStyle: 'medium', timeStyle: 'short' }) : ''
/** Un giorno AAAA-MM-GG com'è su Textor, senza fuso orario */
const giorno = (s: string) => s.split('-').reverse().join('/')
const inviabili = computed(() => righe.value.filter(r => r.voce))
const tutteScelte = computed(() => inviabili.value.length > 0 && inviabili.value.every(r => scelte.value.has(r.chiave)))
const proposte = computed(() => anteprima.value?.richieste.length ?? 0)

let richiesta = 0
/** «inSottofondo»: il controllo periodico di un lavoro in coda, che non vela l'elenco (REQ-UI-37) */
async function carica(altre = false, inSottofondo = false) {
  const mia = ++richiesta
  if (!inSottofondo) { carico.value = true; altreInArrivo.value = altre }
  errore.value = ''
  try {
    const d = await get<CandidateTextor>('textor/candidate/', { ...parametri(), inizio: altre ? righe.value.length : 0, quante: PAGINA })
    if (mia !== richiesta) return
    dati.value = d
    righe.value = altre ? [...righe.value, ...d.risultati] : d.risultati
    if (!altre) scelte.value = new Set()
  } catch (e) { if (mia === richiesta) errore.value = (e as Error).message } finally { if (mia === richiesta) carico.value = false }
}
/** I riferimenti DTS dei passi di una fonte: un lavoro in coda (Attività); la scheda si ricarica finché non finisce. */
const inCorso = (s: SenzaRiferimentoTextor) => s.lavoro?.stato === 'in coda' || s.lavoro?.stato === 'in corso'
let controllo: ReturnType<typeof setTimeout> | undefined
async function aggiornaRiferimenti(s: SenzaRiferimentoTextor) {
  lavoro.value = 'riferimenti'; riferimentiDi.value = s.fonte.slug; errore.value = ''; fatto.value = ''
  try {
    const r = await post<{ task: string; esito?: { passi_aggiornati?: number } }>('textor/riferimenti/', { fonte: s.fonte.slug })
    fatto.value = r.esito ? `Riferimenti aggiornati: ${r.esito.passi_aggiornati ?? 0} passi di «${s.fonte.titolo}».`
      : `Aggiornamento dei riferimenti di «${s.fonte.titolo}» avviato: si segue nelle Attività, la scheda si aggiorna da sola.`
    await carica()
    if (!r.esito) segui(s.fonte.slug)
  } catch (e) { errore.value = (e as Error).message } finally { lavoro.value = '' }
}
function segui(slug: string, volte = 0) {
  clearTimeout(controllo)
  controllo = setTimeout(async () => {
    await carica(false, true)
    const s = dati.value?.senza_riferimento?.find(x => x.fonte.slug === slug)
    if (s && inCorso(s) && volte < 90) segui(slug, volte + 1)
    else if (!s) fatto.value = 'Riferimenti aggiornati: le candidate si possono scegliere.'
  }, 4000)
}
onUnmounted(() => clearTimeout(controllo))
async function caricaInvii() {
  try { invii.value = (await get<{ risultati: InvioTextor[] }>('textor/invii/')).risultati } catch (e) { errore.value = (e as Error).message }
  inviiCaricati.value = true
}
onMounted(() => { void carica(); void caricaInvii() })
let attesa: ReturnType<typeof setTimeout> | undefined
watch(() => [filtri.origini.join(), filtri.fonte], () => { chiudi(); void carica() })
watch(() => filtri.q, () => { clearTimeout(attesa); attesa = setTimeout(() => { chiudi(); void carica() }, 300) })

function origine(o: OrigineTextor) {
  filtri.origini = filtri.origini.includes(o) ? filtri.origini.filter(x => x !== o) : [...filtri.origini, o]
}
function scegli(k: string) {
  const s = new Set(scelte.value)
  if (s.has(k)) s.delete(k); else s.add(k)
  scelte.value = s
  chiudi()
}
function scegliTutte() {
  scelte.value = tutteScelte.value ? new Set() : new Set(inviabili.value.map(r => r.chiave))
  chiudi()
}
function chiudi() { anteprima.value = null; scelta.value = null; controllato.value = false }

async function vedi(cosa: 'scelte' | 'filtri') {
  const p = parametri()
  scelta.value = cosa === 'scelte' ? { voci: [...scelte.value] }
    : { filtri: Object.fromEntries(Object.entries(p).filter(([, v]) => v)) }
  lavoro.value = 'anteprima'; errore.value = ''; fatto.value = ''; controllato.value = false; anteprima.value = null
  try { anteprima.value = await post<AnteprimaTextor>('textor/anteprima/', scelta.value) }
  catch (e) { errore.value = (e as Error).message; scelta.value = null } finally { lavoro.value = '' }
}
async function invia() {
  if (!anteprima.value || !scelta.value || !controllato.value) return
  lavoro.value = 'invio'; errore.value = ''; fatto.value = ''
  try {
    const r = await post<{ invii: InvioTextor[] }>('textor/invia/', { ...scelta.value, conferma: anteprima.value.impronta })
    const arrivati = r.invii.filter(i => i.stato === 'inviato').length
    fatto.value = arrivati === r.invii.length ? `Inviate a Textor ${r.invii.length === 1 ? 'una proposta' : `${r.invii.length} proposte`}.`
      : `${arrivati} di ${r.invii.length} proposte arrivate a Textor: le altre si possono riprovare dall'elenco degli invii.`
    chiudi(); await Promise.all([carica(), caricaInvii()])
  } catch (e) {
    errore.value = (e as Error).message
    if ((e as { status?: number }).status === 409) anteprima.value = null      // va rifatta: si rivede prima di confermare
  } finally { lavoro.value = '' }
}
async function conferma() {
  const c = chiedi.value
  if (!c) return
  lavoro.value = c.invio.id; errore.value = ''; fatto.value = ''
  try {
    if (c.azione === 'riprova') {
      const i = await post<InvioTextor>(`textor/invii/${c.invio.id}/`, {})
      fatto.value = i.stato === 'inviato' ? `Proposta ${i.id_esterno} arrivata a Textor.` : `Proposta ${i.id_esterno}: ${i.messaggio}`
    } else {
      await elimina(`textor/invii/${c.invio.id}/`)
      fatto.value = `Invio annullato: le sue voci sono di nuovo tra quelle da inviare.`
      void carica()
    }
    await caricaInvii()
  } catch (e) { errore.value = (e as Error).message } finally { lavoro.value = ''; chiedi.value = null }
}
async function aggiornaStato() {
  lavoro.value = 'stato'; errore.value = ''; fatto.value = ''
  try {
    const r = await post<StatoLettoTextor>('textor/stato/', {})
    fatto.value = !r.letti && !r.non_trovati ? 'Nessuna proposta in attesa di un esito.'
      : `Lette ${r.letti} proposte: ${r.cambiate} voci con un esito nuovo, ${r.applicate} applicate`
        + (r.reimportate.length ? `; reimportazione avviata per ${r.reimportate.join(', ')}` : '')
        + (r.non_trovati ? `; ${r.non_trovati} non trovate nella risposta di Textor` : '') + '.'
    await caricaInvii()
  } catch (e) { errore.value = (e as Error).message } finally { lavoro.value = '' }
}
</script>

<template>
  <section class="card verso-textor" aria-labelledby="verso-textor-titolo">
    <h2 id="verso-textor-titolo"><Send :size="18" aria-hidden="true" /> Proposte verso Textor</h2>
    <p class="muted">Ciò che il portale ha deciso sulle edizioni di Textor (marcature accettate, nomi convalidati o corretti, date,
      voci dell'indice, identificazioni con Wikidata, segnalazioni) si può proporre ai curatori di Textor, che decidono se applicarlo. Si sceglie che cosa
      inviare, si controlla l'anteprima e si conferma: nulla parte da solo.</p>
    <p v-if="dati && !dati.chiave" class="avviso" role="note">Manca la chiave di Textor: si vedono le candidate e l'anteprima,
      ma per inviare va inserita in <RouterLink :to="{ query: { scheda: 'moduli', modulo: 'connector/textor' } }">Moduli → textor</RouterLink>.</p>
    <div v-for="s in dati?.senza_riferimento ?? []" :key="s.versione" class="avviso riferimenti" role="note">
      <p><strong>{{ s.fonte.titolo }}</strong>: {{ s.passi === 1 ? 'un passo è stato importato' : `${s.passi} passi sono stati importati` }}
        prima che il portale conservasse il riferimento DTS del passo in Textor. Senza, le citazioni, i nomi e le date di
        questa fonte non si possono scegliere né inviare: Textor non saprebbe dove applicarli.</p>
      <div class="barra">
        <button type="button" :disabled="lavoro === 'riferimenti' || inCorso(s)"
                :aria-busy="inCorso(s) || (lavoro === 'riferimenti' && riferimentiDi === s.fonte.slug)" @click="aggiornaRiferimenti(s)">Aggiorna i riferimenti dei passi</button>
        <span v-if="inCorso(s)" class="small" aria-live="polite">In corso, nelle Attività…</span>
        <span v-else-if="s.lavoro" class="small">Ultimo tentativo {{ data(s.lavoro.il) }}: {{ s.lavoro.stato === 'finita' ? s.lavoro.esito : s.lavoro.stato }}</span>
      </div>
      <p v-if="s.lavoro?.stato === 'finita'" class="small">Se dopo l'aggiornamento restano passi senza riferimento, l'originale
        conservato si legge oggi in un altro modo e la versione va rielaborata:
        <code>docker compose exec web python manage.py rielabora_versione --fonte {{ s.fonte.slug }}</code></p>
    </div>
    <p v-if="errore" class="error" role="alert">{{ errore }}</p>
    <p v-if="fatto" class="fatto" role="status">{{ fatto }}</p>

    <h3>Da inviare</h3>
    <div class="filtri">
      <div class="origini" role="group" aria-label="Che cosa">
        <button v-for="(o, k) in ORIGINI" :key="k" type="button" class="chip" :aria-pressed="filtri.origini.includes(k)"
                :title="o.spiega" @click="origine(k)">{{ o.nome }} <span class="n">{{ dati?.per_origine[k] ?? '…' }}</span></button>
      </div>
      <label>Fonte <select v-model="filtri.fonte">
        <option value="">tutte</option>
        <option v-for="f in dati?.fonti ?? []" :key="f.id" :value="f.id">{{ f.titolo }} ({{ f.candidate }})</option>
      </select></label>
      <label>Cerca <input v-model="filtri.q" type="search" :aria-busy="carico && !altreInArrivo && !!filtri.q" placeholder="nome, testo, scheda" /></label>
    </div>

    <p v-if="carico && !righe.length" ><Rotella testo="Carico le candidate…" /></p>
    <p v-else-if="dati && !dati.totale" class="muted">Nulla da inviare<template v-if="filtri.origini.length || filtri.fonte !== '' || filtri.q"> con questi filtri</template>.
      <template v-if="!dati.fonti_textor"> Nessuna fonte di Textor è in uso.</template></p>
    <div v-else-if="dati" class="attende" :aria-busy="carico && !altreInArrivo">
      <div class="barra">
        <label class="spunta"><input type="checkbox" :checked="tutteScelte" :disabled="!inviabili.length" @change="scegliTutte" />
          tutte quelle mostrate</label>
        <span class="muted">{{ scelte.size }} scelte · {{ dati.totale }} con questi filtri</span>
        <button type="button" :disabled="!scelte.size || lavoro === 'anteprima'" :aria-busy="lavoro === 'anteprima' && !!scelta?.voci" @click="vedi('scelte')">Anteprima delle scelte</button>
        <button type="button" class="secondary" :disabled="lavoro === 'anteprima'" :aria-busy="lavoro === 'anteprima' && !!scelta?.filtri" @click="vedi('filtri')">Anteprima di tutte le {{ dati.totale }} dei filtri</button>
      </div>
      <ul class="candidate">
        <li v-for="r in righe" :key="r.chiave" :class="{ esclusa: !r.voce }">
          <input :id="`c-${r.chiave}`" type="checkbox" :checked="scelte.has(r.chiave)" :disabled="!r.voce" @change="scegli(r.chiave)" />
          <div>
            <label :for="`c-${r.chiave}`" class="titolo"><strong>{{ r.descrizione }}</strong></label>
            <span v-if="r.tipo" class="tag">{{ TIPO[r.tipo] }}</span>
            <p class="muted small">{{ ORIGINI[r.origine].nome }} · {{ r.fonte.titolo }} · {{ r.edizione }}<template
              v-if="r.voce"> · rif. {{ r.voce.ref }}</template></p>
            <p v-if="r.passo" class="passo">{{ r.passo.prima }}<mark>{{ r.passo.tratto }}</mark>{{ r.passo.dopo }}</p>
            <p v-if="r.motivo" class="muted small">Non si invia: {{ r.motivo }}.</p>
            <details v-if="r.voce"><summary class="small">La voce</summary><pre>{{ JSON.stringify(r.voce, null, 2) }}</pre></details>
          </div>
        </li>
      </ul>
      <button v-if="righe.length < dati.totale" type="button" class="secondary" :disabled="carico" :aria-busy="carico && altreInArrivo" @click="carica(true)">
        Altre {{ Math.min(PAGINA, dati.totale - righe.length) }}</button>
    </div>

    <p v-if="lavoro === 'anteprima'" ><Rotella testo="Preparo l'anteprima e controllo il testo su Textor (DTS)…" /></p>
    <section v-if="anteprima" class="anteprima" aria-labelledby="anteprima-titolo">
      <h3 id="anteprima-titolo">Anteprima: {{ anteprima.voci }} voci in {{ proposte === 1 ? 'una proposta' : `${proposte} proposte` }}</h3>
      <p class="muted small">Le richieste esatte che partirebbero, una per edizione. Le marcature del primo testo di
        ogni edizione si controllano sul TEI che Textor pubblica (DTS, che espone solo quello).</p>
      <article v-for="r in anteprima.richieste" :key="r.corpo.id" class="richiesta">
        <h4>{{ r.edizione }} <code>{{ r.corpo.id }}</code></h4>
        <ul>
          <li v-for="v in r.voci" :key="v.chiave">{{ v.descrizione }}
            <span v-if="v.controllo" class="tag" :class="ESITO_DTS[v.controllo.esito]" :title="v.controllo.perche">DTS: {{ v.controllo.esito }}</span></li>
        </ul>
        <details><summary class="small">La richiesta (JSON)</summary><pre>{{ JSON.stringify(r.corpo, null, 2) }}</pre></details>
      </article>
      <template v-if="anteprima.escluse.length">
        <h4>Non partono ({{ anteprima.escluse.length }})</h4>
        <ul class="escluse"><li v-for="e in anteprima.escluse" :key="e.chiave">{{ e.descrizione }}: <span class="muted">{{ e.motivo }}</span></li></ul>
      </template>
      <div v-if="anteprima.voci" class="conferma">
        <label class="spunta"><input v-model="controllato" type="checkbox" :disabled="!anteprima.chiave" />
          Ho controllato: inviare a Textor {{ anteprima.voci }} voci in {{ proposte === 1 ? 'una proposta' : `${proposte} proposte` }}</label>
        <button type="button" :disabled="!controllato || !anteprima.chiave || lavoro === 'invio'" :aria-busy="lavoro === 'invio'" @click="invia">Invia a Textor</button>
        <button type="button" class="secondary" @click="chiudi">Annulla</button>
        <p v-if="!anteprima.chiave" class="muted small">Senza la chiave di Textor non si può inviare.</p>
      </div>
      <p v-else class="muted">Nessuna voce da inviare. <button type="button" class="secondary" @click="chiudi">Chiudi</button></p>
    </section>

    <h3>Inviate</h3>
    <div class="barra">
      <button type="button" class="secondary" :disabled="lavoro === 'stato' || !invii.length" :aria-busy="lavoro === 'stato'" @click="aggiornaStato">Leggi l'esito da Textor</button>
      <span class="muted small">Si legge anche da solo ogni notte; una voce applicata fa reimportare l'edizione.</span>
    </div>
    <p v-if="!inviiCaricati"><Rotella testo="Carico gli invii…" /></p>
    <p v-else-if="!invii.length" class="muted">Nessun invio.</p>
    <ul v-else class="invii">
      <li v-for="i in invii" :key="i.id">
        <details>
          <summary>
            <span class="tag" :class="STATO_INVIO[i.stato]">{{ i.stato_nome }}</span>
            <strong>{{ i.edizione }}</strong> <code>{{ i.id_esterno }}</code>
            <span class="muted small"> · {{ i.voci.length }} voci · {{ data(i.inviato_il ?? i.creato_il) }}<template
              v-if="i.inviato_da"> · {{ i.inviato_da }}</template></span>
            <span class="esiti"><span v-for="(n, e) in i.esiti" :key="e" class="tag" :class="ESITO_VOCE[e] ?? 'attenzione'">{{ e }} {{ n }}</span></span>
          </summary>
          <p v-if="i.messaggio" class="small" :class="{ error: i.stato !== 'inviato' }">{{ i.messaggio }}</p>
          <p class="muted small">Tentativi: {{ i.tentativi }}<template v-if="i.id_textor"> · numero su Textor {{ i.id_textor }}</template><template
            v-if="i.stato_letto_il"> · esito letto il {{ data(i.stato_letto_il) }}</template><template
            v-if="i.chiusa"> · chiusa dai curatori</template></p>
          <ol class="voci" start="0">
            <li v-for="v in i.voci" :key="v.posizione">{{ v.descrizione }} <span class="tag" :class="ESITO_VOCE[v.esito] ?? 'attenzione'">{{ v.esito_nome || 'da leggere' }}</span>
              <span v-if="v.decisa_il" class="muted small"> · decisa il {{ giorno(v.decisa_il) }}</span>
              <span v-if="v.modificata" class="muted small"> · modificata dai curatori</span>
              <span v-if="v.nota_textor" class="muted small"> · Textor: «{{ v.nota_textor }}»</span></li>
          </ol>
          <details><summary class="small">La richiesta inviata (JSON)</summary><pre>{{ JSON.stringify(i.richiesta, null, 2) }}</pre></details>
          <div v-if="i.stato !== 'inviato'" class="barra">
            <template v-if="chiedi?.invio.id === i.id">
              <span>{{ chiedi.azione === 'riprova' ? `Inviare di nuovo a Textor la proposta ${i.id_esterno} (${i.voci.length} voci, stesso identificativo)?`
                : `Annullare l'invio ${i.id_esterno}? Le sue voci tornano tra quelle da inviare.` }}</span>
              <button type="button" :disabled="lavoro === i.id" :aria-busy="lavoro === i.id" @click="conferma">{{ chiedi.azione === 'riprova' ? 'Sì, invia di nuovo' : 'Sì, annulla l\'invio' }}</button>
              <button type="button" class="secondary" @click="chiedi = null">No</button>
            </template>
            <template v-else>
              <button type="button" @click="chiedi = { azione: 'riprova', invio: i }">Riprova</button>
              <button type="button" class="secondary" @click="chiedi = { azione: 'annulla', invio: i }">Annulla l'invio</button>
            </template>
          </div>
        </details>
      </li>
    </ul>
  </section>
</template>

<style scoped>
.verso-textor h2 { display: flex; align-items: center; gap: .4rem; }
.avviso { background: var(--warn-bg); color: var(--warn); padding: .5rem .75rem; border-radius: var(--radius); }
.riferimenti p { margin: .2rem 0; }
.riferimenti code { color: var(--ink); }
.fatto { background: var(--ok-bg); color: var(--ok); padding: .5rem .75rem; border-radius: var(--radius); }
.filtri { display: flex; flex-wrap: wrap; gap: .6rem 1rem; align-items: center; margin-bottom: .6rem; }
.origini { display: flex; flex-wrap: wrap; gap: .35rem; }
.chip { border: 1px solid var(--line); background: var(--surface); border-radius: 999px; padding: .2rem .7rem; font: inherit; cursor: pointer; color: var(--ink); }
.chip[aria-pressed="true"] { background: var(--highlight); border-color: var(--rubric); }
.chip .n { color: var(--muted); font-size: .85em; }
.barra { display: flex; flex-wrap: wrap; gap: .5rem 1rem; align-items: center; margin: .5rem 0; }
.candidate, .invii { list-style: none; padding: 0; margin: 0 0 .6rem; }
.candidate li { display: flex; align-items: flex-start; gap: .6rem; padding: .5rem 0; border-top: 1px solid var(--line); }
.candidate li > input { margin-top: .3rem; }
.candidate .titolo { display: inline; color: var(--ink); font-size: 1rem; margin-right: .4rem; }
.spunta { flex-direction: row; align-items: center; gap: .4rem; color: var(--ink); font-size: .95rem; }
.candidate li.esclusa { opacity: .7; }
.candidate p { margin: .15rem 0; }
.passo { font-family: var(--serif, serif); }
.passo mark { background: var(--highlight); padding: 0 .1rem; }
.invii > li { border-top: 1px solid var(--line); padding: .4rem 0; }
.invii summary { cursor: pointer; }
.esiti { display: inline-flex; gap: .25rem; margin-left: .4rem; }
.anteprima { border: 2px solid var(--rubric); border-radius: var(--radius); padding: .75rem 1rem; margin: 1rem 0; }
.richiesta { border-top: 1px solid var(--line); padding-top: .4rem; }
.conferma { display: flex; flex-wrap: wrap; gap: .5rem 1rem; align-items: center; margin-top: .75rem; }
pre { max-height: 18rem; overflow: auto; background: var(--highlight); padding: .5rem; font-size: .8rem; white-space: pre-wrap; }
.small { font-size: .85rem; }
</style>
