<!-- Campanella delle notifiche (REQ-UI-18): numero delle non lette, pannello con l'elenco che si apre solo a richiesta,
     collegamento al punto del portale, «segna tutte come lette». Esc o un clic fuori chiudono il pannello.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later -->
<script setup lang="ts">
import { Bell, CheckCheck, ClipboardCheck, Download, Flag, GitMerge, History, Sparkles, TriangleAlert } from 'lucide-vue-next'
import { computed, nextTick, onBeforeUnmount, onMounted, ref, type Component } from 'vue'
import { useRouter } from 'vue-router'
import type { Notifica, TipoNotifica } from '../api'
import { usaAttesa } from '../attesa'
import { caricaElenco, elenco, nonLette, quando, segnaLette } from '../notifiche'
import { vaiAllaRiga } from '../riga'
import Rotella from './Rotella.vue'

const ICONE: Record<TipoNotifica, Component> = {
  arricchimento: Sparkles, importazione: Download, segnalazione: Flag, anomalie: TriangleAlert,
  proposta: GitMerge, versione: History,
}
const router = useRouter()
const aperto = ref(false)
const errore = ref('')
const radice = ref<HTMLElement | null>(null)
const pannello = ref<HTMLElement | null>(null)
const etichetta = computed(() => nonLette.value
  ? `Notifiche: ${nonLette.value} non ${nonLette.value === 1 ? 'letta' : 'lette'}` : 'Notifiche: nessuna da leggere')

const attesa = usaAttesa()
async function apri() {
  aperto.value = !aperto.value
  if (!aperto.value) return
  errore.value = ''
  try { await attesa.durante('elenco', caricaElenco) } catch (e) { errore.value = (e as Error).message }
  await nextTick()
  pannello.value?.focus()
}

async function tutteLette() {
  errore.value = ''
  try { await attesa.durante('lette', () => segnaLette()) } catch (e) { errore.value = (e as Error).message }
}
async function vai(n: Notifica) {
  aperto.value = false
  if (!n.letta) await segnaLette([n.id]).catch(() => {})
  if (n.collegamento) await vaiAllaRiga(router, n.collegamento)
}

function fuori(ev: MouseEvent) {
  if (aperto.value && radice.value && !radice.value.contains(ev.target as Node)) aperto.value = false
}
function tasto(ev: KeyboardEvent) { if (ev.key === 'Escape') aperto.value = false }
onMounted(() => { document.addEventListener('click', fuori); document.addEventListener('keydown', tasto) })
onBeforeUnmount(() => { document.removeEventListener('click', fuori); document.removeEventListener('keydown', tasto) })
</script>

<template>
  <div ref="radice" class="campanella">
    <button type="button" class="icona" :aria-label="etichetta" :title="etichetta" :aria-expanded="aperto"
            aria-controls="pannello-notifiche" @click.stop="apri">
      <Bell :size="22" aria-hidden="true" />
      <span v-if="nonLette" class="contatore" aria-hidden="true">{{ nonLette > 99 ? '99+' : nonLette }}</span>
    </button>
    <div v-if="aperto" id="pannello-notifiche" ref="pannello" class="pannello" role="dialog" aria-label="Notifiche" tabindex="-1">
      <div class="testa">
        <strong>Notifiche</strong>
        <button v-if="nonLette" type="button" class="leggero" :disabled="attesa.di('lette')" :aria-busy="attesa.di('lette')" @click="tutteLette"><CheckCheck :size="16" aria-hidden="true" /> Segna tutte come lette</button>
      </div>
      <p v-if="errore" class="error">{{ errore }}</p>
      <p v-else-if="!elenco.length && attesa.di('elenco')" class="vuoto"><Rotella testo="Carico le notifiche…" /></p>
      <p v-else-if="!elenco.length" class="vuoto"><ClipboardCheck :size="20" aria-hidden="true" /> Nessuna notifica.</p>
      <ul v-else>
        <li v-for="n in elenco" :key="n.id" :class="[n.esito, { nuova: !n.letta }]">
          <button type="button" class="voce" @click="vai(n)">
            <component :is="ICONE[n.tipo]" :size="20" class="tipo" aria-hidden="true" />
            <span class="corpo"><span class="titolo">{{ n.titolo }}</span>
              <span v-if="n.testo" class="testo">{{ n.testo }}</span>
              <span class="quando">{{ quando(n.creata_il) }}<template v-if="!n.letta"> · nuova</template></span></span>
          </button>
        </li>
      </ul>
      <RouterLink class="preferenze" to="/amministrazione?scheda=notifiche" @click="aperto = false">Scegli quali notifiche ricevere</RouterLink>
    </div>
  </div>
</template>

<style scoped>
.campanella { position: relative; }
.icona { position: relative; background: none; border: 0; padding: .35rem; color: var(--ink); cursor: pointer; border-radius: 50%; line-height: 0; }
.icona:hover { background: var(--highlight); }
.contatore { position: absolute; top: -2px; right: -4px; min-width: 1.15rem; height: 1.15rem; padding: 0 .25rem; border-radius: 999px;
  background: var(--rubric); color: var(--accent-ink); font: 600 .7rem/1.15rem var(--font-body); text-align: center; }
.pannello { position: absolute; right: 0; top: calc(100% + .4rem); z-index: 50; width: min(26rem, 92vw); max-height: 70vh; overflow: auto;
  background: var(--surface); color: var(--ink); border: 1px solid var(--line); border-radius: 8px; box-shadow: 0 10px 30px rgb(0 0 0 / .18); }
.testa { display: flex; justify-content: space-between; align-items: center; gap: .5rem; padding: .7rem .9rem; border-bottom: 1px solid var(--line);
  position: sticky; top: 0; background: var(--surface); }
.leggero { background: none; border: 0; color: var(--link); cursor: pointer; display: inline-flex; gap: .3rem; align-items: center; font-size: .85rem; padding: 0; }
ul { list-style: none; margin: 0; padding: 0; }
li + li { border-top: 1px solid var(--line); }
.voce { display: flex; gap: .7rem; width: 100%; text-align: left; padding: .7rem .9rem; background: none; border: 0; color: inherit; cursor: pointer; font: inherit; }
.voce:hover { background: var(--highlight); }
li.nuova .voce { background: color-mix(in srgb, var(--highlight) 60%, transparent); }
li.nuova .titolo { font-weight: 600; }
.tipo { flex: none; margin-top: .15rem; color: var(--muted); }
li.errore .tipo { color: var(--crit); }
li.ok .tipo { color: var(--ok); }
.corpo { display: flex; flex-direction: column; gap: .15rem; min-width: 0; }
.testo { color: var(--muted); font-size: .88rem; overflow-wrap: anywhere; }
.quando { color: var(--muted); font-size: .8rem; }
.vuoto { display: flex; gap: .5rem; align-items: center; color: var(--muted); padding: 1rem .9rem; margin: 0; }
.preferenze { display: block; padding: .6rem .9rem; border-top: 1px solid var(--line); font-size: .85rem; }
</style>
