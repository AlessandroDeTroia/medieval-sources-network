<!-- Presenze del sovrano secondo i Regesta Imperii (REQ-CON-06, REQ-ARR-23, REQ-ANA-24): tappe in ordine di data,
     ciascuna con luogo, giorni e precisione, i regesti che la attestano e il modo in cui il luogo è stato collegato
     alla scheda del portale. Dati esterni, distinti dalle fonti; un amministratore può rifiutare una presenza con
     una motivazione. Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). -->
<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { get, post, type Presenza, type Presenze, type Tappa } from '../api'
import { usaAttesa } from '../attesa'
import { LOCALE, tr } from '../lingua'
import { caricaSessione, sessione } from '../sessione'
import Rotella from './Rotella.vue'

const props = defineProps<{ entita: number }>()
const dati = ref<Presenze | null>(null)
const errore = ref('')
const attesa = usaAttesa()
const motivazioni = reactive<Record<number, string>>({})

async function carica() {
  errore.value = ''
  try { dati.value = await attesa.durante('dati', () => get<Presenze>(`entita/${props.entita}/presenze/`)) }
  catch (e) { errore.value = (e as Error).message }
}
onMounted(() => { caricaSessione(); carica() })
watch(() => props.entita, carica)

const presenze = computed(() => dati.value?.presenze ?? [])
const perRegesto = computed(() => new Map(presenze.value.map(p => [p.regesto, p])))
const anni = computed(() => {
  const gruppi = new Map<number, Tappa[]>()
  for (const t of dati.value?.tappe ?? []) {
    const anno = Number(t.da.slice(0, 4))
    gruppi.set(anno, [...(gruppi.get(anno) ?? []), t])
  }
  return [...gruppi.entries()].map(([anno, tappe]) => ({ anno, tappe }))
})
const intervallo = computed(() => anni.value.length ? `${anni.value[0].anno}–${anni.value[anni.value.length - 1].anno}` : '')
const collegate = computed(() => presenze.value.filter(p => p.scheda_luogo).length)
const incompatibili = computed(() => presenze.value.filter(p => p.incompatibile_con?.length).length)

/** Le date del regesto scritte nella lingua della pagina; a mezzogiorno UTC, così il fuso non sposta il giorno. */
const data = (iso: string, forma: Intl.DateTimeFormatOptions) => new Date(`${iso}T12:00:00Z`).toLocaleDateString(LOCALE, { ...forma, timeZone: 'UTC' })
const giorno = (iso: string) => data(iso, { day: 'numeric', month: 'long', year: 'numeric' })
function quando(da: string, a: string): string {
  if (da === a) return giorno(da)
  const [ad, md] = da.split('-'), [aa, ma] = a.split('-')
  if (ad === aa && md === ma && da.endsWith('-01') && Number(a.slice(8)) >= 28) return data(da, { month: 'long', year: 'numeric' })
  if (ad === aa && da.endsWith('-01-01') && a.endsWith('-12-31')) return ad
  return `${giorno(da)} – ${giorno(a)}`
}
function voci(t: Tappa): Presenza[] { return t.regesti.map(r => perRegesto.value.get(r)).filter((p): p is Presenza => !!p) }
function metodo(t: Tappa): string { return voci(t)[0]?.collegamento?.metodo ?? '' }
function conflitto(t: Tappa): boolean { return voci(t).some(p => p.incompatibile_con?.length) }

async function rifiuta(p: Presenza) {
  errore.value = ''
  try {
    await attesa.durante(p.id, async () => {
      await post(`dati-esterni/${p.id}/decidi/`, { esito: 'rifiutato', motivazione: motivazioni[p.id] ?? '' }); await carica()
    })
  }
  catch (e) { errore.value = (e as Error).message }
}
</script>

<template>
  <section v-if="presenze.length" class="card" aria-labelledby="titolo-presenze">
    <h2 id="titolo-presenze">{{ tr('Dove era, secondo i Regesta Imperii') }}</h2>
    <p class="muted small">
      {{ tr('{0} regesti datati e localizzati ({1}), uniti in {2} tappe: il luogo di emissione di un atto dice dove si trovava la corte quel giorno. Dati esterni, distinti dalle fonti del portale: regesti dei', { 0: presenze.length, 1: intervallo, 2: dati?.tappe.length }) }} <a href="https://www.regesta-imperii.de/" rel="noopener" target="_blank">Regesta Imperii</a>
      {{ tr('(Accademia di Magonza, CC BY 4.0) con i luoghi normalizzati da') }}
      <a href="https://doi.org/10.1111/ajps.70047" rel="noopener" target="_blank">Müller-Crepon et al. 2025</a>.
      {{ tr('Le date sono quelle del regesto. {0} presenze sono collegate a un luogo del portale', { 0: collegate }) }}<template
        v-if="incompatibili">{{ tr('; {0} lo mettono lo stesso giorno in luoghi lontani e sono segnalate', { 0: incompatibili }) }}</template>.
    </p>
    <p v-if="errore" class="error">{{ errore }}</p>
    <details v-for="g in anni" :key="g.anno" class="anno">
      <summary>{{ g.anno }} <span class="muted small">· {{ g.tappe.length }} {{ g.tappe.length === 1 ? tr('tappa') : tr('tappe') }}</span></summary>
      <ol class="tappe">
        <li v-for="t in g.tappe" :key="t.regesti[0]">
          <strong>{{ quando(t.da, t.a) }}</strong> ·
          <RouterLink v-if="t.scheda_luogo" :to="`/schede/${t.scheda_luogo}`">{{ t.scheda_luogo_nome }}</RouterLink>
          <span v-else>{{ t.luogo }}</span>
          <span v-if="t.scheda_luogo && t.luogo !== t.scheda_luogo_nome" class="muted small">{{ ' ' }}{{ tr('(«{0}» nel regesto)', { 0: t.luogo }) }}</span>
          <span v-if="t.incerta" class="tag" :title="tr('Almeno un regesto è datato solo al mese, all\'anno o a un intervallo')">{{ tr('data incerta') }}</span>
          <span v-if="metodo(t) === 'vicinanza'" class="tag attenzione"
                :title="tr('Luogo collegato solo perché vicinissimo: da controllare')">{{ tr('luogo per vicinanza') }}</span>
          <span v-if="conflitto(t)" class="tag critico"
                :title="tr('Un altro regesto lo stesso giorno lo mette in un luogo lontano')">{{ tr('regesti in contrasto') }}</span>
          <span class="muted small"> · {{ tr('regesti:') }}
            <template v-for="(p, i) in voci(t)" :key="p.id"><template v-if="i">, </template><a :href="p.url" rel="noopener"
              target="_blank">{{ p.regesto }}</a></template>
          </span>
          <ul v-if="sessione.amministratore" class="decidi">
            <li v-for="p in voci(t)" :key="p.id">
              <label>Motivazione per {{ p.regesto }} <input v-model="motivazioni[p.id]" type="text" /></label>
              <button type="button" :disabled="attesa.qualcuna.value" :aria-busy="attesa.di(p.id)" @click="rifiuta(p)">Rifiuta</button>
            </li>
          </ul>
        </li>
      </ol>
    </details>
  </section>
  <p v-else-if="attesa.di('dati')"><Rotella :testo="tr('Cerco le presenze nei Regesta Imperii…')" /></p>
</template>

<style scoped>
.anno summary { cursor: pointer; padding: .15rem 0; }
.tappe { margin: .2rem 0 .6rem; padding-left: 1.6rem; }
.tappe > li { margin: .25rem 0; }
.tappe .tag { margin-left: .4rem; }
.decidi { list-style: none; padding-left: 0; margin: .2rem 0; }
.decidi li { display: flex; gap: .4rem; align-items: center; flex-wrap: wrap; }
</style>
