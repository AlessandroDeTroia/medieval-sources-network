<!-- I suggerimenti arrivati dalla pagina pubblica (REQ-UI-67), solo per gli amministratori: si leggono, si segnano come
     letti, si risponde con il proprio programma di posta, si cancellano con i dati di chi li ha scritti.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later -->
<script setup lang="ts">
import { Check, Mail, RotateCcw, Trash2 } from 'lucide-vue-next'
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { elimina, get, modifica, type Page } from '../api'
import { usaAttesa } from '../attesa'
import { mostraRiga } from '../riga'
import IconaAzione from './IconaAzione.vue'
import Rotella from './Rotella.vue'

interface Suggerimento {
  id: number; nome: string; cognome: string; email: string; istituto: string; testo: string
  creato_il: string; letto_da: string | null; letto_il: string | null
}
const route = useRoute()
const dati = ref<(Page<Suggerimento> & { da_leggere: number }) | null>(null)
const pagina = ref(1)
const soloDaLeggere = ref(false)
const daConfermare = ref<number | null>(null)
const errore = ref('')
const attesa = usaAttesa()
/** la riga che una notifica ha nominato (REQ-UI-44) */
const cercata = computed(() => String(route.query.riga ?? ''))
const giorno = (s: string) => new Date(s).toLocaleString('it-IT', { dateStyle: 'long', timeStyle: 'short' })
const risposta = (s: Suggerimento) => `mailto:${encodeURIComponent(s.email)}?subject=${encodeURIComponent('Il tuo suggerimento per Medieval Sources Network')}`

async function esegui(chiave: string, fn: () => Promise<void>) {
  errore.value = ''
  try { await attesa.durante(chiave, fn) } catch (e) { errore.value = (e as Error).message }
}
async function leggi() {
  dati.value = await get('suggerimenti/ricevuti/', { page: pagina.value, da_leggere: soloDaLeggere.value ? 1 : undefined })
}
const segna = (s: Suggerimento) => esegui(`s${s.id}`, async () => {
  await modifica(`suggerimenti/ricevuti/${s.id}/`, { letto: !s.letto_il })
  await rileggi()
})
const cancella = (s: Suggerimento) => esegui(`s${s.id}`, async () => {
  await elimina(`suggerimenti/ricevuti/${s.id}/`)
  daConfermare.value = null
  await rileggi()
})
/** Tolta l'ultima riga di una pagina, quella pagina non c'è più: si torna alla precedente. */
async function rileggi() {
  if (pagina.value > 1 && dati.value?.results.length === 1) pagina.value--
  else await leggi()
}
watch([pagina, soloDaLeggere], () => { void esegui('elenco', leggi) })
function filtra(solo: boolean) { pagina.value = 1; soloDaLeggere.value = solo }
watch(cercata, async id => {
  await esegui('elenco', leggi)
  if (id) await mostraRiga(id)
}, { immediate: true })
</script>

<template>
  <section class="ricevuti">
    <h2>Suggerimenti</h2>
    <p class="muted">Ciò che scrive chi consulta il portale dalla pagina <RouterLink :to="{ name: 'suggerimenti' }">Suggerimenti</RouterLink>.
      Contengono dati personali: vanno cancellati quando non servono più.</p>
    <p v-if="dati"><label class="filtro"><input type="checkbox" :checked="soloDaLeggere" @change="filtra(($event.target as HTMLInputElement).checked)" />
      Solo da leggere ({{ dati.da_leggere }})</label></p>
    <p v-if="errore" class="error" role="alert">{{ errore }}</p>
    <p v-if="!dati && attesa.di('elenco')"><Rotella testo="Carico i suggerimenti…" /></p>
    <p v-else-if="dati && !dati.results.length" class="muted">{{ soloDaLeggere ? 'Nessun suggerimento da leggere.' : 'Nessun suggerimento ricevuto.' }}</p>
    <ul v-else-if="dati" class="elenco">
      <li v-for="s in dati.results" :id="`suggerimento-${s.id}`" :key="s.id" tabindex="-1" class="card"
          :class="{ nuovo: !s.letto_il, 'riga-cercata': cercata === `suggerimento-${s.id}` }">
        <p class="chi"><strong>{{ s.nome }} {{ s.cognome }}</strong><template v-if="s.istituto">, {{ s.istituto }}</template>
          <span v-if="!s.letto_il" class="tag">da leggere</span></p>
        <p class="muted dati"><a :href="risposta(s)">{{ s.email }}</a> · {{ giorno(s.creato_il) }}<template
          v-if="s.letto_il"> · letto{{ s.letto_da ? ` da ${s.letto_da}` : '' }}</template></p>
        <p class="testo">{{ s.testo }}</p>
        <div class="azioni">
          <template v-if="daConfermare === s.id">
            <button type="button" class="pericolo" :disabled="attesa.qualcuna.value" :aria-busy="attesa.di(`s${s.id}`)" @click="cancella(s)">Conferma la cancellazione</button>
            <button type="button" class="secondary" @click="daConfermare = null">Annulla</button>
          </template>
          <template v-else>
            <a class="rispondi" :href="risposta(s)"><Mail :size="16" aria-hidden="true" /> Rispondi</a>
            <IconaAzione :icona="s.letto_il ? RotateCcw : Check" :testo="s.letto_il ? 'Da leggere' : 'Letto'" :occupato="attesa.di(`s${s.id}`)"
                         :etichetta="`Segna come ${s.letto_il ? 'da leggere' : 'letto'} il suggerimento di ${s.nome} ${s.cognome}`" @click="segna(s)" />
            <IconaAzione :icona="Trash2" testo="Cancella" :etichetta="`Cancella il suggerimento di ${s.nome} ${s.cognome} e i suoi dati`" @click="daConfermare = s.id" />
          </template>
        </div>
      </li>
    </ul>
    <p v-if="dati && (dati.previous || dati.next)" class="pagine">
      <button type="button" class="secondary" :disabled="!dati.previous" @click="pagina--">Più recenti</button>
      <button type="button" class="secondary" :disabled="!dati.next" @click="pagina++">Meno recenti</button></p>
  </section>
</template>

<style scoped>
.elenco { list-style: none; margin: 0; padding: 0; }
.elenco li { max-width: none; overflow-wrap: anywhere; }
.filtro { display: inline-flex; flex-direction: row; align-items: center; gap: .45rem; }
.filtro input { width: auto; min-height: 0; }
.nuovo { border-left: 4px solid var(--rubric); }
.chi { margin: 0; }
.chi .tag { margin-left: .4rem; }
.dati { font-size: .85rem; margin: .2rem 0 .6rem; }
.testo { white-space: pre-wrap; margin: 0 0 .8rem; }
.azioni, .pagine { display: flex; flex-wrap: wrap; align-items: center; gap: .6rem; }
.rispondi { display: inline-flex; align-items: center; gap: .35rem; }
.pericolo { background: var(--rubric); border-color: var(--rubric); }
</style>
