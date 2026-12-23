<!-- Attività in corso (REQ-UI-29): accanto alla campanella, il numero dei lavori che girano; il pannello, che si apre
     solo a richiesta, elenca quelli in corso e gli ultimi finiti, con chi li ha avviati, da quanto girano e com'è
     andata; ognuna in coda o in corso si può fermare (REQ-UI-31), e il registro completo, con «Ferma tutto», è in
     Amministrazione. Esc o un clic fuori chiudono il pannello. Solo per gli amministratori.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later -->
<script setup lang="ts">
import { Activity, CircleAlert, CircleCheck, CircleHelp, CircleStop, Clock, LoaderCircle } from 'lucide-vue-next'
import { computed, nextTick, onBeforeUnmount, onMounted, ref, type Component } from 'vue'
import { useRouter } from 'vue-router'
import type { Attivita } from '../api'
import { aggiornaAttivita, attivita, durata, inCorso, interrompiAttivita } from '../attivita'
import { vaiAllaRiga } from '../riga'
import Rotella from './Rotella.vue'
import AvanzamentoLavoro from './AvanzamentoLavoro.vue'
import { quando } from '../notifiche'

const router = useRouter()
const aperto = ref(false)
const radice = ref<HTMLElement | null>(null)
const pannello = ref<HTMLElement | null>(null)
const etichetta = computed(() => inCorso.value
  ? `Attività in corso: ${inCorso.value}` : 'Attività: nulla in corso')
const STATI: Record<string, { icona: Component; classe: string; parola: string }> = {
  'in coda': { icona: Clock, classe: 'coda', parola: 'in coda' },
  'in corso': { icona: LoaderCircle, classe: 'corso', parola: 'in corso' },
  finita: { icona: CircleCheck, classe: 'ok', parola: 'finita' },
  errore: { icona: CircleAlert, classe: 'errore', parola: 'errore' },
  interrotta: { icona: CircleStop, classe: 'muto', parola: 'interrotta' },
}
const stato = (a: Attivita) => a.senza_notizie ? { icona: CircleHelp, classe: 'muto', parola: 'senza notizie' } : STATI[a.stato] ?? STATI['in coda']
const vive = computed(() => attivita.value.filter(a => !a.senza_notizie && (a.stato === 'in coda' || a.stato === 'in corso')))
const altre = computed(() => attivita.value.filter(a => !vive.value.includes(a)))

const caricando = ref(false)
async function apri() {
  aperto.value = !aperto.value
  if (!aperto.value) return
  caricando.value = true
  try { await aggiornaAttivita() } finally { caricando.value = false }
  await nextTick()
  pannello.value?.focus()
}
async function vai(a: Attivita) {
  aperto.value = false
  if (a.collegamento) await vaiAllaRiga(router, a.collegamento)
}
const errore = ref('')
async function interrompi(a: Attivita) {
  errore.value = ''
  try { await interrompiAttivita(a) } catch (e) { errore.value = (e as Error).message }
}
function fuori(ev: MouseEvent) {
  if (aperto.value && radice.value && !radice.value.contains(ev.target as Node)) aperto.value = false
}
function tasto(ev: KeyboardEvent) { if (ev.key === 'Escape') aperto.value = false }
onMounted(() => { document.addEventListener('click', fuori); document.addEventListener('keydown', tasto) })
onBeforeUnmount(() => { document.removeEventListener('click', fuori); document.removeEventListener('keydown', tasto) })
</script>

<template>
  <div ref="radice" class="attivita">
    <button type="button" class="icona" :aria-label="etichetta" :title="etichetta" :aria-expanded="aperto"
            aria-controls="pannello-attivita" @click.stop="apri">
      <LoaderCircle v-if="inCorso" :size="22" class="gira" aria-hidden="true" /><Activity v-else :size="22" aria-hidden="true" />
      <span v-if="inCorso" class="contatore" aria-hidden="true">{{ inCorso > 99 ? '99+' : inCorso }}</span>
    </button>
    <div v-if="aperto" id="pannello-attivita" ref="pannello" class="pannello" role="dialog" aria-label="Attività" tabindex="-1">
      <div class="testa">
        <strong>Attività</strong>
        <span class="muted piccolo" role="status">{{ inCorso ? `${inCorso} in corso` : 'Nulla in corso: puoi passare ad altre operazioni.' }}</span>
        <RouterLink class="piccolo registro" to="/amministrazione?scheda=attivita" @click="aperto = false">Registro e «Ferma tutto»</RouterLink>
      </div>
      <p v-if="errore" class="error piccolo" role="alert">{{ errore }}</p>
      <p v-if="caricando && !attivita.length" class="vuoto"><Rotella testo="Carico le attività…" /></p>
      <p v-else-if="!attivita.length" class="vuoto"><Activity :size="20" aria-hidden="true" /> Nessuna attività registrata.</p>
      <ul v-else>
        <li v-for="a in [...vive, ...altre]" :key="a.id" :class="stato(a).classe">
          <button type="button" class="voce" :disabled="!a.collegamento" @click="vai(a)">
            <component :is="stato(a).icona" :size="20" class="tipo" :class="{ gira: a.stato === 'in corso' && !a.senza_notizie }" aria-hidden="true" />
            <span class="corpo">
              <span class="titolo">{{ a.titolo }}</span>
              <span class="dettagli">{{ stato(a).parola }}<template v-if="a.stato !== 'in coda'"> · {{ durata(a) }}</template>
                · {{ quando(a.creata_il) }}<template v-if="a.avviata_da"> · {{ a.avviata_da }}</template><template v-else> · automatica</template></span>
              <span v-if="a.esito" class="esito">{{ a.esito }}</span>
              <span v-if="a.senza_notizie" class="esito">Nessuna notizia da ore: probabilmente si è interrotta (per esempio un riavvio). Si può riavviare.</span>
            </span>
          </button>
          <AvanzamentoLavoro v-if="a.avanzamento || a.interrompibile" class="sotto" :avanzamento="a.avanzamento"
                             :interrompibile="a.interrompibile" :in-coda="a.stato === 'in coda'" @interrompi="interrompi(a)" />
        </li>
      </ul>
    </div>
  </div>
</template>

<style scoped>
.attivita { position: relative; }
.icona { position: relative; background: none; border: 0; padding: .35rem; color: var(--ink); cursor: pointer; border-radius: 50%; line-height: 0; }
.icona:hover { background: var(--highlight); }
.contatore { position: absolute; top: -2px; right: -4px; min-width: 1.15rem; height: 1.15rem; padding: 0 .25rem; border-radius: 999px;
  background: var(--accent); color: var(--accent-ink); font: 600 .7rem/1.15rem var(--font-body); text-align: center; }
.pannello { position: absolute; right: 0; top: calc(100% + .4rem); z-index: 50; width: min(28rem, 92vw); max-height: 70vh; overflow: auto;
  background: var(--surface); color: var(--ink); border: 1px solid var(--line); border-radius: 8px; box-shadow: 0 10px 30px rgb(0 0 0 / .18); }
.testa { display: flex; justify-content: space-between; align-items: baseline; gap: .5rem; padding: .7rem .9rem; border-bottom: 1px solid var(--line);
  position: sticky; top: 0; background: var(--surface); flex-wrap: wrap; }
.piccolo { font-size: .82rem; }
ul { list-style: none; margin: 0; padding: 0; }
li { max-width: none; }
li + li { border-top: 1px solid var(--line); }
.voce { display: flex; gap: .7rem; width: 100%; text-align: left; padding: .65rem .9rem; background: none; border: 0; color: inherit; cursor: pointer; font: inherit; min-height: 0; }
.voce:disabled { cursor: default; opacity: 1; }
.voce:hover:not(:disabled) { background: var(--highlight); }
.tipo { flex: none; margin-top: .15rem; color: var(--muted); }
li.corso .tipo, li.coda .tipo { color: var(--accent); }
li.ok .tipo { color: var(--ok); }
li.errore .tipo { color: var(--crit); }
.corpo { display: flex; flex-direction: column; gap: .12rem; min-width: 0; }
.titolo { font-weight: 600; overflow-wrap: anywhere; }
.dettagli { color: var(--muted); font-size: .8rem; }
.esito { font-size: .86rem; overflow-wrap: anywhere; }
li.errore .esito { color: var(--crit); }
.sotto { padding: 0 .9rem .65rem 2.6rem; }
.vuoto { display: flex; gap: .5rem; align-items: center; color: var(--muted); padding: 1rem .9rem; margin: 0; }
.gira { animation: gira 1.1s linear infinite; }
@keyframes gira { to { transform: rotate(360deg); } }
@media (prefers-reduced-motion: reduce) { .gira { animation: none; } }
</style>
