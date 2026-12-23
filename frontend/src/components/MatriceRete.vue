<!-- Matrice delle adiacenze: una riga e una colonna per persona, una casella colorata per legame, più scura se il
     legame si ripete. Utile per i gruppi (Okoe et al. 2019); dice sempre quante persone mostra sul totale, perché
     l'ordine delle righe non faccia sbagliare la grandezza della rete (Ren et al. 2019).
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). -->
<script setup lang="ts">
import { tr } from '../lingua'
import { computed } from 'vue'
import type { GraphData } from '../api'
import { breve, matrice, type OrdineMatrice } from '../esplora'

const props = defineProps<{ run: GraphData; ordine: OrdineMatrice; scegliOrdine?: boolean; selected?: string | null }>()
const emit = defineEmits<{ select: [id: string]; ordine: [o: OrdineMatrice] }>()
const m = computed(() => matrice(props.run, props.ordine))
const massimo = computed(() => m.value.celle.reduce((x, r) => Math.max(x, ...r), 1))
/** Tre gradazioni: un legame, ripetuto, tra i più forti della matrice. */
function classe(w: number, i: number, j: number) {
  if (i === j) return 'diagonale'
  if (!w) return ''
  return w >= Math.max(3, massimo.value * .6) ? 'forte' : w > 1 ? 'medio' : 'debole'
}
const NOMI: Record<OrdineMatrice, string> = { gruppo: tr('gruppo'), grado: tr('numero di legami'), nome: tr('nome') }
</script>

<template>
  <div class="matrice">
    <div class="testa">
      <p class="muted small">{{ tr('Le {0} persone più collegate su {1} con almeno un legame, ordinate per {2}: ogni casella colorata è un legame, più scura se ripetuto.', { 0: m.mostrate, 1: m.totale, 2: NOMI[ordine] }) }}</p>
      <label v-if="scegliOrdine" class="ordine">{{ tr('Ordina per') }}
        <select :value="ordine" :aria-label="tr('Ordine della matrice')" @change="emit('ordine', ($event.target as HTMLSelectElement).value as OrdineMatrice)">
          <option value="gruppo">{{ tr('gruppo') }}</option><option value="grado">{{ tr('numero di legami') }}</option><option value="nome">{{ tr('nome') }}</option>
        </select></label>
    </div>
    <div class="scorri">
      <table :aria-label="tr('Matrice delle adiacenze di {0} persone', { 0: m.mostrate })">
        <thead><tr><th></th><th v-for="c in m.righe" :key="c.id" scope="col" class="colonna" :title="c.label"><span>{{ breve(c.label) }}</span></th></tr></thead>
        <tbody>
          <tr v-for="(r, i) in m.righe" :key="r.id" :class="{ scelta: String(r.id) === selected }">
            <th scope="row"><button type="button" class="link" @click="emit('select', String(r.id))">{{ breve(r.label) }}</button></th>
            <td v-for="(w, j) in m.celle[i]" :key="j" :class="classe(w, i, j)"
                :title="i === j ? r.label : `${r.label} – ${m.righe[j].label}${w ? `: ${w}` : tr(': nessun legame')}`"></td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<style scoped>
.matrice { padding: .6rem; min-width: 0; }
.testa { display: flex; flex-wrap: wrap; gap: .4rem 1rem; align-items: baseline; }
.testa p { margin: 0 0 .5rem; }
.ordine { flex-direction: row; align-items: center; gap: .4rem; font-size: .85rem; color: var(--muted); }
.small { font-size: .82rem; }
.scorri { overflow: auto; max-height: 560px; }
table { border-collapse: collapse; font-size: .75rem; }
th[scope=row] { text-align: right; white-space: nowrap; padding-right: .3rem; font-weight: 500; }
th.colonna { height: 6.5rem; vertical-align: bottom; padding: 0; }
th.colonna span { display: inline-block; writing-mode: vertical-rl; transform: rotate(180deg); white-space: nowrap; font-weight: 500; max-height: 6.3rem; overflow: hidden; }
td { width: 16px; height: 16px; min-width: 16px; border: 1px solid var(--bg); background: var(--surface); padding: 0; }
td.diagonale { background: var(--line); }
td.debole { background: color-mix(in srgb, var(--rubric) 40%, var(--surface)); }
td.medio { background: color-mix(in srgb, var(--rubric) 75%, var(--surface)); }
td.forte { background: color-mix(in srgb, var(--rubric) 100%, black 25%); }
tr.scelta th { background: var(--highlight); }
.link { background: transparent; border: 0; padding: 0 .1rem; color: var(--link); font-size: .75rem; cursor: pointer; }
.link:hover, .link:focus-visible { text-decoration: underline; }
</style>
