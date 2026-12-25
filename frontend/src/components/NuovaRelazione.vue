<!-- Aggiungere una relazione letta in un passo (REQ-ARR-17): dalla menzione scelta nel Lettore a un'altra menzione dello
     stesso passo, con tipo, certezza e nota. Entra come interpretazione dello studioso, con il suo nome.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later. -->
<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { get, post, type Mention, type Relazione, type TipoRelazione, type Vocabolario } from '../api'
import { inGerarchia } from '../tipi-relazione'
import { leggiData } from '../date-corrette'

const props = defineProps<{ segmento: number; soggetto: Mention; menzioni: Mention[] }>()
const emit = defineEmits<{ aggiunta: [r: Relazione] }>()

const tipi = ref<TipoRelazione[]>([])
const oggetto = ref<number | ''>('')
const tipo = ref('')
const certezza = ref('medium')
const nota = ref('')
/** la data del fatto, se il passo la dice (REQ-MOD-06); vuota, vale quella del passo o del documento */
const da = ref(''), a = ref(''), certezzaData = ref('medium')
const errore = ref('')
const occupato = ref(false)
const caricandoTipi = ref(true)
const fatta = ref<Relazione | null>(null)

onMounted(async () => { try { tipi.value = (await get<Vocabolario>('livelli/')).tipi } catch { tipi.value = [] } finally { caricandoTipi.value = false } })
watch(() => [props.segmento, props.soggetto.entity], () => { oggetto.value = ''; tipo.value = ''; fatta.value = null; errore.value = '' })

const altre = computed(() => {
  const viste = new Set<number>()
  return props.menzioni.filter(m => m.entity !== props.soggetto.entity && !viste.has(m.entity) && viste.add(m.entity))
})
const scelta = computed(() => altre.value.find(m => m.entity === oggetto.value))
const tipiAdatti = computed(() => inGerarchia(tipi.value.filter(t => t.assegnabile !== false)).filter(t => !scelta.value || (t.oggetto === 'luogo') === (scelta.value.kind === 'place')))

async function aggiungi() {
  errore.value = ''
  const dal = leggiData(da.value), al = a.value.trim() ? leggiData(a.value) : dal
  if ((da.value.trim() || a.value.trim()) && (!dal || !al)) { errore.value = 'Data del fatto non valida: si scrive 1258, 8/1258 o 10/8/1258.'; return }
  occupato.value = true
  try {
    fatta.value = await post<Relazione>('relazioni/', { segmento: props.segmento, soggetto: props.soggetto.entity,
      oggetto: oggetto.value, tipo: tipo.value, certezza: certezza.value, nota: nota.value,
      ...(dal && al ? { data: { da: dal.dal, a: al.al, certezza: certezzaData.value } } : {}) })
    emit('aggiunta', fatta.value)
    nota.value = ''; da.value = ''; a.value = ''
  } catch (e) { errore.value = (e as Error).message } finally { occupato.value = false }
}
</script>

<template>
  <form class="nuova-relazione" @submit.prevent="aggiungi">
    <h3>Aggiungi una relazione</h3>
    <p v-if="!altre.length" class="muted small">Nel passo non ci sono altre schede citate.</p>
    <template v-else>
      <label>{{ soggetto.label }} è…
        <select v-model="tipo" required aria-label="Tipo di relazione" :aria-busy="caricandoTipi">
          <option value="" disabled>tipo di relazione</option>
          <option v-for="t in tipiAdatti" :key="t.codice" :value="t.codice">{{ t.etichetta }}</option>
        </select></label>
      <label>…di
        <select v-model="oggetto" required aria-label="Altra scheda del passo">
          <option value="" disabled>scheda citata nel passo</option>
          <option v-for="m in altre" :key="m.entity" :value="m.entity">{{ m.label }} ({{ m.surface }})</option>
        </select></label>
      <label>Certezza <select v-model="certezza"><option value="high">alta</option><option value="medium">media</option><option value="low">bassa</option></select></label>
      <label>Nota <input v-model="nota" type="text" placeholder="come lo dice il passo" /></label>
      <fieldset>
        <legend>Data del fatto <span class="muted">(se il passo la dice)</span></legend>
        <label>Dal <input v-model="da" type="text" placeholder="1254 o 10/8/1254" /></label>
        <label>al <input v-model="a" type="text" placeholder="se è un intervallo" /></label>
        <label v-if="da.trim()">Certezza della data <select v-model="certezzaData"><option value="high">alta</option><option value="medium">media</option><option value="low">bassa</option></select></label>
      </fieldset>
      <button type="submit" :disabled="occupato || !tipo || !oggetto" :aria-busy="occupato">Aggiungi</button>
      <p v-if="fatta" class="small">Aggiunta: {{ fatta.soggetto.label }} {{ fatta.tipo_etichetta }} {{ fatta.oggetto.label }}.</p>
      <p v-if="errore" class="error small">{{ errore }}</p>
    </template>
  </form>
</template>

<style scoped>
.nuova-relazione { margin-top: 1rem; border-top: 1px solid var(--line, #ddd); padding-top: .6rem; }
.nuova-relazione h3 { font-size: .95rem; margin: 0 0 .4rem; }
.nuova-relazione label { display: block; margin-bottom: .4rem; font-size: .9rem; }
.nuova-relazione fieldset { border: 0; padding: 0; margin: 0; min-width: 0; } .nuova-relazione legend { font-size: .9rem; padding: 0; }
.nuova-relazione select, .nuova-relazione input { width: 100%; }
</style>
