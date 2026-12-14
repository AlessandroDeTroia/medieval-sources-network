<!-- Per una versione: validità rispetto agli schemi che la fonte dichiara (REQ-VAL-11) e che cosa cambia rispetto alla
     versione importata prima (REQ-VAL-16). I gruppi di cambiamenti sono anche anomalie da decidere nella Revisione.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). -->
<script setup lang="ts">
import { computed } from 'vue'
import type { Confronto, SourceVersion } from '../api'

const props = defineProps<{ versione: SourceVersion }>()
const MAX = 8
const s = computed(() => props.versione.schema ?? null)
const c = computed(() => {
  const x = props.versione.confronto
  return x && 'precedente' in x ? (x as Confronto) : null
})
const num = (x: number | undefined) => (x ?? 0).toLocaleString('it-IT')
const tipi: Record<string, string> = { person: 'persona', place: 'luogo', group: 'gruppo', assente: 'assente' }
const tipo = (t: string) => tipi[t] ?? t
const passaggio = (k: string) => k.split('→').map(tipo).join(' → ')
</script>

<template>
  <h3>Schema dichiarato dalla fonte</h3>
  <p v-if="!s || (!s.schemi?.length && !s.errore)" class="muted">La versione non dichiara uno schema (istruzione
    <code>xml-model</code>): la conformità non si misura.</p>
  <p v-else-if="s.errore" class="error">Controllo non riuscito: {{ s.errore }}</p>
  <template v-else>
    <p>File controllati: <strong>{{ num(s.file_controllati) }}</strong>, validi: <strong>{{ num(s.file_validi) }}</strong>
      <span v-if="s.file_senza_schema" class="muted"> · {{ num(s.file_senza_schema) }} senza schema dichiarato</span></p>
    <ul class="schemi">
      <li v-for="x in s.schemi" :key="x.href">
        <code>{{ x.href }}</code> ({{ x.tipo }}):
        <template v-if="x.stato === 'verificato'">verificato<span v-if="x.non_validi">, {{ num(x.non_validi) }} file non validi</span>
          <span v-if="x.sostituto" class="muted"> · non è nel pacchetto: usato {{ x.origine }}. {{ x.nota }}</span></template>
        <span v-else class="muted">non verificabile: {{ x.motivo }}</span>
      </li>
    </ul>
    <details v-if="s.errori?.length">
      <summary>Primi errori ({{ s.errori.length }})</summary>
      <ul><li v-for="(e, i) in s.errori" :key="i"><code>{{ e.file }}</code><template v-if="e.riga">, riga {{ e.riga }}</template>:
        {{ e.messaggio }}</li></ul>
    </details>
  </template>

  <h3>Rispetto alla versione precedente</h3>
  <p v-if="!c" class="muted">È la prima versione importata di questa fonte.</p>
  <p v-else-if="c.errore" class="error">Confronto con {{ c.precedente_etichetta }} non riuscito: {{ c.errore }}</p>
  <template v-else>
    <p>Confronto con <code>{{ c.precedente_etichetta }}</code>:
      {{ c.stesso_testo ? 'stesso testo' : 'il testo cambia' }} ·
      segmenti {{ num(c.segmenti.prima) }} → {{ num(c.segmenti.dopo) }}
      ({{ num(c.segmenti.testo_cambiato) }} cambiati, {{ num(c.segmenti.rimossi) }} rimossi, {{ num(c.segmenti.aggiunti) }} nuovi) ·
      menzioni {{ num(c.menzioni.prima) }} → {{ num(c.menzioni.dopo) }}
      ({{ num(c.menzioni.cambio_tipo) }} cambiano tipo, {{ num(c.menzioni.cambio_entita) }} cambiano voce,
      {{ num(c.menzioni.rimosse) }} rimosse, {{ num(c.menzioni.aggiunte) }} nuove)</p>
    <p v-if="c.documenti.rimossi.length" class="avviso forte">Documenti rimossi: {{ c.documenti.rimossi.join(', ') }}</p>
    <template v-if="c.menzioni.gruppi_cambio_tipo.length">
      <p>Passaggi di tipo:
        <span v-for="(k, p) in c.menzioni.passaggi_di_tipo" :key="p" class="tag">{{ passaggio(String(p)) }}: {{ num(k) }}</span></p>
      <table>
        <thead><tr><th>Prima</th><th>Ora</th><th class="num">Menzioni</th><th>Forme</th></tr></thead>
        <tbody>
          <tr v-for="g in c.menzioni.gruppi_cambio_tipo.slice(0, MAX)" :key="g.da.id + g.a.id">
            <td>{{ g.da.etichetta }} <span class="muted">({{ tipo(g.da.tipo) }})</span></td>
            <td>{{ g.a.etichetta }} <span class="muted">({{ tipo(g.a.tipo) }})</span></td>
            <td class="num">{{ num(g.n) }}</td><td>{{ g.forme.join(', ') }}</td>
          </tr>
        </tbody>
      </table>
      <p v-if="c.menzioni.gruppi_cambio_tipo.length > MAX" class="muted">e altri {{ c.menzioni.gruppi_cambio_tipo.length - MAX }}
        gruppi: tutti sono anomalie da decidere nella Revisione.</p>
    </template>
    <p v-if="c.entita.identificativi_persi.length">Voci che perdono identificativi esterni:
      {{ c.entita.identificativi_persi.slice(0, MAX).map(x => `${x.entita.etichetta} (${x.persi.join(', ')})`).join('; ') }}</p>
    <p v-if="c.indicatori?.length">Indicatori peggiorati:
      {{ c.indicatori.map(x => `${x.etichetta} da ${x.prima} a ${x.dopo}`).join('; ') }}</p>
  </template>
</template>

<style scoped>
h3 { margin: 1.2rem 0 .4rem; }
.schemi { margin: .2rem 0; padding-left: 1.2rem; }
.tag + .tag { margin-left: .3rem; }
</style>
