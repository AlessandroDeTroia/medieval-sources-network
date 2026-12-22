<!-- Correggere un'unione della base comune (REQ-MOD-11), solo per gli amministratori e con il motivo:
     «Annulla l'unione» rende la variante una scheda a sé; «Rendi principale» rovescia l'unione (la variante diventa la
     scheda principale e le altre varianti la seguono). Ogni passo resta nella storia delle schede.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later -->
<script setup lang="ts">
import { ArrowLeftRight, Unlink } from 'lucide-vue-next'
import { ref } from 'vue'
import { post, type Entity } from '../api'

const props = defineProps<{ variante: { id: number; label: string }; principale: string }>()
const emit = defineEmits<{ fatto: [{ azione: 'separa' | 'inverti'; scheda: Entity }] }>()
const azione = ref<'separa' | 'inverti' | null>(null)
const motivo = ref('')
const errore = ref('')
const occupato = ref(false)

function apri(a: 'separa' | 'inverti') { azione.value = azione.value === a ? null : a; errore.value = '' }
async function conferma() {
  if (!azione.value || !motivo.value.trim()) { errore.value = 'Scrivi il motivo: resta nella storia della scheda.'; return }
  occupato.value = true; errore.value = ''
  try {
    const scheda = await post<Entity>(`entita/${props.variante.id}/${azione.value}/`, { motivo: motivo.value.trim() })
    emit('fatto', { azione: azione.value, scheda })
    azione.value = null; motivo.value = ''
  } catch (e) { errore.value = (e as Error).message }
  finally { occupato.value = false }
}
</script>

<template>
  <div class="correggi-unione">
    <div class="pulsanti" role="group" :aria-label="`Correggi l'unione di ${variante.label}`">
      <button type="button" class="secondary" :aria-pressed="azione === 'separa'" :title="`${variante.label} torna una scheda a sé`" @click="apri('separa')">
        <Unlink :size="15" aria-hidden="true" /> Annulla l'unione</button>
      <button type="button" class="secondary" :aria-pressed="azione === 'inverti'"
              :title="`${variante.label} diventa la scheda principale; ${principale} e le altre varianti vi sono ricondotte`" @click="apri('inverti')">
        <ArrowLeftRight :size="15" aria-hidden="true" /> Rendi principale</button>
    </div>
    <form v-if="azione" class="conferma" @submit.prevent="conferma">
      <p class="small">{{ azione === 'separa'
        ? `«${variante.label}» non sarà più ricondotta a «${principale}»: tornerà una scheda a sé, con le sue menzioni.`
        : `«${variante.label}» diventerà la scheda principale; «${principale}» e le altre sue varianti saranno ricondotte a lei.` }}
        Le reti si ricalcolano con la nuova base comune.</p>
      <label>Motivo <textarea v-model="motivo" rows="2" required placeholder="es. unione fatta nel verso sbagliato"></textarea></label>
      <p class="riga">
        <button type="submit" :disabled="occupato" :aria-busy="occupato">{{ azione === 'separa' ? 'Annulla l\'unione' : 'Rendi principale' }}</button>
        <button type="button" class="secondary" @click="azione = null">Lascia com'è</button>
      </p>
      <p v-if="errore" class="error" role="alert">{{ errore }}</p>
    </form>
  </div>
</template>

<style scoped>
.pulsanti { display: flex; flex-wrap: wrap; gap: .35rem; }
.pulsanti button { display: inline-flex; align-items: center; gap: .3rem; font-size: .85rem; padding: .2rem .6rem; }
.pulsanti button[aria-pressed='true'] { border-color: var(--accent); color: var(--accent); }
.conferma { margin-top: .5rem; border: 1px solid var(--line); border-radius: var(--radius); padding: .6rem .7rem; background: var(--surface); max-width: 40rem; }
.conferma textarea { width: 100%; }
.riga { display: flex; gap: .4rem; margin: .4rem 0 0; }
.small { font-size: .85rem; margin: 0 0 .4rem; }
</style>
