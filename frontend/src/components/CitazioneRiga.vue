<!-- La citazione del portale per esteso, a sinistra nel piè di pagina (REQ-UI-55): una riga sola, che se non ci sta si
     accorcia alla vista. Il testo intero resta nella pagina, quindi si copia intero anche selezionandolo.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later -->
<script setup lang="ts">
import { tr } from '../lingua'
import { Check, Copy } from 'lucide-vue-next'
import { onBeforeUnmount, ref } from 'vue'
import { CITAZIONE_TESTO } from '../crediti'

const testo = ref<HTMLElement>()
const esito = ref<'' | 'copiata' | 'selezionata'>('')
let attesa: ReturnType<typeof setTimeout> | undefined

async function copia() {
  clearTimeout(attesa)
  try {
    await navigator.clipboard.writeText(CITAZIONE_TESTO)
    esito.value = 'copiata'
  } catch {
    // senza permesso per gli appunti (o senza HTTPS) il testo resta selezionato: basta Ctrl+C
    if (testo.value) window.getSelection()?.selectAllChildren(testo.value)
    esito.value = 'selezionata'
  }
  attesa = setTimeout(() => { esito.value = '' }, 4000)
}
onBeforeUnmount(() => clearTimeout(attesa))
</script>

<template>
  <div class="citazione-riga">
    <p><strong>{{ tr('Come citare.') }}</strong> <span ref="testo" class="testo-citazione">{{ CITAZIONE_TESTO }}</span></p>
    <button type="button" :title="tr('Copia la citazione')" :aria-label="tr('Copia la citazione')" @click="copia">
      <component :is="esito === 'copiata' ? Check : Copy" :size="14" aria-hidden="true" />
    </button>
    <span class="esito" role="status">{{ esito === 'copiata' ? tr('Copiata') : esito === 'selezionata' ? tr('Selezionata: premi Ctrl+C') : '' }}</span>
  </div>
</template>

<style scoped>
.citazione-riga { display: flex; align-items: center; gap: .4rem; min-width: 0; color: var(--muted); }
p { margin: 0; min-width: 0; max-width: none; font-size: .68rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
button { flex: none; display: inline-flex; align-items: center; justify-content: center; width: 1.5rem; height: 1.5rem; padding: 0;
  border: 0; border-radius: 4px; background: none; color: var(--muted); cursor: pointer; }
button:hover { color: var(--ink); background: var(--highlight); }
.esito { flex: none; color: var(--ink); }
.esito:empty { display: none; }
</style>
