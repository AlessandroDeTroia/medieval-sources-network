<!-- Le appartenenze nella scheda di una persona, o i membri in quella di un gruppo (REQ-MOD-04): ruolo, periodo, quanto sono
     sostenute e i passi che le provano o le contraddicono. Chi amministra le modifica, le ritira e vede le relazioni lette
     nei passi che potrebbero sostenerne una: nessuna lo diventa da sé.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later. -->
<script setup lang="ts">
import { ArrowUpRight, Pencil, ShieldQuestion, Undo2, X } from 'lucide-vue-next'
import { computed, ref, watch } from 'vue'
import { STATIC, get, modifica, post, type Appartenenza, type PossibileAppartenenza, type VocabolarioGruppi } from '../api'
import { CERTEZZA } from '../etichette'
import { DATA_NON_VALIDA, VUOTO, estremi, periodo, vocabolarioGruppi } from '../gruppi-ed-eventi'
import { tr } from '../lingua'
import { aperta, sessione } from '../sessione'

const props = defineProps<{ scheda: { id: number; label: string; kind: string }; voci: Appartenenza[] }>()
const emit = defineEmits<{ cambiate: [] }>()
const amministra = computed(() => !STATIC && sessione.value.amministratore)
const persona = computed(() => props.scheda.kind === 'person')
const attive = computed(() => props.voci.filter(v => v.stato === 'attiva'))
const ritirate = computed(() => props.voci.filter(v => v.stato !== 'attiva'))
const altra = (v: { persona: Appartenenza['persona']; gruppo: Appartenenza['gruppo'] }) => persona.value ? v.gruppo : v.persona
const SPIEGA: Record<Appartenenza['sostegno'], string> = {
  dichiarata: tr('Almeno un passo la dice in modo esplicito.'),
  concordi: tr('Nessun passo la dice, ma la sostengono indizi di natura diversa, in passi diversi.'),
  debole: tr('La sostiene un solo tipo di indizio, anche se ripetuto: è un\'ipotesi, non una prova.'),
  senza: tr('Nessun passo delle versioni in uso la sostiene.'),
}

// ------------------------------------------------------------------ ciò che si può registrare da una relazione letta
const possibili = ref<PossibileAppartenenza[]>([])
let giro = 0
watch([() => props.scheda.id, amministra, () => props.voci], async () => {
  const mio = ++giro
  const r = amministra.value ? await get<PossibileAppartenenza[]>('appartenenze/possibili/', { scheda: props.scheda.id }).catch(() => []) : []
  if (mio === giro) possibili.value = r
}, { immediate: true })

const errore = ref('')
const inCorso = ref('')
async function fai(chiave: string, cosa: () => Promise<unknown>) {
  errore.value = ''; inCorso.value = chiave
  try { await cosa(); modulo.value = null; emit('cambiate') } catch (e) { errore.value = (e as Error).message } finally { inCorso.value = '' }
}
function registra(p: PossibileAppartenenza) {
  // con la stessa persona, lo stesso gruppo e lo stesso ruolo il passo è un indizio in più, non un'altra appartenenza
  const gia = attive.value.find(v => v.persona.id === p.persona.id && v.gruppo.id === p.gruppo.id && v.ruolo === p.ruolo)
  void fai(`p${p.fattoide}`, () => gia
    ? post(`appartenenze/${gia.id}/indizi/`, { fattoide: p.fattoide })
    : post('appartenenze/', { persona: p.persona.id, gruppo: p.gruppo.id, ruolo: p.ruolo, indizio: { fattoide: p.fattoide } }))
}

// ------------------------------------------------------------------ modificare e ritirare
const voc = ref<VocabolarioGruppi>(VUOTO)
const modulo = ref<{ id: number; che: 'modifica' | 'ritira' } | null>(null)
const m = ref({ ruolo: '', nellaFonte: '', da: '', a: '', periodoNota: '', certezza: '', motivazione: '', motivo: '' })
async function apri(v: Appartenenza, che: 'modifica' | 'ritira') {
  if (modulo.value?.id === v.id && modulo.value.che === che) { modulo.value = null; return }
  const suo = v.periodo.origine === 'studioso'
  m.value = { ruolo: v.ruolo, nellaFonte: v.ruolo_nella_fonte, da: (suo && v.periodo.da) || '', a: (suo && v.periodo.a) || '',
    periodoNota: v.periodo.nota ?? '', certezza: v.certezza, motivazione: v.motivazione, motivo: '' }
  errore.value = ''; modulo.value = { id: v.id, che }
  if (che === 'modifica' && !voc.value.ruoli.length) try { voc.value = await vocabolarioGruppi() } catch (e) { errore.value = (e as Error).message }
}
function salva(v: Appartenenza) {
  const tempo = estremi(m.value.da, m.value.a)
  if (!tempo) { errore.value = DATA_NON_VALIDA; return }
  void fai(`m${v.id}`, () => modifica(`appartenenze/${v.id}/`, { ruolo: m.value.ruolo, ruolo_nella_fonte: m.value.nellaFonte, ...tempo,
    periodo_nota: m.value.periodoNota, certezza: m.value.certezza, motivazione: m.value.motivazione }))
}
</script>

<template>
  <section v-if="voci.length || possibili.length || (amministra && !persona)" class="card appartenenze">
    <h2>{{ persona ? tr('Appartenenze ai gruppi') : tr('Membri') }}</h2>
    <p class="muted small">{{ tr('Un\'appartenenza è l\'interpretazione di uno studioso, con i passi che la sostengono. Non si ricava dal comparire insieme, né dai gruppi calcolati in Esplora.') }}</p>
    <ul v-if="attive.length">
      <li v-for="v in attive" :key="v.id">
        <p class="capo"><RouterLink :to="{ name: 'scheda', params: { id: altra(v).id } }"><strong>{{ altra(v).label }}</strong></RouterLink>
          <span>{{ tr(v.ruolo_etichetta) }}<template v-if="v.ruolo_nella_fonte"> («{{ v.ruolo_nella_fonte }}»)</template></span>
          <span class="muted">{{ periodo(v.periodo) }}</span>
          <span class="sostegno" :class="v.sostegno" :title="SPIEGA[v.sostegno]">{{ tr(v.sostegno_etichetta) }}</span>
          <span v-if="v.contrari" class="sostegno contrari">{{ v.contrari === 1 ? tr('un passo la contraddice') : tr('{0} passi la contraddicono', { 0: v.contrari }) }}</span>
          <span class="muted small">{{ tr('certezza {0}', { 0: CERTEZZA[v.certezza] ?? v.certezza }) }}</span></p>
        <p v-if="v.troppo_certa" class="avviso small">La certezza è alta, ma i passi che contano adesso non bastano più: va riletta.</p>
        <p v-if="v.motivazione" class="small">{{ v.motivazione }}</p>
        <p v-if="v.periodo.nota" class="muted small">Periodo: {{ v.periodo.nota }}</p>
        <details><summary>{{ tr('Passi citati: {0}', { 0: v.indizi.length }) }}</summary>
          <ul class="indizi">
            <li v-for="i in v.indizi" :key="i.id" :class="{ spento: !i.conta }">
              <p class="small"><strong>{{ tr(i.etichetta) }}</strong><template v-if="i.contrario"> · <span class="contro">{{ tr('contrario') }}</span></template>
                <template v-if="i.nota"> · {{ i.nota }}</template></p>
              <blockquote>{{ i.passo }}</blockquote>
              <p class="muted small"><RouterLink v-if="i.versione && aperta('lettore')" :to="{ name: 'lettore', params: { version: i.versione }, query: { documento: String(i.documento) } }">{{ i.fonte }}, {{ i.titolo }} <ArrowUpRight :size="13" aria-hidden="true" /></RouterLink>
                <template v-else>{{ i.fonte }}<template v-if="i.titolo">, {{ i.titolo }}</template></template>
                <template v-if="!i.conta"> · non conta: il passo non è più nella versione in uso, o la relazione è stata rifiutata</template>
                <template v-else-if="i.cambiato"> · il testo è cambiato da quando fu scelto</template>
                <button v-if="amministra" type="button" class="link" :disabled="!!inCorso" :aria-busy="inCorso === `i${i.id}`"
                        @click="fai(`i${i.id}`, () => post(`appartenenze/${v.id}/togli-indizio/`, { indizio: i.id }))">togli</button></p>
            </li>
          </ul></details>
        <div v-if="amministra" class="comandi">
          <button type="button" class="secondary" :aria-expanded="modulo?.id === v.id && modulo.che === 'modifica'" @click="apri(v, 'modifica')"><Pencil :size="14" aria-hidden="true" /> Modifica</button>
          <button type="button" class="secondary" :aria-expanded="modulo?.id === v.id && modulo.che === 'ritira'" @click="apri(v, 'ritira')"><X :size="14" aria-hidden="true" /> Ritira</button>
        </div>
        <form v-if="modulo?.id === v.id && modulo.che === 'modifica'" class="modulo" @submit.prevent="salva(v)">
          <label>Ruolo <select v-model="m.ruolo"><option v-for="r in voc.ruoli" :key="r.codice" :value="r.codice" :title="r.significato">{{ r.etichetta }}</option></select></label>
          <label>Come lo chiama la fonte <input v-model="m.nellaFonte" type="text" maxlength="200" /></label>
          <label>Dal <input v-model="m.da" type="text" placeholder="1254" /></label>
          <label>al <input v-model="m.a" type="text" placeholder="1266" /></label>
          <label v-if="m.da.trim() || m.a.trim()">Da dove viene il periodo <input v-model="m.periodoNota" type="text" required /></label>
          <label>Certezza <select v-model="m.certezza"><option v-for="(nome, k) in CERTEZZA" :key="k" :value="k">{{ nome }}</option></select></label>
          <label class="larga">Perché si sostiene <textarea v-model="m.motivazione" rows="2"></textarea></label>
          <button type="submit" :disabled="!!inCorso" :aria-busy="inCorso === `m${v.id}`">Salva</button>
        </form>
        <form v-if="modulo?.id === v.id && modulo.che === 'ritira'" class="modulo" @submit.prevent="fai(`r${v.id}`, () => post(`appartenenze/${v.id}/ritira/`, { motivo: m.motivo }))">
          <label class="larga">Perché si ritira <input v-model="m.motivo" type="text" required /></label>
          <button type="submit" :disabled="!!inCorso || !m.motivo.trim()" :aria-busy="inCorso === `r${v.id}`">Ritira l'appartenenza</button>
        </form>
      </li>
    </ul>
    <p v-else class="muted small">{{ tr('Nessuna appartenenza registrata.') }}</p>
    <p v-if="amministra" class="muted small">Se ne registra una dal Lettore, scegliendo una menzione nel passo che la sostiene.</p>

    <details v-if="possibili.length" class="possibili" open><summary><ShieldQuestion :size="15" aria-hidden="true" /> Relazioni lette nei passi che potrebbero sostenerne una ({{ possibili.length }})</summary>
      <ul>
        <li v-for="p in possibili" :key="p.fattoide">
          <p>{{ p.persona.label }} <em>{{ p.relazione }}</em> {{ p.gruppo.label }} <span class="muted small">· {{ p.stato }} · {{ p.fonte }}</span></p>
          <blockquote>{{ p.passo }}</blockquote>
          <button type="button" class="secondary" :disabled="!!inCorso" :aria-busy="inCorso === `p${p.fattoide}`" @click="registra(p)">Il passo lo dice: registra</button>
        </li>
      </ul></details>
    <details v-if="ritirate.length" class="ritirate"><summary>Ritirate ({{ ritirate.length }})</summary>
      <ul><li v-for="v in ritirate" :key="v.id" class="small">{{ altra(v).label }}, {{ v.ruolo_etichetta }}: {{ v.storia?.[v.storia.length - 1]?.motivo }}
        <button v-if="amministra" type="button" class="link" :disabled="!!inCorso" @click="fai(`s${v.id}`, () => post(`appartenenze/${v.id}/ripristina/`, {}))"><Undo2 :size="13" aria-hidden="true" /> ripristina</button></li></ul></details>
    <p v-if="errore" class="error" role="alert">{{ errore }}</p>
  </section>
</template>

<style scoped>
h2 { font-size: 1.05rem; margin: 0 0 .3rem; }
ul { list-style: none; margin: 0; padding: 0; } p { max-width: none; margin: .15rem 0; }
.appartenenze > ul > li { border-top: 1px solid var(--line); padding: .5rem 0; max-width: none; }
.capo { display: flex; flex-wrap: wrap; gap: .2rem .7rem; align-items: baseline; }
.sostegno { font-size: .78rem; border: 1px solid var(--line); border-radius: 999px; padding: 0 .5rem; }
.sostegno.dichiarata, .sostegno.concordi { color: var(--ok); border-color: var(--ok); }
.sostegno.debole, .sostegno.senza, .contro { color: var(--warn); border-color: var(--warn); }
.sostegno.contrari { color: var(--warn); border-color: var(--warn); border-style: dashed; }
.avviso { color: var(--warn); }
blockquote { margin: .15rem 0; padding-left: .7rem; border-left: 3px solid var(--line); overflow-wrap: anywhere; max-width: none; }
.indizi li, .possibili li { padding: .35rem 0; max-width: none; } .spento blockquote { opacity: .6; }
.comandi { display: flex; gap: .4rem; margin-top: .3rem; } .comandi button { display: inline-flex; align-items: center; gap: .3rem; }
.modulo { display: flex; flex-wrap: wrap; gap: .4rem .7rem; align-items: end; margin-top: .4rem; }
.modulo label { display: flex; flex-direction: column; gap: .1rem; font-size: .88rem; } .larga { flex: 1 1 100%; } .larga input, .larga textarea { width: 100%; }
summary { cursor: pointer; font-size: .88rem; } .possibili, .ritirate { margin-top: .5rem; border-top: 1px solid var(--line); padding-top: .4rem; }
.link { background: none; border: 0; padding: 0; margin-left: .5rem; min-height: 0; color: var(--link); cursor: pointer; font: inherit; text-decoration: underline; }
</style>
