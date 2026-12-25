<!-- Legenda dei legami che è anche il comando dei livelli (REQ-ANA-15). È un pannello sul disegno della rete, come quello
     della mappa (REQ-UI-43), e si apre e si chiude. Ogni livello si accende e si spegne con il suo campione di colore:
     grigio per la co-presenza nel testo, il colore del livello per le relazioni dichiarate. Un livello senza relazioni nelle fonti scelte resta spento, con il motivo. Nella modalità avanzata
     ogni livello acceso ha un peso: il legame disegnato è la somma pesata dei livelli. Se la co-presenza è accesa con
     altri livelli il server avverte, nelle note sulla rete, che può nascondere la struttura delle relazioni: la rete aggregata perde
     l'informazione su quale livello regge un legame (Kivelä et al. 2014).
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). -->
<script setup lang="ts">
import { formatoNumeri, tr } from '../lingua'
import { computed } from 'vue'
import { COPRESENZA, PESO_MASSIMO, STATIC, type LivelloDisponibile } from '../api'
import { coppieDi, nomeTipoIn, rientrato } from '../tipi-relazione'
import PerSaperneDiPiu from './PerSaperneDiPiu.vue'

const props = defineProps<{
  disponibili: LivelloDisponibile[]; accesi: string[]; copresenza: boolean; pesi: Record<string, number>
  /** il tipo a cui è ristretto un livello, con i più specifici (REQ-MOD-05) */
  relazioni: Record<string, string>
  colori: Record<string, string>; avanzata: boolean; unita: string
  /** ci sono relazioni inferite (tinta chiara) tra quelle disegnate */
  inferite?: boolean
  aperta: boolean
}>()
const emit = defineEmits<{ cambia: [v: { livelli: string[]; copresenza: boolean; pesi: Record<string, number>; relazioni: Record<string, string> }]; apri: [] }>()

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
/** Quanti tipi di legame si vedono, su quanti ce ne sono nell'ambito: si legge anche a pannello chiuso. */
const inVista = computed(() => props.accesi.length + (props.copresenza ? 1 : 0))
const num = formatoNumeri()

function invia(livelli: string[], copresenza: boolean, pesi: Record<string, number> = props.pesi,
  relazioni: Record<string, string> = props.relazioni) {
  emit('cambia', { livelli, copresenza: livelli.length ? copresenza : true, pesi,
    relazioni: Object.fromEntries(Object.entries(relazioni).filter(([k, v]) => v && livelli.includes(k))) })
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
const restringi = (codice: string, tipo: string) => invia(props.accesi, props.copresenza, props.pesi, { ...props.relazioni, [codice]: tipo })
/** La tendina dei tipi serve se c'è da scegliere, o se una scelta fatta altrove ora non ha coppie. */
const siRestringe = (l: LivelloDisponibile) => props.accesi.includes(l.codice) && ((l.tipi?.length ?? 0) > 1 || !!props.relazioni[l.codice])
const peso = (codice: string) => props.pesi[codice] ?? 1
</script>

<template>
  <section class="livelli-legenda" :class="{ aperta }" :aria-label="tr('Legami nel grafo')">
    <button type="button" class="testa" :aria-expanded="aperta" aria-controls="livelli-legenda-corpo" @click="emit('apri')">
      <span class="freccia" aria-hidden="true">{{ aperta ? '▾' : '▸' }}</span>
      <span class="pallini" aria-hidden="true"><span v-if="copresenza" class="campione testo"></span><span
        v-for="k in accesi" :key="k" class="campione" :style="{ background: colori[k] }"></span></span>{{ tr('Legami') }}
      <small class="muted">{{ tr('{inVista} di {1}', { inVista, 1: attivabili.length + 1 }) }}</small></button>
    <div v-show="aperta" id="livelli-legenda-corpo">
      <ul>
        <li>
          <button type="button" class="livello" :aria-pressed="copresenza" :disabled="!accesi.length"
                  :title="accesi.length ? '' : tr('La co-presenza si spegne quando è acceso almeno un livello di relazioni')"
                  @click="invia(accesi, !copresenza)">
            <span class="campione testo" aria-hidden="true"></span>{{ tr('citati {unita}', { unita }) }}</button>
          <input v-if="avanzata && copresenza && accesi.length" type="number" class="peso" min="0.1" :max="PESO_MASSIMO" step="0.1"
                 :value="peso(COPRESENZA)" :aria-label="tr('Peso della co-presenza')" @change="pesa(COPRESENZA, ($event.target as HTMLInputElement).value)" />
        </li>
        <li v-for="l in attivabili" :key="l.codice">
          <button type="button" class="livello" :aria-pressed="accesi.includes(l.codice)"
                  :title="tr('{0} {1} nell\'ambito', { 0: num(l.coppie), 1: l.coppie === 1 ? tr('coppia legata') : tr('coppie legate') })" @click="alterna(l.codice)">
            <span class="campione" :style="{ background: colori[l.codice] }" aria-hidden="true"></span>{{ l.etichetta }}
            <small class="muted">{{ num(coppieDi(l, relazioni[l.codice])) }}</small></button>
          <input v-if="avanzata && accesi.includes(l.codice)" type="number" class="peso" min="0.1" :max="PESO_MASSIMO" step="0.1"
                 :value="peso(l.codice)" :aria-label="tr('Peso del livello {0}', { 0: l.etichetta })" @change="pesa(l.codice, ($event.target as HTMLInputElement).value)" />
          <select v-if="siRestringe(l)" class="tipi-livello" :value="relazioni[l.codice] ?? ''" :aria-label="tr('Relazioni del livello {0}', { 0: l.etichetta })"
                  @change="restringi(l.codice, ($event.target as HTMLSelectElement).value)">
            <option value="">{{ tr('tutte le relazioni') }}</option>
            <option v-if="relazioni[l.codice] && !l.tipi?.some(t => t.codice === relazioni[l.codice])" :value="relazioni[l.codice]">{{ nomeTipoIn(l, relazioni[l.codice]) }} · 0</option>
            <option v-for="t in l.tipi" :key="t.codice" :value="t.codice">{{ rientrato(t.etichetta, t.profondita) }} · {{ num(t.coppie) }}</option>
          </select>
        </li>
      </ul>
      <PerSaperneDiPiu class="nota">
        <p>
          <template v-if="accesi.length">{{ tr('Misure, «In evidenza», colori e dimensioni dei nodi seguono i livelli accesi') }}<template v-if="avanzata">{{ tr('; il legame pesa la somma dei livelli per il loro peso') }}</template>.</template>
          <template v-else-if="!STATIC">{{ tr('Accendi un livello per aggiungere alla rete le relazioni dichiarate dalle fonti: misure e disegno si ricalcolano.') }}</template>
          <template v-if="inferite">{{ ` ${tr('Colore più tenue: relazione inferita, da rivedere.')}` }}</template>
        </p>
        <p v-if="attivabili.some(siRestringe)">{{ tr('Un livello acceso si può restringere a un tipo di relazione. Un tipo generale comprende quelli rientrati sotto di esso e conta ogni coppia una volta sola.') }}</p>
        <p v-for="s in spenti" :key="s.motivo" class="spento"><span class="nomi">{{ s.nomi.join(', ') }}</span>: {{ s.motivo }}</p>
        <p>{{ tr('Legame grigio: co-presenza {unita}, cioè chi è citato con chi, non che rapporto c\'era.', { unita }) }}<template v-if="accesi.length">{{ ` ${tr('Gli archi colorati sono le relazioni dichiarate dalle fonti, anche tra chi non è citato insieme: un clic su un legame ne mostra tipi, livelli e prove.')}` }}</template><template v-if="avanzata && !STATIC">{{ ` ${tr('Le misure per livello sono nel riquadro «Livelli».')}` }}</template></p>
      </PerSaperneDiPiu>
    </div>
  </section>
</template>

<style scoped>
.livelli-legenda { position: absolute; top: .5rem; right: .5rem; z-index: 3; box-sizing: border-box; width: max-content; max-width: min(17rem, calc(100% - 1rem));
  max-height: calc(100% - 1rem); overflow-y: auto; background: color-mix(in srgb, var(--surface) 94%, transparent);
  border: 1px solid var(--line); border-radius: var(--radius); box-shadow: 0 1px 6px rgb(0 0 0 / .15); padding: .25rem .5rem; font-size: .8rem; }
.testa { all: unset; box-sizing: border-box; cursor: pointer; font-weight: 600; display: flex; align-items: center; gap: .35rem; padding: .1rem 0;
  width: 100%; color: var(--ink); }
.testa:focus-visible { outline: 2px solid var(--link); outline-offset: 2px; border-radius: 3px; }
.aperta .testa { margin-bottom: .25rem; }
.freccia { color: var(--muted); width: .7rem; }
.pallini { display: inline-flex; }
.campione { display: inline-block; flex: none; width: .7rem; height: .7rem; border-radius: 50%; }
.campione.testo { background: color-mix(in srgb, var(--graph-edge, #d6cfc2) 80%, var(--ink)); }
.pallini .campione { width: .55rem; height: .55rem; margin-right: -.15rem; border: 1px solid var(--surface); }
ul { display: flex; flex-direction: column; gap: .3rem; list-style: none; margin: 0; padding: 0; }
li { display: flex; flex-wrap: wrap; align-items: center; gap: .3rem; }
.tipi-livello { flex: 1 0 100%; width: 100%; min-width: 0; min-height: 0; font-size: .78rem; padding: .1rem .3rem; }
.livello { flex: 1; display: inline-flex; align-items: center; gap: .4rem; min-height: 0; padding: .15rem .5rem; font-size: .8rem; text-align: left;
  background: var(--surface); color: var(--muted); border: 1px solid var(--line); border-radius: 999px; }
.livello small { margin-left: auto; }
.livello[aria-pressed=true] { color: var(--ink); border-color: var(--ink); }
.livello[aria-pressed=false] .campione { opacity: .3; }
.livello:disabled { opacity: 1; cursor: default; }
.peso { width: 3.6rem; min-height: 0; font-size: .8rem; padding: .05rem .3rem; }
.nota { margin: .3rem 0 .1rem; }
.nomi { font-style: italic; }
</style>
