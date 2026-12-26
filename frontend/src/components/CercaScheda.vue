<!-- Cercare una scheda per nome e sceglierla, tra quelle dei tipi ammessi (REQ-MOD-04).
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later. -->
<script setup lang="ts">
import { onBeforeUnmount, ref, watch } from 'vue'
import { get, type Entity, type Page, type SchedaBreve } from '../api'
import { TIPO_ENTITA } from '../etichette'

const props = defineProps<{ tipi: string[]; etichetta: string }>()
const scelta = defineModel<SchedaBreve | null>({ required: true })
const testo = ref('')
const trovate = ref<Entity[]>([])
const cercando = ref(false)
let giro = 0
let timer: ReturnType<typeof setTimeout> | undefined
watch(testo, t => {
  clearTimeout(timer)
  const mio = ++giro
  cercando.value = t.trim().length >= 2
  if (!cercando.value) { trovate.value = []; return }
  timer = setTimeout(async () => {
    try {
      const pagine = await Promise.all(props.tipi.map(kind => get<Page<Entity>>('entita/', { q: t.trim(), kind })))
      if (mio === giro) trovate.value = pagine.flatMap(p => p.results).slice(0, 8)
    } catch { if (mio === giro) trovate.value = [] } finally { if (mio === giro) cercando.value = false }
  }, 250)
})
onBeforeUnmount(() => clearTimeout(timer))
function scegli(e: Entity) { scelta.value = { id: e.id, label: e.label, kind: e.kind }; testo.value = '' }
</script>

<template>
  <div class="cerca-scheda">
    <p v-if="scelta" class="scelta"><strong>{{ scelta.label }}</strong>
      <button type="button" class="link" @click="scelta = null">cambia</button></p>
    <template v-else>
      <label>{{ etichetta }} <input v-model="testo" type="search" placeholder="cerca per nome o forma" :aria-busy="cercando" /></label>
      <ul v-if="trovate.length">
        <li v-for="e in trovate" :key="e.id"><button type="button" class="link" @click="scegli(e)">{{ e.label }}</button>
          <small class="muted"> {{ TIPO_ENTITA[e.kind] ?? 'istituzione' }} · scheda {{ e.id }}</small></li>
      </ul>
      <p v-else-if="testo.trim().length > 1 && !cercando" class="muted small">Nessuna scheda con questo nome.</p>
    </template>
  </div>
</template>

<style scoped>
.scelta { margin: 0 0 .4rem; } ul { list-style: none; margin: 0 0 .4rem; padding: 0; max-height: 11rem; overflow: auto; } li { padding: .1rem 0; }
label { display: block; font-size: .9rem; margin-bottom: .3rem; } label input { width: 100%; }
.link { background: none; border: 0; padding: 0; min-height: 0; color: var(--link); cursor: pointer; font: inherit; text-align: left; text-decoration: underline; }
</style>
