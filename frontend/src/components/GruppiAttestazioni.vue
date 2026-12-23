<!-- I gruppi di attestazioni di una scheda che forse riunisce più persone (REQ-VAL-22): anni, documenti, chi è citato
     accanto e qualche documento da aprire, per giudicare sui testi prima di dividere.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later -->
<script setup lang="ts">
import type { GruppoAttestazioni } from '../api'
import { contati } from '../correzione'

defineProps<{ gruppi: GruppoAttestazioni[]; isolate: number; postume: number }>()
const anni = (g: GruppoAttestazioni) => g.da === g.a ? String(g.da) : `${g.da}–${g.a}`
</script>

<template>
  <div class="gruppi">
    <section v-for="g in gruppi" :key="`${g.da}-${g.a}`">
      <h4>{{ anni(g) }}</h4>
      <p class="muted">{{ contati(g.documenti, 'documento', 'documenti') }}, {{ contati(g.menzioni, 'menzione', 'menzioni') }}</p>
      <p v-if="g.accanto.length">Accanto: {{ g.accanto.join(', ') }}</p>
      <ul>
        <li v-for="e in g.esempi" :key="e.documento">
          <RouterLink :to="{ name: 'lettore', params: { version: e.versione }, query: { documento: String(e.documento) } }" :title="e.titolo">{{ e.titolo }}</RouterLink>
        </li>
      </ul>
    </section>
    <p v-if="isolate || postume" class="muted fuori">Dividendo, restano sulla scheda:
      <template v-if="isolate">{{ contati(isolate, 'documento isolato', 'documenti isolati') }}</template><template v-if="isolate && postume"> e </template><template v-if="postume">{{ contati(postume, 'menzione', 'menzioni') }} dopo la morte o fuori dalla vita nota</template>.</p>
  </div>
</template>

<style scoped>
.gruppi { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 15rem), 1fr)); gap: .5rem 1.25rem; margin: .5rem 0; font-size: .9rem; }
section { min-width: 0; border-left: 3px solid var(--line); padding-left: .6rem; }
h4 { margin: 0; font-size: 1rem; }
p { margin: .1rem 0; }
ul { margin: .15rem 0 0; padding: 0; list-style: none; }
li { max-width: none; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.fuori { grid-column: 1 / -1; font-size: .85rem; }
</style>
