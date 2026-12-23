<!-- Una riga del registro degli arricchimenti (REQ-UI-45): che cosa è stato avviato e su quale fonte, com'è andata, i
     conteggi che contano di più; il resto a richiesta. Se il lavoro è vivo, l'avanzamento e «Interrompi».
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later -->
<script setup lang="ts">
import { CircleAlert, CircleCheck, CircleStop, Clock, LoaderCircle } from 'lucide-vue-next'
import { computed, type Component } from 'vue'
import type { Arricchimento, ModuloArricchimento } from '../api'
import { conteggi, inEvidenza, parametri } from '../arricchimenti'
import { durata } from '../attivita'
import { quando } from '../notifiche'
import AvanzamentoLavoro from './AvanzamentoLavoro.vue'

const props = defineProps<{ lavoro: Arricchimento; modulo?: ModuloArricchimento; fonti: { id: number; title: string }[] }>()
const emit = defineEmits<{ interrompi: [] }>()

const STATI: Record<Arricchimento['stato'], { icona: Component; classe: string }> = {
  'in coda': { icona: Clock, classe: 'attenzione' }, 'in corso': { icona: LoaderCircle, classe: 'attenzione' },
  finito: { icona: CircleCheck, classe: 'ok' }, errore: { icona: CircleAlert, classe: 'critico' }, interrotto: { icona: CircleStop, classe: '' },
}
const vivo = computed(() => props.lavoro.stato === 'in coda' || props.lavoro.stato === 'in corso')
const tutti = computed(() => conteggi(props.lavoro.esito))
const primi = computed(() => inEvidenza(tutti.value))
const scelte = computed(() => parametri(props.lavoro, props.modulo, props.fonti))
const esatta = (iso: string) => new Date(iso).toLocaleString('it-IT', { dateStyle: 'long', timeStyle: 'short' })
const conProposte = computed(() => props.lavoro.stato === 'finito' && !!props.modulo?.produce?.includes('proposte'))
</script>

<template>
  <li :id="`lavoro-${lavoro.id}`" tabindex="-1" class="lavoro" :class="{ vivo }">
    <div class="capo">
      <strong class="nome">{{ modulo?.titolo ?? lavoro.modulo }}</strong>
      <span class="tag" :class="STATI[lavoro.stato].classe"><component :is="STATI[lavoro.stato].icona" :size="14" aria-hidden="true" /> {{ lavoro.stato }}</span>
    </div>
    <p v-if="scelte.length" class="scelte"><span v-for="s in scelte" :key="s">{{ s }}</span></p>
    <p class="muted dettagli"><time :datetime="lavoro.creato_il" :title="esatta(lavoro.creato_il)">{{ quando(lavoro.creato_il) }}</time>
      <template v-if="lavoro.iniziato_il && lavoro.finito_il"> · durato {{ durata({ creata_il: lavoro.creato_il, iniziata_il: lavoro.iniziato_il, finita_il: lavoro.finito_il }) }}</template><template v-if="lavoro.avviato_da"> · {{ lavoro.avviato_da }}</template></p>
    <AvanzamentoLavoro v-if="vivo" :avanzamento="lavoro.avanzamento" interrompibile :in-coda="lavoro.stato === 'in coda'" @interrompi="emit('interrompi')" />
    <p v-else-if="lavoro.errore" class="esito" :class="{ error: lavoro.stato === 'errore' }">{{ lavoro.errore }}</p>
    <template v-else-if="tutti.length">
      <dl v-if="primi.length" class="numeri"><div v-for="c in primi" :key="c.nome"><dt>{{ c.nome }}</dt><dd>{{ c.valore }}</dd></div></dl>
      <p v-else class="esito muted">Nessuna novità: tutti i conteggi sono a zero.</p>
      <details v-if="tutti.length > primi.length" class="altri">
        <summary>Tutti i conteggi ({{ tutti.length }})</summary>
        <dl><div v-for="c in tutti" :key="c.nome"><dt>{{ c.nome }}</dt><dd>{{ c.valore }}</dd></div></dl>
      </details>
    </template>
    <p v-if="conProposte" class="esito"><RouterLink to="/amministrazione?scheda=proposte">Vai alle proposte da decidere</RouterLink></p>
  </li>
</template>

<style scoped>
.lavoro { max-width: none; padding: .7rem .8rem; border-top: 1px solid var(--line); }
.capo { display: flex; justify-content: space-between; align-items: flex-start; gap: .6rem; }
.nome { line-height: 1.3; overflow-wrap: anywhere; min-width: 0; }
.tag { flex: none; display: inline-flex; align-items: center; gap: .25rem; }
p { margin: .2rem 0 0; max-width: none; }
.scelte { display: flex; flex-wrap: wrap; gap: .1rem .8rem; font-size: .88rem; overflow-wrap: anywhere; }
.dettagli { font-size: .82rem; }
.esito { font-size: .88rem; overflow-wrap: anywhere; }
dl { margin: 0; }
.numeri { display: flex; flex-wrap: wrap; gap: .3rem 1.2rem; margin-top: .4rem; }
.numeri div { display: flex; flex-direction: column-reverse; }
dt { color: var(--muted); font-size: .8rem; line-height: 1.25; }
dd { margin: 0; font-variant-numeric: tabular-nums; }
.numeri dd { font-weight: 700; font-size: 1.1rem; line-height: 1.2; }
.altri { margin-top: .35rem; font-size: .85rem; }
.altri summary { cursor: pointer; color: var(--link); }
.altri dl div { display: flex; justify-content: space-between; gap: 1rem; padding: .15rem 0; border-top: 1px solid var(--line); }
.vivo .tag svg.lucide-loader-circle { animation: gira 1.4s linear infinite; }
@keyframes gira { to { transform: rotate(360deg); } }
@media (prefers-reduced-motion: reduce) { .vivo .tag svg { animation: none; } }
</style>
