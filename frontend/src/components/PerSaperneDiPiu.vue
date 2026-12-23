<!-- «Per saperne di più»: la spiegazione lunga resta fuori dal pannello e compare in un riquadro al passaggio del
     puntatore, al tocco o con il tasto Tab; Esc la chiude. Il riquadro è collegato al pulsante con aria-describedby,
     così il lettore di schermo la legge anche quando è nascosta. Serve a tenere corti i pannelli, con la spiegazione
     a un gesto di distanza (Shneiderman 1996, «details on demand», doi:10.1109/VL.1996.545307).
     Il riquadro è posato sulla finestra (position: fixed), non sul pannello: così non lo taglia un pannello che scorre
     né la mappa, e se sotto non c'è posto va sopra.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later -->
<script setup lang="ts">
import { tr } from '../lingua'
import { Info } from 'lucide-vue-next'
import { computed, nextTick, onBeforeUnmount, ref, useId, watch } from 'vue'

withDefaults(defineProps<{ testo?: string; /** solo il segno «i», con il testo per i lettori di schermo: dove lo spazio è poco */ soloIcona?: boolean }>(), { testo: tr('Per saperne di più') })
const id = useId()
const aperto = ref(false)   // aperto con un tocco o un clic: resta finché non si tocca di nuovo o si esce
const sopraIl = ref(false)  // il puntatore è sul pulsante o sul riquadro
const aFuoco = ref(false)
const visibile = computed(() => aperto.value || sopraIl.value || aFuoco.value)

const radice = ref<HTMLElement>()
const pulsante = ref<HTMLElement>()
const riquadro = ref<HTMLElement>()
const pos = ref({ top: 0, left: 0, sopra: false })
const MARGINE = 8

function posiziona() {
  const b = pulsante.value?.getBoundingClientRect()
  const r = riquadro.value
  if (!b || !r) return
  const w = r.offsetWidth, h = r.offsetHeight
  const left = Math.max(MARGINE, Math.min(b.left, window.innerWidth - w - MARGINE))
  const sopra = b.bottom + 4 + h > window.innerHeight - MARGINE && b.top - 4 - h >= MARGINE
  pos.value = { left, top: sopra ? b.top - 4 - h : b.bottom + 4, sopra }
}
watch(visibile, async v => {
  // «popover» porta il riquadro sopra a tutta la pagina: i pannelli vicini non lo coprono. Dove manca resta il piano alto.
  if (v) riquadro.value?.showPopover?.()
  else riquadro.value?.hidePopover?.()
  if (v) {
    await nextTick()
    posiziona()
    window.addEventListener('scroll', posiziona, true)
    window.addEventListener('resize', posiziona)
    document.addEventListener('pointerdown', fuori, true)
  } else {
    window.removeEventListener('scroll', posiziona, true)
    window.removeEventListener('resize', posiziona)
    document.removeEventListener('pointerdown', fuori, true)
  }
})
onBeforeUnmount(() => {
  window.removeEventListener('scroll', posiziona, true)
  window.removeEventListener('resize', posiziona)
  document.removeEventListener('pointerdown', fuori, true)
})
function spegni() { aperto.value = false; sopraIl.value = false; aFuoco.value = false }
/** Al tocco non c'è un puntatore che esce: il riquadro si chiude toccando altrove, anche la mappa, o di nuovo il pulsante. */
function fuori(e: Event) { if (!radice.value?.contains(e.target as Node | null)) spegni() }
function tocca() { if (aperto.value) spegni(); else aperto.value = true }
function esce(e: FocusEvent) {
  if (!radice.value?.contains(e.relatedTarget as Node | null)) aFuoco.value = false
}
function chiudi() { spegni(); pulsante.value?.focus() }
</script>

<template>
  <div ref="radice" class="sapere" :class="{ aperto: visibile }" @keydown.esc="chiudi"
       @mouseenter="sopraIl = true" @mouseleave="sopraIl = false; aperto = false" @focusin="aFuoco = true" @focusout="esce">
    <button ref="pulsante" type="button" class="link" :aria-expanded="visibile" :aria-describedby="id" :aria-label="soloIcona ? testo : undefined" @click="tocca">
      <Info :size="soloIcona ? 15 : 13" aria-hidden="true" /><template v-if="!soloIcona">{{ testo }}</template></button>
    <div :id="id" ref="riquadro" role="tooltip" popover="manual" class="spiegazione" :class="{ sopra: pos.sopra }"
         :style="{ top: `${pos.top}px`, left: `${pos.left}px` }"><slot /></div>
  </div>
</template>

<style scoped>
.sapere { display: inline-block; }
.sapere > button { display: inline-flex; align-items: center; gap: .25rem; background: none; border: 0; padding: 0; min-height: 0;
  color: var(--link); font: inherit; font-size: .82rem; cursor: pointer; }
.spiegazione {
  visibility: hidden; position: fixed; z-index: 2000; inset: auto; margin: 0; border: 0; overflow: visible;
  width: max-content; max-width: min(18rem, calc(100vw - 16px)); padding: .5rem .65rem; border-radius: 4px;
  background: var(--ink, #1f1d1a); color: var(--surface, #fff); font-size: .8rem; line-height: 1.4; font-weight: 400;
  text-align: left; white-space: normal; box-shadow: 0 2px 8px rgb(0 0 0 / .2);
}
/* un ponte invisibile fra pulsante e riquadro: passando dall'uno all'altro il riquadro non si chiude */
.spiegazione::before { content: ''; position: absolute; left: 0; right: 0; top: -6px; height: 6px; }
.spiegazione.sopra::before { top: auto; bottom: -6px; }
.sapere.aperto .spiegazione { visibility: visible; }
.spiegazione :deep(p) { margin: 0 0 .35rem; max-width: none; color: inherit; }
.spiegazione :deep(p:last-child) { margin-bottom: 0; }
.spiegazione :deep(a) { color: inherit; text-decoration: underline; }
.spiegazione :deep(ul) { margin: .2rem 0; padding-left: 1rem; }
.spiegazione :deep(.muted), .spiegazione :deep(strong) { color: inherit; }
</style>
