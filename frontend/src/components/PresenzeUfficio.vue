<!-- Presenze d'ufficio (REQ-RET-13): chi compare negli atti per la sua funzione, perché lo si dice, e la stessa rete con e
     senza di loro. Il conto parte quando lo si chiede o quando il comando è acceso. Nessuno esce dalla rete finché non si
     preme il comando; chi esce è nominato e si può rimettere, uno per uno.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later -->
<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { get, type ConfrontoUfficio, type PresenzaUfficio, type RigaUfficio } from '../api'
import { formatoNumeri, percento, tr } from '../lingua'
import { perche } from '../ufficio'
import Rotella from './Rotella.vue'

const props = defineProps<{ parametri: Record<string, string>; attivo: boolean; tieni: number[]; togli: number[] }>()
const emit = defineEmits<{ scegli: [id: number]; comando: [acceso: boolean]; tieni: [ids: number[]]; togli: [ids: number[]] }>()

const GUIDA = 'https://github.com/AlessandroDeTroia/medieval-sources-network/blob/main/docs/presenze-ufficio.md'
/** quante si elencano prima di «mostra tutte» */
const IN_VISTA = 8
const n = formatoNumeri({ maximumFractionDigits: 0 })
const piccolo = formatoNumeri({ maximumSignificantDigits: 2 })

const chiesto = ref(false)
const tutte = ref(false)
const dati = ref<ConfrontoUfficio | null>(null)
const errore = ref('')
const carico = ref(false)
const aperto = computed(() => props.attivo || chiesto.value)
// quanti nodi si disegnano non conta: il confronto è sulla rete intera
const chiave = computed(() => { const { limite: _l, ...resto } = props.parametri; return JSON.stringify(resto) })
let richiesta = 0
watch([chiave, aperto], async ([k, si]) => {
  if (!si) return
  const mia = ++richiesta
  errore.value = ''; carico.value = true
  try {
    const r = await get<ConfrontoUfficio>('esplora/ufficio/', JSON.parse(k))
    if (mia === richiesta) dati.value = r
  } catch (e) { if (mia === richiesta) { errore.value = (e as Error).message; dati.value = null } }
  finally { if (mia === richiesta) carico.value = false }
}, { immediate: true })

const elenco = computed(() => { const p = dati.value?.persone ?? []; return tutte.value ? p : p.slice(0, IN_VISTA) })
function cambia(x: PresenzaUfficio) {
  if (x.segno === 'mano') emit('togli', props.togli.filter(i => i !== x.id))
  else emit('tieni', x.stato === 'tenuta' ? props.tieni.filter(i => i !== x.id) : [...props.tieni, x.id])
}
const c = computed(() => dati.value?.confronto ?? null)
const RIGHE = computed(() => c.value ? ([
  [tr('Nodi'), n(c.value.con.nodi), n(c.value.senza.nodi)], [tr('Legami'), n(c.value.con.legami), n(c.value.senza.legami)],
  [tr('Densità'), piccolo(c.value.con.densita), piccolo(c.value.senza.densita)], [tr('Parti separate'), n(c.value.con.componenti), n(c.value.senza.componenti)],
  [tr('Nodi della parte maggiore'), n(c.value.con.principale), n(c.value.senza.principale)], [tr('Senza legami'), n(c.value.con.senza_legami), n(c.value.senza.senza_legami)],
]) : [])
const posto = (x?: number | null) => x ? `${n(x)}°` : '–'
const passa = (r: RigaUfficio, campo: 'posto' | 'ponte') => `${posto(r.con[campo])} → ${r.tolta ? tr('tolta') : posto(r.senza?.[campo])}`
const legami = (r: RigaUfficio) => r.tolta ? n(r.con.legami) : `${n(r.con.legami)} → ${n(r.senza?.legami ?? 0)}`
</script>

<template>
  <section class="presenze-ufficio" :aria-label="tr('Presenze d\'ufficio')" :aria-busy="carico">
    <p v-if="!aperto" class="small"><button type="button" class="link chiedi" @click="chiesto = true">{{ tr('Chi è al centro per la sua funzione negli atti?') }}</button></p>
    <template v-else>
      <h3>{{ tr('Presenze d\'ufficio') }}<Rotella v-if="carico && dati" /></h3>
      <p v-if="carico && !dati" class="small"><Rotella :testo="tr('Cerco chi compare per funzione…')" /></p>
      <p v-if="errore" class="muted small">{{ tr('Presenze d\'ufficio non disponibili: {errore}', { errore }) }}</p>
      <template v-if="dati">
        <p v-if="!dati.persone.length" class="small nessuna">{{ dati.narrative === dati.edizioni ? tr('Le fonti scelte sono narrative: qui le presenze d\'ufficio non si cercano.') : tr('Con queste fonti e questo periodo le regole non riconoscono nessuna presenza d\'ufficio.') }}</p>
        <template v-else>
          <p class="small">{{ tr('Compaiono in molti atti per la loro funzione, secondo le regole del portale:') }}</p>
          <ul class="riconosciute"><li v-for="x in elenco" :key="x.id" :class="x.stato">
            <button type="button" class="link" @click="emit('scegli', x.id)">{{ x.label }}</button>
            <small class="muted">{{ ` ${perche(x)}` }}</small>
            <template v-if="attivo"><small v-if="x.stato === 'scelta'">{{ ` · ${tr('resta: la rete è intorno a questa persona')}` }}</small>
              <template v-else>{{ ' ' }}<button type="button" class="link stato" :disabled="carico" :aria-label="x.stato === 'tolta' ? tr('Tieni {0} nella rete', { 0: x.label }) : tr('Togli {0}', { 0: x.label })"
                @click="cambia(x)">{{ x.stato === 'tolta' ? tr('tolta · tieni') : tr('tenuta · togli') }}</button></template></template>
          </li></ul>
          <button v-if="dati.persone.length > IN_VISTA" type="button" class="link small" :aria-expanded="tutte" @click="tutte = !tutte">{{ tutte ? tr('Mostra solo le prime') : tr('Mostra tutte ({0})', { 0: n(dati.persone.length) }) }}</button>
        </template>
        <p v-if="attivo || c"><button type="button" class="secondary comando" @click="emit('comando', !attivo)">{{ attivo ? tr('Rimettile nella rete') : tr('Togli dalla rete ({0})', { 0: n(dati.persone.filter(x => x.stato === 'tolta').length) }) }}</button></p>
        <template v-if="c">
          <div class="scorri"><table class="con-e-senza">
            <caption>{{ tr('La stessa rete con e senza di loro') }}</caption>
            <thead><tr><td></td><th scope="col">{{ tr('Con') }}</th><th scope="col">{{ tr('Senza') }}</th></tr></thead>
            <tbody><tr v-for="[nome, con, senza] in RIGHE" :key="nome"><th scope="row">{{ nome }}</th><td>{{ con }}</td><td>{{ senza }}</td></tr></tbody>
          </table></div>
          <p v-if="c.soli" class="small soli">{{ c.soli === 1 ? tr('1 nodo aveva legami solo con loro e ne resta senza.') : tr('{0} nodi avevano legami solo con loro e ne restano senza.', { 0: n(c.soli) }) }}</p>
          <details open><summary>{{ tr('Chi sta al centro, con e senza') }}</summary>
            <div class="scorri"><table class="primi-ufficio">
              <thead><tr><th scope="col">{{ tr('Con più legami') }}</th><th scope="col">{{ tr('Posto') }}</th><th scope="col">{{ tr('Posto come ponte') }}</th></tr></thead>
              <tbody>
                <tr v-for="r in c.persone" :key="r.id" :class="{ tolta: r.tolta }"><td><button type="button" class="link" @click="emit('scegli', r.id)">{{ r.label }}</button> <small class="muted">{{ tr('{0} legami', { 0: legami(r) }) }}</small></td><td>{{ passa(r, 'posto') }}</td><td>{{ passa(r, 'ponte') }}</td></tr>
              </tbody>
              <tbody v-if="c.entrano.length" class="entrano"><tr><th colspan="3" scope="colgroup">{{ tr('Entrano tra i primi dieci') }}</th></tr>
                <tr v-for="r in c.entrano" :key="r.id"><td><button type="button" class="link" @click="emit('scegli', r.id)">{{ r.label }}</button> <small class="muted">{{ tr('{0} legami', { 0: legami(r) }) }}</small></td><td>{{ passa(r, 'posto') }}</td><td>{{ passa(r, 'ponte') }}</td></tr>
              </tbody>
            </table></div>
            <p class="muted small">{{ tr('Sulla rete intera. Il posto come ponte viene dalla betweenness: quanti percorsi più brevi passano da lì.') }}<template v-if="c.stima">{{ ` ${tr('Qui è una stima, perché la rete è grande.')}` }}</template></p>
          </details>
        </template>
        <details class="regole-ufficio"><summary>{{ tr('Regole e limiti') }}</summary>
          <p class="small">{{ tr('Si riconosce chi in almeno {0} atti è giudice, notaio o cancelliere, e lo è in almeno {1} degli atti in cui ha un ruolo noto. Per chi emana gli atti o ha un titolo d\'ufficio serve anche che compaia in almeno {2} dei documenti di un\'edizione. Basta la frequenza da {3} in su. Le percentuali valgono da {4} documenti per edizione.', { 0: dati.soglie.atti_minimi, 1: percento(dati.soglie.quota_ruolo), 2: percento(dati.soglie.quota_insieme), 3: percento(dati.soglie.quota_frequenza), 4: dati.soglie.documenti_minimi }) }}</p>
          <p class="small">{{ tr('Sono soglie scelte dal portale. I ruoli letti dal testo sono solo una parte di quelli presenti, perciò qualcuno può mancare. Una scheda che unisce più omonimi può essere riconosciuta per errore. Chi è tolto esce da tutte le fonti scelte, cronache comprese.') }}</p>
          <p class="small">{{ tr('Per togliere altre persone accendi il comando, scegli la persona nel grafo e premi «Togli come presenza d\'ufficio».') }}
            <a :href="GUIDA" rel="noopener" target="_blank">{{ tr('Metodo e prove') }}</a></p>
        </details>
      </template>
    </template>
  </section>
</template>

<style scoped>
.presenze-ufficio { border-bottom: 1px solid var(--line); margin-bottom: .7rem; padding-bottom: .4rem; }
h3 { font-size: .95rem; margin: .2rem 0 .3rem; }
p { margin: .25rem 0 .4rem; }
.riconosciute { list-style: none; margin: 0 0 .3rem; padding: 0; }
.riconosciute li { margin: .15rem 0 .35rem; line-height: 1.35; }
.riconosciute .tenuta > .link:first-child { font-weight: 600; }
.link { background: none; border: 0; padding: 0; min-height: 0; color: var(--link); font: inherit; text-align: left; text-decoration: underline; cursor: pointer; }
.stato { font-size: .82rem; }
.scorri { overflow-x: auto; }
table { border-collapse: collapse; font-size: .82rem; width: 100%; }
caption { text-align: left; font-weight: 600; padding: .2rem 0; }
th, td { text-align: right; padding: .15rem .3rem; border-bottom: 1px solid var(--line); font-variant-numeric: tabular-nums; }
th { font-weight: 600; }
th:first-child, td:first-child { text-align: left; }
.primi-ufficio td:not(:first-child) { white-space: nowrap; }
.primi-ufficio th, .primi-ufficio td { padding-inline: .12rem; }
.primi-ufficio small { display: block; }
.primi-ufficio th { white-space: normal; }
.tolta td { color: var(--muted); }
summary { cursor: pointer; color: var(--link); font-size: .88rem; }
</style>
