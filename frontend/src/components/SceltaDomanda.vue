<!-- Le domande della lettura guidata come un solo controllo a segmenti (REQ-UI-12): un gruppo di scelte esclusive,
     con icona e nome breve; la domanda intera è nel nome accessibile e nel suggerimento, e titola la lettura a destra.
     Le domande restano tutte in vista (nessun menu da aprire): orientano senza imporre (Ceneda et al. 2017,
     doi:10.1109/TVCG.2016.2598468), e ognuna è un compito sui grafi (Lee et al. 2006, doi:10.1145/1168149.1168168).
     Da tastiera è un gruppo di pulsanti di opzione: Tab entra sulla domanda scelta, le frecce cambiano domanda.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later -->
<script setup lang="ts">
import { tr } from '../lingua'
import { Boxes, History, Link2, MapPin, Route, Target } from 'lucide-vue-next'
import { nextTick, ref, type Component } from 'vue'
import { DOMANDE, type Domanda } from '../esplora'

const props = defineProps<{ modelValue: Domanda }>()
const emit = defineEmits<{ 'update:modelValue': [d: Domanda] }>()

const ICONE: Record<Domanda, Component> = { centro: Target, ponte: Route, gruppi: Boxes, legami: Link2, tempo: History, dove: MapPin }
const bottoni = ref<HTMLButtonElement[]>([])

async function sposta(e: KeyboardEvent) {
  const i = DOMANDE.findIndex(d => d.id === props.modelValue)
  const passi: Record<string, number> = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1, Home: -i, End: DOMANDE.length - 1 - i }
  if (!(e.key in passi)) return
  e.preventDefault()
  const j = (i + passi[e.key] + DOMANDE.length) % DOMANDE.length
  emit('update:modelValue', DOMANDE[j].id)
  await nextTick()
  bottoni.value[j]?.focus()
}
</script>

<template>
  <div class="scelta-domanda">
    <span id="domanda-titolo" class="titolo">{{ tr('Che cosa vuoi capire?') }}</span>
    <div class="segmenti" role="radiogroup" aria-labelledby="domanda-titolo" @keydown="sposta">
      <button v-for="d in DOMANDE" :key="d.id" ref="bottoni" type="button" role="radio" :aria-checked="modelValue === d.id"
              :tabindex="modelValue === d.id ? 0 : -1" :class="{ scelto: modelValue === d.id }"
              :title="`${d.etichetta}? ${d.guida}`" @click="emit('update:modelValue', d.id)">
        <component :is="ICONE[d.id]" :size="15" aria-hidden="true" />
        <span>{{ d.breve }}</span><span class="sr-only">: {{ d.etichetta }}</span>
      </button>
    </div>
  </div>
</template>

<style scoped>
.scelta-domanda { display: flex; align-items: center; gap: .3rem .6rem; flex-wrap: wrap; min-width: 0; }
.titolo { font-family: var(--font-display); font-weight: var(--display-weight); font-size: .95rem; color: var(--muted); }
.segmenti {
  position: relative;   /* tiene qui i testi per i lettori di schermo: altrimenti allargavano la pagina sul telefono */
  display: inline-flex; max-width: 100%; overflow-x: auto; scrollbar-width: thin;
  border: 1px solid var(--line); border-radius: var(--radius); background: var(--surface);
}
.segmenti button {
  display: inline-flex; align-items: center; gap: .3rem; white-space: nowrap;
  padding: .28rem .65rem; font-size: .88rem; line-height: 1.2;
  background: transparent; color: var(--ink); border: 0; border-radius: 0; cursor: pointer;
}
.segmenti button + button { border-left: 1px solid var(--line); }
.segmenti button:hover { color: var(--accent); background: color-mix(in srgb, var(--accent) 7%, transparent); }
.segmenti button.scelto { background: var(--accent); color: var(--accent-ink); }
/* telefono in verticale: icona sopra e nome sotto, così le sei domande stanno tutte in vista senza scorrere di lato */
@media (max-width: 640px) {
  .scelta-domanda { width: 100%; }
  .titolo { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
  .segmenti { display: flex; width: 100%; overflow: hidden; }
  .segmenti button { flex: 1 1 auto; min-width: 0; flex-direction: column; justify-content: center; gap: .15rem; min-height: 48px; padding: .3rem .1rem; font-size: clamp(.64rem, 3.1vw, .8rem); }
}
.segmenti button:focus-visible { outline: 2px solid var(--accent); outline-offset: -3px; }
.segmenti button.scelto:focus-visible { outline-color: var(--accent-ink); }
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
</style>
