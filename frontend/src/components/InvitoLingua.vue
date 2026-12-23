<!-- Propone la pagina nella lingua del browser, o in quella scelta un'altra volta (REQ-UI-57). Propone e basta: chi apre un
     indirizzo condiviso vede la lingua di quell'indirizzo. La risposta si ricorda, e l'invito non torna.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later -->
<script setup lang="ts">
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
    <span :lang="lingua.id">{{ lingua.invito }}</span>
    <button type="button" class="vai" :lang="lingua.id" @click="cambiaLingua(lingua.id)">{{ lingua.nome }}</button>
    <button type="button" class="chiudi" :aria-label="tr('Resta in questa lingua')" :title="tr('Resta in questa lingua')" @click="resta">×</button>
  </div>
</template>

<style scoped>
.invito-lingua { display: flex; justify-content: center; align-items: center; gap: .6rem; padding: .35rem .8rem;
  font-size: .88rem; background: var(--highlight); border-bottom: 1px solid var(--line); }
.vai { padding: .2rem .7rem; font-size: inherit; }
.chiudi { padding: .2rem .6rem; font-size: 1.1rem; line-height: 1.2; color: var(--ink); background: none; border-color: transparent; }
</style>
