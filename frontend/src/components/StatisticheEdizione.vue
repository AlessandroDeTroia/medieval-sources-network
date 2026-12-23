<!-- Qualità di un'edizione nella revisione (REQ-VAL-G6): indicatori della valutazione, che cosa contiene (documenti,
     menzioni, persone, luoghi, gruppi, relazioni) e segnali su che cosa le reti possono dire con questi dati.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). -->
<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { get, type EdizioneRevisione, type ProfiloSchede, type StatisticheEdizione } from '../api'
import { segnali } from '../qualita'
import Rotella from './Rotella.vue'
import TermineSpiegato from './TermineSpiegato.vue'

const props = defineProps<{ edizione: EdizioneRevisione }>()
const s = ref<StatisticheEdizione | null>(null)
const errore = ref('')

async function carica() {
  errore.value = ''
  s.value = null
  try { s.value = await get<StatisticheEdizione>(`versioni/${props.edizione.id}/statistiche/`) }
  catch (e) { errore.value = (e as Error).message }
}
watch(() => props.edizione.id, carica, { immediate: true })

const avvisi = computed(() => s.value ? segnali(s.value) : [])
const pc = (v: number | null | undefined) => v == null ? '–' : `${(100 * v).toLocaleString('it-IT', { maximumFractionDigits: 1 })}%`
const num = (v: number | null | undefined) => v == null ? '–' : v.toLocaleString('it-IT', { maximumFractionDigits: 2 })
const PROVENIENZA: Record<string, string> = {
  'prov-edition': 'testo della fonte', 'prov-editorial': 'intervento editoriale', 'prov-tradition': 'tradizione',
  'prov-normalization': 'normalizzazione', 'prov-inference': 'inferenza', 'prov-interpretation': 'interpretazione', 'prov-external': 'fonte esterna',
}
const DEF = {
  identificate: 'quota delle schede collegate ad almeno un archivio di autorità (Wikidata, VIAF, GeoNames, Pleiades, GND); le chiavi interne della fonte non contano',
  unaVolta: 'quota delle schede che compaiono una volta sola nell\'edizione: legami fragili, spesso nomi difficili da identificare',
  provvisorie: 'schede create dall\'importazione e non ancora riviste',
  inferite: 'menzioni non lette nel testo ma dedotte (identificazioni della fonte o del portale)',
  componente: 'quota delle persone nella parte più grande della rete di co-presenza per frase, con le inferenze',
  senzaLegami: 'persone che non compaiono mai nella stessa frase con un\'altra persona',
}
const profili = computed(() => s.value
  ? ([['Persone', s.value.persone], ['Luoghi', s.value.luoghi], ['Gruppi', s.value.gruppi]] as [string, ProfiloSchede][]).filter(([, p]) => p.schede)
  : [])
/** La certezza è della fonte solo dove la fonte la dichiara: altrove l'assegna la mappatura (REQ-CON-03). */
const dichiarate = computed(() => {
  const n = s.value?.dal_connettore?.menzioni_con_cert
  if (typeof n !== 'number') return null
  return n ? `Certezza dichiarata dalla fonte per ${num(n)} menzioni; per le altre la assegna il portale secondo la provenienza.`
    : 'La fonte non dichiara la certezza delle menzioni: la assegna il portale secondo la provenienza.'
})
const connettore = computed(() => Object.entries(s.value?.dal_connettore ?? {})
  .map(([k, v]) => [k.replaceAll('_', ' '), typeof v === 'object' && v !== null
    ? Object.entries(v as Record<string, unknown>).map(([a, b]) => `${a.replaceAll('_', ' ')}: ${typeof b === 'object' ? JSON.stringify(b) : b}`).join(' · ')
    : String(v)] as [string, string]))
</script>

<template>
  <section class="qualita" aria-labelledby="titolo-qualita">
    <h3 id="titolo-qualita">Qualità della fonte</h3>
    <p v-if="errore" class="error">{{ errore }}</p>
    <table v-if="edizione.indicatori?.length" class="indicatori">
      <thead><tr><th>Indicatore della valutazione</th><th class="num">Valore</th><th>Livello</th></tr></thead>
      <tbody>
        <tr v-for="i in edizione.indicatori" :key="i.code">
          <td>{{ i.label }}<span v-if="i.solo_pubblicazione" class="muted"> (per la pubblicazione)</span></td>
          <td class="num">{{ i.valore == null ? 'non misurato' : pc(i.valore) }}</td>
          <td><span class="tag" :class="i.livello">{{ i.livello }}</span></td>
        </tr>
      </tbody>
    </table>
    <template v-if="s">
      <ul v-if="avvisi.length" class="segnali">
        <li v-for="a in avvisi" :key="a.testo" :class="a.livello">{{ a.testo }}</li>
      </ul>
      <div class="griglia">
        <div class="card">
          <h4>Documenti</h4>
          <dl>
            <dt>documenti</dt><dd>{{ num(s.documenti.totale) }}</dd>
            <dt>datati</dt><dd>{{ num(s.documenti.datati) }} ({{ pc(s.documenti.quota_datati) }})</dd>
            <dt>anni</dt><dd>{{ s.documenti.dal ?? '–' }}–{{ s.documenti.al ?? '–' }}</dd>
            <dt>frasi</dt><dd>{{ num(s.documenti.segmenti) }}</dd>
          </dl>
        </div>
        <div class="card">
          <h4>Menzioni</h4>
          <dl>
            <dt>menzioni</dt><dd>{{ num(s.menzioni.totale) }} <span class="muted">({{ num(s.menzioni.per_documento) }} per documento)</span></dd>
            <dt>dal testo</dt><dd>{{ pc(s.menzioni.dal_testo) }}</dd>
            <dt><TermineSpiegato t="inferite" :valore="pc(s.menzioni.inferite)" :spiega="DEF.inferite" /></dt><dd>{{ pc(s.menzioni.inferite) }}</dd>
            <dt>certezza alta · media · bassa</dt><dd>{{ pc(s.menzioni.certezza.high) }} · {{ pc(s.menzioni.certezza.medium) }} · {{ pc(s.menzioni.certezza.low) }}</dd>
            <dt>riviste da uno studioso</dt><dd>{{ pc(s.menzioni.riviste) }}</dd>
          </dl>
          <p class="muted small">Provenienza: <template v-for="(n, k, i) in s.menzioni.per_provenienza" :key="k">{{ i ? ' · ' : '' }}{{ PROVENIENZA[k] ?? k }} {{ num(n) }}</template></p>
          <p v-if="dichiarate !== null" class="muted small">{{ dichiarate }}</p>
        </div>
        <div v-for="[nome, p] in profili" :key="nome" class="card">
          <h4>{{ nome }}</h4>
          <dl>
            <dt>schede</dt><dd>{{ num(p.schede) }} <span class="muted">({{ num(p.menzioni) }} menzioni)</span></dd>
            <dt><TermineSpiegato t="identificate" :valore="pc(p.identificate)" :spiega="DEF.identificate" /></dt><dd>{{ pc(p.identificate) }}</dd>
            <template v-if="p.con_coordinate !== undefined"><dt>con coordinate</dt><dd>{{ pc(p.con_coordinate) }}</dd></template>
            <dt><TermineSpiegato t="citate una volta" :valore="pc(p.citate_una_volta)" :spiega="DEF.unaVolta" /></dt><dd>{{ pc(p.citate_una_volta) }}</dd>
            <dt><TermineSpiegato t="provvisorie" :valore="pc(p.provvisorie)" :spiega="DEF.provvisorie" /></dt><dd>{{ pc(p.provvisorie) }}</dd>
            <template v-if="p.ricondotte"><dt>ricondotte ad altre</dt><dd>{{ num(p.ricondotte) }}</dd></template>
          </dl>
          <p class="muted small">Più citate:
            <template v-for="(x, i) in p.piu_citate" :key="x.id">{{ i ? ', ' : '' }}<RouterLink :to="`/schede/${x.id}`">{{ x.label }}</RouterLink> ({{ x.menzioni }})</template></p>
        </div>
        <div class="card">
          <h4>Relazioni</h4>
          <dl>
            <dt>persone nella rete per frase</dt><dd>{{ num(s.relazioni.rete_persone.persone) }}</dd>
            <dt>legami di co-presenza</dt><dd>{{ num(s.relazioni.rete_persone.legami) }} <span class="muted">(densità {{ num(s.relazioni.rete_persone.densita) }})</span></dd>
            <dt>parti separate</dt><dd>{{ num(s.relazioni.rete_persone.componenti) }}</dd>
            <dt><TermineSpiegato t="nella parte maggiore" :valore="pc(s.relazioni.rete_persone.quota_componente_principale)" :spiega="DEF.componente" /></dt>
            <dd>{{ pc(s.relazioni.rete_persone.quota_componente_principale) }}</dd>
            <dt><TermineSpiegato t="senza legami" :valore="num(s.relazioni.rete_persone.persone_senza_legami)" :spiega="DEF.senzaLegami" /></dt>
            <dd>{{ num(s.relazioni.rete_persone.persone_senza_legami) }}</dd>
          </dl>
          <p v-if="Object.keys(s.relazioni.fattoidi).length" class="muted small">Dichiarate dalla fonte:
            <template v-for="(n, k, i) in s.relazioni.fattoidi" :key="k">{{ i ? ' · ' : '' }}{{ k }} {{ num(n) }}</template>
            <template v-if="s.relazioni.tipi_piu_frequenti.length"> ({{ s.relazioni.tipi_piu_frequenti.map(t => `${t.tipo} ${t.n}`).join(', ') }})</template></p>
        </div>
        <div v-if="Object.keys(s.archivi_di_autorita).length" class="card">
          <h4>Archivi di autorità</h4>
          <dl><template v-for="(n, k) in s.archivi_di_autorita" :key="k"><dt>{{ k }}</dt><dd>{{ num(n) }} schede</dd></template></dl>
        </div>
      </div>
      <details v-if="connettore.length" class="connettore">
        <summary>Che cosa ha letto il connettore</summary>
        <dl><template v-for="[k, v] in connettore" :key="k"><dt>{{ k }}</dt><dd>{{ v }}</dd></template></dl>
      </details>
    </template>
    <p v-else-if="!errore" ><Rotella testo="Calcolo delle statistiche…" /></p>
  </section>
</template>

<style scoped>
.qualita { margin-top: .8rem; border-top: 1px solid var(--line); padding-top: .6rem; }
.qualita h3 { margin: 0 0 .5rem; }
.indicatori { margin-bottom: .6rem; }
.segnali { margin: .2rem 0 .7rem; padding-left: 1.1rem; }
.segnali li { margin-bottom: .25rem; }
.segnali li.attenzione { color: var(--warn); }
.griglia { display: grid; grid-template-columns: repeat(auto-fill, minmax(230px, 1fr)); gap: .6rem; }
.griglia .card { margin: 0; padding: .6rem .7rem; }
.griglia h4 { margin: 0 0 .35rem; font-size: .95rem; }
dl { display: grid; grid-template-columns: 1fr auto; gap: .15rem .6rem; margin: 0; font-size: .88rem; }
dt { color: var(--muted); }
dd { margin: 0; text-align: right; font-variant-numeric: tabular-nums; }
.connettore { margin-top: .6rem; font-size: .85rem; }
.connettore dl { grid-template-columns: max-content 1fr; }
.connettore dd { text-align: left; overflow-wrap: anywhere; }
</style>
