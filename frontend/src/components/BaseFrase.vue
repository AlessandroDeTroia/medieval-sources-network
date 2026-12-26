<!-- Su che cosa poggia una frase di Esplora (REQ-CMP-10): misura, soglia che ne ha scelto le parole, ciò che è incerto, e i
     passi delle fonti dei legami da cui viene. I passi si chiedono solo quando si aprono, con gli stessi filtri della rete.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later. -->
<script setup lang="ts">
import { computed, ref, useId, watch } from 'vue'
import { STATIC, type PassiInsieme, type Relazione } from '../api'
import { formatoNumeri, tr } from '../lingua'
import { PASSI_PER_LEGAME, passiInsieme, relazioniTra, type Base, type Coppia } from '../prove'
import { aperta } from '../sessione'
import Rotella from './Rotella.vue'

const props = withDefaults(defineProps<{
  base: Base
  /** fonti, periodo e unità della rete: gli stessi per i passi */
  ambito: Record<string, string>
  nome: (id: number) => string
  /** la rete conta anche le relazioni dichiarate, o solo quelle */
  relazioni?: boolean; copresenza?: boolean
}>(), { copresenza: true })

interface Voce { coppia: Coppia; insieme: PassiInsieme | null; relazioni: Relazione[]; errore: boolean }
const id = useId()
const aperti = ref(false)
const carico = ref(false)
const voci = ref<Voce[]>([])
const coppie = computed(() => (STATIC ? [] : props.base.coppie ?? []))
const num = formatoNumeri()
let richiesta = 0
async function carica() {
  const mia = ++richiesta
  carico.value = true; voci.value = []
  const lette = await Promise.all(coppie.value.map(async (coppia): Promise<Voce> => {
    const [insieme, relazioni] = await Promise.allSettled([
      !props.copresenza ? Promise.resolve(null) : passiInsieme(props.ambito, ...coppia),
      props.relazioni ? relazioniTra(...coppia) : Promise.resolve([]),
    ])
    return { coppia, insieme: insieme.status === 'fulfilled' ? insieme.value : null, relazioni: relazioni.status === 'fulfilled' ? relazioni.value : [],
      errore: insieme.status === 'rejected' || relazioni.status === 'rejected' }
  }))
  if (mia === richiesta) { voci.value = lette; carico.value = false }
}
// cambiati i filtri la frase poggia su altri passi: quelli aperti si rileggono
watch(() => JSON.stringify([coppie.value, props.ambito, props.relazioni, props.copresenza]), () => { if (aperti.value) void carica() })
function alterna() { aperti.value = !aperti.value; if (aperti.value) void carica(); else richiesta++ }
</script>

<template>
  <div v-if="base.misura || base.soglia || base.incerto || coppie.length || base.scheda" class="base-frase small">
    <span v-if="base.misura" class="muted">{{ tr('misura: {0}', { 0: base.misura }) }}</span>
    <span v-if="base.soglia" class="muted soglia-frase">{{ tr('soglia: {0}', { 0: base.soglia }) }}</span>
    <span v-if="base.incerto" class="incerto">{{ base.incerto }}</span>
    <button v-if="coppie.length" type="button" class="link" :aria-expanded="aperti" :aria-controls="id" @click="alterna">{{ aperti ? tr('Chiudi i passi') : tr('Passi delle fonti') }}</button>
    <RouterLink v-if="base.scheda && aperta('scheda')" :to="{ name: 'scheda', params: { id: base.scheda.id } }">{{ tr('Menzioni di {0}', { 0: base.scheda.label }) }}</RouterLink>
    <div v-if="aperti && coppie.length" :id="id" class="passi-frase" :aria-busy="carico">
      <Rotella v-if="carico" :testo="tr('Cerco i passi…')" />
      <section v-for="v in voci" :key="v.coppia.join('-')">
        <h4>{{ nome(v.coppia[0]) }} – {{ nome(v.coppia[1]) }}</h4>
        <ul>
          <li v-for="r in v.relazioni.slice(0, PASSI_PER_LEGAME)" :key="`r${r.id}`">
            <p class="passo-frase">«{{ r.contesto }}»</p>
            <span class="muted">{{ r.soggetto.label }} {{ r.tipo_etichetta }} {{ r.oggetto.label }}<template v-if="r.origine === 'modulo' && r.status === 'non verificato'"> · {{ tr('inferita') }}</template> · </span>
            <RouterLink v-if="aperta('lettore') && r.versione && r.documento_id" :to="{ name: 'lettore', params: { version: r.versione }, query: { documento: String(r.documento_id) } }">{{ r.fonte }}</RouterLink>
            <span v-else class="muted">{{ r.fonte }}</span>
          </li>
          <li v-for="x in v.insieme?.passi.slice(0, PASSI_PER_LEGAME) ?? []" :key="x.segmento">
            <p class="passo-frase">«{{ x.testo }}»</p>
            <RouterLink v-if="aperta('lettore')" :to="{ name: 'lettore', params: { version: x.versione }, query: { documento: String(x.documento_id) } }">{{ x.fonte }} · {{ x.documento }}</RouterLink>
            <span v-else class="muted">{{ x.fonte }} · {{ x.documento }}</span>
          </li>
        </ul>
        <p v-if="(v.insieme?.totale ?? 0) > PASSI_PER_LEGAME" class="muted">{{ tr('Citati insieme in {0} passi: qui i primi {1}.', { 0: num(v.insieme!.totale), 1: PASSI_PER_LEGAME }) }}</p>
        <p v-if="v.errore" class="muted">{{ tr('I passi non si possono leggere ora.') }}</p>
        <p v-else-if="!v.relazioni.length && !v.insieme?.totale" class="muted">{{ tr('Nessun passo trovato: il legame può venire da un archivio esterno.') }}</p>
      </section>
    </div>
  </div>
</template>

<style scoped>
.base-frase { display: flex; flex-wrap: wrap; gap: .1rem .7rem; align-items: baseline; margin: -.25rem 0 .75rem; font-size: .8rem; line-height: 1.35; }
.incerto { color: var(--warn, #8a5a00); }
.link { background: none; border: 0; padding: 0; min-height: 0; font: inherit; color: var(--link); cursor: pointer; }
.link:hover, .link:focus-visible { text-decoration: underline; }
.passi-frase { flex: 1 1 100%; border-left: 2px solid var(--line); padding-left: .6rem; margin-top: .3rem; }
.passi-frase h4 { margin: .35rem 0 .1rem; font-size: .85rem; }
.passi-frase ul { list-style: none; margin: 0; padding: 0; }
.passi-frase li { margin-bottom: .4rem; }
.passi-frase p { margin: 0 0 .15rem; max-width: none; }
</style>
