<!-- Nome di una fonte (REQ-UI-27): un amministratore sceglie un nome diverso da quello del portale e può sempre
     riportarlo al predefinito (Nielsen, Molich 1990, doi:10.1145/97243.97281: controllo e libertà dell'utente).
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later -->
<script setup lang="ts">
import { Check, RotateCcw, X } from 'lucide-vue-next'
import { ref } from 'vue'
import { post, type FonteInElenco } from '../api'
import IconaAzione from './IconaAzione.vue'

const props = defineProps<{ fonte: FonteInElenco }>()
const emit = defineEmits<{ fatto: [string]; chiudi: [] }>()
const nome = ref(props.fonte.nome)
const errore = ref('')
/** che cosa si sta salvando: il nome scritto o il ritorno a quello del portale */
const occupato = ref<'' | 'nome' | 'portale'>('')

async function salva(valore: string) {
  errore.value = ''; occupato.value = valore ? 'nome' : 'portale'
  try {
    const r = await post<{ nome: string }>(`fonti/${props.fonte.id}/nome/`, { nome: valore })
    emit('fatto', r.nome)
  } catch (e) { errore.value = (e as Error).message } finally { occupato.value = '' }
}
</script>

<template>
  <form class="rinomina" @submit.prevent="salva(nome)">
    <label :for="`nome-${fonte.id}`">Nome mostrato nel portale</label>
    <div class="campo">
      <input :id="`nome-${fonte.id}`" v-model="nome" maxlength="300" required />
      <IconaAzione :icona="Check" etichetta="Salva il nome" tipo="submit" variante="primaria" :disabilitato="!!occupato || !nome.trim()" :occupato="occupato === 'nome'" />
      <IconaAzione :icona="X" etichetta="Annulla" variante="tenue" @click="emit('chiudi')" />
    </div>
    <p class="muted piccolo">Dal portale: «{{ fonte.titolo_portale }}»
      <button v-if="fonte.nome_scelto" type="button" class="link ripristina" :disabled="!!occupato" :aria-busy="occupato === 'portale'" @click="salva('')">
        <RotateCcw :size="13" aria-hidden="true" /> Torna al nome del portale</button></p>
    <p v-if="errore" class="error" role="alert">{{ errore }}</p>
  </form>
</template>

<style scoped>
.rinomina { margin: .5rem 0 0; display: grid; gap: .25rem; }
.campo { display: flex; gap: .3rem; align-items: center; }
.campo input { flex: 1; min-width: 0; }
.piccolo { font-size: .82rem; margin: 0; }
.ripristina { display: inline-flex; align-items: center; gap: .2rem; margin-left: .4rem; background: none; border: 0; color: var(--link);
  cursor: pointer; font: inherit; padding: 0; min-height: 0; }
</style>
