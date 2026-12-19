<!-- Lettore del testo: segmenti con le menzioni evidenziate e la loro provenienza.
     I documenti arrivano per pagine di 50; l'indice permette di cercare un documento per segnatura,
     titolo o anno e di aprirlo. ?documento=<id> apre la pagina del documento e lo porta in vista. -->
<script setup lang="ts">
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { STATIC, get, type DocIndexEntry, type Mention, type TextPage } from '../api'
import NuovaRelazione from '../components/NuovaRelazione.vue'
import { caricaSessione, sessione } from '../sessione'

const props = defineProps<{ version: string }>()
const route = useRoute()
const router = useRouter()
const data = ref<TextPage | null>(null)
const index = ref<DocIndexEntry[]>([])
const active = ref<Mention | null>(null)
const activeSeg = ref<{ id: number; mentions: Mention[] } | null>(null)
const error = ref('')
const search = ref('')
const focus = ref<number | null>(null)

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

const fmtDate = (a?: string | null, b?: string | null) => !a && !b ? '' : a === b || !b ? (a ?? '') : !a ? b : `${a} – ${b}`
const results = computed(() => {
  const q = search.value.trim().toLowerCase()
  if (!q) return []
  return index.value.filter(d => d.xml_id.toLowerCase().includes(q) || (d.title ?? '').toLowerCase().includes(q)
    || (d.date_not_before ?? '').startsWith(q) || (d.date_not_after ?? '').startsWith(q)).slice(0, 30)
})

async function load() {
  error.value = ''
  const doc = route.query.documento ? String(route.query.documento) : ''
  const page = route.query.pagina ? String(route.query.pagina) : ''
  try {
    data.value = await get<TextPage>(`versioni/${props.version}/testo/`, doc ? { documento: doc } : page ? { pagina: page } : {})
    focus.value = doc ? Number(doc) : null
    if (focus.value) { await nextTick(); document.getElementById(`doc-${focus.value}`)?.scrollIntoView?.({ block: 'start' }) }
  } catch (e) { error.value = (e as Error).message }
}
async function loadIndex() {
  try { index.value = (await get<{ documents: DocIndexEntry[] }>(`versioni/${props.version}/indice/`)).documents }
  catch { index.value = [] }                              // senza indice resta la navigazione per pagine
}
function goPage(p: number) { router.push({ name: 'lettore', params: { version: props.version }, query: { pagina: String(p) } }) }
function openDoc(d: DocIndexEntry) { search.value = ''; router.push({ name: 'lettore', params: { version: props.version }, query: { documento: String(d.id) } }) }

onMounted(() => { load(); loadIndex(); if (!STATIC) void caricaSessione() })
watch(() => props.version, () => { load(); loadIndex() })
watch(() => [route.query.pagina, route.query.documento], load)
</script>

<template>
  <h1>Lettore del testo</h1>
  <p class="muted">
    <span class="m-person">persona</span> · <span class="m-place">luogo</span> ·
    <span class="m-person m-inferred">inferenza</span> – clic su una menzione per i dettagli.
  </p>
  <p v-if="error" class="error">{{ error }}</p>
  <div v-if="data" class="naviga">
    <p class="muted">Documenti {{ (data.pagina - 1) * 50 + 1 }}–{{ (data.pagina - 1) * 50 + data.documents.length }} di {{ data.totale_documenti }}
      <template v-if="data.pagine > 1"> · pagina {{ data.pagina }} di {{ data.pagine }}</template></p>
    <div v-if="data.pagine > 1" class="row">
      <button class="secondary" :disabled="data.pagina <= 1" @click="goPage(data.pagina - 1)">Precedenti</button>
      <button class="secondary" :disabled="data.pagina >= data.pagine" @click="goPage(data.pagina + 1)">Successivi</button>
    </div>
    <label v-if="index.length > 1" class="cerca">Cerca un documento
      <input v-model="search" type="search" placeholder="segnatura, titolo o anno (es. 1270)" />
    </label>
    <ul v-if="results.length" class="risultati card">
      <li v-for="d in results" :key="d.id"><a href="#" @click.prevent="openDoc(d)">{{ d.xml_id }}</a>
        <span class="muted"> {{ d.title }} {{ fmtDate(d.date_not_before, d.date_not_after) }}</span></li>
    </ul>
    <p v-else-if="search.trim()" class="muted">Nessun documento trovato.</p>
  </div>
  <div class="lettura">
    <div>
      <article v-for="d in data?.documents ?? []" :id="`doc-${d.id}`" :key="d.id" class="card" :class="{ cercato: d.id === focus }">
        <h2>{{ d.title || d.xml_id }}</h2>
        <p v-if="d.date_not_before || d.date_not_after" class="muted">{{ d.xml_id }} · {{ fmtDate(d.date_not_before, d.date_not_after) }}</p>
        <p v-else-if="d.datazione?.ereditata" class="muted small data-ereditata" :title="d.datazione.nota">
          {{ d.xml_id }} · senza data propria · data ereditata {{ d.datazione.origine === 'fonte' ? 'dalla fonte' : 'dalla raccolta' }}:
          {{ fmtDate(d.datazione.da, d.datazione.a) }}. Vale per tutta l'opera, non per questo passo.</p>
        <p v-for="s in d.segments" :key="s.id" class="testo-fonte">
          <template v-for="(p, i) in pieces(s.text, s.mentions)" :key="i">
            <span v-if="p.m" :class="[p.m.kind === 'place' ? 'm-place' : 'm-person', p.m.provenance === 'prov-inference' && 'm-inferred']"
                  :title="p.m.label" @click="active = p.m; activeSeg = s">{{ p.text }}</span>
            <template v-else>{{ p.text }}</template>
          </template>
        </p>
      </article>
    </div>
    <aside class="card">
      <template v-if="active">
        <h2>{{ active.surface }}</h2>
        <p>Entità: <RouterLink :to="{ name: 'scheda', params: { id: active.entity } }">{{ active.label }}</RouterLink></p>
        <p>Provenienza: <code>{{ active.provenance }}</code><br>Certezza: {{ active.cert }}</p>
        <NuovaRelazione v-if="!STATIC && sessione.amministratore && activeSeg" :segmento="activeSeg.id" :soggetto="active" :menzioni="activeSeg.mentions" />
      </template>
      <p v-else class="muted">Nessuna menzione selezionata.</p>
    </aside>
  </div>
</template>

<style scoped>
.naviga { margin-bottom: 1rem; }
.cerca { max-width: 28rem; margin-top: .6rem; }
.risultati { list-style: none; padding: .6rem 1rem; max-width: 40rem; }
.risultati li { padding: .15rem 0; }
article.cercato { outline: 2px solid var(--accent); outline-offset: 2px; }
</style>
