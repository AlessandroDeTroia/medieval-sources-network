<!-- Chiavi dell'API pubblica delle schede (REQ-NF-15), solo per gli amministratori: si rilasciano a un responsabile con
     nome e indirizzo email, si vede quanto sono usate, si revocano. La chiave intera compare una volta sola, appena
     creata: il server ne conserva l'impronta.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later -->
<script setup lang="ts">
import { Ban, Copy, KeyRound, Trash2 } from 'lucide-vue-next'
import { onMounted, ref } from 'vue'
import { elimina, get, post } from '../api'
import { usaAttesa } from '../attesa'
import IconaAzione from './IconaAzione.vue'
import Rotella from './Rotella.vue'

interface Limiti { al_minuto: number; al_giorno: number }
interface Chiave {
  id: number; indizio: string; responsabile: string; indirizzo: string; uso: string; scade_il: string | null
  stato: 'attiva' | 'scaduta' | 'revocata'; creata_da: string | null; creata_il: string
  revocata_da: string | null; revocata_il: string | null; ultimo_uso: string | null; oggi: number; limiti: Limiti
}
const GUIDA = 'https://github.com/AlessandroDeTroia/medieval-sources-network/blob/main/docs/api-pubblica.md'
const VUOTO = { responsabile: '', indirizzo: '', uso: '', scade_il: '', limite_minuto: '' as number | '', limite_giorno: '' as number | '' }

const chiavi = ref<Chiave[] | null>(null)
const predefiniti = ref<Limiti | null>(null)
const modulo = ref({ ...VUOTO })
const nuova = ref<{ chiave: string; responsabile: string } | null>(null)
const daConfermare = ref<number | null>(null)
const errore = ref('')
const esito = ref('')
const attesa = usaAttesa()
const giorno = (s: string | null) => s ? new Date(s).toLocaleDateString('it-IT', { dateStyle: 'medium' }) : ''
const numero = (n: number) => n.toLocaleString('it-IT')

async function esegui(chiave: string, fn: () => Promise<void>) {
  errore.value = ''; esito.value = ''
  try { await attesa.durante(chiave, fn) } catch (e) { errore.value = (e as Error).message }
}
async function leggi() {
  const r = await get<{ predefiniti: Limiti; chiavi: Chiave[] }>('chiavi-api/')
  chiavi.value = r.chiavi; predefiniti.value = r.predefiniti
}
const crea = () => esegui('crea', async () => {
  const dati = Object.fromEntries(Object.entries(modulo.value).filter(([, v]) => v !== ''))
  const r = await post<Chiave & { chiave: string }>('chiavi-api/', dati)
  nuova.value = { chiave: r.chiave, responsabile: r.responsabile }
  modulo.value = { ...VUOTO }
  await leggi()
})
const revoca = (k: Chiave) => esegui(`k${k.id}`, async () => {
  await post(`chiavi-api/${k.id}/revoca/`, {})
  daConfermare.value = null
  esito.value = `Chiave di ${k.responsabile} revocata: non vale più da subito.`
  await leggi()
})
const cancella = (k: Chiave) => esegui(`k${k.id}`, async () => {
  await elimina(`chiavi-api/${k.id}/`)
  daConfermare.value = null
  esito.value = `Chiave di ${k.responsabile} cancellata, con nome e indirizzo.`
  await leggi()
})
async function copia() {
  try { await navigator.clipboard.writeText(nuova.value!.chiave); esito.value = 'Chiave copiata.' }
  catch { esito.value = 'Copia non riuscita: selezionare la chiave a mano.' }
}
onMounted(() => esegui('elenco', leggi))
</script>

<template>
  <section class="chiavi-api">
    <h2>Chiavi API</h2>
    <p class="muted">Con una chiave un programma esterno legge le schede, senza poterle cambiare. Ogni chiave ha un
      responsabile e un limite di richieste, così il traffico di fuori non rallenta il portale.
      <a :href="GUIDA" target="_blank" rel="noopener">Guida per chi usa l'API</a></p>

    <div v-if="nuova" class="card nuova" role="status">
      <p><strong>Chiave per {{ nuova.responsabile }}.</strong> Va copiata adesso: chiuso questo riquadro non si può più rileggere.</p>
      <p class="valore"><code>{{ nuova.chiave }}</code>
        <IconaAzione :icona="Copy" testo="Copia" etichetta="Copia la chiave" @click="copia" /></p>
      <button type="button" class="secondary" @click="nuova = null">Ho copiato la chiave</button>
    </div>

    <form class="card" @submit.prevent="crea">
      <h3>Nuova chiave</h3>
      <div class="campi">
        <label>Nome del responsabile <input v-model.trim="modulo.responsabile" name="responsabile" required maxlength="200" autocomplete="off" /></label>
        <label>Indirizzo email <input v-model.trim="modulo.indirizzo" name="indirizzo" type="email" required maxlength="254" autocomplete="off" /></label>
        <label>Progetto o ente (facoltativo) <input v-model.trim="modulo.uso" name="uso" maxlength="300" autocomplete="off" /></label>
        <label>Ultimo giorno valido (facoltativo) <input v-model="modulo.scade_il" name="scade_il" type="date" /></label>
        <label>Richieste al minuto <input v-model="modulo.limite_minuto" name="limite_minuto" type="number" min="1" max="600" :placeholder="predefiniti ? String(predefiniti.al_minuto) : ''" /></label>
        <label>Richieste al giorno <input v-model="modulo.limite_giorno" name="limite_giorno" type="number" min="1" max="200000" :placeholder="predefiniti ? String(predefiniti.al_giorno) : ''" /></label>
      </div>
      <button type="submit" :disabled="!modulo.responsabile || !modulo.indirizzo || attesa.qualcuna.value" :aria-busy="attesa.di('crea')">
        <KeyRound :size="16" aria-hidden="true" /> Rilascia la chiave</button>
    </form>

    <p v-if="errore" class="error" role="alert">{{ errore }}</p>
    <p v-if="esito" role="status">{{ esito }}</p>
    <p v-if="!chiavi && attesa.di('elenco')"><Rotella testo="Carico le chiavi…" /></p>
    <p v-else-if="chiavi && !chiavi.length" class="muted">Nessuna chiave rilasciata.</p>
    <ul v-else-if="chiavi" class="elenco">
      <li v-for="k in chiavi" :key="k.id" class="card" :class="k.stato">
        <div class="chi">
          <strong>{{ k.responsabile }}</strong> <a :href="`mailto:${k.indirizzo}`">{{ k.indirizzo }}</a>
          <span class="tag" :class="{ ok: k.stato === 'attiva' }">{{ k.stato }}</span>
          <p v-if="k.uso">{{ k.uso }}</p>
          <p class="muted dati"><code>{{ k.indizio }}</code> · rilasciata il {{ giorno(k.creata_il) }}<template v-if="k.creata_da"> da {{ k.creata_da }}</template>
            <template v-if="k.scade_il"> · vale fino al {{ giorno(k.scade_il) }}</template>
            <template v-if="k.revocata_il"> · revocata il {{ giorno(k.revocata_il) }}<template v-if="k.revocata_da"> da {{ k.revocata_da }}</template></template></p>
          <p class="muted dati">Oggi {{ numero(k.oggi) }} richieste su {{ numero(k.limiti.al_giorno) }}, al più {{ numero(k.limiti.al_minuto) }} al minuto ·
            {{ k.ultimo_uso ? `ultimo uso il ${giorno(k.ultimo_uso)}` : 'mai usata' }}</p>
        </div>
        <div class="azioni">
          <template v-if="daConfermare === k.id">
            <button type="button" class="pericolo" :disabled="attesa.qualcuna.value" :aria-busy="attesa.di(`k${k.id}`)"
                    @click="k.stato === 'attiva' ? revoca(k) : cancella(k)">{{ k.stato === 'attiva' ? 'Conferma la revoca' : 'Conferma la cancellazione' }}</button>
            <button type="button" class="secondary" @click="daConfermare = null">Annulla</button>
          </template>
          <IconaAzione v-else-if="k.stato === 'attiva'" :icona="Ban" testo="Revoca" :etichetta="`Revoca la chiave di ${k.responsabile}`" @click="daConfermare = k.id" />
          <IconaAzione v-else :icona="Trash2" testo="Cancella" :etichetta="`Cancella la chiave di ${k.responsabile} e i suoi dati`" @click="daConfermare = k.id" />
        </div>
      </li>
    </ul>
  </section>
</template>

<style scoped>
h3 { margin-top: 0; }
.campi { display: grid; grid-template-columns: repeat(auto-fit, minmax(15rem, 1fr)); gap: .7rem; margin-bottom: .8rem; }
.campi input { width: 100%; box-sizing: border-box; }
.nuova { border-left: 4px solid var(--ok); }
.valore { display: flex; flex-wrap: wrap; align-items: center; gap: .6rem; }
.valore code { overflow-wrap: anywhere; user-select: all; font-size: 1rem; }
.elenco { list-style: none; margin: 0; padding: 0; }
.elenco li { display: flex; flex-wrap: wrap; justify-content: space-between; gap: .6rem; max-width: none; }
.elenco li:not(.attiva) .chi { opacity: .75; }
.chi { flex: 1 1 20rem; min-width: 0; overflow-wrap: anywhere; }
.chi p { margin: .25rem 0 0; }
.chi .tag { margin-left: .4rem; }
.dati { font-size: .85rem; }
.azioni { display: flex; flex-wrap: wrap; gap: .4rem; align-items: flex-start; }
.pericolo { background: var(--rubric); border-color: var(--rubric); }
</style>
