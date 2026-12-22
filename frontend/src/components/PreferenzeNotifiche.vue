<!-- Quali notifiche ricevere (REQ-UI-18): ogni tipo si accende o si spegne; vale solo per l'utente collegato.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later -->
<script setup lang="ts">
import { onMounted, ref } from 'vue'
import type { PreferenzeNotifiche } from '../api'
import { caricaPreferenze, salvaPreferenze } from '../notifiche'
import Rotella from './Rotella.vue'

const pref = ref<PreferenzeNotifiche | null>(null)
const errore = ref('')
const esito = ref('')
/** il tipo che si sta salvando */
const salvando = ref('')

onMounted(async () => { try { pref.value = await caricaPreferenze() } catch (e) { errore.value = (e as Error).message } })

async function cambia(tipo: string, acceso: boolean) {
  if (!pref.value) return
  esito.value = ''; errore.value = ''; salvando.value = tipo
  const spenti = acceso ? pref.value.spenti.filter(t => t !== tipo) : [...pref.value.spenti, tipo]
  try { pref.value = await salvaPreferenze(spenti); esito.value = 'Preferenze salvate.' } catch (e) { errore.value = (e as Error).message } finally { salvando.value = '' }
}
</script>

<template>
  <section class="card">
    <h2>Notifiche</h2>
    <p class="muted">Le notifiche compaiono sulla campanella in alto, senza finestre che si aprono da sole. Scegli quali ricevere.</p>
    <p v-if="errore" class="error" role="alert">{{ errore }}</p>
    <p v-if="!pref && !errore"><Rotella testo="Carico le preferenze…" /></p>
    <ul v-if="pref" class="tipi">
      <li v-for="t in pref.tipi" :key="t.tipo">
        <label><input type="checkbox" :checked="!pref.spenti.includes(t.tipo)" :disabled="!!salvando" @change="cambia(t.tipo, ($event.target as HTMLInputElement).checked)">
          {{ t.etichetta }} <Rotella v-if="salvando === t.tipo" /></label>
      </li>
    </ul>
    <p v-if="esito" class="muted" role="status">{{ esito }}</p>
  </section>
</template>

<style scoped>
.tipi { list-style: none; padding: 0; display: grid; grid-template-columns: repeat(auto-fill, minmax(14rem, 1fr)); gap: .4rem 1rem; }
.tipi label { flex-direction: row; align-items: center; gap: .5rem; }
</style>
