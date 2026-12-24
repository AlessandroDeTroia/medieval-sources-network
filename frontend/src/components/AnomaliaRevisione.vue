<!-- Un'anomalia nella revisione (REQ-UI-34, REQ-VAL-G9): che cosa ha trovato il controllo, che cosa indica (una
     scheda, una coppia, un documento…), le segnalazioni degli studiosi e la decisione. Le scelte possibili sono quelle
     che hanno senso per quell'anomalia, e ciascuna dice prima che cosa farà ai dati (feedforward: Vermeulen et al.
     2013, doi:10.1145/2470654.2466255); si decide sul posto, senza cambiare vista, con la motivazione.
     Gli amministratori decidono, chi ha un account segnala (REQ-VAL-G5).
     In elenco è una riga compatta con la casella per sceglierla insieme ad altre (REQ-UI-35); il dettaglio si apre
     a richiesta.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later -->
<script setup lang="ts">
import { Check, CornerDownLeft, Flag, FlagOff, Info, OctagonAlert, TriangleAlert, X } from 'lucide-vue-next'
import { computed, reactive, ref, type Component } from 'vue'
import { etichettaDecisione, post, type Anomaly, type GruppoAttestazioni } from '../api'
import { usaAttesa } from '../attesa'
import { sessione } from '../sessione'
import EffettoCorrezione from './EffettoCorrezione.vue'
import GruppiAttestazioni from './GruppiAttestazioni.vue'
import IconaAzione from './IconaAzione.vue'

const props = defineProps<{
  anomalia: Anomaly; puoDecidere: boolean; puoSegnalare: boolean; bloccoSegnala?: string
  /** casella per la scelta di molte insieme (REQ-UI-35); assente = niente casella */
  scelta?: boolean
  /** scelta perché è scelto il suo gruppo intero: la casella è spuntata e non si toglie da sola */
  sceltaDalGruppo?: boolean
  /** dettaglio aperto all'inizio */
  aperta?: boolean
}>()
const emit = defineEmits<{ cambiata: [Anomaly]; scegli: [boolean, MouseEvent] }>()
const dettaglio = ref(props.aperta ?? false)

const GRAVITA: Record<string, Component> = { alta: OctagonAlert, media: TriangleAlert, bassa: Info }
const a = computed(() => props.anomalia)
const mia = computed(() => a.value.segnalazioni?.find(x => x.autore === sessione.value.utente))
const scelte = computed(() => a.value.scelte ?? [])
const rivista = computed(() => a.value.decision_status !== 'automatica, non rivista')
/** la scelta aperta: il modulo con l'effetto e la motivazione */
const aperta = ref<string | null>(null)
const form = reactive({ reason: '' })
const errore = ref('')
/** dopo «va bene»: le altre anomalie che tengono ancora fuori lo stesso dato (REQ-VAL-D7) */
const trattenuto = ref<string[]>([])
const attesa = usaAttesa()
/** i gruppi di attestazioni di una scheda che forse riunisce più persone (REQ-VAL-22) */
const gruppi = computed(() => (a.value.rule === 'arco_oltre_una_vita' || a.value.rule === 'attestazioni_separate')
  ? (a.value.evidence.gruppi as GruppoAttestazioni[] | undefined) ?? [] : [])
/** dopo aver unito o diviso si può vedere quanto cambia la rete */
const corretta = computed(() => rivista.value && ((a.value.decision === 'unire' && !!a.value.evidence.unione)
  || (a.value.decision === 'dividere' && !!a.value.evidence.divisione)))
const nuove = computed(() => (a.value.evidence.divisione as { nuove: { scheda: number; etichetta: string }[] } | undefined)?.nuove ?? [])
/** le schede e i passi da guardare prima di decidere, dai controlli di coerenza (REQ-VAL-21) */
const collegate = computed(() => (a.value.evidence.collegate as { scheda: number; etichetta: string }[] | undefined) ?? [])
const passi = computed(() => (a.value.evidence.passi as { versione: number; documento: number; titolo: string }[] | undefined) ?? [])
/** era già stata decisa, ma intanto la fonte ha cambiato la data: la decisione non vale più da sé (REQ-AGG-05) */
const decisaPrima = computed(() => a.value.evidence.decisa_prima as
  { decisione: string; motivo: string; da: string | null; data_prima: (string | null)[]; data_ora: (string | null)[] } | undefined)
const periodo = (d: (string | null)[]) => [...new Set(d.filter(Boolean))].join(' – ') || 'senza data'
const effettoDi = (d: string) => scelte.value.find(s => s.decisione === d)?.effetto ?? ''
const parola = (d: string) => { const e = etichettaDecisione(d); return e.charAt(0).toUpperCase() + e.slice(1) }

function apri(d: string, motivo = '') {
  dettaglio.value = true
  aperta.value = aperta.value === d && !motivo ? null : d
  form.reason = motivo || (!props.puoDecidere && mia.value?.decision === d ? mia.value.reason : '')
  errore.value = ''
}
async function conferma() {
  if (!aperta.value) return
  errore.value = ''
  try {
    const azione = props.puoDecidere ? 'decide' : 'segnala'
    const r = await attesa.durante('conferma', () => post<Anomaly>(`anomalie/${a.value.id}/${azione}/`, { decision: aperta.value, reason: form.reason }))
    aperta.value = null
    trattenuto.value = r.effetto?.trattenuto_da ?? []
    emit('cambiata', r)
  } catch (e) { errore.value = (e as Error).message }
}
async function ritira() {
  try { emit('cambiata', await attesa.durante('ritira', () => post<Anomaly>(`anomalie/${a.value.id}/segnala/`, { ritira: true }))) }
  catch (e) { errore.value = (e as Error).message }
}
const quando = (s: string) => new Date(s).toLocaleString('it-IT', { dateStyle: 'short', timeStyle: 'short' })
</script>

<template>
  <li class="anomalia" :class="{ rivista, spuntata: scelta || sceltaDalGruppo, aperta: dettaglio }">
    <div class="testa">
      <input v-if="scelta !== undefined" type="checkbox" class="casella" :checked="scelta || sceltaDalGruppo"
             :disabled="sceltaDalGruppo" :aria-label="`Scegli l'anomalia ${a.code}`"
             @click="emit('scegli', ($event.target as HTMLInputElement).checked, $event)" />
      <span class="tag gravita" :class="a.severity"><component :is="GRAVITA[a.severity] ?? Info" :size="13" aria-hidden="true" /> {{ a.severity }}</span>
      <button type="button" class="messaggio" :aria-expanded="dettaglio" @click="dettaglio = !dettaglio">{{ a.message }}</button>
      <span v-if="a.segnalazioni?.length" class="tag" :title="`${a.segnalazioni.length} segnalazioni`"><Flag :size="12" aria-hidden="true" /> {{ a.segnalazioni.length }}</span>
      <span class="stato" :class="{ ok: rivista }">{{ rivista ? parola(a.decision) : 'da rivedere' }}</span>
    </div>
    <template v-if="dettaglio">
    <p class="dove muted">
      <code>{{ a.rule }}</code>
      <template v-if="a.oggetto?.tipo === 'scheda' || a.oggetto?.tipo === 'coppia'"> ·
        <template v-for="(id, i) in a.oggetto.ids" :key="id"><template v-if="i"> e </template><RouterLink :to="`/schede/${id}`">scheda {{ id }}</RouterLink></template>
      </template>
      <template v-else-if="a.oggetto?.tipo === 'documento' && a.version"> ·
        <RouterLink :to="{ name: 'lettore', params: { version: a.version }, query: { documento: String(a.oggetto.ids[0]) } }">documento nel lettore</RouterLink>
      </template>
      <template v-else-if="a.target"> · {{ a.target }}</template>
      <span v-if="a.ambito === 'portale'" class="tag">intera base</span>
      <span v-if="a.attiva === false" class="tag ok">non più rilevata</span>
    </p>

    <p v-if="collegate.length" class="dove collegate">Schede collegate:
      <template v-for="(c, i) in collegate" :key="c.scheda"><template v-if="i">, </template><RouterLink :to="`/schede/${c.scheda}`">{{ c.etichetta }}</RouterLink></template>
    </p>
    <p v-if="!rivista && decisaPrima" class="dove decisa-prima">Nella versione di prima era stato deciso <strong>{{ etichettaDecisione(decisaPrima.decisione) }}</strong><template
      v-if="decisaPrima.da"> da {{ decisaPrima.da }}</template><template v-if="decisaPrima.motivo">: «{{ decisaPrima.motivo }}»</template>. Intanto la fonte ha cambiato
      la data da {{ periodo(decisaPrima.data_prima) }} a {{ periodo(decisaPrima.data_ora) }}: va deciso di nuovo.</p>
    <p v-if="passi.length" class="dove passi">Da leggere:
      <template v-for="(p, i) in passi" :key="p.documento"><template v-if="i">, </template><RouterLink
        :to="{ name: 'lettore', params: { version: p.versione }, query: { documento: String(p.documento) } }">{{ p.titolo || 'documento' }}</RouterLink></template>
    </p>

    <GruppiAttestazioni v-if="gruppi.length > 1" :gruppi="gruppi" :isolate="Number(a.evidence.isolate ?? 0)" :postume="Number(a.evidence.postume ?? 0)" />

    <ul v-if="a.segnalazioni?.length" class="segnalazioni" :aria-label="`Segnalazioni sull'anomalia ${a.code}`">
      <li v-for="x in a.segnalazioni" :key="x.id">
        <Flag :size="12" aria-hidden="true" /> <strong>{{ x.autore }}</strong> propone <em>{{ etichettaDecisione(x.decision) }}</em>: «{{ x.reason }}»
        <span class="muted">{{ quando(x.aggiornata_il) }}</span>
        <IconaAzione v-if="puoDecidere && scelte.some(s => s.decisione === x.decision)" :icona="CornerDownLeft" variante="tenue"
                     :etichetta="`Decidi come propone ${x.autore}`" @click="apri(x.decision, `Come segnalato da ${x.autore}: ${x.reason}`)" />
      </li>
    </ul>

    <p v-if="rivista" class="decisione">
      <Check :size="14" aria-hidden="true" /> <strong>{{ parola(a.decision) }}</strong>
      <span class="muted"><template v-if="a.decisa_da"> · deciso da {{ a.decisa_da }}</template><template v-if="a.reason">: «{{ a.reason }}»</template></span>
    </p>

    <template v-if="corretta">
      <p v-if="a.decision === 'dividere'" class="dove">Schede nate dalla divisione:
        <template v-for="(n, i) in nuove" :key="n.scheda"><template v-if="i">, </template><RouterLink :to="`/schede/${n.scheda}`">{{ n.etichetta }}</RouterLink></template>
      </p>
      <EffettoCorrezione :key="`${a.decision}-${a.decided_at}`" :anomalia="a.id" />
    </template>

    <div v-if="puoDecidere || puoSegnalare" class="scelte" role="group" :aria-label="`${puoDecidere ? 'Decidi' : 'Segnala'} l'anomalia ${a.code}`">
      <span class="muted chi">{{ puoDecidere ? (rivista ? 'Cambia:' : 'Decidi:') : (mia ? 'La tua segnalazione:' : 'Segnala:') }}</span>
      <button v-for="s in scelte" :key="s.decisione" type="button" class="scelta"
              :class="{ premuta: aperta === s.decisione, attuale: (puoDecidere ? rivista && a.decision : mia?.decision) === s.decisione }"
              :aria-pressed="aperta === s.decisione" :title="s.effetto" @click="apri(s.decisione)">{{ parola(s.decisione) }}</button>
      <IconaAzione v-if="!puoDecidere && mia" :icona="FlagOff" variante="tenue" etichetta="Ritira la tua segnalazione" :occupato="attesa.di('ritira')" @click="ritira" />
    </div>
    <p v-else class="muted chi">
      <IconaAzione :icona="Flag" variante="tenue" :etichetta="`Segnala che cosa fare dell'anomalia ${a.code}`" :bloccato="bloccoSegnala" />
    </p>

    <form v-if="aperta" class="conferma" @submit.prevent="conferma">
      <p class="effetto"><strong>{{ parola(aperta) }}</strong>: {{ effettoDi(aperta) }}<template v-if="!puoDecidere">. Decide un amministratore.</template></p>
      <label>Motivazione (obbligatoria)<input v-model="form.reason" required /></label>
      <IconaAzione :icona="Check" tipo="submit" variante="primaria" :testo="puoDecidere ? 'Conferma' : 'Invia'" :disabilitato="attesa.qualcuna.value" :occupato="attesa.di('conferma')"
                   :etichetta="puoDecidere ? 'Conferma la decisione' : 'Invia la segnalazione agli amministratori'" />
      <IconaAzione :icona="X" etichetta="Annulla" @click="aperta = null" />
    </form>
    </template>
    <p v-if="trattenuto.length" class="muted trattenuto" role="status">Il dato resta fuori dalle reti: lo {{ trattenuto.length === 1 ? 'trattiene ancora l\'anomalia' : 'trattengono ancora le anomalie' }} {{ trattenuto.join(', ') }}.</p>
    <p v-if="errore" class="error" role="alert">{{ errore }}</p>
  </li>
</template>

<style scoped>
.anomalia { list-style: none; border-top: 1px solid var(--line); padding: .35rem .25rem; max-width: none; }
.anomalia.spuntata { background: var(--highlight); }
.anomalia.aperta { padding-bottom: .6rem; }
.anomalia.rivista .messaggio { color: var(--muted); }
.testa { display: flex; gap: .5rem; align-items: center; }
.casella { flex: none; width: 1.05rem; height: 1.05rem; margin: 0; }
.messaggio { flex: 1; min-width: 0; text-align: left; background: none; border: 0; padding: 0; color: inherit; font: inherit;
  cursor: pointer; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.anomalia.aperta .messaggio { white-space: normal; }
.stato { flex: none; font-size: .8rem; color: var(--muted); }
.stato.ok { color: var(--ok); }
.tag.gravita { display: inline-flex; align-items: center; gap: .25rem; flex: none; }
.dove { margin: .2rem 0 0; font-size: .85rem; display: flex; gap: .35rem; flex-wrap: wrap; align-items: baseline; }
.collegate, .passi { display: block; }
.segnalazioni { margin: .35rem 0 0; padding-left: 1rem; font-size: .85rem; }
.decisione { margin: .3rem 0 0; font-size: .9rem; color: var(--ok); }
.decisione .muted { color: var(--muted); }
.scelte { display: flex; gap: .35rem; align-items: center; flex-wrap: wrap; margin-top: .35rem; }
.chi { font-size: .85rem; margin: .3rem 0 0; }
.scelta { font-size: .85rem; padding: .15rem .7rem; border: 1px solid var(--line); border-radius: 999px; background: var(--surface); color: var(--ink); cursor: pointer; }
.scelta.attuale { border-color: var(--ok); color: var(--ok); background: var(--ok-bg); }
.scelta.premuta { background: var(--accent); border-color: var(--accent); color: var(--accent-ink); }
.conferma { display: flex; flex-wrap: wrap; gap: .5rem; align-items: end; margin-top: .4rem; padding: .5rem; background: var(--highlight); border-radius: var(--radius); }
.conferma .effetto { flex-basis: 100%; margin: 0; font-size: .9rem; }
.conferma label { flex: 1; min-width: 14rem; }
</style>
