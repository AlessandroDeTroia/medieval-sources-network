<!-- Menu dell'utente (REQ-UI-19): iniziale del nome come avatar; nel menu il ruolo, il tema, le proprie decisioni sulle schede (REQ-MOD-15), le preferenze delle
     notifiche, il pannello Django per gli amministratori e l'uscita. Senza accesso: «Accedi» e il tema.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later -->
<script setup lang="ts">
import { tr } from '../lingua'
import { BellRing, ListChecks, LogIn, LogOut, Palette, Settings2 } from 'lucide-vue-next'
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { MIE_DECISIONI, STATIC } from '../api'
import { sessione } from '../sessione'
import { TEMI, applicaTema, tema, type Tema } from '../tema'

defineProps<{ uscendo?: boolean }>()
const emit = defineEmits<{ esci: [] }>()
const aperto = ref(false)
const radice = ref<HTMLElement | null>(null)
const iniziale = computed(() => (sessione.value.utente ?? '?').slice(0, 1).toUpperCase())
const titolo = computed(() => sessione.value.autenticato ? tr('Menu di {0}', { 0: sessione.value.utente ?? '' }) : tr('Tema e accesso'))

function fuori(ev: MouseEvent) {
  if (aperto.value && radice.value && !radice.value.contains(ev.target as Node)) aperto.value = false
}
function tasto(ev: KeyboardEvent) { if (ev.key === 'Escape') aperto.value = false }
onMounted(() => { document.addEventListener('click', fuori); document.addEventListener('keydown', tasto) })
onBeforeUnmount(() => { document.removeEventListener('click', fuori); document.removeEventListener('keydown', tasto) })
</script>

<template>
  <div ref="radice" class="menu-utente">
    <RouterLink v-if="!STATIC && !sessione.autenticato" to="/accedi" class="accedi" :title="tr('Accedi')">
      <LogIn :size="20" aria-hidden="true" /><span class="etichetta">{{ tr('Accedi') }}</span></RouterLink>
    <button type="button" class="avatar" :class="{ anonimo: !sessione.autenticato }" :aria-label="titolo" :title="titolo"
            :aria-busy="uscendo || undefined" :aria-expanded="aperto" aria-controls="menu-utente" @click.stop="aperto = !aperto">
      <template v-if="uscendo" /><template v-else-if="sessione.autenticato">{{ iniziale }}</template><Palette v-else :size="20" aria-hidden="true" />
    </button>
    <div v-if="aperto" id="menu-utente" class="tendina">
      <div v-if="sessione.autenticato" class="chi">
        <strong>{{ sessione.utente }}</strong>
        <span class="muted">{{ sessione.amministratore ? tr('amministratore') : tr('studioso') }}</span>
      </div>
      <label class="voce tema"><Palette :size="18" aria-hidden="true" /> {{ tr('Tema') }}
        <select :value="tema" :aria-label="tr('Tema tipografico')" @change="applicaTema(($event.target as HTMLSelectElement).value as Tema)">
          <option v-for="t in TEMI" :key="t.id" :value="t.id" :title="t.descrizione">{{ t.nome }}</option>
        </select>
      </label>
      <template v-if="sessione.autenticato">
        <RouterLink class="voce" :to="MIE_DECISIONI" @click="aperto = false">
          <ListChecks :size="18" aria-hidden="true" /> {{ tr('Le mie decisioni sulle schede') }}</RouterLink>
        <RouterLink class="voce" to="/amministrazione?scheda=notifiche" @click="aperto = false">
          <BellRing :size="18" aria-hidden="true" /> {{ tr('Preferenze delle notifiche') }}</RouterLink>
        <a v-if="sessione.amministratore" class="voce" href="/admin/"><Settings2 :size="18" aria-hidden="true" /> {{ tr('Pannello Django') }}</a>
        <button type="button" class="voce" @click="aperto = false; emit('esci')"><LogOut :size="18" aria-hidden="true" /> {{ tr('Esci') }}</button>
      </template>
    </div>
  </div>
</template>

<style scoped>
.avatar[aria-busy='true']::before { margin: 0; }
.menu-utente { position: relative; display: flex; align-items: center; gap: .4rem; }
.accedi { display: inline-flex; align-items: center; gap: .3rem; text-decoration: none; color: var(--ink); padding: .3rem .5rem; border-radius: 999px; }
.accedi:hover { background: var(--highlight); }
.avatar { width: 2.1rem; height: 2.1rem; border-radius: 50%; border: 0; cursor: pointer; display: grid; place-items: center;
  background: var(--accent); color: var(--accent-ink); font: 700 1rem var(--font-body); padding: 0; }
.avatar.anonimo { background: none; color: var(--ink); }
.avatar.anonimo:hover { background: var(--highlight); }
.tendina { position: absolute; right: 0; top: calc(100% + .4rem); z-index: 50; min-width: 15rem; padding: .3rem 0;
  background: var(--surface); color: var(--ink); border: 1px solid var(--line); border-radius: 8px; box-shadow: 0 10px 30px rgb(0 0 0 / .18); }
.chi { display: flex; flex-direction: column; padding: .6rem .9rem; border-bottom: 1px solid var(--line); }
.voce { display: flex; align-items: center; gap: .6rem; width: 100%; padding: .55rem .9rem; background: none; border: 0; color: inherit;
  font: inherit; text-decoration: none; cursor: pointer; text-align: left; }
.voce:hover { background: var(--highlight); }
.tema { flex-direction: row; }
.tema select { margin-left: auto; padding: .15rem .3rem; }
@media (max-width: 1023px) { .etichetta { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); } }
</style>
