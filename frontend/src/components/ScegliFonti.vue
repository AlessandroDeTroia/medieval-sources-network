<!-- Scelta delle fonti in Esplora (REQ-UI-26): con molte edizioni l'elenco di caselle non si usa più. Come per le
     persone, un campo cerca tra le edizioni esistenti (titolo, portale, tipo); una scelta si aggiunge alle altre e si
     toglie con la ×. Nessuna scelta: tutte le fonti dell'ambito. Anche un gruppo di fonti (es. i Registri della
     cancelleria angioina) si cerca per nome e aggiunge in un colpo tutte le sue fonti (REQ-UI-27).
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later -->
<script setup lang="ts">
import { tr } from '../lingua'
import { computed, ref } from 'vue'

export interface EdizioneScelta { id: number; titolo: string; portale: string; tipo: string }
export interface GruppoScelto { id: number; nome: string; edizioni: number[] }
const props = defineProps<{ edizioni: EdizioneScelta[]; scelte: number[]; nomeTipo?: (t: string) => string; quante?: number
  gruppi?: GruppoScelto[]; segnaposto?: string
  /** le scelte si mostrano altrove (es. nell'elenco ordinato di un gruppo) */
  nascondiScelte?: boolean
  /** l'elenco delle edizioni sta ancora arrivando (REQ-UI-37) */
  inArrivo?: boolean }>()
const emit = defineEmits<{ aggiungi: [number]; togli: [number] }>()
const testo = ref('')
const tipo = (t: string) => (props.nomeTipo ? props.nomeTipo(t) : t).toLowerCase()
const trovate = computed(() => {
  const t = testo.value.trim().toLowerCase()
  if (!t) return []
  return props.edizioni
    .filter(e => !props.scelte.includes(e.id) && `${e.titolo} ${e.portale} ${tipo(e.tipo)}`.toLowerCase().includes(t))
    .slice(0, props.quante ?? 8)
})
/** Gruppi con almeno una fonte disponibile e non ancora scelta. */
const gruppiTrovati = computed(() => {
  const t = testo.value.trim().toLowerCase()
  if (!t) return []
  const ci = new Set(props.edizioni.map(e => e.id))
  return (props.gruppi ?? [])
    .map(g => ({ ...g, mancano: g.edizioni.filter(id => ci.has(id) && !props.scelte.includes(id)) }))
    .filter(g => g.mancano.length && g.nome.toLowerCase().includes(t))
})
function aggiungiGruppo(g: { mancano: number[] }) { for (const id of g.mancano) emit('aggiungi', id); testo.value = '' }
const nome = (id: number) => props.edizioni.find(e => e.id === id)?.titolo ?? tr('edizione {id}', { id })
function aggiungi(id: number) { emit('aggiungi', id); testo.value = '' }
function prima() {
  if (gruppiTrovati.value.length) aggiungiGruppo(gruppiTrovati.value[0])
  else if (trovate.value.length) aggiungi(trovate.value[0].id)
}
</script>

<template>
  <div class="scegli-fonti">
    <ul v-if="scelte.length && !nascondiScelte" class="scelte" :aria-label="tr('Fonti scelte')">
      <li v-for="id in scelte" :key="id">
        <span>{{ nome(id) }}</span>
        <button type="button" class="togli" :aria-label="tr('Togli {0}', { 0: nome(id) })" :title="tr('Togli {0}', { 0: nome(id) })" @click="emit('togli', id)">×</button>
      </li>
    </ul>
    <p v-else-if="!nascondiScelte" class="tutte small">{{ tr('Tutte le fonti') }} <span class="muted">({{ inArrivo ? '…' : edizioni.length }})</span></p>
    <input v-model="testo" type="search" :placeholder="segnaposto ?? (scelte.length ? tr('aggiungi un\'altra fonte o un gruppo') : tr('cerca una fonte o un gruppo'))"
           :aria-label="tr('Cerca una fonte')" :aria-busy="inArrivo" autocomplete="off" @keydown.enter.prevent="prima" />
    <ul v-if="trovate.length || gruppiTrovati.length" class="trovate" :aria-label="tr('Fonti trovate')">
      <li v-for="g in gruppiTrovati" :key="`g${g.id}`" class="gruppo"><button type="button" class="link" @click="aggiungiGruppo(g)">
        <strong>{{ g.nome }}</strong> <small class="muted">{{ tr('· gruppo · {0}', { 0: g.mancano.length === 1 ? tr('1 fonte') : tr('{0} fonti', { 0: g.mancano.length }) }) }}</small></button></li>
      <li v-for="e in trovate" :key="e.id"><button type="button" class="link" @click="aggiungi(e.id)">{{ e.titolo }}
        <small class="muted">· {{ tipo(e.tipo) }} · {{ e.portale }}</small></button></li>
    </ul>
    <p v-else-if="testo.trim() && !inArrivo" class="muted small">{{ tr('Nessuna fonte con queste parole') }}<template v-if="edizioni.length">{{ ` ${tr('tra le {0} disponibili', { 0: edizioni.length })}` }}</template>.</p>
  </div>
</template>

<style scoped>
.scelte, .trovate { list-style: none; margin: 0 0 .45rem; padding: 0; display: flex; flex-wrap: wrap; gap: .3rem; }
.scelte li { display: inline-flex; align-items: center; gap: .15rem; background: var(--highlight); border: 1px solid var(--line);
  border-radius: 999px; padding: .1rem .2rem .1rem .6rem; font-size: .85rem; max-width: 100%; }
.scelte span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.togli { border: 0; background: transparent; color: var(--ink); font-size: 1rem; line-height: 1; padding: .1rem .35rem; min-width: 0; min-height: 0; cursor: pointer; }
.togli:hover, .togli:focus-visible { color: var(--crit); }
.tutte { margin: 0 0 .4rem; }
input { width: 100%; }
.trovate { flex-direction: column; gap: 0; margin-top: .3rem; border: 1px solid var(--line); border-radius: 4px; max-height: 14rem; overflow-y: auto; }
.trovate li { max-width: none; }
.trovate li + li { border-top: 1px solid var(--line); }
.link { display: block; width: 100%; background: transparent; border: 0; padding: .3rem .5rem; color: var(--ink); cursor: pointer; text-align: left; font: inherit; font-size: .88rem; }
.link:hover, .link:focus-visible { background: var(--highlight); }
.small { font-size: .8rem; }
</style>
