<!-- Cambiare il tipo di una scheda della base comune (REQ-MOD-12): persona, luogo, gruppo, in ogni verso. Solo per gli
     amministratori e con il motivo, come la correzione delle unioni; il cambio passa alle varianti ricondotte e resta
     nella storia della scheda. Dopo il cambio si mostrano gli avvisi del server (decisioni, proposte, coordinate).
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later -->
<script setup lang="ts">
import { MapPin, Shapes, User, Users } from 'lucide-vue-next'
import { computed, ref, type Component } from 'vue'
import { post, type Entity } from '../api'
import { TIPO_ENTITA } from '../etichette'

const props = defineProps<{ scheda: { id: number; label: string; kind: string }; varianti?: number }>()
const emit = defineEmits<{ fatto: [{ scheda: Entity; avvisi: string[] }] }>()

const TIPI: { id: string; icona: Component }[] = [
  { id: 'person', icona: User }, { id: 'place', icona: MapPin }, { id: 'group', icona: Users },
]
const aperto = ref(false)
const nuovo = ref('')
const motivo = ref('')
const errore = ref('')
const occupato = ref(false)
const altri = computed(() => TIPI.filter(t => t.id !== props.scheda.kind))
const nome = (k: string) => TIPO_ENTITA[k] ?? k
const ARTICOLO: Record<string, string> = { person: 'una', place: 'un', group: 'un' }

function apri() {
  aperto.value = !aperto.value
  errore.value = ''
  nuovo.value = altri.value[0]?.id ?? ''
}
async function conferma() {
  if (!nuovo.value) return
  if (!motivo.value.trim()) { errore.value = 'Scrivi il motivo: resta nella storia della scheda.'; return }
  occupato.value = true; errore.value = ''
  try {
    const r = await post<Entity & { avvisi?: string[] }>(`entita/${props.scheda.id}/tipo/`, { tipo: nuovo.value, motivo: motivo.value.trim() })
    const { avvisi = [], ...scheda } = r
    emit('fatto', { scheda: scheda as Entity, avvisi })
    aperto.value = false; motivo.value = ''
  } catch (e) { errore.value = (e as Error).message }
  finally { occupato.value = false }
}
</script>

<template>
  <div class="cambia-tipo">
    <button type="button" class="secondary apri" :aria-expanded="aperto" @click="apri">
      <Shapes :size="15" aria-hidden="true" /> Cambia tipo</button>
    <form v-if="aperto" class="conferma" @submit.prevent="conferma">
      <fieldset>
        <legend class="small">«{{ scheda.label }}» è {{ ARTICOLO[scheda.kind] ?? '' }} {{ nome(scheda.kind) }}. Diventa:</legend>
        <label v-for="t in altri" :key="t.id" class="scelta">
          <input v-model="nuovo" type="radio" name="tipo" :value="t.id" />
          <component :is="t.icona" :size="15" aria-hidden="true" /> {{ nome(t.id) }}
        </label>
      </fieldset>
      <p class="small">Le menzioni restano quelle che sono; cambiano le reti, le faccette e la mappa.<template v-if="varianti">
        Cambiano anche le {{ varianti }} schede ricondotte a questa.</template>
        Una nuova versione della fonte non rimette il tipo di prima. Si torna indietro rifacendo il cambio.</p>
      <label>Motivo <textarea v-model="motivo" rows="2" required placeholder="es. toponimo marcato come persona nella fonte"></textarea></label>
      <p class="riga">
        <button type="submit" :disabled="occupato || !nuovo" :aria-busy="occupato">Diventa {{ nome(nuovo) }}</button>
        <button type="button" class="secondary" @click="aperto = false">Lascia com'è</button>
      </p>
      <p v-if="errore" class="error" role="alert">{{ errore }}</p>
    </form>
  </div>
</template>

<style scoped>
.apri { display: inline-flex; align-items: center; gap: .3rem; font-size: .85rem; padding: .2rem .6rem; }
.apri[aria-expanded='true'] { border-color: var(--accent); color: var(--accent); }
.conferma { margin-top: .5rem; border: 1px solid var(--line); border-radius: var(--radius); padding: .6rem .7rem; background: var(--surface); max-width: 40rem; }
.conferma textarea { width: 100%; }
fieldset { border: 0; padding: 0; margin: 0 0 .4rem; display: flex; flex-wrap: wrap; gap: .3rem .9rem; align-items: center; }
legend { padding: 0; margin-bottom: .3rem; width: 100%; }
.scelta { display: inline-flex; align-items: center; gap: .3rem; cursor: pointer; }
.riga { display: flex; gap: .4rem; margin: .4rem 0 0; }
.small { font-size: .85rem; margin: 0 0 .4rem; }
</style>
