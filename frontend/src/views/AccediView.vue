<!-- Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later -->
<script setup lang="ts">
import { tr } from '../lingua'
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ErroreApi } from '../api'
import { accedi, caricaSessione, sessione, sezionePubblica } from '../sessione'

const route = useRoute()
const router = useRouter()
const utente = ref('')
const password = ref('')
const errore = ref('')
const invio = ref(false)

// si torna solo a percorsi interni del portale; senza una pagina da riaprire, o dalla presentazione, si va alle fonti
const dopo = computed(() => {
  const d = String(route.query.dopo ?? '/fonti')
  return d.startsWith('/') && d !== '/' && !d.startsWith('//') && !d.startsWith('/accedi') ? d : '/fonti'
})

/** Ciò che si apre senza credenziali (REQ-NF-14, REQ-NF-23): dipende da come è installato il portale. */
const PUBBLICHE = [{ nome: 'esplora', testo: tr('Esplora') }, { nome: 'schede', testo: tr('Schede') }, { nome: 'fonti', testo: tr('Fonti e corpus') },
  { nome: 'progetto', testo: tr('Il progetto') }]
const pubbliche = computed(() => (sessione.value.accesso_riservato ? PUBBLICHE.filter(p => sezionePubblica(sessione.value, p.nome)) : []))

// chi apre direttamente questa pagina non è passato dalla lettura della sessione: serve agli avvisi qui sotto e
// al cookie CSRF dell'accesso
onMounted(() => { void caricaSessione() })

async function invia() {
  errore.value = ''
  invio.value = true
  try {
    await accedi(utente.value.trim(), password.value)
    password.value = ''
    await router.replace(dopo.value)
  } catch (e) {
    errore.value = e instanceof ErroreApi && e.status === 429
      ? tr('Troppi tentativi: riprovare tra un minuto.')
      : e instanceof Error ? e.message : String(e)
  } finally {
    invio.value = false
  }
}
</script>

<template>
  <section class="accesso">
    <h1>{{ tr('Accesso') }}</h1>
    <p v-if="sessione.accesso_riservato">
      {{ tr('L\'accesso al portale è riservato: per consultarlo per intero servono le credenziali ricevute dall\'amministratore.') }}
    </p>
    <p v-if="pubbliche.length" class="pubblica">
      {{ tr('Senza credenziali si possono leggere:') }}
      <template v-for="(p, i) in pubbliche" :key="p.nome"><template v-if="i">, </template><RouterLink :to="{ name: p.nome }">{{ p.testo }}</RouterLink></template>.
    </p>
    <p v-else>{{ tr('Accedere serve per le decisioni di revisione, i controlli e il salvataggio delle reti.') }}</p>
    <form @submit.prevent="invia">
      <label>{{ tr('Nome utente') }}
        <input v-model="utente" name="utente" autocomplete="username" required autofocus>
      </label>
      <label>{{ tr('Password') }}
        <input v-model="password" name="password" type="password" autocomplete="current-password" required>
      </label>
      <p v-if="errore" class="errore" role="alert">{{ errore }}</p>
      <button type="submit" :disabled="invio" :aria-busy="invio">{{ invio ? tr('Accesso in corso…') : tr('Accedi') }}</button>
    </form>
  </section>
</template>

<style scoped>
.accesso { max-width: 26rem; margin: 2rem auto; }
form { display: grid; gap: 0.9rem; }
label { display: grid; gap: 0.3rem; }
.errore { color: var(--crit); background: var(--crit-bg); padding: .4rem .6rem; border-radius: var(--radius); margin: 0; }
button { justify-self: start; }
</style>
