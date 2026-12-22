<!-- La chiave per le proposte verso Textor (REQ-CON-12), solo per gli amministratori, dentro il connettore «textor»
     del pannello Moduli. È facoltativa: l'importazione delle fonti da Textor non la usa. Si inserisce come una password:
     salvata, è cifrata nel database e nessuno la rilegge per intero, nemmeno chi amministra; resta un indizio
     (inizio e ultime cifre) per riconoscerla. Si sostituisce, si toglie e si prova su Textor, che spiega i rifiuti.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later -->
<script setup lang="ts">
import { KeyRound } from 'lucide-vue-next'
import { onMounted, ref } from 'vue'
import { elimina, get, post } from '../api'
import Rotella from './Rotella.vue'

interface StatoChiave {
  servizio: string; cifratura: 'dedicata' | 'derivata'; configurata: boolean; leggibile?: boolean; indizio?: string
  salvata_da?: string | null; salvata_il?: string; verificata_il?: string | null
  esito_verifica?: '' | 'valida' | 'rifiutata' | 'non abilitata' | 'irraggiungibile' | 'errore' | 'illeggibile'
  messaggio_verifica?: string; avvisi?: string[]
}

const stato = ref<StatoChiave | null>(null)
const errore = ref('')
const nuova = ref('')
const avvisi = ref<string[]>([])
const lavoro = ref<'' | 'salvo' | 'verifico' | 'tolgo'>('')
const sostituisci = ref(false)
const confermaTogli = ref(false)
const fatto = ref('')

const ESITO: Record<string, string> = {
  valida: 'funziona', rifiutata: 'rifiutata (401)', 'non abilitata': 'non accettata (403)',
  irraggiungibile: 'Textor non risponde', errore: 'risposta inattesa', illeggibile: 'da reinserire',
}
const data = (s?: string | null) => s ? new Date(s).toLocaleString('it-IT', { dateStyle: 'medium', timeStyle: 'short' }) : ''

async function carica() {
  try { stato.value = await get<StatoChiave>('textor/chiave/'); errore.value = '' } catch (e) { errore.value = (e as Error).message }
}
onMounted(carica)

async function salva() {
  if (!nuova.value.trim() || lavoro.value) return
  lavoro.value = 'salvo'; errore.value = ''; fatto.value = ''
  try {
    const r = await post<StatoChiave>('textor/chiave/', { chiave: nuova.value })
    stato.value = r; avvisi.value = r.avvisi ?? []; sostituisci.value = false
    fatto.value = 'Chiave salvata, cifrata. Da qui in poi se ne vede solo l\'indizio.'
  } catch (e) { errore.value = (e as Error).message } finally { nuova.value = ''; lavoro.value = '' }   // la chiave non resta nel campo
}
async function verifica() {
  lavoro.value = 'verifico'; errore.value = ''; fatto.value = ''
  try { stato.value = await post<StatoChiave>('textor/chiave/verifica/', {}) } catch (e) { errore.value = (e as Error).message } finally { lavoro.value = '' }
}
async function togli() {
  lavoro.value = 'tolgo'; errore.value = ''; fatto.value = ''
  try { await elimina('textor/chiave/'); await carica(); avvisi.value = []; fatto.value = 'Chiave tolta.' }
  catch (e) { errore.value = (e as Error).message } finally { lavoro.value = ''; confermaTogli.value = false }
}
</script>

<template>
  <section class="textor-chiave" aria-labelledby="textor-chiave-titolo">
    <h4 id="textor-chiave-titolo"><KeyRound :size="15" aria-hidden="true" /> Chiave per le proposte <span class="tag">facoltativa</span></h4>
    <p class="muted">L'importazione delle fonti da Textor non la usa. Serve per proporre a Textor marcature e suggerimenti:
      Textor le accetta solo dai sistemi con una chiave, che si chiede alla redazione di CESURA. Si inserisce qui come una password: viene cifrata nel database e <strong>nessuno può
      rileggerla per intero</strong>, nemmeno chi amministra. Per cambiarla se ne inserisce una nuova. Le proposte si
      scelgono e si inviano in <RouterLink :to="{ query: { scheda: 'textor' } }">Verso Textor</RouterLink>.</p>

    <p v-if="!stato && !errore" ><Rotella testo="Carico…" /></p>
    <template v-if="stato">
      <dl class="stato">
        <dt>Chiave</dt>
        <dd v-if="stato.configurata"><code>{{ stato.indizio }}</code>
          <span class="muted"> · salvata<template v-if="stato.salvata_da"> da {{ stato.salvata_da }}</template> il {{ data(stato.salvata_il) }}</span></dd>
        <dd v-else>nessuna</dd>
        <template v-if="stato.configurata">
          <dt>Verifica</dt>
          <dd v-if="stato.esito_verifica"><span class="esito" :class="stato.esito_verifica === 'valida' ? 'buono' : 'cattivo'">{{ ESITO[stato.esito_verifica] ?? stato.esito_verifica }}</span>
            <span class="muted"> · {{ data(stato.verificata_il) }}</span></dd>
          <dd v-else class="muted">non ancora fatta</dd>
        </template>
      </dl>
      <p v-if="stato.configurata && stato.leggibile === false" class="error" role="alert">La chiave salvata non si decifra più:
        è cambiata la chiave di cifratura del server. Va inserita di nuovo.</p>
      <p v-if="stato.messaggio_verifica" class="messaggio" :class="{ error: stato.esito_verifica !== 'valida' }">{{ stato.messaggio_verifica }}</p>

      <div v-if="stato.configurata" class="azioni">
        <button type="button" :disabled="!!lavoro" :aria-busy="lavoro === 'verifico'" @click="verifica">{{ lavoro === 'verifico' ? 'Verifico…' : 'Verifica su Textor' }}</button>
        <button v-if="!sostituisci" type="button" class="secondary" @click="sostituisci = true">Sostituisci</button>
        <button v-if="!confermaTogli" type="button" class="secondary" @click="confermaTogli = true">Togli</button>
        <template v-else>
          <button type="button" class="pericolo" :disabled="!!lavoro" :aria-busy="lavoro === 'tolgo'" @click="togli">Conferma: togli la chiave</button>
          <button type="button" class="secondary" @click="confermaTogli = false">Annulla</button>
        </template>
      </div>

      <form v-if="!stato.configurata || sostituisci" class="nuova" @submit.prevent="salva">
        <label>{{ stato.configurata ? 'Nuova chiave' : 'Chiave' }}
          <input v-model="nuova" type="password" name="chiave-textor" autocomplete="new-password" spellcheck="false"
                 autocapitalize="off" placeholder="txp_…" /></label>
        <div class="azioni">
          <button type="submit" :disabled="!nuova.trim() || !!lavoro" :aria-busy="lavoro === 'salvo'">{{ lavoro === 'salvo' ? 'Salvo…' : 'Salva la chiave' }}</button>
          <button v-if="sostituisci" type="button" class="secondary" @click="sostituisci = false; nuova = ''">Annulla</button>
        </div>
      </form>

      <ul v-if="avvisi.length" class="avvisi">
        <li v-for="a in avvisi" :key="a">{{ a }}</li>
      </ul>
      <p v-if="fatto" role="status" class="small">{{ fatto }}</p>
      <p v-if="stato.cifratura === 'derivata'" class="muted small">La cifratura usa una chiave ricavata dalla
        <code>DJANGO_SECRET_KEY</code> del server: se la si cambia, questa chiave va reinserita. Con
        <code>MSN_CHIAVE_CIFRATURA</code> il server usa una chiave di cifratura dedicata (docs/connettore-textor.md).</p>
      <p v-else class="muted small">La cifratura usa la chiave dedicata del server (<code>MSN_CHIAVE_CIFRATURA</code>), che non sta
        nel database.</p>
    </template>
    <p v-if="errore" class="error" role="alert">{{ errore }}</p>
  </section>
</template>

<style scoped>
h4 { display: flex; align-items: center; gap: .3rem; font-size: .95rem; margin: 1rem 0 .4rem; }
h4 .tag { font-weight: 400; font-size: .75rem; }
.stato { display: grid; grid-template-columns: max-content 1fr; gap: .3rem .8rem; margin: .6rem 0; }
.stato dt { font-weight: 600; }
.stato dd { margin: 0; }
.esito { font-weight: 600; }
.esito.buono { color: var(--ok, #2d6a2d); }
.esito.cattivo { color: var(--rubric); }
.messaggio { margin: .3rem 0 .6rem; }
.azioni { display: flex; flex-wrap: wrap; gap: .4rem; margin: .5rem 0; }
.nuova { margin-top: .6rem; max-width: 32rem; }
.nuova input { font-family: var(--mono, monospace); }
.avvisi { padding-left: 1.1rem; color: var(--warn, #8a5a00); }
.pericolo { background: var(--rubric); border-color: var(--rubric); }
</style>
