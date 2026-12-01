<!-- Lettore del testo: segmenti con le menzioni evidenziate e la loro provenienza. -->
<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import { get, type Mention, type TextDocument } from '../api'

const props = defineProps<{ version: string }>()
const docs = ref<TextDocument[]>([])
const total = ref(0)
const active = ref<Mention | null>(null)
const error = ref('')

type Piece = { text: string; m?: Mention }
function pieces(text: string, mentions: Mention[]): Piece[] {
  const out: Piece[] = []
  let pos = 0
  for (const m of mentions) {
    if (m.start < pos) continue                       // menzioni annidate: si mostra la più esterna
    if (m.start > pos) out.push({ text: text.slice(pos, m.start) })
    out.push({ text: text.slice(m.start, m.end), m })
    pos = m.end
  }
  if (pos < text.length) out.push({ text: text.slice(pos) })
  return out
}

async function load() {
  try {
    const data = await get<{ documents: TextDocument[]; totale_documenti: number }>(`versioni/${props.version}/testo/`)
    docs.value = data.documents; total.value = data.totale_documenti
  } catch (e) { error.value = (e as Error).message }
}
onMounted(load)
watch(() => props.version, load)
</script>

<template>
  <h1>Lettore del testo</h1>
  <p class="muted">
    <span class="m-person">persona</span> · <span class="m-place">luogo</span> ·
    <span class="m-person m-inferred">inferenza</span> – clic su una menzione per i dettagli.
    Documenti mostrati: {{ docs.length }} di {{ total }}.
  </p>
  <p v-if="error" class="error">{{ error }}</p>
  <div class="grid2" style="grid-template-columns: 3fr 1fr">
    <div>
      <article v-for="d in docs" :key="d.id" class="card">
        <h2>{{ d.title || d.xml_id }}</h2>
        <p v-for="s in d.segments" :key="s.id" style="font-family: Georgia, serif">
          <template v-for="(p, i) in pieces(s.text, s.mentions)" :key="i">
            <span v-if="p.m" :class="[p.m.kind === 'place' ? 'm-place' : 'm-person', p.m.provenance === 'prov-inference' && 'm-inferred']"
                  :title="p.m.label" @click="active = p.m">{{ p.text }}</span>
            <template v-else>{{ p.text }}</template>
          </template>
        </p>
      </article>
    </div>
    <aside class="card" style="position: sticky; top: 1rem; align-self: start">
      <template v-if="active">
        <h2>{{ active.surface }}</h2>
        <p>Entità: <RouterLink :to="{ name: 'scheda', params: { id: active.entity } }">{{ active.label }}</RouterLink></p>
        <p>Provenienza: <code>{{ active.provenance }}</code><br>Certezza: {{ active.cert }}</p>
      </template>
      <p v-else class="muted">Nessuna menzione selezionata.</p>
    </aside>
  </div>
</template>
