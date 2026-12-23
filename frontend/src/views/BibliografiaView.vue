<!-- Bibliografia (REQ-UI-40): gli studi usati dal portale, raccolti per temi, con la ricerca e il collegamento alle note
     di metodo che li citano. Il tema scelto sta nell'indirizzo (?tema=…), così si può citare.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later -->
<script setup lang="ts">
import { Search } from 'lucide-vue-next'
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { TEMI, VOCI, cerca, indirizzo, indirizzoNota, nomeNota } from '../bibliografia'

const route = useRoute()
const router = useRouter()
const testo = ref('')
const tema = computed(() => TEMI.find(t => t.id === route.query.tema)?.id ?? '')
const trovate = computed(() => cerca(VOCI, testo.value))
/** Quante voci di ogni tema rispondono alla ricerca. */
const conteggi = computed(() => {
  const n: Record<string, number> = {}
  for (const v of trovate.value) n[v.tema] = (n[v.tema] ?? 0) + 1
  return n
})
const gruppi = computed(() => TEMI
  .filter(t => !tema.value || t.id === tema.value)
  .map(t => ({ ...t, voci: trovate.value.filter(v => v.tema === t.id) }))
  .filter(t => t.voci.length))
const mostrate = computed(() => gruppi.value.reduce((n, g) => n + g.voci.length, 0))

const scegli = (id: string) => router.replace({ query: { ...route.query, tema: id || undefined } })
</script>

<template>
  <h1>Bibliografia</h1>
  <p class="intro">Gli studi, le edizioni e le norme su cui si fonda il portale, ordinati per temi. Sotto ogni voce ci sono le
    note di metodo che la citano. Il segno <span class="tag">non letto per intero</span> riguarda gli studi di cui la nota
    dichiara di aver visto solo una parte, il riassunto o la scheda: ciò che se ne riporta va ricontrollato sul testo. Il
    segno <span class="tag">citato, non letto</span> riguarda le opere riprese dalla bibliografia di uno studio: sono qui come
    rimando, e il portale non ne ricava nulla. Per gli altri, la nota collegata dice come sono stati letti.</p>

  <div class="cerca">
    <Search :size="16" aria-hidden="true" />
    <input v-model="testo" type="search" placeholder="Cerca un autore, un titolo, un anno" aria-label="Cerca nella bibliografia" />
  </div>

  <div class="temi" role="group" aria-label="Temi">
    <button type="button" :aria-pressed="!tema" @click="scegli('')">Tutti i temi <span class="n">{{ trovate.length }}</span></button>
    <button v-for="t in TEMI" :key="t.id" type="button" :aria-pressed="tema === t.id" :disabled="!conteggi[t.id] && tema !== t.id"
            @click="scegli(t.id)">{{ t.nome }} <span class="n">{{ conteggi[t.id] ?? 0 }}</span></button>
  </div>

  <p class="muted esito" role="status">{{ mostrate === 1 ? '1 voce' : `${mostrate} voci` }}</p>

  <section v-for="g in gruppi" :key="g.id" :aria-labelledby="`tema-${g.id}`">
    <h2 :id="`tema-${g.id}`">{{ g.nome }}</h2>
    <p class="muted descrizione">{{ g.descrizione }}</p>
    <ul class="voci">
      <li v-for="v in g.voci" :id="v.id" :key="v.id">
        <span class="autori">{{ v.autori }}</span> ({{ v.anno }}). <cite>{{ v.titolo }}</cite>. {{ v.sede }}.
        <a v-if="indirizzo(v)" :href="indirizzo(v)!" target="_blank" rel="noopener">{{ v.doi ? `doi:${v.doi}` : 'testo o scheda in rete' }}</a>
        <span v-if="v.nonIntero" class="tag">non letto per intero</span>
        <span v-if="v.soloCitata" class="tag">citato, non letto</span>
        <span class="usata">Citato in:
          <template v-for="(n, i) in v.note" :key="n"><template v-if="i">, </template><a :href="indirizzoNota(n)" target="_blank" rel="noopener">{{ nomeNota(n) }}</a></template></span>
      </li>
    </ul>
  </section>
  <p v-if="!gruppi.length" class="muted">Nessuna voce con questa ricerca{{ tema ? ' in questo tema' : '' }}.</p>
</template>

<style scoped>
.intro { max-width: 75ch; }
.cerca { display: flex; align-items: center; gap: .4rem; border: 1px solid var(--line); border-radius: 999px; padding: .15rem .8rem;
  background: var(--surface); color: var(--muted); max-width: 32rem; margin: 1rem 0 .8rem; }
.cerca:focus-within { outline: 2px solid var(--focus); outline-offset: 1px; }
.cerca input { flex: 1; border: 0; background: transparent; padding: .35rem 0; min-width: 0; color: var(--ink); }
.cerca input:focus { outline: none; }
.temi { display: flex; flex-wrap: wrap; gap: .35rem; }
.temi button { font: inherit; font-size: .85rem; border: 1px solid var(--line); border-radius: 999px; background: var(--surface);
  color: var(--ink); padding: .2rem .7rem; min-height: 0; cursor: pointer; }
.temi button:hover:not(:disabled) { background: var(--highlight); }
.temi button[aria-pressed="true"] { background: var(--accent); border-color: var(--accent); color: var(--accent-ink); }
.temi button:disabled { opacity: .5; cursor: default; }
.n { font-family: var(--font-data); font-size: .78rem; }
.esito { margin: .8rem 0 0; font-size: .88rem; }
.descrizione { margin: 0 0 .5rem; }
.voci { list-style: none; margin: 0; padding: 0; }
.voci li { max-width: 85ch; padding: .5rem 0 .5rem 1.4rem; text-indent: -1.4rem; overflow-wrap: anywhere; }
.voci li + li { border-top: 1px solid var(--line); }
.voci li > * { text-indent: 0; }
.autori { font-weight: 600; }
.usata { display: block; font-size: .82rem; color: var(--muted); }
/* sul telefono i temi stanno su una riga che scorre, così le voci si vedono subito */
@media (max-width: 640px) {
  .temi { flex-wrap: nowrap; overflow-x: auto; padding: .2rem .2rem .5rem; }
  .temi button { flex: none; }
}
</style>
