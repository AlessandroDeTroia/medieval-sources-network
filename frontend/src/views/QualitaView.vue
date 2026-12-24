<!-- Qualità dei dati: la scheda di un corpus (tutto il portale, una raccolta, un gruppo) o di una rete, da leggere, citare
     e scaricare (REQ-QUA-09), e per chi ha un account raccolte e gruppi a confronto (REQ-QUA-08). Le sezioni le scrive
     src/schede-qualita.ts, le stesse del file scaricato.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later -->
<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter, type LocationQueryRaw } from 'vue-router'
import { STATIC, get, type InsiemeQualita, type SchedaQualita } from '../api'
import Rotella from '../components/Rotella.vue'
import { numero } from '../fonti'
import { percento, tr } from '../lingua'
import { anomalieDaRivedere, markdown, sezioni, titolo, type Casella } from '../schede-qualita'
import { visitatore } from '../sessione'

const route = useRoute(), router = useRouter()
const scheda = ref<SchedaQualita | null>(null)
const confronto = ref<InsiemeQualita[]>([])
const errore = ref(''), esito = ref('')
const carico = ref(true)
const origine = window.location.origin

const query = computed(() => Object.fromEntries(Object.entries(route.query).filter(([, v]) => typeof v === 'string' && v)) as Record<string, string>)
/** Da dove si legge la scheda: una rete salvata, la rete di Esplora con gli stessi parametri, o un corpus. */
const lettura = computed((): { percorso: string; parametri: Record<string, string> } => {
  const { rete, tipo, raccolta, gruppo, fonti, ...altri } = query.value
  if (rete && /^\d+$/.test(rete)) return { percorso: `reti/${rete}/scheda/`, parametri: {} }
  const ambito = Object.fromEntries(Object.entries({ raccolta, gruppo, fonti }).filter(([, v]) => v)) as Record<string, string>
  return tipo === 'rete' ? { percorso: 'esplora/scheda/', parametri: { ...altri, ...ambito } } : { percorso: 'qualita/scheda/', parametri: ambito }
})
let richiesta = 0
async function carica() {
  if (STATIC) { carico.value = false; return }
  const mia = ++richiesta
  errore.value = ''; esito.value = ''; carico.value = true
  try {
    const s = await get<SchedaQualita>(lettura.value.percorso, lettura.value.parametri)
    if (mia === richiesta) scheda.value = s
  } catch (e) { if (mia === richiesta) { scheda.value = null; errore.value = (e as Error).message } }
  finally { if (mia === richiesta) carico.value = false }
}
watch(() => JSON.stringify(lettura.value), carica, { immediate: true })

const corpus = computed(() => scheda.value?.genere === 'corpus')
/** Il confronto serve una volta sola, e solo dove si sceglie un corpus. */
watch(() => corpus.value && !visitatore.value && (scheda.value?.insiemi?.length ?? 0) > 1, async si => {
  if (si && !confronto.value.length) try { confronto.value = (await get<{ insiemi: InsiemeQualita[] }>('qualita/')).insiemi } catch { /* la scheda si legge anche senza */ }
}, { immediate: true })

type Scelta = Pick<InsiemeQualita, 'tipo' | 'id' | 'slug'>
const chiave = (i: Scelta): LocationQueryRaw => i.tipo === 'raccolta' ? { raccolta: i.slug } : i.tipo === 'gruppo' ? { gruppo: String(i.id) } : {}
const nome = (i: { tipo: string; nome: string }) => i.tipo === 'portale' ? tr('Tutto il portale') : i.nome
const scelto = computed(() => (scheda.value?.insiemi ?? []).findIndex(i => i.tipo === scheda.value!.ambito.tipo && i.id === scheda.value!.ambito.id))
function scegli(e: Event) {
  const i = scheda.value?.insiemi?.[Number((e.target as HTMLSelectElement).value)]
  if (i) void router.push({ name: 'qualita', query: chiave(i) })
}
const versoEsplora = computed(() => {
  const { tipo: _t, ...resto } = query.value
  return { name: 'esplora', query: resto }
})
const parti = computed(() => scheda.value ? sezioni(scheda.value, origine) : [])
/** Un visitatore apre nel lettore solo le edizioni con una licenza aperta. */
const leggibili = computed(() => new Set((scheda.value?.edizioni ?? []).filter(e => !visitatore.value || e.licenza_aperta).map(e => e.id)))
const apribile = (x: Casella) => x.versione !== undefined && leggibili.value.has(x.versione)

/** Le edizioni valide sullo schema, tra quelle che si sono potute controllare. */
function schema(i: InsiemeQualita) {
  const r = i.indicatori.find(x => x.code === 'conformita_schema')
  return r?.misurate ? tr('{0} su {1}', { 0: r.livelli?.ok ?? 0, 1: r.misurate }) : '–'
}
const quota = (parte: number, tutto: number) => tutto ? percento(parte / tutto) : '–'
const jsonld = computed(() => `/api/${lettura.value.percorso}?${new URLSearchParams({ ...lettura.value.parametri, formato: 'jsonld' })}`)
function scarica() {
  const s = scheda.value
  if (!s) return
  try {
    const url = URL.createObjectURL(new Blob([markdown(s, origine)], { type: 'text/markdown' }))
    const a = document.createElement('a')
    a.href = url; a.download = `msn-scheda-${s.genere}-${s.impronta.slice(0, 12)}.md`; a.click()
    setTimeout(() => URL.revokeObjectURL(url), 1000)
    esito.value = tr('Scaricato {nome}.', { nome: a.download })
  } catch { esito.value = tr('Questo browser non permette di scaricare il file.') }
}
</script>

<template>
  <div class="testa-pagina"><h1>{{ tr('Qualità dei dati') }}</h1></div>
  <p class="muted">{{ tr('Che cosa contengono i dati, quanto sono completi e che cosa non possono dire. Da leggere prima di usarli e da allegare a chi li cita.') }}</p>
  <p v-if="STATIC" class="muted">Nella versione dimostrativa le schede di qualità non ci sono.</p>
  <p v-if="errore" class="error" role="alert">{{ errore }} <RouterLink v-if="Object.keys(query).length" :to="{ name: 'qualita' }">{{ tr('Tutto il portale') }}</RouterLink></p>
  <p v-if="carico && !scheda"><Rotella :testo="tr('Preparo la scheda…')" /></p>

  <article v-if="scheda" class="scheda" :aria-busy="carico">
    <div class="scelta">
      <h2 class="nome">{{ titolo(scheda) }}<Rotella v-if="carico" /></h2>
      <label v-if="corpus && (scheda.insiemi?.length ?? 0) > 1">{{ tr('Scheda di') }}
        <select :value="scelto" @change="scegli">
          <option v-if="scelto < 0" :value="-1">{{ titolo(scheda) }}</option>
          <option v-for="(i, n) in scheda.insiemi" :key="`${i.tipo}-${i.id}`" :value="n">{{ nome(i) }} ({{ i.edizioni }})</option>
        </select></label>
      <RouterLink v-if="!corpus" :to="versoEsplora">{{ tr('Apri la rete in Esplora') }}</RouterLink>
      <span class="scarica">
        <button type="button" class="secondary" @click="scarica">{{ tr('Scarica il testo') }}</button>
        <a :href="jsonld" download>{{ tr('Dati (JSON-LD)') }}</a>
      </span>
    </div>
    <p v-if="esito" class="small" role="status">{{ esito }}</p>

    <details v-if="corpus && confronto.length > 1" class="confronto" :open="scheda.ambito.tipo === 'portale'">
      <summary>{{ tr('Raccolte e gruppi a confronto') }}</summary>
      <div class="scorri" tabindex="0" role="group" :aria-label="tr('Raccolte e gruppi a confronto')"><table>
        <thead><tr><th scope="col">{{ tr('Insieme') }}</th><th scope="col" class="num">{{ tr('Edizioni') }}</th><th scope="col" class="num">{{ tr('Documenti datati') }}</th>
          <th scope="col" class="num">{{ tr('Persone') }}</th><th scope="col" class="num">{{ tr('Persone identificate') }}</th><th scope="col" class="num">{{ tr('Luoghi identificati') }}</th>
          <th scope="col">{{ tr('Schema') }}</th><th scope="col">{{ tr('Anomalie da rivedere') }}</th></tr></thead>
        <tbody><tr v-for="i in confronto" :key="`${i.tipo}-${i.id}`">
          <th scope="row"><RouterLink :to="{ name: 'qualita', query: chiave(i) }">{{ nome(i) }}</RouterLink></th>
          <td class="num">{{ numero(i.edizioni) }}</td><td class="num">{{ quota(i.insieme.datati, i.insieme.documenti) }}</td>
          <td class="num">{{ numero(i.insieme.persone.schede) }}</td><td class="num">{{ quota(i.insieme.persone.identificate, i.insieme.persone.schede) }}</td>
          <td class="num">{{ quota(i.insieme.luoghi.identificate, i.insieme.luoghi.schede) }}</td>
          <td>{{ schema(i) }}</td><td>{{ anomalieDaRivedere(i.anomalie) }}</td></tr></tbody>
      </table></div>
      <p class="muted small">{{ tr('Qui ogni persona e ogni luogo contano una volta sola nell\'insieme. «Schema»: edizioni il cui file rispetta lo schema che dichiara, tra quelle controllate.') }}</p>
    </details>

    <nav class="indice" :aria-label="tr('Sezioni della scheda')"><a v-for="z in parti" :key="z.id" :href="`#${z.id}`">{{ z.titolo }}</a></nav>
    <section v-for="z in parti" :key="z.id" :aria-labelledby="z.id">
      <h3 :id="z.id">{{ z.titolo }}</h3>
      <template v-for="(b, n) in z.blocchi" :key="n">
        <p v-if="b.tipo === 'testo'">{{ b.testo }}</p>
        <ul v-else-if="b.tipo === 'elenco'"><li v-for="v in b.voci" :key="v">{{ v }}</li></ul>
        <dl v-else-if="b.tipo === 'voci'"><div v-for="[k, v] in b.righe" :key="k"><dt>{{ k }}</dt><dd>{{ v }}</dd></div></dl>
        <div v-else class="scorri" tabindex="0" role="group" :aria-label="b.nome"><table>
          <thead><tr><th v-for="k in b.colonne" :key="k" scope="col">{{ k }}</th></tr></thead>
          <tbody><tr v-for="(r, i) in b.righe" :key="i"><td v-for="(x, j) in r" :key="j">
            <RouterLink v-if="apribile(x)" :to="{ name: 'lettore', params: { version: x.versione } }">{{ x.testo }}</RouterLink>
            <a v-else-if="x.url" :href="x.url">{{ x.testo }}</a>
            <span v-else-if="x.livello" class="tag" :class="x.livello">{{ x.testo }}</span>
            <template v-else>{{ x.testo }}</template></td></tr></tbody>
        </table></div>
      </template>
    </section>
  </article>
</template>

<style scoped>
.scheda { max-width: 72rem; }
.scelta { display: flex; flex-wrap: wrap; align-items: center; gap: .5rem 1.2rem; margin: .8rem 0; }
.nome { margin: 0; }
.scelta select { max-width: min(22rem, 100%); }
.scarica { display: flex; flex-wrap: wrap; align-items: center; gap: .4rem .9rem; margin-left: auto; }
.confronto { margin: .8rem 0 1.2rem; }
summary { cursor: pointer; font-weight: 600; padding: .3rem 0; }
.indice { display: flex; flex-wrap: wrap; gap: .3rem 1rem; padding: .5rem 0; border-block: 1px solid var(--line); font-size: .92rem; }
section { margin-top: 1.6rem; }
section > p, section > ul { max-width: 75ch; }
h3 { margin: 0 0 .5rem; scroll-margin-top: 5rem; }
.scorri { overflow-x: auto; margin-bottom: .6rem; }
.scorri th { text-transform: none; letter-spacing: 0; font-size: .85rem; }
.scorri .num { text-align: right; }
tbody th { font-weight: 500; color: inherit; }
dl { margin: 0 0 .7rem; max-width: 60rem; }
dl > div { display: grid; grid-template-columns: minmax(12rem, 22rem) 1fr; gap: .2rem 1rem; padding: .3rem 0; border-bottom: 1px solid var(--line); }
dt { color: var(--muted); }
dd { margin: 0; overflow-wrap: anywhere; font-variant-numeric: tabular-nums; }
@media (max-width: 40rem) { .scorri table { min-width: 44rem; } dl > div { grid-template-columns: 1fr; gap: 0; } .scarica { margin-left: 0; } }
</style>
