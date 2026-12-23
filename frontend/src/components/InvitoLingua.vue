<!-- Propone la pagina nella lingua del browser, o in quella scelta un'altra volta (REQ-UI-57). Propone e basta: chi apre un
     indirizzo condiviso vede la lingua di quell'indirizzo. La risposta si ricorda, e l'invito non torna.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later -->
<script setup lang="ts">
import { Globe, X } from 'lucide-vue-next'
import { computed, ref } from 'vue'
import { useRoute } from 'vue-router'
import { LINGUA, LINGUE, TRADOTTE, cambiaLingua, daProporre, ricorda, tr } from '../lingua'

const route = useRoute()
const proposta = ref(daProporre())
const lingua = computed(() => (TRADOTTE.includes(String(route.name)) ? LINGUE.find(l => l.id === proposta.value) : undefined))
function resta() { ricorda(LINGUA); proposta.value = null }
</script>

<template>
  <div v-if="lingua" class="invito-lingua" role="region" :aria-label="tr('Lingua')">
    <Globe class="globo" :size="18" aria-hidden="true" />
    <span :lang="lingua.id">{{ lingua.invito }}</span>
    <button type="button" class="secondary vai" :lang="lingua.id" @click="cambiaLingua(lingua.id)">{{ lingua.nome }}</button>
    <button type="button" class="chiudi" :aria-label="tr('Resta in questa lingua')" :title="tr('Resta in questa lingua')" @click="resta"><X :size="18" aria-hidden="true" /></button>
  </div>
</template>

<style scoped>
.invito-lingua { display: flex; justify-content: center; align-items: center; gap: .6rem; padding: .35rem .8rem;
  font-size: .88rem; background: var(--highlight); border-bottom: 1px solid var(--line); }
.globo { flex: none; color: var(--accent); }
.vai { padding: .2rem .8rem; border-radius: 999px; font-size: inherit; white-space: nowrap; }
.chiudi { display: grid; place-items: center; flex: none; padding: .3rem; border: 0; border-radius: 50%; color: var(--ink); background: none; }
.chiudi:hover { background: var(--surface); }
@media (pointer: coarse) { .chiudi { min-width: 44px; } }
</style>
