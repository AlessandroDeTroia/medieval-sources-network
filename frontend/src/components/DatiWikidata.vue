<!-- Dati della scheda letti da Wikidata (REQ-ARR-20, REQ-ARR-21, REQ-UI-11) dal Norman Sicily Project (REQ-ARR-34) e, per i
     luoghi, da GeoNames (REQ-ARR-16), un
     riquadro per archivio: date, cariche, eventi e parentele, sempre distinti dalle fonti, con elemento, data di
     lettura, rango e riferimenti. Parentele verso altre schede del portale, cariche, eventi e identificativi che il
     portale non ha sono proposte: le vedono tutti, le decide un amministratore con una motivazione. Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). -->
<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { get, post, type DatoEsterno } from '../api'
import { usaAttesa } from '../attesa'
import { caricaSessione, sessione } from '../sessione'
import { SCHEMA_ID, periodoEsterno, urlArchivio, urlIdentificativo } from '../etichette'
import { LOCALE, tr } from '../lingua'
import ProveLuogo from './ProveLuogo.vue'
import Rotella from './Rotella.vue'

const props = defineProps<{ entita: number }>()
/** Una proposta è stata decisa: la linea del tempo della scheda è da richiedere (REQ-UI-11). */
const emit = defineEmits<{ deciso: [] }>()
const dati = ref<DatoEsterno[]>([])
const motivazioni = reactive<Record<number, string>>({})
const errore = ref('')
const attesa = usaAttesa()

async function carica() {
  errore.value = ''
  try { dati.value = await attesa.durante('dati', () => get<DatoEsterno[]>(`entita/${props.entita}/esterni/`)) }
  catch (e) { errore.value = (e as Error).message }
}
onMounted(() => { caricaSessione(); carica() })
watch(() => props.entita, carica)

const ORDINE = ['nascita', 'floruit', 'morte', 'carica', 'evento', 'parentela', 'identificativo', 'luogo'] as const
const TITOLI: Record<string, string> = { nascita: tr('Nascita'), morte: tr('Morte'), floruit: tr('Floruit'), carica: tr('Cariche'),
  evento: tr('Eventi'), parentela: tr('Parentele'), identificativo: tr('Identificativi'), luogo: tr('Luogo') }
/** Che cosa aspetta una decisione, contato per tipo: «2 cariche, 1 evento». */
const CONTA: Record<string, [string, string]> = { carica: [tr('carica'), tr('cariche')], evento: [tr('evento'), tr('eventi')],
  parentela: [tr('parentela'), tr('parentele')], identificativo: [tr('identificativo'), tr('identificativi')], luogo: [tr('luogo'), tr('luoghi')] }
const ARCHIVI = ['wikidata', 'norman-sicily', 'geonames'] as const
const DA: Record<string, string> = { wikidata: tr('Da Wikidata'), 'norman-sicily': tr('Dal Norman Sicily Project'), geonames: tr('Da GeoNames') }
/** Un riquadro per archivio, con i suoi dati per tipo: due archivi che non concordano restano visibili entrambi. */
const riquadri = computed(() => ARCHIVI.map(archivio => {
  const voci = dati.value.filter(d => d.archivio === archivio)
  return {
    archivio, elemento: voci[0]?.elemento ?? '', vuoto: !voci.length,
    gruppi: ORDINE.map(t => ({ tipo: t, voci: voci.filter(d => d.tipo === t) })).filter(g => g.voci.length),
    proposte: ORDINE.map(t => ({ t, n: voci.filter(d => d.tipo === t && d.stato === 'proposta').length })).filter(x => x.n)
      .map(({ t, n }) => `${n} ${(CONTA[t] ?? [t, t])[n === 1 ? 0 : 1]}`).join(', '),
    lettura: voci[0] ? new Date(voci[0].letto_il).toLocaleDateString(LOCALE) : '',
  }
}).filter(r => !r.vuoto))

async function decidi(d: DatoEsterno, esito: 'accettato' | 'rifiutato') {
  errore.value = ''
  try {
    await attesa.durante(`${esito}-${d.id}`, async () => {
      await post(`dati-esterni/${d.id}/decidi/`, { esito, motivazione: motivazioni[d.id] ?? '' }); emit('deciso'); await carica()
    })
  }
  catch (e) { errore.value = (e as Error).message }
}
</script>

<template>
  <p v-if="errore" class="error">{{ errore }}</p>
  <p v-if="riquadri.length" class="muted small guida">{{ tr('Dati di archivi esterni, distinti dalle fonti: servono a confrontare e a proporre aggiunte, non sostituiscono ciò che dicono le fonti. Vanno sempre controllati.') }}</p>
  <div v-if="riquadri.length" class="riquadri">
  <section v-for="r in riquadri" :key="r.archivio" class="card" :aria-labelledby="`titolo-${r.archivio}`">
    <h2 :id="`titolo-${r.archivio}`">{{ DA[r.archivio] }}</h2>
    <p v-if="r.archivio === 'wikidata'" class="muted small">
      {{ tr('Elemento') }} <a :href="urlArchivio(r.archivio, r.elemento)" rel="noopener" target="_blank">{{ r.elemento }}</a>{{ tr(', letto il {0}. Un dato senza riferimenti non è verificabile su Wikidata.', { 0: r.lettura }) }}
    </p>
    <p v-else-if="r.archivio === 'geonames'" class="muted small">
      {{ tr('Il nome della scheda cercato su') }} <a href="https://www.geonames.org" rel="noopener" target="_blank">GeoNames</a>
      (<a href="https://creativecommons.org/licenses/by/4.0/" rel="noopener" target="_blank">CC BY 4.0</a>) {{ tr('il {0}, vicino ai luoghi citati negli stessi passi. È un gazetteer moderno: che il luogo sia quello della fonte lo decide un amministratore, e solo allora la scheda riceve identificativo e coordinate.', { 0: r.lettura }) }}
    </p>
    <p v-else class="muted small">
      {{ tr('Scheda') }} <a :href="urlArchivio(r.archivio, r.elemento)" rel="noopener" target="_blank">{{ r.elemento }}</a>{{ tr(', letta il {0} (D. M. Hayes, J. Hayes e collaboratori,', { 0: r.lettura }) }} <a href="https://creativecommons.org/licenses/by/4.0/" rel="noopener" target="_blank">CC BY 4.0</a>).
      {{ tr('Date e titoli come li scrive il progetto, che non indica la fonte di ogni singolo dato.') }}
    </p>
    <p v-if="r.proposte" class="tag attenzione">{{ tr('Proposte per la base comune: {0} ({1})', { 0: r.proposte, 1: sessione.amministratore ? tr('decidi qui sotto') : tr('decide un amministratore') }) }}</p>
    <template v-for="g in r.gruppi" :key="g.tipo">
      <h3>{{ TITOLI[g.tipo] }}</h3>
      <ul class="esterni">
        <li v-for="d in g.voci" :key="d.id">
          <template v-if="d.tipo === 'parentela' || d.tipo === 'carica' || d.tipo === 'evento'">
            <span v-if="d.tipo === 'parentela'">{{ tr(d.rapporto) }}: </span>
            <RouterLink v-if="d.oggetto_scheda" :to="`/schede/${d.oggetto_scheda.id}`">{{ d.oggetto_scheda.label }}</RouterLink>
            <span v-else>{{ d.etichetta || d.oggetto_qid }}</span>
          </template>
          <template v-if="d.tipo === 'identificativo'">{{ SCHEMA_ID[d.rapporto] ?? d.rapporto }}:
            <a :href="urlIdentificativo(d.rapporto, d.etichetta)" rel="noopener" target="_blank">{{ d.etichetta }}</a></template>
          <template v-if="d.tipo === 'luogo'">
            <a :href="urlArchivio(d.archivio, d.elemento)" rel="noopener" target="_blank">{{ d.etichetta }}</a>
            <dl class="prove small"><ProveLuogo :luogo="d.tempo" /></dl>
          </template>
          <span v-if="periodoEsterno(d.tempo)">{{ d.tipo === 'nascita' || d.tipo === 'morte' || d.tipo === 'floruit' ? '' : ' · ' }}{{ periodoEsterno(d.tempo) }}</span>
          <span v-if="d.archivio === 'wikidata'" class="muted small"> · {{ d.riferimenti ? `${d.riferimenti} ${d.riferimenti === 1 ? tr('riferimento') : tr('riferimenti')}` : tr('senza riferimenti') }}<template v-if="d.rango === 'preferred'">{{ ' ' }}· {{ tr('preferito') }}</template></span>
          <span v-if="d.prevale" class="tag ok" :title="tr('Gli archivi in ordine di importanza si scelgono in Amministrazione → Arricchimenti')">{{ tr('vale questa') }}</span>
          <span v-if="d.stato === 'proposta'" class="tag attenzione">{{ tr('proposta') }}</span>
          <span v-else-if="d.stato === 'accettato'" class="tag ok" :title="d.motivazione">{{ d.decisa_da ? tr('accettata da {0}', { 0: d.decisa_da }) : tr('accettata') }}</span>
          <span v-else-if="d.stato === 'rifiutato'" class="tag critico" :title="d.motivazione">{{ tr('rifiutata da {0}', { 0: d.decisa_da }) }}</span>
          <ul v-if="sessione.amministratore && d.avvisi?.length" class="muted small"><li v-for="a in d.avvisi" :key="a">{{ a }}</li></ul>
          <div v-if="d.stato === 'proposta' && sessione.amministratore" class="decidi">
            <label>Motivazione <input v-model="motivazioni[d.id]" type="text" /></label>
            <button type="button" :disabled="attesa.qualcuna.value" :aria-busy="attesa.di(`accettato-${d.id}`)" @click="decidi(d, 'accettato')">Accetta</button>
            <button type="button" :disabled="attesa.qualcuna.value" :aria-busy="attesa.di(`rifiutato-${d.id}`)" @click="decidi(d, 'rifiutato')">Rifiuta</button>
          </div>
        </li>
      </ul>
    </template>
  </section>
  </div>
  <p v-if="!dati.length && attesa.di('dati')"><Rotella :testo="tr('Cerco i dati da archivi esterni…')" /></p>
</template>

<style scoped>
/* gli archivi affiancati: si confrontano senza scorrere */
.guida { max-width: none; margin: 0 0 .6rem; }
.riquadri { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 24rem), 1fr)); gap: .8rem; align-items: start; margin-bottom: 1rem; }
.riquadri .card { margin: 0; }
.card h2 { font-size: 1.05rem; margin: 0 0 .3rem; }
.card h3 { font-size: .85rem; color: var(--muted); font-family: var(--font-body); margin: .7rem 0 .15rem; }
.esterni { margin: 0 0 .6rem; padding-left: 1.2rem; }
.esterni li { margin: .2rem 0; }
.esterni .tag { margin-left: .4rem; }
.prove { display: grid; grid-template-columns: max-content 1fr; gap: .1rem .7rem; margin: .2rem 0; }
.decidi { display: flex; gap: .4rem; align-items: center; flex-wrap: wrap; margin: .3rem 0; }
</style>
