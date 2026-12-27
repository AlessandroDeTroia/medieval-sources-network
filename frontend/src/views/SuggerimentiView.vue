<!-- «Suggerimenti» (REQ-UI-67): chiunque scrive a chi cura il portale, anche senza account e con il portale riservato.
     Contro gli invii automatici il browser risolve un piccolo calcolo (antispam.ts), senza immagini da riconoscere né
     servizi esterni. Li leggono gli amministratori (SuggerimentiRicevuti.vue).
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later -->
<script setup lang="ts">
import { nextTick, ref } from 'vue'
import { Send } from 'lucide-vue-next'
import { risolvi, type Prova } from '../antispam'
import { ErroreApi, csrf, get, post } from '../api'
import { tr } from '../lingua'
import { caricaSessione } from '../sessione'

const VUOTO = { nome: '', cognome: '', email: '', istituto: '', testo: '', lasciare_vuoto: '' }
const TESTO_MAX = 5000
const modulo = ref({ ...VUOTO })
const invio = ref(false)
const errore = ref('')
/** l'indirizzo a cui si risponderà, a messaggio inviato */
const inviato = ref('')
const esito = ref<HTMLElement | null>(null)

function spiega(e: unknown): string {
  if (e instanceof ErroreApi) {
    if (e.status === 429) return tr('Troppi invii in poco tempo: riprovare più tardi.')
    if (e.dati?.codice === 'prova') return tr('Il controllo antispam non è riuscito: riprovare.')
    if (e.dati?.codice === 'dati') return tr('Alcuni dati non sono validi: controllare l\'indirizzo email e la lunghezza dei testi.')
  }
  return tr('Invio non riuscito: riprovare tra poco. Il testo scritto resta qui.')
}
async function invia() {
  if (invio.value) return
  errore.value = ''; invio.value = true
  try {
    // il cookie CSRF arriva con la sessione; se manca la si rilegge, come per l'accesso
    await caricaSessione()
    if (!csrf()) await caricaSessione(true)
    const prova = await get<Prova>('suggerimenti/prova/')
    await post('suggerimenti/invia/', { ...modulo.value, gettone: prova.gettone, numero: await risolvi(prova) })
    inviato.value = modulo.value.email
    modulo.value = { ...VUOTO }
    await nextTick()
    esito.value?.focus()
  } catch (e) { errore.value = spiega(e) } finally { invio.value = false }
}
</script>

<template>
  <article class="suggerimenti">
    <h1>{{ tr('Suggerimenti') }}</h1>
    <div v-if="inviato" ref="esito" class="card grazie" role="status" tabindex="-1">
      <p><strong>{{ tr('Grazie, il suggerimento è arrivato.') }}</strong></p>
      <p>{{ tr('Se serve una risposta, arriverà a {0}.', { 0: inviato }) }}</p>
      <button type="button" class="secondary" @click="inviato = ''">{{ tr('Scrivi un altro suggerimento') }}</button>
    </div>
    <template v-else>
      <p>{{ tr('Chi trova un errore, conosce una fonte che manca o vuole proporre un miglioramento può scriverlo qui. Lo legge chi cura il portale.') }}</p>
      <form @submit.prevent="invia">
        <label>{{ tr('Il tuo nome') }} <input v-model.trim="modulo.nome" name="nome" required maxlength="100" autocomplete="given-name" /></label>
        <label>{{ tr('Il tuo cognome') }} <input v-model.trim="modulo.cognome" name="cognome" required maxlength="100" autocomplete="family-name" /></label>
        <label>{{ tr('Indirizzo email') }} <input v-model.trim="modulo.email" name="email" type="email" required maxlength="254" autocomplete="email" /></label>
        <label>{{ tr('Istituto di riferimento (facoltativo)') }} <input v-model.trim="modulo.istituto" name="istituto" maxlength="200" autocomplete="organization" /></label>
        <label class="intera">{{ tr('Il tuo suggerimento') }} <textarea v-model.trim="modulo.testo" name="testo" rows="8" required :maxlength="TESTO_MAX" /></label>
        <!-- la vedono solo i programmi che riempiono ogni casella -->
        <label class="trappola" aria-hidden="true">{{ tr('Lasciare vuota questa casella') }} <input v-model="modulo.lasciare_vuoto" name="lasciare_vuoto" tabindex="-1" autocomplete="off" /></label>
        <div class="intera note">
          <p>{{ tr('Nome, indirizzo email e istituto servono solo a valutare il suggerimento e a rispondere, e non si pubblicano.') }}
            <RouterLink :to="{ name: 'privacy' }">{{ tr('Informativa sulla privacy') }}</RouterLink></p>
          <p>{{ tr('Contro i messaggi automatici, al momento dell\'invio il browser risolve da sé un breve calcolo: nessuna immagine da riconoscere e nessun servizio esterno.') }}</p>
        </div>
        <p v-if="errore" class="intera error" role="alert">{{ errore }}</p>
        <button type="submit" class="intera" :disabled="invio" :aria-busy="invio"><Send :size="16" aria-hidden="true" />
          {{ invio ? tr('Controllo antispam e invio…') : tr('Invia il suggerimento') }}</button>
      </form>
    </template>
  </article>
</template>

<style scoped>
.suggerimenti { max-width: 44rem; margin: 0 auto; }
form { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 16rem), 1fr)); gap: 1rem; margin-top: 1.2rem; }
label { display: grid; gap: .3rem; align-content: start; }
label input, label textarea { width: 100%; box-sizing: border-box; }
textarea { resize: vertical; }
.intera { grid-column: 1 / -1; }
.note { color: var(--muted); font-size: .88rem; }
.note p { margin: 0 0 .4rem; }
.error { margin: 0; }
button { justify-self: start; display: inline-flex; align-items: center; gap: .45rem; }
.trappola { position: absolute; left: -9999px; }
.grazie { border-left: 4px solid var(--ok); overflow-wrap: anywhere; }
</style>
