<!-- Registro delle attività (REQ-UI-31), scheda «Attività» dell'Amministrazione: tutto ciò che è in coda, in corso,
     senza notizie o finito, con filtri per stato e tipo e i conteggi; ogni lavoro in coda o in corso si ferma dalla sua
     riga, e «Ferma tutto» svuota la coda e ferma tutto, annullando le modifiche in corso. Le conseguenze si leggono
     prima di confermare (Norman 1983, doi:10.1145/2163.358092); poter fermare è un controllo che l'utente deve avere
     (Nielsen e Molich 1990, doi:10.1145/97243.97281).
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later -->
<script setup lang="ts">
import { CircleStop, RotateCw } from 'lucide-vue-next'
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { get, type Attivita, type RegistroAttivita } from '../api'
import { durata, fermaTutto, interrompiAttivita } from '../attivita'
import { numero } from '../fonti'
import { quando } from '../notifiche'
import Rotella from './Rotella.vue'
import AvanzamentoLavoro from './AvanzamentoLavoro.vue'

const STATI = [
  { id: 'attive', nome: 'Attive' }, { id: 'in corso', nome: 'In corso' }, { id: 'in coda', nome: 'In coda' },
  { id: 'senza notizie', nome: 'Senza notizie' }, { id: 'finita', nome: 'Finite' }, { id: 'interrotta', nome: 'Interrotte' },
  { id: 'errore', nome: 'Errori' }, { id: 'tutte', nome: 'Tutte' },
] as const
const OGNI_MS = 5000

const stato = ref<string>('attive')
const tipo = ref('')
const pagina = ref(1)
const dati = ref<RegistroAttivita | null>(null)
const errore = ref('')
const esito = ref('')
const conferma = ref(false)
const occupato = ref(false)
let timer: ReturnType<typeof setInterval> | undefined

const c = (k: string) => dati.value?.conti[k] ?? 0
const conto = (id: string) => id === 'attive' ? c('in corso') + c('in coda') + c('senza notizie')
  : id === 'tutte' ? Object.values(dati.value?.conti ?? {}).reduce((x, y) => x + y, 0) : c(id)
const daFermare = computed(() => conto('attive'))
const pagine = computed(() => dati.value ? Math.max(1, Math.ceil(dati.value.totale / dati.value.per_pagina)) : 1)
const parola = (a: Attivita) => a.senza_notizie ? 'senza notizie' : a.stato
const classe = (a: Attivita) => a.senza_notizie ? 'muto'
  : ({ 'in corso': 'attenzione', 'in coda': 'attenzione', finita: 'ok', errore: 'critico', interrotta: 'muto' } as Record<string, string>)[a.stato]

/** quello che gira in sottofondo ogni pochi secondi non si mostra: velerebbe l'elenco di continuo (REQ-UI-37) */
const caricando = ref(false)
const fermando = ref<number | null>(null)
let richiesta = 0
async function carica(inSottofondo = false) {
  const mia = ++richiesta
  if (!inSottofondo) caricando.value = true
  try {
    const r = await get<RegistroAttivita>('attivita/registro/', {
      stato: stato.value, ...(tipo.value ? { tipo: tipo.value } : {}), ...(pagina.value > 1 ? { pagina: String(pagina.value) } : {}),
    })
    if (mia !== richiesta) return
    dati.value = r
    errore.value = ''
  } catch (e) { if (mia === richiesta) errore.value = (e as Error).message }
  finally { if (mia === richiesta) caricando.value = false }
}
watch([stato, tipo], () => { pagina.value = 1; void carica() })
watch(pagina, () => void carica())
onMounted(() => { void carica(); timer = setInterval(() => { if (!document.hidden && !caricando.value) void carica(true) }, OGNI_MS) })
onBeforeUnmount(() => clearInterval(timer))

async function interrompi(a: Attivita) {
  errore.value = ''
  try { await interrompiAttivita(a); await carica() } catch (e) { errore.value = (e as Error).message }
}
async function fermaSubito(a: Attivita) {
  errore.value = ''; fermando.value = a.id
  try { await interrompiAttivita(a, true); await carica() } catch (e) { errore.value = (e as Error).message } finally { fermando.value = null }
}
async function fermaOgni() {
  conferma.value = false; occupato.value = true; errore.value = ''; esito.value = ''
  try {
    const r = await fermaTutto()
    esito.value = `Fatto: ${r.annullate_in_coda} in coda annullate, ${r.interrotte_in_corso} in corso interrotte, `
      + `${r.chiuse_senza_notizie} senza notizie chiuse${r.messaggi_tolti_dalla_coda ? `, ${r.messaggi_tolti_dalla_coda} lavori tolti dalla coda` : ''}.`
    await carica()
  } catch (e) { errore.value = (e as Error).message }
  finally { occupato.value = false }
}
</script>

<template>
  <section class="card registro-attivita" aria-labelledby="titolo-registro">
    <div class="testa">
      <h2 id="titolo-registro">Registro delle attività</h2>
      <button type="button" class="secondary piccolo" :disabled="caricando" :aria-busy="caricando" @click="carica()"><RotateCw :size="15" aria-hidden="true" /> Aggiorna</button>
    </div>
    <p class="muted">Ogni lavoro del portale: importazioni (con i controlli sull'intera base, che ne sono l'ultima fase),
      arricchimenti, controlli, reti, eliminazioni. Uno in coda o in corso si ferma dalla sua riga: in coda non parte, in
      corso si interrompe e le modifiche ancora in corso si annullano. «Senza notizie» sono lavori fermati da un riavvio:
      fermarli chiude la voce.</p>

    <div class="filtri">
      <div class="stati" role="group" aria-label="Stato">
        <button v-for="s in STATI" :key="s.id" type="button" class="chip" :aria-pressed="stato === s.id" @click="stato = s.id">
          {{ s.nome }} <span class="n">{{ numero(conto(s.id)) }}</span></button>
      </div>
      <label>Tipo <select v-model="tipo">
        <option value="">tutti</option>
        <option v-for="(n, t) in dati?.tipi ?? {}" :key="t" :value="t">{{ t }} ({{ n }})</option>
      </select></label>
    </div>

    <div v-if="daFermare" class="reset">
      <p v-if="conferma" class="conferma" role="group" aria-label="Conferma di «Ferma tutto»">
        Fermare tutto? {{ c('in coda') }} in coda non partiranno, {{ c('in corso') }} in corso si interrompono annullando le
        modifiche ancora in corso, {{ c('senza notizie') }} senza notizie si chiudono; la coda si svuota.
        <button type="button" class="critico" @click="fermaOgni">Sì, ferma tutto</button>
        <button type="button" class="secondary" @click="conferma = false">No</button>
      </p>
      <button v-else type="button" class="critico" :disabled="occupato" :aria-busy="occupato" @click="conferma = true">
        <CircleStop :size="16" aria-hidden="true" /> Ferma tutto ({{ daFermare }})</button>
    </div>
    <p v-if="esito" class="ok" role="status">{{ esito }}</p>
    <p v-if="errore" class="error" role="alert">{{ errore }}</p>

    <p v-if="!dati && caricando"><Rotella testo="Carico il registro…" /></p>
    <div class="attende" :aria-busy="caricando && !!dati">
    <p v-if="dati && !dati.attivita.length" class="muted vuoto">Nessuna attività{{ stato === 'tutte' ? '' : ` con stato «${STATI.find(s => s.id === stato)?.nome.toLowerCase()}»` }}.</p>
    <ul v-else-if="dati" class="voci">
      <li v-for="a in dati.attivita" :key="a.id">
        <div class="riga">
          <span class="tag" :class="classe(a)">{{ parola(a) }}</span>
          <span class="titolo"><RouterLink v-if="a.collegamento" :to="a.collegamento">{{ a.titolo }}</RouterLink><template v-else>{{ a.titolo }}</template></span>
          <span class="muted dettagli">{{ a.tipo }} · {{ quando(a.creata_il) }}<template v-if="a.stato !== 'in coda'"> · {{ durata(a) }}</template>
            · {{ a.avviata_da ?? 'automatica' }}</span>
        </div>
        <p v-if="a.esito" class="esito">{{ a.esito }}</p>
        <AvanzamentoLavoro v-if="a.interrompibile" :avanzamento="a.avanzamento" interrompibile :in-coda="a.stato === 'in coda'"
                           @interrompi="interrompi(a)" />
        <button v-if="a.interrompibile && a.avanzamento?.interruzione_chiesta" type="button" class="secondary piccolo subito"
                :disabled="fermando === a.id" :aria-busy="fermando === a.id" @click="fermaSubito(a)">Ferma subito, senza aspettare</button>
      </li>
    </ul>
    </div>
    <nav v-if="pagine > 1" class="pagine" aria-label="Pagine del registro">
      <button type="button" class="secondary piccolo" :disabled="pagina <= 1" @click="pagina--">Più recenti</button>
      <span class="muted">pagina {{ pagina }} di {{ pagine }}</span>
      <button type="button" class="secondary piccolo" :disabled="pagina >= pagine" @click="pagina++">Meno recenti</button>
    </nav>
  </section>
</template>

<style scoped>
.testa { display: flex; justify-content: space-between; align-items: center; gap: .5rem; }
.testa h2 { margin: 0; }
.piccolo { min-height: 0; padding: .2rem .55rem; font-size: .82rem; display: inline-flex; gap: .3rem; align-items: center; }
.filtri { display: flex; flex-wrap: wrap; gap: .6rem 1rem; align-items: center; margin: .6rem 0; }
.stati { display: flex; flex-wrap: wrap; gap: .3rem; }
.chip { min-height: 0; padding: .2rem .6rem; border-radius: 999px; font-size: .85rem; background: var(--surface); color: var(--ink);
  border: 1px solid var(--line); }
.chip[aria-pressed='true'] { background: var(--ink); color: var(--surface); border-color: var(--ink); }
.chip .n { font-family: var(--font-data); opacity: .75; margin-left: .2rem; }
.reset { margin: .4rem 0 .6rem; }
.conferma { display: flex; flex-wrap: wrap; align-items: center; gap: .4rem; margin: 0; max-width: none; }
.critico { background: var(--crit); color: #fff; border-color: var(--crit); display: inline-flex; gap: .3rem; align-items: center; }
.voci { list-style: none; margin: 0; padding: 0; }
.voci li { padding: .55rem 0; border-top: 1px solid var(--line); max-width: none; }
.riga { display: flex; flex-wrap: wrap; gap: .3rem .6rem; align-items: baseline; }
.titolo { font-weight: 600; }
.dettagli { font-size: .82rem; }
.esito { margin: .2rem 0 0; font-size: .85rem; max-width: none; }
.subito { margin-top: .3rem; }
.pagine { display: flex; gap: .6rem; align-items: center; margin-top: .6rem; }
.ok { color: var(--ok); }
.vuoto { margin-top: .6rem; }
</style>
