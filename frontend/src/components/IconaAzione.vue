<!-- Pulsante o collegamento con icona e suggerimento (REQ-UI-22). L'etichetta è il nome accessibile e compare
     come suggerimento al passaggio del mouse e al fuoco da tastiera; si chiude con Esc e resta finché il puntatore ci
     sta sopra (WCAG 2.1, criterio 1.4.13). Un'azione «bloccata» resta visibile e raggiungibile, ma dice perché non si
     può fare e chi può farla: anticipa l'esito prima del clic (Vermeulen et al. 2013, doi:10.1145/2470654.2466255).
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later -->
<script setup lang="ts">
import { Lock } from 'lucide-vue-next'
import { computed, nextTick, onBeforeUnmount, ref, type Component } from 'vue'
import type { RouteLocationRaw } from 'vue-router'

const props = withDefaults(defineProps<{
  icona: Component
  etichetta: string
  /** testo accanto all'icona (facoltativo); senza, il pulsante è solo icona */
  testo?: string
  to?: RouteLocationRaw
  premuto?: boolean
  /** motivo per cui l'azione non si può fare: il pulsante resta, con un lucchetto */
  bloccato?: string
  disabilitato?: boolean
  /** la risposta del server sta arrivando (REQ-UI-37): la rotellina al posto dell'icona, e intanto non si ripreme */
  occupato?: boolean
  tipo?: 'button' | 'submit'
  variante?: 'normale' | 'primaria' | 'tenue'
  lato?: 'centro' | 'destra' | 'sinistra'
  ruolo?: string
}>(), { tipo: 'button', variante: 'normale', lato: 'centro', premuto: undefined })
const emit = defineEmits<{ click: [MouseEvent] }>()

let seq = 0
const id = `sugg-${Math.random().toString(36).slice(2, 8)}-${++seq}`
const aperto = ref(false)
const radice = ref<HTMLElement | null>(null)
const nuvola = ref<HTMLElement | null>(null)
/** Posizione fissa sullo schermo: il suggerimento esce dalle tabelle che scorrono e non esce dai bordi. */
const posizione = ref<Record<string, string>>({})
let attesa: ReturnType<typeof setTimeout> | undefined
/** Il suggerimento segue il pulsante anche se la pagina scorre (lo scorrimento arriva anche dal fuoco da tastiera). */
function posiziona() {
  const r = radice.value?.getBoundingClientRect(), t = nuvola.value?.getBoundingClientRect()
  if (!r || !t) return
  const largo = window.innerWidth || document.documentElement.clientWidth
  const alto = window.innerHeight || document.documentElement.clientHeight
  const desiderata = props.lato === 'destra' ? r.right - t.width : props.lato === 'sinistra' ? r.left : r.left + r.width / 2 - t.width / 2
  const left = Math.max(8, Math.min(desiderata, largo - t.width - 8))
  const sotto = r.bottom + 6 + t.height <= alto - 4
  posizione.value = { left: `${left}px`, top: `${sotto ? r.bottom + 6 : Math.max(4, r.top - 6 - t.height)}px` }
}
async function apri() {
  aperto.value = true
  window.addEventListener('scroll', posiziona, { passive: true, capture: true })
  await nextTick()
  posiziona()
}
function mostra(subito = false) {
  clearTimeout(attesa)
  if (subito) void apri()
  else attesa = setTimeout(() => { void apri() }, 350)
}
function nascondi() {
  clearTimeout(attesa); aperto.value = false
  window.removeEventListener('scroll', posiziona, { capture: true })
}
onBeforeUnmount(nascondi)
const suggerimento = computed(() => props.bloccato ? `${props.etichetta} — ${props.bloccato}` : props.etichetta)

function clic(e: MouseEvent) {
  if (props.bloccato || props.disabilitato || props.occupato) { e.preventDefault(); mostra(true); return }
  nascondi()
  emit('click', e)
}
</script>

<template>
  <span ref="radice" class="icona-azione" :class="[variante, { bloccato: !!bloccato, aperto }]"
        @mouseenter="mostra()" @mouseleave="nascondi" @focusin="mostra(true)" @focusout="nascondi" @keydown.esc="nascondi">
    <RouterLink v-if="to && !bloccato" :to="to" class="pulsante" :aria-label="testo ? undefined : etichetta" :aria-describedby="testo ? id : undefined">
      <component :is="icona" :size="18" aria-hidden="true" /><span v-if="testo" class="testo">{{ testo }}</span>
    </RouterLink>
    <button v-else :type="tipo" class="pulsante" :aria-label="testo ? undefined : etichetta" :aria-pressed="ruolo === 'tab' ? undefined : premuto" :aria-selected="ruolo === 'tab' ? !!premuto : undefined"
            :aria-disabled="bloccato || disabilitato || occupato ? 'true' : undefined" :aria-busy="occupato || undefined" :aria-describedby="bloccato || testo ? id : undefined"
            :role="ruolo" @click="clic">
      <component :is="icona" v-if="!occupato" :size="18" aria-hidden="true" /><span v-if="testo" class="testo">{{ testo }}</span>
      <Lock v-if="bloccato" class="lucchetto" :size="11" aria-hidden="true" />
    </button>
    <span :id="id" ref="nuvola" role="tooltip" class="suggerimento" :style="posizione" :hidden="!aperto" :aria-hidden="!testo && !bloccato">{{ suggerimento }}</span>
  </span>
</template>

<style scoped>
.icona-azione { position: relative; display: inline-flex; }
.pulsante { display: inline-flex; align-items: center; justify-content: center; gap: .3rem; min-width: 2.1rem; min-height: 2.1rem;
  padding: .25rem .45rem; border: 1px solid var(--line); border-radius: var(--radius); background: var(--surface); color: var(--ink);
  cursor: pointer; font: inherit; font-size: .88rem; text-decoration: none; position: relative; }
.pulsante:hover { border-color: var(--accent); color: var(--accent); }
.pulsante:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
.pulsante[aria-pressed='true'], .pulsante[aria-selected='true'] { background: var(--accent); color: var(--accent-ink); border-color: var(--accent); }
.primaria .pulsante { background: var(--accent); color: var(--accent-ink); border-color: var(--accent); }
.primaria .pulsante:hover { filter: brightness(1.08); color: var(--accent-ink); }
.tenue .pulsante { border-color: transparent; background: transparent; }
.tenue .pulsante:hover { border-color: var(--line); }
.bloccato .pulsante, .pulsante[aria-disabled='true'] { opacity: .55; cursor: not-allowed; }
.bloccato .pulsante:hover { color: var(--ink); border-color: var(--line); }
/* la distanza la dà già il pulsante */
.pulsante[aria-busy='true']::before { margin-right: 0; width: 18px; height: 18px; }
.pulsante[aria-busy='true'] { opacity: .8; cursor: progress; }
.lucchetto { position: absolute; right: -3px; bottom: -3px; background: var(--surface); border-radius: 50%; padding: 1px; }
.suggerimento { position: fixed; top: 0; left: 0; z-index: 60;
  background: var(--ink); color: var(--surface); font-size: .78rem; line-height: 1.3; padding: .3rem .5rem; border-radius: 4px;
  width: max-content; max-width: 16rem; white-space: normal; text-align: left; pointer-events: auto; box-shadow: 0 2px 8px rgb(0 0 0 / .2); }
.suggerimento[hidden] { display: none; }
</style>
