<!-- Gli archivi esterni in cui la scheda è identificata, come sigle: WD Wikidata, NS Norman Sicily Project, GN GeoNames…
     (REQ-UI-47). Ogni sigla apre la pagina dell'archivio in una nuova finestra. Con «codici» accanto alla sigla c'è il
     codice. Gli identificativi messi da parte dalla validazione non compaiono.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later -->
<script setup lang="ts">
import { ExternalLink } from 'lucide-vue-next'
import { computed } from 'vue'
import type { ExternalId } from '../api'
import { identificativi } from '../etichette'
import { tr } from '../lingua'

const props = defineProps<{ ids: ExternalId[]; codici?: boolean }>()
const voci = computed(() => identificativi(props.ids).filter(x => !x.ignorato))
</script>

<template>
  <span v-if="voci.length" class="sigle">
    <component :is="x.url ? 'a' : 'span'" v-for="x in voci" :key="x.archivio + x.codice" class="sigla" v-bind="x.url ? { href: x.url, target: '_blank', rel: 'noopener' } : {}"
               :title="`${x.nome}: ${x.codice}${x.url ? ` ${tr('(si apre in una nuova finestra)')}` : ''}`">
      <abbr aria-hidden="true">{{ x.sigla }}</abbr><span class="sr-only">{{ x.nome }}{{ codici ? '' : ` ${x.codice}` }}{{ x.url ? tr(', nuova finestra') : '' }}</span>
      <span v-if="codici" class="codice">{{ x.codice }}</span><ExternalLink v-if="codici && x.url" :size="12" aria-hidden="true" />
    </component>
  </span>
</template>

<style scoped>
.sigle { display: inline-flex; flex-wrap: wrap; gap: .3rem; }
.sigla { display: inline-flex; align-items: center; gap: .3rem; min-height: 1.5rem; padding: 0 .45rem; border: 1px solid var(--line); border-radius: 4px;
  background: var(--surface); color: var(--link); font-size: .78rem; line-height: 1.3; text-decoration: none; }
a.sigla:hover { border-color: var(--accent); background: var(--highlight); text-decoration: none; }
.sigla abbr { font-family: var(--font-data); font-weight: 700; letter-spacing: .03em; }
.codice { font-family: var(--font-data); color: var(--ink); }
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
</style>
