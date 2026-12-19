<!-- Legenda dei legami che è anche il comando dei livelli (REQ-ANA-15). Ogni livello si accende e si spegne con il suo
     campione di colore e tratto: la co-presenza nel testo sottile e grigia, le relazioni dichiarate spesse e del colore
     del loro livello. Un livello senza relazioni nelle fonti scelte resta spento, con il motivo. Nella modalità avanzata
     ogni livello acceso ha un peso: il legame disegnato è la somma pesata dei livelli. Se la co-presenza è accesa con
     altri livelli il server avverte che può nascondere la struttura delle relazioni: la rete aggregata perde
     l'informazione su quale livello regge un legame (Kivelä et al. 2014).
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). -->
<script setup lang="ts">
import { computed } from 'vue'
import { COPRESENZA, PESO_MASSIMO, type LivelloDisponibile } from '../api'
import PerSaperneDiPiu from './PerSaperneDiPiu.vue'

const props = defineProps<{
  disponibili: LivelloDisponibile[]; accesi: string[]; copresenza: boolean; pesi: Record<string, number>
  colori: Record<string, string>; avanzata: boolean; unita: string; avvertenze: string[]
  /** ci sono relazioni inferite (tinta chiara) tra quelle disegnate */
  inferite?: boolean
}>()
const emit = defineEmits<{ cambia: [v: { livelli: string[]; copresenza: boolean; pesi: Record<string, number> }] }>()

const attivabili = computed(() => props.disponibili.filter(l => l.coppie > 0 || props.accesi.includes(l.codice)))
/** I livelli spenti, raggruppati per motivo: una riga per motivo, non una per livello. */
const spenti = computed(() => {
  const per = new Map<string, string[]>()
  for (const l of props.disponibili) {
    if (l.coppie > 0 || props.accesi.includes(l.codice) || !l.motivo) continue
    per.set(l.motivo, [...(per.get(l.motivo) ?? []), l.etichetta])
  }
  return [...per.entries()].map(([motivo, nomi]) => ({ motivo, nomi }))
})
const num = (v: number) => v.toLocaleString('it-IT')

function invia(livelli: string[], copresenza: boolean, pesi: Record<string, number> = props.pesi) {
  emit('cambia', { livelli, copresenza: livelli.length ? copresenza : true, pesi })
}
function alterna(codice: string) {
  const ordine = props.disponibili.map(l => l.codice)
  const accesi = props.accesi.includes(codice) ? props.accesi.filter(x => x !== codice) : [...props.accesi, codice]
  invia(accesi.sort((a, b) => ordine.indexOf(a) - ordine.indexOf(b)), props.copresenza)
}
function pesa(codice: string, valore: string) {
  const v = Math.round(Number(valore) * 10) / 10
  if (!(v > 0)) return
  invia(props.accesi, props.copresenza, { ...props.pesi, [codice]: Math.min(v, PESO_MASSIMO) })
}
const peso = (codice: string) => props.pesi[codice] ?? 1
</script>

<template>
  <fieldset class="livelli-legenda small" aria-describedby="livelli-legenda-nota">
    <legend>Legami nel grafo</legend>
    <ul>
      <li>
        <label :title="accesi.length ? '' : 'La co-presenza si spegne quando è acceso almeno un livello di relazioni'">
          <input type="checkbox" :checked="copresenza" :disabled="!accesi.length" @change="invia(accesi, !copresenza)" />
          <span class="tratto testo" aria-hidden="true"></span> citati {{ unita }}</label>
        <input v-if="avanzata && copresenza && accesi.length" type="number" class="peso" min="0.1" :max="PESO_MASSIMO" step="0.1"
               :value="peso(COPRESENZA)" aria-label="Peso della co-presenza" @change="pesa(COPRESENZA, ($event.target as HTMLInputElement).value)" />
      </li>
      <li v-for="l in attivabili" :key="l.codice">
        <label :title="`${num(l.coppie)} ${l.coppie === 1 ? 'coppia legata' : 'coppie legate'} nell'ambito`">
          <input type="checkbox" :checked="accesi.includes(l.codice)" @change="alterna(l.codice)" />
          <span class="tratto relazione" :style="{ background: colori[l.codice] }" aria-hidden="true"></span>
          {{ l.etichetta }} <small class="muted">({{ num(l.coppie) }})</small></label>
        <input v-if="avanzata && accesi.includes(l.codice)" type="number" class="peso" min="0.1" :max="PESO_MASSIMO" step="0.1"
               :value="peso(l.codice)" :aria-label="`Peso del livello ${l.etichetta}`" @change="pesa(l.codice, ($event.target as HTMLInputElement).value)" />
      </li>
    </ul>
    <PerSaperneDiPiu class="nota">
    <p id="livelli-legenda-nota">
      <template v-if="accesi.length">Misure, «In evidenza», colori e dimensioni dei nodi seguono i livelli accesi<template v-if="avanzata">; il
        legame pesa la somma dei livelli per il loro peso</template>.</template>
      <template v-else>Accendi un livello per aggiungere alla rete le relazioni dichiarate dalle fonti: misure e disegno si ricalcolano.</template>
      <template v-if="inferite"> Tinta piena: relazione dichiarata o convalidata; tinta chiara: inferita, da rivedere.</template>
    </p>
    <p v-for="s in spenti" :key="s.motivo" class="spento"><span class="nomi">{{ s.nomi.join(', ') }}</span>: {{ s.motivo }}</p>
    <slot />
    </PerSaperneDiPiu>
    <p v-for="(a, i) in avvertenze" :key="i" class="avviso" role="status">{{ a }}</p>
  </fieldset>
</template>

<style scoped>
.livelli-legenda { border: 1px solid var(--line); border-radius: var(--radius); padding: .35rem .6rem .45rem; margin: .5rem 0 0; }
.livelli-legenda legend { font-size: .82rem; color: var(--muted); padding: 0 .25rem; }
ul { display: flex; flex-wrap: wrap; gap: .25rem 1.1rem; list-style: none; margin: 0; padding: 0; }
li { display: inline-flex; align-items: center; gap: .3rem; }
label { display: inline-flex; flex-direction: row; align-items: center; gap: .35rem; cursor: pointer; color: var(--ink); font-size: .85rem; }
input[type=checkbox] { margin: 0; padding: 0; min-height: 0; }
input[type=checkbox]:disabled + .tratto { opacity: .6; }
.tratto { display: inline-block; width: 1.5rem; border-radius: 2px; }
.tratto.testo { height: 2px; background: var(--graph-edge, #d6cfc2); outline: 1px solid var(--line); outline-offset: 0; }
.tratto.relazione { height: 4px; }
.peso { width: 4.2rem; font-size: .8rem; padding: .05rem .3rem; }
.nota { margin: .3rem 0 0; }
.nomi { font-style: italic; }
.avviso { margin: .35rem 0 0; }
</style>
