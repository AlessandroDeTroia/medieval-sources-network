<!-- Quanto dura un legame (REQ-RET-10), accanto al periodo su cui agisce: le interazioni nell'anno o anche nel seguente,
     una regola per tipo di relazione, legami attivi e parentele insieme o separati. Dice quante relazioni il periodo
     lascia fuori e perché. Il riquadro sta sopra la pagina, come le spiegazioni, e si chiude con Esc o toccando altrove.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later -->
<script setup lang="ts">
import { Hourglass } from 'lucide-vue-next'
import { computed, nextTick, onBeforeUnmount, ref, useId, watch } from 'vue'
import { REGOLE_DURATA, type DurateScelte, type LegamiGuardati, type RegolaDurata, type StatoDurate } from '../api'
import { NOMI_REGOLE } from '../durata'
import { formatoNumeri, tr } from '../lingua'

const props = defineProps<{ stato: StatoDurate; conPeriodo: boolean; conLivelli: boolean; durate: DurateScelte; interazioni: number; legami: LegamiGuardati }>()
const emit = defineEmits<{ durate: [DurateScelte]; interazioni: [number]; legami: [LegamiGuardati] }>()

const GUIDA = 'https://github.com/AlessandroDeTroia/medieval-sources-network/blob/main/docs/durata-legami.md'
const n = formatoNumeri({ maximumFractionDigits: 0 })
const id = useId()
const aperto = ref(false)
const radice = ref<HTMLElement>()
const pulsante = ref<HTMLElement>()
const riquadro = ref<HTMLElement>()
const pos = ref({ top: 0, left: 0 })
const MARGINE = 8

const cambiate = computed(() => props.durate === 'nessuna' || Object.keys(props.durate).length > 0)
const regolaDi = (r: StatoDurate['regole'][number]): RegolaDurata =>
  props.durate === 'nessuna' ? 'interazione' : props.durate[r.tipo] ?? r.predefinita
function cambia(r: StatoDurate['regole'][number], v: RegolaDurata) {
  // da «solo gli anni attestati» si riparte scrivendo ogni tipo, così gli altri restano come si vedono
  const ora: Record<string, RegolaDurata> = props.durate === 'nessuna'
    ? Object.fromEntries(props.stato.regole.filter(x => x.predefinita !== 'interazione').map(x => [x.tipo, 'interazione' as RegolaDurata])) : { ...props.durate }
  if (v === r.predefinita) delete ora[r.tipo]
  else ora[r.tipo] = v
  emit('durate', ora)
}
const fuori = computed(() => {
  const f = props.stato.fuori
  return [f.finito && tr('già finite {0}', { 0: n(f.finito) }), f.non_ancora && tr('non ancora cominciate {0}', { 0: n(f.non_ancora) }),
    f.senza_data && tr('senza una data {0}', { 0: n(f.senza_data) })].filter(Boolean).join(', ')
})

function posiziona() {
  const b = pulsante.value?.getBoundingClientRect(), r = riquadro.value
  if (!b || !r) return
  const sotto = b.bottom + 4
  const top = sotto + r.offsetHeight <= window.innerHeight - MARGINE ? sotto : Math.max(MARGINE, Math.min(b.top - 4 - r.offsetHeight, window.innerHeight - r.offsetHeight - MARGINE))
  pos.value = { top, left: Math.max(MARGINE, Math.min(b.left, window.innerWidth - r.offsetWidth - MARGINE)) }
}
function fuoriDaQui(e: Event) { if (!radice.value?.contains(e.target as Node | null)) aperto.value = false }
function ascolta(si: boolean) {
  const f = si ? 'addEventListener' : 'removeEventListener'
  window[f]('scroll', posiziona, true)
  window[f]('resize', posiziona)
  document[f]('pointerdown', fuoriDaQui, true)
}
watch(aperto, async v => {
  await nextTick()
  if (v) riquadro.value?.showPopover?.()
  else riquadro.value?.hidePopover?.()
  if (v) posiziona()
  ascolta(v)
})
onBeforeUnmount(() => ascolta(false))
function chiudi() { if (aperto.value) { aperto.value = false; pulsante.value?.focus() } }
</script>

<template>
  <span ref="radice" class="durata-legami" @keydown.esc.stop="chiudi">
    <button ref="pulsante" type="button" class="apri-durate" :aria-expanded="aperto" :aria-controls="id" @click="aperto = !aperto">
      <Hourglass :size="13" aria-hidden="true" /> {{ tr('durata dei legami') }}</button>
    <div :id="id" ref="riquadro" popover="manual" class="riquadro-durate" role="group" :aria-label="tr('Durata dei legami')"
         :class="{ aperto }" :style="{ top: `${pos.top}px`, left: `${pos.left}px` }">
      <template v-if="aperto">
        <template v-if="conPeriodo">
          <p>{{ tr('Nel periodo contano i legami che allora esistevano, non quelli già finiti o non ancora cominciati.') }}</p>
          <p v-if="fuori" class="fuori-periodo"><strong>{{ tr('Relazioni fuori dal periodo: {0}.', { 0: fuori }) }}</strong></p>
          <label class="riga"><span>{{ tr('interazioni (citati insieme, azioni, presenze)') }}</span>
            <select :value="interazioni" @change="emit('interazioni', Number(($event.target as HTMLSelectElement).value))">
              <option :value="1">{{ tr('nel loro anno') }}</option><option :value="2">{{ tr('nel loro anno e nel seguente') }}</option></select></label>
        </template>
        <label v-if="conLivelli" class="riga"><span>{{ tr('legami da guardare') }}</span>
          <select class="attivi-potenziali" :value="legami" @change="emit('legami', ($event.target as HTMLSelectElement).value as LegamiGuardati)">
            <option value="">{{ tr('tutti') }}</option><option value="attivi">{{ tr('attivi, senza le parentele') }}</option>
            <option value="potenziali">{{ tr('potenziali, le sole parentele') }}</option></select></label>
        <template v-if="conPeriodo && stato.regole.length">
          <details class="elenco-regole" @toggle="posiziona"><summary>{{ tr('Durata per tipo di legame ({0})', { 0: n(stato.regole.length) }) }}</summary>
            <label v-for="r in stato.regole" :key="r.tipo" class="riga"><span>{{ r.etichetta }}</span>
              <select :value="regolaDi(r)" :class="{ cambiata: regolaDi(r) !== r.predefinita }" @change="cambia(r, ($event.target as HTMLSelectElement).value as RegolaDurata)">
                <option v-for="x in REGOLE_DURATA" :key="x" :value="x">{{ NOMI_REGOLE[x] }}</option></select></label>
          </details>
          <p class="comandi"><button v-if="cambiate" type="button" class="link" @click="emit('durate', {})">{{ tr('Torna alle durate di partenza') }}</button>
            <button v-if="durate !== 'nessuna'" type="button" class="link" @click="emit('durate', 'nessuna')">{{ tr('Conta solo gli anni attestati') }}</button></p>
        </template>
        <p class="muted">{{ tr('Le durate sono convenzioni del portale, non dati delle fonti. Se la fine non è nota, il legame conta fino all\'ultima attestazione.') }}
          <a :href="GUIDA" rel="noopener" target="_blank">{{ tr('Regole e limiti') }}</a></p>
      </template>
    </div>
  </span>
</template>

<style scoped>
.durata-legami { display: inline-flex; }
.apri-durate { display: inline-flex; align-items: center; gap: .25rem; border: 1px dashed var(--line); border-radius: 999px; background: transparent; color: var(--link);
  padding: .15rem .6rem; margin: .1rem 0 .3rem; font: inherit; font-size: .85rem; min-height: 0; cursor: pointer; }
.apri-durate:hover, .apri-durate:focus-visible, .apri-durate[aria-expanded="true"] { border-color: var(--accent); }
.riquadro-durate { display: none; position: fixed; z-index: 2000; inset: auto; margin: 0; width: min(27rem, calc(100vw - 16px)); max-height: min(32rem, calc(100vh - 16px)); overflow-y: auto;
  box-sizing: border-box; padding: .6rem .75rem; border: 1px solid var(--line); border-radius: 6px; background: var(--surface); color: var(--ink); font-size: .85rem; line-height: 1.4;
  white-space: normal; box-shadow: 0 2px 10px rgb(0 0 0 / .18); }
.riquadro-durate.aperto { display: block; }
.riquadro-durate p { margin: 0 0 .4rem; max-width: none; }
label.riga { display: flex; flex-direction: row; color: inherit; align-items: center; justify-content: space-between; gap: .6rem; margin: .2rem 0; }
.riga select { flex: none; width: 13.5rem; max-width: 55%; font-size: .82rem; }
.riga select.cambiata { border-color: var(--accent); font-weight: 600; }
.elenco-regole summary { cursor: pointer; color: var(--link); }
.elenco-regole { border-top: 1px solid var(--line); margin-top: .4rem; padding-top: .3rem; }
.comandi .link { background: none; border: 0; padding: 0; min-height: 0; color: var(--link); font: inherit; text-decoration: underline; cursor: pointer; }
.comandi { display: flex; flex-wrap: wrap; gap: .3rem 1rem; margin-top: .4rem !important; }
</style>
