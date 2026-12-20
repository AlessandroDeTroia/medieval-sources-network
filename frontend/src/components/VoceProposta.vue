<!-- Il dettaglio di una voce della casella delle proposte (REQ-UI-36): che cosa si propone, il passo con i tratti
     evidenziati, le schede coinvolte, gli avvisi e la nota; per chi amministra, le decisioni possibili per quel tipo,
     ciascuna con il suo effetto detto prima (REQ-VAL-G9). Le regole sono quelle di sempre: motivazione per rifiutare,
     per correggere una relazione e sempre per date e dati da Wikidata.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later -->
<script setup lang="ts">
import { BookOpen, Check, Filter, Pencil, Undo2, X } from 'lucide-vue-next'
import { computed, ref, watch } from 'vue'
import { ORIGINI_RELAZIONE, type EsitoVoce, type SchedaBreve, type VoceCoda } from '../api'
import { TIPO_ENTITA } from '../etichette'
import { EFFETTI, NOME_TIPO, motivazioneNecessaria, titoloVoce } from '../proposte'

const props = defineProps<{ voce: VoceCoda; amministratore: boolean; lavoro?: boolean; errore?: string }>()
const emit = defineEmits<{
  decidi: [d: { esito: EsitoVoce; motivazione: string; tipo_relazione?: string }]
  ritira: []
  scheda: [s: SchedaBreve]
}>()

const motivazione = ref('')
const nuovoTipo = ref('')
const avviso = ref('')
const campoMotivo = ref<HTMLTextAreaElement | null>(null)
const sceltaTipo = ref<HTMLSelectElement | null>(null)
watch(() => props.voce.voce, () => { motivazione.value = ''; nuovoTipo.value = ''; avviso.value = '' })

const decidibile = computed(() => props.amministratore && props.voce.stato === 'attesa')
const sempreMotivo = computed(() => props.voce.tipo === 'data' || props.voce.tipo === 'wikidata')
const CERTEZZA: Record<string, string> = { high: 'alta', medium: 'media', low: 'bassa' }
const ESITO: Record<string, string> = { attesa: 'da decidere', accettata: 'accettata', rifiutata: 'rifiutata' }
const giorno = (s: string | null) => (s ? new Date(s).toLocaleDateString('it-IT') : '')

/** Dove aprire il passo nel Lettore. */
const lettore = computed(() => {
  const v = props.voce
  const [versione, documento] = v.tipo === 'citazione' ? [v.dettaglio.versione, v.dettaglio.documento]
    : v.tipo === 'data' ? [v.dettaglio.documento.versione, v.dettaglio.documento.id]
      : v.tipo === 'relazione' ? [v.dettaglio.versione, v.dettaglio.documento_id] : [undefined, undefined]
  return versione && documento ? { name: 'lettore', params: { version: versione }, query: { documento: String(documento) } } : null
})
const documento = computed(() => props.voce.tipo === 'citazione' ? props.voce.dettaglio.documento_xml_id
  : props.voce.tipo === 'data' ? props.voce.dettaglio.documento.titolo || props.voce.dettaglio.documento.xml_id
    : props.voce.tipo === 'relazione' ? props.voce.dettaglio.documento : '')

function decidi(esito: EsitoVoce) {
  avviso.value = ''
  if (!decidibile.value || props.lavoro) return
  if (esito === 'correggi' && !nuovoTipo.value) {
    avviso.value = 'Scegli il tipo giusto.'
    sceltaTipo.value?.focus()
    return
  }
  if (motivazioneNecessaria(props.voce.tipo, esito) && !motivazione.value.trim()) {
    avviso.value = esito === 'accetta' ? 'Per questo tipo serve sempre una motivazione.'
      : esito === 'rifiuta' ? 'Per rifiutare serve una motivazione.' : 'Per correggere serve una nota.'
    campoMotivo.value?.focus()
    return
  }
  emit('decidi', { esito, motivazione: motivazione.value.trim(), ...(esito === 'correggi' ? { tipo_relazione: nuovoTipo.value } : {}) })
}
function correggi() {
  if (props.voce.tipo !== 'relazione') return
  if (nuovoTipo.value) decidi('correggi')
  else sceltaTipo.value?.focus()
}
defineExpose({ decidi, correggi, motiva: () => campoMotivo.value?.focus() })
</script>

<template>
  <article class="voce" :aria-labelledby="`titolo-${voce.voce}`">
    <header>
      <p class="tipo-riga"><span class="tipo" :class="voce.tipo">{{ NOME_TIPO[voce.tipo] }}</span>
        <span class="esito" :class="voce.stato">{{ ESITO[voce.stato] }}</span></p>
      <h3 :id="`titolo-${voce.voce}`">{{ titoloVoce(voce) }}</h3>
      <p class="muted small">
        <template v-if="voce.autore">{{ voce.tipo === 'scheda' || voce.tipo === 'citazione' ? `proposta da ${voce.autore}` : voce.autore }}</template>
        <template v-if="voce.quando"> · {{ giorno(voce.quando) }}</template>
        <template v-if="voce.fonte"> · {{ voce.fonte }}</template>
        <template v-if="documento"> · <RouterLink v-if="lettore" :to="lettore">{{ documento }}</RouterLink><template v-else>{{ documento }}</template></template>
      </p>
    </header>

    <blockquote v-if="voce.contesto" class="passo"><template v-for="(p, i) in voce.contesto" :key="i"><mark v-if="p.ruolo"
      :class="p.ruolo" :title="p.ruolo">{{ p.t }}</mark><template v-else>{{ p.t }}</template></template></blockquote>
    <p v-if="voce.tipo === 'relazione' && voce.contesto" class="legenda small muted">
      <mark class="soggetto">{{ voce.dettaglio.soggetto.label }}</mark> {{ voce.dettaglio.tipo_etichetta }}
      <mark class="oggetto">{{ voce.dettaglio.oggetto.label }}</mark>
      <template v-if="!voce.contesto.some(p => p.ruolo)"> · le due schede non sono marcate in questo tratto del passo</template></p>
    <RouterLink v-if="lettore" :to="lettore" class="apri small"><BookOpen :size="14" aria-hidden="true" /> Apri il passo nel Lettore</RouterLink>

    <ul v-if="voce.schede.length" class="schede">
      <li v-for="s in voce.schede" :key="s.id">
        <RouterLink :to="`/schede/${s.id}`">{{ s.label }}</RouterLink> <span class="muted small">{{ TIPO_ENTITA[s.kind] ?? s.kind }}</span>
        <button type="button" class="filtra" :title="`Solo le voci di ${s.label}`" :aria-label="`Solo le voci di ${s.label}`"
                @click="emit('scheda', s)"><Filter :size="13" aria-hidden="true" /></button>
      </li>
    </ul>

    <dl class="fatti small">
      <template v-if="voce.tipo === 'relazione'">
        <dt>Origine</dt><dd>{{ ORIGINI_RELAZIONE[voce.dettaglio.origine] ?? voce.dettaglio.origine }} · {{ voce.dettaglio.resp }}</dd>
        <dt>Certezza</dt><dd>{{ CERTEZZA[voce.dettaglio.cert] ?? voce.dettaglio.cert }}</dd>
        <dt>Livelli</dt><dd>{{ voce.dettaglio.livelli.join(', ') || '—' }}</dd>
      </template>
      <template v-else-if="voce.tipo === 'data'">
        <dt>Data</dt><dd>{{ voce.dettaglio.not_before }}<template v-if="voce.dettaglio.not_after !== voce.dettaglio.not_before"> – {{ voce.dettaglio.not_after }}</template>
          (precisione: {{ voce.dettaglio.precisione }})</dd>
        <dt>Certezza</dt><dd>{{ CERTEZZA[voce.dettaglio.certezza] ?? voce.dettaglio.certezza }}<template v-if="voce.dettaglio.metodo"> · {{ voce.dettaglio.metodo }}</template></dd>
        <template v-if="voce.dettaglio.evidenza.indizione">
          <dt>Indizione</dt><dd>citata {{ voce.dettaglio.evidenza.indizione.citata }}, attesa {{ voce.dettaglio.evidenza.indizione.attesa }}
            ({{ voce.dettaglio.evidenza.indizione.stile }}): {{ voce.dettaglio.evidenza.indizione.concorda ? 'concorda' : 'non concorda' }}</dd>
        </template>
      </template>
      <template v-else-if="voce.tipo === 'wikidata'">
        <dt>Dato</dt><dd>{{ voce.dettaglio.tipo }}<template v-if="voce.dettaglio.rapporto"> ({{ voce.dettaglio.rapporto }})</template>:
          {{ voce.dettaglio.etichetta }}<template v-if="voce.dettaglio.anno_da"> · {{ voce.dettaglio.anno_da }}<template
            v-if="voce.dettaglio.anno_a && voce.dettaglio.anno_a !== voce.dettaglio.anno_da">–{{ voce.dettaglio.anno_a }}</template></template></dd>
        <dt>Da</dt><dd><a :href="`https://www.wikidata.org/wiki/${voce.dettaglio.elemento}`" rel="noopener" target="_blank">{{ voce.dettaglio.elemento }}</a>,
          proprietà {{ voce.dettaglio.proprieta }} · {{ voce.dettaglio.riferimenti }} {{ voce.dettaglio.riferimenti === 1 ? 'riferimento' : 'riferimenti' }}</dd>
      </template>
      <template v-else-if="voce.tipo === 'citazione'">
        <template v-if="voce.dettaglio.prima.length">
          <dt>Marcatura di prima</dt>
          <dd><span v-for="m in voce.dettaglio.prima" :key="m.id" class="prima">«{{ m.surface }}» → {{ m.label }}</span></dd>
        </template>
        <template v-if="!voce.dettaglio.entita_scheda">
          <dt>Scheda nuova</dt><dd>{{ voce.dettaglio.nuova_label }} ({{ TIPO_ENTITA[voce.dettaglio.nuova_kind] ?? voce.dettaglio.nuova_kind }})</dd>
        </template>
      </template>
    </dl>

    <ul v-if="voce.avvisi.length" class="avvisi small"><li v-for="(a, i) in voce.avvisi" :key="i">{{ a }}</li></ul>
    <p v-if="voce.nota" class="nota small"><strong>Nota di chi propone:</strong> {{ voce.nota }}</p>

    <section v-if="decidibile" class="decidi" aria-label="Decidere">
      <label class="motivo">Motivazione <span class="muted small">{{ sempreMotivo ? '(sempre obbligatoria per questo tipo)'
        : '(obbligatoria per rifiutare' + (voce.tipo === 'relazione' ? ' o correggere)' : ')') }}</span>
        <textarea ref="campoMotivo" v-model="motivazione" rows="2" @keydown.ctrl.enter.prevent="decidi('accetta')"
                  @keydown.meta.enter.prevent="decidi('accetta')" /></label>
      <div class="pulsanti">
        <button type="button" :disabled="lavoro" @click="decidi('accetta')"><Check :size="15" aria-hidden="true" />
          {{ voce.tipo === 'relazione' ? 'Convalida' : 'Accetta' }} <kbd>A</kbd></button>
        <button type="button" class="secondary" :disabled="lavoro" @click="decidi('rifiuta')"><X :size="15" aria-hidden="true" /> Rifiuta <kbd>R</kbd></button>
        <span v-if="voce.tipo === 'relazione' && voce.dettaglio.tipi_possibili.length" class="correggi">
          <select ref="sceltaTipo" v-model="nuovoTipo" aria-label="Tipo giusto della relazione">
            <option value="">correggi il tipo…</option>
            <option v-for="t in voce.dettaglio.tipi_possibili" :key="t.codice" :value="t.codice">{{ t.etichetta }}</option>
          </select>
          <button type="button" class="secondary" :disabled="lavoro || !nuovoTipo" @click="decidi('correggi')"><Pencil :size="15" aria-hidden="true" /> Correggi <kbd>C</kbd></button>
        </span>
      </div>
      <p v-if="avviso || errore" class="error small" role="alert">{{ avviso || errore }}</p>
      <ul class="effetti small muted">
        <li><strong>{{ voce.tipo === 'relazione' ? 'Convalidando' : 'Accettando' }}:</strong> {{ EFFETTI[voce.tipo].accetta }}.</li>
        <li><strong>Rifiutando:</strong> {{ EFFETTI[voce.tipo].rifiuta }}.</li>
        <li v-if="voce.tipo === 'relazione'"><strong>Correggendo:</strong> {{ EFFETTI.relazione.correggi }}.</li>
      </ul>
    </section>

    <section v-else class="decisa">
      <p v-if="voce.stato === 'attesa'" class="muted">In attesa della decisione di un amministratore.</p>
      <p v-else><strong>{{ voce.stato_proprio }}</strong><template v-if="voce.decisa_da"> da {{ voce.decisa_da }}</template><template
        v-if="voce.decisa_il">, {{ giorno(voce.decisa_il) }}</template></p>
      <p v-if="voce.motivazione" class="small">{{ voce.motivazione }}</p>
      <button v-if="voce.tipo === 'citazione' && voce.dettaglio.mia && voce.stato === 'attesa'" type="button" class="secondary"
              :disabled="lavoro" @click="emit('ritira')"><Undo2 :size="15" aria-hidden="true" /> Ritira la proposta</button>
      <p v-if="errore" class="error small" role="alert">{{ errore }}</p>
    </section>
  </article>
</template>

<style scoped>
.voce { display: flex; flex-direction: column; gap: .55rem; }
header h3 { margin: .1rem 0 .15rem; font-size: 1.15rem; line-height: 1.3; }
header p { margin: 0; }
.tipo-riga { display: flex; gap: .4rem; align-items: center; }
.tipo, .esito { font-size: .75rem; padding: .05rem .45rem; border-radius: 999px; border: 1px solid var(--line); }
.tipo.scheda { background: var(--pers-bg); } .tipo.citazione { background: var(--place-bg); } .tipo.data { background: var(--warn-bg); }
.tipo.wikidata { background: var(--ok-bg); } .tipo.relazione { background: var(--highlight); }
.esito.accettata { color: var(--ok); border-color: var(--ok); } .esito.rifiutata { color: var(--crit); border-color: var(--crit); }
.passo { margin: 0; padding: .55rem .75rem; border-left: 3px solid var(--line); background: var(--surface); font-family: var(--font-text);
  line-height: 1.6; white-space: pre-wrap; }
mark { padding: 0 .1rem; border-radius: 2px; background: var(--highlight); color: inherit; }
mark.soggetto { background: var(--pers-bg); box-shadow: inset 0 -2px 0 var(--pers); }
mark.oggetto { background: var(--place-bg); box-shadow: inset 0 -2px 0 var(--place); }
mark.proposta { background: var(--warn-bg); box-shadow: inset 0 -2px 0 var(--warn); }
mark.data { background: var(--ok-bg); box-shadow: inset 0 -2px 0 var(--ok); }
.legenda { margin: -.25rem 0 0; }
.apri { display: inline-flex; align-items: center; gap: .3rem; align-self: flex-start; }
.schede { list-style: none; margin: 0; padding: 0; display: flex; flex-wrap: wrap; gap: .3rem 1rem; }
.filtra { background: none; border: 0; color: var(--muted); padding: 0 .2rem; min-height: 0; cursor: pointer; vertical-align: middle; }
.filtra:hover { color: var(--link); }
.fatti { display: grid; grid-template-columns: max-content 1fr; gap: .15rem .7rem; margin: 0; }
.fatti dt { color: var(--muted); } .fatti dd { margin: 0; }
.prima { display: block; }
.avvisi { margin: 0; padding: .4rem .6rem .4rem 1.4rem; background: var(--warn-bg); border-radius: var(--radius); }
.nota { margin: 0; }
.decidi { border-top: 1px solid var(--line); padding-top: .6rem; display: flex; flex-direction: column; gap: .45rem; }
.motivo { display: flex; flex-direction: column; gap: .2rem; }
.motivo textarea { width: 100%; resize: vertical; font: inherit; }
.pulsanti { display: flex; flex-wrap: wrap; gap: .4rem; align-items: center; }
.pulsanti button { display: inline-flex; align-items: center; gap: .3rem; }
.correggi { display: inline-flex; gap: .3rem; align-items: center; }
.correggi select { max-width: 14rem; }
kbd { font-family: var(--font-data); font-size: .7rem; padding: 0 .25rem; border: 1px solid currentColor; border-radius: 3px; opacity: .7; }
.effetti { margin: 0; padding-left: 1.1rem; }
.decisa { border-top: 1px solid var(--line); padding-top: .6rem; }
.decisa p { margin: .2rem 0; }
</style>
