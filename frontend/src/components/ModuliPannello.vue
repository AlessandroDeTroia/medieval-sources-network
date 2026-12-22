<!-- Pannello «Moduli» (REQ-UI-30): l'elenco di connettori, arricchimenti, regole e misure, raccolti per tipo; ciascuno si
     apre con descrizione, documentazione, bibliografia e opzioni. Prima l'elenco, poi i dettagli a richiesta
     (Shneiderman 1996, doi:10.1109/VL.1996.545307); ogni opzione mostra il valore predefinito e vi si torna con un clic
     (Nielsen, Molich 1990, doi:10.1145/97243.97281). Tutti vedono le opzioni in vigore; le cambiano gli amministratori.
     Il connettore «textor» ha in più, solo per gli amministratori, la chiave facoltativa per le proposte (REQ-CON-12).
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later -->
<script setup lang="ts">
import { ArrowDown, ArrowUp, BookMarked, Check, ChevronRight, FileText, KeyRound, RotateCcw, Search, SlidersHorizontal } from 'lucide-vue-next'
import { computed, onMounted, ref } from 'vue'
import { STATIC, elimina, get, post, type OpzioneModulo, type SchedaModulo } from '../api'
import { usaAttesa } from '../attesa'
import { sessione } from '../sessione'
import IconaAzione from './IconaAzione.vue'
import Rotella from './Rotella.vue'
import TextorChiave from './TextorChiave.vue'

/** ``apri``: il modulo da aprire subito, come «connector/textor» (dall'indirizzo). */
const props = defineProps<{ apri?: string }>()

const REPO = 'https://github.com/AlessandroDeTroia/medieval-sources-network/blob/main/'
const TIPI: { tipo: SchedaModulo['tipo']; nome: string }[] = [
  { tipo: 'connector', nome: 'Connettori' }, { tipo: 'enricher', nome: 'Arricchimenti' },
  { tipo: 'rule', nome: 'Regole e controlli' }, { tipo: 'measure', nome: 'Misure delle reti' },
]
const moduli = ref<SchedaModulo[]>([])
const errore = ref('')
const messaggio = ref('')
const testo = ref('')
const aperto = ref<string>('')
const bozza = ref<Record<string, unknown>>({})
const attesa = usaAttesa()
const occupato = computed(() => attesa.di('salva') || attesa.di('ripristina'))
const modifica = computed(() => !STATIC && sessione.value.amministratore)
const chiave = (m: SchedaModulo) => `${m.tipo}/${m.nome}`
/** I moduli con una chiave d'accesso facoltativa, che si gestisce dentro il modulo. */
const conChiave = (m: SchedaModulo) => modifica.value && chiave(m) === 'connector/textor'
/** Copia dei valori, per la bozza: gli oggetti reattivi non si copiano con structuredClone. */
const copia = <T,>(v: T): T => JSON.parse(JSON.stringify(v)) as T
const trovati = computed(() => {
  const t = testo.value.trim().toLowerCase()
  return moduli.value.filter(m => !t || `${m.nome} ${m.descrizione} ${m.riferimenti.join(' ')}`.toLowerCase().includes(t))
})
const perTipo = computed(() => TIPI.map(t => ({ ...t, moduli: trovati.value.filter(m => m.tipo === t.tipo) })).filter(t => t.moduli.length))
const corrente = computed(() => moduli.value.find(m => chiave(m) === aperto.value) ?? null)
const cambiate = computed(() => corrente.value ? corrente.value.opzioni.filter(o => JSON.stringify(bozza.value[o.chiave]) !== JSON.stringify(o.valore)) : [])

async function carica() {
  try { moduli.value = await attesa.durante('elenco', () => get<SchedaModulo[]>('moduli/')) } catch (e) { errore.value = (e as Error).message }
  const m = props.apri ? moduli.value.find(x => chiave(x) === props.apri) : undefined
  if (m && aperto.value !== chiave(m)) apri(m)
}
function apri(m: SchedaModulo) {
  messaggio.value = ''; errore.value = ''
  aperto.value = aperto.value === chiave(m) ? '' : chiave(m)
  bozza.value = Object.fromEntries(m.opzioni.map(o => [o.chiave, copia(o.valore)]))
}
function aggiorna(m: SchedaModulo) {
  moduli.value = moduli.value.map(x => (chiave(x) === chiave(m) ? m : x))
  bozza.value = Object.fromEntries(m.opzioni.map(o => [o.chiave, copia(o.valore)]))
}
async function salva() {
  const m = corrente.value
  if (!m || !cambiate.value.length) return
  errore.value = ''; messaggio.value = ''
  try {
    aggiorna(await attesa.durante('salva', () =>
      post<SchedaModulo>(`moduli/${m.tipo}/${m.nome}/`, Object.fromEntries(cambiate.value.map(o => [o.chiave, bozza.value[o.chiave]])))))
    messaggio.value = 'Opzioni salvate: valgono dalla prossima esecuzione del modulo.'
  } catch (e) { errore.value = (e as Error).message }
}
async function ripristina(o?: OpzioneModulo) {
  const m = corrente.value
  if (!m) return
  errore.value = ''; messaggio.value = ''
  try {
    // la rotellina sta sul pulsante premuto: quello dell'opzione o quello di tutte
    await attesa.durante('ripristina', () => attesa.durante(`ripristina-${o?.chiave ?? ''}`, async () => {
      await elimina(`moduli/${m.tipo}/${m.nome}/${o ? `?chiave=${encodeURIComponent(o.chiave)}` : ''}`)
      aggiorna(await get<SchedaModulo>(`moduli/${m.tipo}/${m.nome}/`))
    }))
    messaggio.value = o ? `«${o.etichetta}» è tornata al valore predefinito.` : 'Tutte le opzioni sono tornate ai valori predefiniti.'
  } catch (e) { errore.value = (e as Error).message }
}
function sposta(o: OpzioneModulo, i: number, d: -1 | 1) {
  const v = [...(bozza.value[o.chiave] as string[])]; [v[i], v[i + d]] = [v[i + d], v[i]]; bozza.value[o.chiave] = v
}
const etichettaDi = (o: OpzioneModulo, v: unknown) => o.scelte.find(s => s.valore === v)?.etichetta ?? String(v)
function mostra(o: OpzioneModulo, v: unknown): string {
  if (o.tipo === 'si/no') return v ? 'sì' : 'no'
  if (o.tipo === 'ordine') return (v as string[]).map(x => etichettaDi(o, x)).join(' → ')
  if (o.tipo === 'scelta') return etichettaDi(o, v)
  return String(v)
}
/** Un riferimento con il DOI o l'indirizzo come collegamento. */
function parti(r: string): { testo: string; url?: string }[] {
  const m = r.match(/(doi:\s*(10\.\S+)|https?:\/\/\S+)/)
  if (!m) return [{ testo: r }]
  const url = m[2] ? `https://doi.org/${m[2]}` : m[1]
  return [{ testo: r.slice(0, m.index) }, { testo: m[1], url }, { testo: r.slice((m.index ?? 0) + m[1].length) }]
}

onMounted(carica)
defineExpose({ carica })
</script>

<template>
  <section class="moduli">
    <h2>Moduli</h2>
    <p class="muted">Connettori delle fonti, arricchimenti, regole dei controlli e misure delle reti: per ciascuno descrizione,
      bibliografia e opzioni. {{ modifica ? 'Le opzioni cambiate valgono dalla prossima esecuzione.' : 'Le opzioni le cambiano gli amministratori.' }}</p>
    <p v-if="errore" class="error" role="alert">{{ errore }}</p>
    <div class="cerca">
      <Search :size="16" aria-hidden="true" />
      <input v-model="testo" type="search" placeholder="Cerca un modulo, un metodo o un autore" aria-label="Cerca tra i moduli" />
    </div>
    <p v-if="attesa.di('elenco') && !moduli.length"><Rotella testo="Carico i moduli…" /></p>
    <div v-for="t in perTipo" :key="t.tipo" class="tipo">
      <h3>{{ t.nome }} <span class="muted n">{{ t.moduli.length }}</span></h3>
      <ul>
        <li v-for="m in t.moduli" :key="chiave(m)" :class="{ aperto: aperto === chiave(m) }">
          <button type="button" class="riga" :aria-expanded="aperto === chiave(m)" :aria-controls="`modulo-${m.tipo}-${m.nome}`" @click="apri(m)">
            <ChevronRight :size="16" class="freccia" aria-hidden="true" />
            <span class="nome"><code>{{ m.nome }}</code> <span class="muted">v{{ m.versione }}</span></span>
            <span class="desc">{{ m.descrizione }}</span>
            <span v-if="m.opzioni.length" class="segni" :title="`${m.opzioni.length} opzioni`">
              <SlidersHorizontal :size="14" aria-hidden="true" />{{ m.opzioni.length }}
              <span v-if="m.opzioni.some(o => o.cambiata)" class="tag cambiate">cambiate</span></span>
            <span v-if="conChiave(m)" class="segni" title="Chiave facoltativa per le proposte"><KeyRound :size="14" aria-hidden="true" /></span>
          </button>
          <div v-if="aperto === chiave(m)" :id="`modulo-${m.tipo}-${m.nome}`" class="dettaglio">
            <p>{{ m.descrizione }}</p>
            <p v-if="m.documentazione"><a :href="REPO + m.documentazione" target="_blank" rel="noopener">
              <FileText :size="14" aria-hidden="true" /> Documentazione: {{ m.documentazione }}</a></p>
            <template v-if="m.opzioni.length">
              <h4><SlidersHorizontal :size="15" aria-hidden="true" /> Opzioni</h4>
              <form class="opzioni" @submit.prevent="salva">
                <fieldset v-for="o in m.opzioni" :key="o.chiave" :disabled="!modifica || occupato" :class="{ cambiata: o.cambiata }">
                  <legend>{{ o.etichetta }} <span v-if="o.cambiata" class="tag cambiate">cambiata</span></legend>
                  <label v-if="o.tipo === 'si/no'" class="si-no"><input v-model="bozza[o.chiave]" type="checkbox" /> {{ bozza[o.chiave] ? 'sì' : 'no' }}</label>
                  <input v-else-if="o.tipo === 'intero' || o.tipo === 'numero'" v-model.number="bozza[o.chiave]" type="number"
                         :step="o.tipo === 'intero' ? 1 : 'any'" :min="o.minimo ?? undefined" :max="o.massimo ?? undefined" :aria-label="o.etichetta" />
                  <select v-else-if="o.tipo === 'scelta'" v-model="bozza[o.chiave]" :aria-label="o.etichetta">
                    <option v-for="s in o.scelte" :key="s.valore" :value="s.valore">{{ s.etichetta }}</option>
                  </select>
                  <ol v-else-if="o.tipo === 'ordine'" class="ordine">
                    <li v-for="(v, i) in (bozza[o.chiave] as string[])" :key="v">
                      <span>{{ etichettaDi(o, v) }}</span>
                      <template v-if="modifica">
                        <IconaAzione :icona="ArrowUp" variante="tenue" :etichetta="`Prima: ${etichettaDi(o, v)}`" :disabilitato="i === 0" @click="sposta(o, i, -1)" />
                        <IconaAzione :icona="ArrowDown" variante="tenue" :etichetta="`Dopo: ${etichettaDi(o, v)}`"
                                     :disabilitato="i === (bozza[o.chiave] as string[]).length - 1" @click="sposta(o, i, 1)" />
                      </template>
                    </li>
                  </ol>
                  <p v-if="o.aiuto" class="aiuto">{{ o.aiuto }}</p>
                  <p class="aiuto predefinito">Predefinito: {{ mostra(o, o.predefinito) }}
                    <button v-if="modifica && o.cambiata" type="button" class="link" :aria-busy="attesa.di(`ripristina-${o.chiave}`)" @click="ripristina(o)"><RotateCcw :size="12" aria-hidden="true" /> torna al predefinito</button></p>
                </fieldset>
                <div v-if="modifica" class="azioni">
                  <span v-if="m.aggiornate_da" class="muted piccolo">Ultimo cambiamento: {{ m.aggiornate_da }}</span>
                  <IconaAzione v-if="m.opzioni.some(o => o.cambiata)" :icona="RotateCcw" testo="Tutte ai predefiniti" etichetta="Riporta tutte le opzioni ai valori predefiniti" :disabilitato="occupato" :occupato="attesa.di('ripristina-')" @click="ripristina()" />
                  <IconaAzione :icona="Check" tipo="submit" variante="primaria" :testo="cambiate.length ? `Salva (${cambiate.length})` : 'Salva'"
                               etichetta="Salva le opzioni cambiate" :disabilitato="!cambiate.length || occupato" :occupato="attesa.di('salva')" />
                </div>
                <p v-if="messaggio" class="ok" role="status">{{ messaggio }}</p>
              </form>
            </template>
            <p v-else class="muted">Questo modulo non ha opzioni da tarare.</p>
            <TextorChiave v-if="conChiave(m)" />
            <h4><BookMarked :size="15" aria-hidden="true" /> Bibliografia</h4>
            <ul v-if="m.riferimenti.length" class="bibliografia">
              <li v-for="r in m.riferimenti" :key="r"><template v-for="(p, i) in parti(r)" :key="i">
                <a v-if="p.url" :href="p.url" target="_blank" rel="noopener">{{ p.testo }}</a><template v-else>{{ p.testo }}</template></template></li>
            </ul>
            <p v-else class="muted">Nessun riferimento dichiarato.</p>
          </div>
        </li>
      </ul>
    </div>
    <p v-if="moduli.length && !perTipo.length" class="muted">Nessun modulo con questa ricerca.</p>
  </section>
</template>

<style scoped>
.cerca { display: flex; align-items: center; gap: .4rem; border: 1px solid var(--line); border-radius: 999px; padding: .15rem .8rem;
  background: var(--surface); color: var(--muted); max-width: 32rem; margin-bottom: .8rem; }
.cerca input { flex: 1; border: 0; background: transparent; padding: .35rem 0; min-width: 0; color: var(--ink); }
.cerca input:focus { outline: none; }
.tipo h3 { font-size: 1rem; margin: 1rem 0 .3rem; }
.tipo h3::before { content: none; }
.n { font-family: var(--font-data); font-size: .8rem; font-weight: 400; }
.tipo > ul { list-style: none; margin: 0; padding: 0; border: 1px solid var(--line); border-radius: 8px; background: var(--surface); }
.tipo > ul > li { max-width: none; }
.tipo > ul > li + li { border-top: 1px solid var(--line); }
.riga { display: grid; grid-template-columns: auto minmax(10rem, 16rem) minmax(0, 1fr) auto auto; gap: .6rem; align-items: center; width: 100%;
  text-align: left; background: none; border: 0; color: inherit; font: inherit; padding: .5rem .7rem; cursor: pointer; min-height: 0; }
.riga:hover { background: var(--highlight); }
.freccia { transition: transform .15s; }
.aperto .freccia { transform: rotate(90deg); }
.desc { color: var(--muted); font-size: .88rem; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.segni { display: inline-flex; align-items: center; gap: .25rem; font-family: var(--font-data); font-size: .8rem; color: var(--muted); }
.tag.cambiate { background: var(--highlight); color: var(--ink); font-weight: 400; font-family: var(--font-body); }
.dettaglio { padding: .2rem 1rem 1rem 2.3rem; border-top: 1px dashed var(--line); }
.dettaglio h4 { display: flex; align-items: center; gap: .3rem; font-size: .95rem; margin: 1rem 0 .4rem; }
.opzioni { display: grid; gap: .6rem; }
fieldset { border: 1px solid var(--line); border-left: 3px solid var(--line); border-radius: var(--radius); padding: .4rem .7rem .5rem; margin: 0; }
fieldset.cambiata { border-left-color: var(--accent); }
legend { font-weight: 600; padding: 0 .3rem; }
.si-no { display: inline-flex; align-items: center; gap: .4rem; flex-direction: row; }
.ordine { margin: 0; padding-left: 1.3rem; }
.ordine li { display: flex; align-items: center; gap: .2rem; max-width: none; }
.ordine li span { flex: 1; }
.aiuto { font-size: .85rem; color: var(--muted); margin: .3rem 0 0; }
.predefinito { font-size: .8rem; }
.link { background: none; border: 0; color: var(--link); cursor: pointer; font: inherit; padding: 0 0 0 .4rem; min-height: 0; display: inline-flex; align-items: center; gap: .15rem; }
.azioni { display: flex; flex-wrap: wrap; gap: .5rem; align-items: center; justify-content: flex-end; }
.piccolo { font-size: .82rem; margin-right: auto; }
.bibliografia { margin: 0; padding-left: 1.2rem; font-size: .9rem; }
@media (max-width: 760px) {
  .riga { grid-template-columns: auto minmax(0, 1fr) auto auto; }
  .desc { grid-column: 2 / -1; white-space: normal; }
  .dettaglio { padding-left: 1rem; }
}
</style>
