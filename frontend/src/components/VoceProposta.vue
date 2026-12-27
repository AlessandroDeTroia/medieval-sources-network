<!-- Il dettaglio di una voce della casella delle proposte (REQ-UI-36): che cosa si propone, il passo con i tratti
     evidenziati, le schede coinvolte, gli avvisi e la nota; per chi amministra, le decisioni possibili per quel tipo,
     ciascuna con il suo effetto detto prima (REQ-VAL-G9). Le regole sono quelle di sempre: motivazione per rifiutare,
     per correggere una relazione e sempre per conflitti, date, dati da Wikidata e concordanze. Di una concordanza (REQ-VAL-32) si
     vedono i due documenti affiancati, con l'inizio del testo, e chi accetta può cambiare la relazione proposta.
     Di una data si possono correggere il tratto di testo e l'intervallo, e poi accettarla corretta (REQ-UI-41).
     Di un conflitto con la fonte aggiornata (REQ-AGG-05) si vedono la fonte di prima, la decisione e la fonte di adesso.
     Di una menzione scelta tra schede omonime dal modulo (REQ-ARR-11) si vedono certezza, candidate e prove.
     Di una citazione con il tipo sbagliato (REQ-ARR-36) si vede che cosa indica il nome, perché, e che cos'è la scheda in Wikidata.
     Di una partecipazione a un atto si corregge il ruolo, di un titolo il titolo, dal vocabolario (REQ-MOD-03).
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later -->
<script setup lang="ts">
import { BookOpen, Check, Filter, Pencil, Undo2, X } from 'lucide-vue-next'
import { computed, ref, watch } from 'vue'
import { ORIGINI_RELAZIONE, RELAZIONI_CONCORDANZA, testoAzione, type AttributoInCoda, type DataCorretta, type DocumentoBreve, type EsitoVoce, type SceltaTraOmonime, type SchedaBreve, type TipoDellaCitazione, type VoceCoda } from '../api'
import { NOMI_ARCHIVIO, SCHEMA_ID, TIPO_ENTITA, periodoEsterno, urlArchivio, urlIdentificativo } from '../etichette'
import { DAL_PASSO, EFFETTI, MOTIVO_SEMPRE, NOME_TIPO, motivazioneNecessaria, titoloVoce, verbi } from '../proposte'
import ConfrontoConflitto from './ConfrontoConflitto.vue'
import CorreggiData from './CorreggiData.vue'
import DataDelFatto from './DataDelFatto.vue'
import ProveLuogo from './ProveLuogo.vue'
import TreDate from './TreDate.vue'

const props = defineProps<{ voce: VoceCoda; amministratore: boolean; lavoro?: boolean
  /** l'azione di cui si aspetta la risposta: la rotellina sta su quel pulsante */
  inCorso?: string; errore?: string }>()
const emit = defineEmits<{
  decidi: [d: { esito: EsitoVoce; motivazione: string; tipo_relazione?: string; valore_corretto?: string; relazione_concordanza?: string; data_corretta?: DataCorretta }]
  ritira: []
  /** la relazione ha una data del fatto nuova, o non l'ha più (REQ-MOD-06) */
  datata: []
  scheda: [s: SchedaBreve]
}>()

const motivazione = ref('')
const nuovoTipo = ref('')
const relazioneConcordanza = ref('')
const avviso = ref('')
const correggendoData = ref(false)
const correzione = ref<{ corretta: DataCorretta | null; errore: string }>({ corretta: null, errore: '' })
/** le indizioni attese: una, o due se l'intervallo sta a cavallo del cambio */
const attese = (x: number | number[]) => [x].flat().join(' o ')
/** come l'anno scritto è stato ricondotto allo stile moderno, in una frase (REQ-ARR-15) */
function stileAnno(s: { esito: string; anno_scritto: number; motivo?: string; ambito?: string; scelta?: string; possibili?: { da: string; a: string; stili: string[] }[] }) {
  if (s.motivo) return `${s.motivo}; anno come nel testo`
  if (s.esito === 'non documentato') return `nessuno studio noto al portale lo attesta${s.ambito ? ` (${s.ambito})` : ''}: anno come nel testo`
  const letture = (s.possibili ?? []).map(p => `${p.da === p.a ? p.da : `${p.da} – ${p.a}`} (${p.stili.join(', ')})`).join(' oppure ')
  const inizio = { convertita: `anno scritto ${s.anno_scritto}, convertito`, intervallo: `incerto, anno scritto ${s.anno_scritto}` }[s.esito] ?? 'anno come nel testo'
  return [`${inizio}: ${letture}`, s.ambito, s.scelta && `scelto con: ${s.scelta}`].filter(Boolean).join(' · ')
}
const campoMotivo = ref<HTMLTextAreaElement | null>(null)
const sceltaTipo = ref<HTMLSelectElement | null>(null)
watch(() => props.voce.voce, () => {
  correggendoData.value = false; correzione.value = { corretta: null, errore: '' }
  motivazione.value = ''; nuovoTipo.value = ''; avviso.value = ''
  relazioneConcordanza.value = props.voce.tipo === 'concordanza' ? props.voce.dettaglio.relazione : ''
}, { immediate: true })

const decidibile = computed(() => props.amministratore && props.voce.stato === 'attesa')
const sempreMotivo = computed(() => MOTIVO_SEMPRE.has(props.voce.tipo))
const CERTEZZA: Record<string, string> = { high: 'alta', medium: 'media', low: 'bassa' }
const ESITO: Record<string, string> = { attesa: 'da decidere', accettata: 'accettata', rifiutata: 'rifiutata' }
/** Il dettaglio di una partecipazione o di un titolo. */
const attributo = computed<AttributoInCoda | null>(() => props.voce.tipo === 'partecipazione' || props.voce.tipo === 'titolo' ? props.voce.dettaglio : null)
/** Le letture tra cui correggere: tipi di relazione, ruoli o titoli. */
const correzioni = computed(() => props.voce.tipo === 'relazione' ? props.voce.dettaglio.tipi_possibili : attributo.value?.valori_possibili ?? [])
const DA_CORREGGERE: Partial<Record<VoceCoda['tipo'], [string, string, string]>> = {
  relazione: ['correggi il tipo…', 'Tipo giusto della relazione', 'Scegli il tipo giusto.'],
  partecipazione: ['correggi il ruolo…', 'Ruolo giusto nell\'atto', 'Scegli il ruolo giusto.'],
  titolo: ['correggi il titolo…', 'Titolo giusto', 'Scegli il titolo giusto.'],
}
const giorno = (s: string | null) => (s ? new Date(s).toLocaleDateString('it-IT') : '')
/** I due documenti di una concordanza, con l'inizio del testo e dove aprirli nel Lettore. */
const coppia = computed(() => {
  const v = props.voce
  if (v.tipo !== 'concordanza') return []
  const d = v.dettaglio
  const uno = (doc: DocumentoBreve, fonte: string, estratto: string) => ({
    doc, fonte, estratto, nome: doc.titolo || doc.xml_id,
    date: doc.dal ? (doc.al && doc.al !== doc.dal ? `${doc.dal} – ${doc.al}` : doc.dal) : 'senza data',
    lettore: { name: 'lettore', params: { version: doc.versione }, query: { documento: String(doc.id) } },
  })
  return [uno(d.documento_a, d.fonti.a, d.estratti.a), uno(d.documento_b, d.fonti.b, d.estratti.b)]
})
/** La scelta tra schede omonime fatta dal modulo «disambiguazione», se la proposta viene da lì (REQ-ARR-11). */
const omonime = computed(() => props.voce.tipo !== 'citazione' ? null
  : props.voce.dettaglio.avvisi.find((a): a is SceltaTraOmonime => a.codice === 'disambiguazione' && 'candidate' in a) ?? null)
/** Che cosa indica il nome in questo passo, se la proposta viene dal modulo «tipo-citazioni» (REQ-ARR-36). */
const tipoCitazione = computed(() => props.voce.tipo !== 'citazione' ? null
  : props.voce.dettaglio.avvisi.find((a): a is TipoDellaCitazione => a.codice === 'tipo-citazioni' && 'prove' in a) ?? null)
const peso = (x: number) => (x > 0 ? '+' : '−') + Math.abs(x).toLocaleString('it-IT', { maximumFractionDigits: 1 })
const percento = (x: number | undefined) => (x == null ? '' : `${Math.round(x * 100)}%`)

/** Dove aprire il passo nel Lettore. */
const lettore = computed(() => {
  const v = props.voce
  const [versione, documento] = v.tipo === 'citazione' || v.tipo === 'conflitto' ? [v.dettaglio.versione, v.dettaglio.documento]
    : v.tipo === 'data' ? [v.dettaglio.documento.versione, v.dettaglio.documento.id]
      : v.tipo === 'relazione' || v.tipo === 'partecipazione' || v.tipo === 'titolo' ? [v.dettaglio.versione, v.dettaglio.documento_id] : [undefined, undefined]
  return versione && documento ? { name: 'lettore', params: { version: versione }, query: { documento: String(documento) } } : null
})
const documento = computed(() => props.voce.tipo === 'citazione' ? props.voce.dettaglio.documento_xml_id
  : props.voce.tipo === 'data' ? props.voce.dettaglio.documento.titolo || props.voce.dettaglio.documento.xml_id
    : props.voce.tipo === 'relazione' || props.voce.tipo === 'partecipazione' || props.voce.tipo === 'titolo' ? props.voce.dettaglio.documento
      : props.voce.tipo === 'conflitto' ? props.voce.dettaglio.documento_titolo : '')

function decidi(esito: EsitoVoce) {
  avviso.value = ''
  if (!decidibile.value || props.lavoro) return
  const dataAperta = correggendoData.value && esito === 'accetta'
  if (dataAperta && correzione.value.errore) { avviso.value = 'La data corretta non è valida.'; return }
  if (esito === 'correggi' && !nuovoTipo.value) {
    avviso.value = DA_CORREGGERE[props.voce.tipo]?.[2] ?? ''
    sceltaTipo.value?.focus()
    return
  }
  if (motivazioneNecessaria(props.voce.tipo, esito) && !motivazione.value.trim()) {
    avviso.value = esito === 'accetta' ? 'Per questo tipo serve sempre una motivazione.'
      : esito === 'rifiuta' ? 'Per rifiutare serve una motivazione.' : 'Per correggere serve una nota.'
    campoMotivo.value?.focus()
    return
  }
  const cambiata = props.voce.tipo === 'concordanza' && esito === 'accetta' && relazioneConcordanza.value
    && relazioneConcordanza.value !== props.voce.dettaglio.relazione
  if (dataAperta && correzione.value.corretta) {
    emit('decidi', { esito: 'correggi', motivazione: motivazione.value.trim(), data_corretta: correzione.value.corretta })
    return
  }
  emit('decidi', { esito, motivazione: motivazione.value.trim(), ...(esito !== 'correggi' ? {} : props.voce.tipo === 'relazione' ? { tipo_relazione: nuovoTipo.value } : { valore_corretto: nuovoTipo.value }),
    ...(cambiata ? { relazione_concordanza: relazioneConcordanza.value } : {}) })
}
function correggi() {
  if (props.voce.tipo === 'data') {
    if (!decidibile.value || props.lavoro) return
    avviso.value = ''
    correggendoData.value = !correggendoData.value
    correzione.value = { corretta: null, errore: '' }
    return
  }
  if (!DAL_PASSO.has(props.voce.tipo)) return
  if (nuovoTipo.value) decidi('correggi')
  else sceltaTipo.value?.focus()
}
defineExpose({ decidi, correggi, motiva: () => campoMotivo.value?.focus() })
</script>

<template>
  <article class="voce" :aria-labelledby="`titolo-${voce.voce}`">
    <header>
      <p class="tipo-riga"><span class="tipo" :class="voce.tipo">{{ NOME_TIPO[voce.tipo] }}</span>
        <span class="esito" :class="voce.stato">{{ voce.tipo === 'conflitto' ? voce.stato_proprio : ESITO[voce.stato] }}</span></p>
      <h3 :id="`titolo-${voce.voce}`">{{ titoloVoce(voce) }}</h3>
      <p class="muted small">
        <template v-if="voce.tipo === 'conflitto'">trovato aggiornando la fonte</template>
        <template v-else-if="voce.autore">{{ voce.tipo === 'scheda' || voce.tipo === 'citazione' ? `proposta da ${voce.autore}` : voce.autore }}</template>
        <template v-if="voce.quando"> · {{ giorno(voce.quando) }}</template>
        <template v-if="voce.fonte"> · {{ voce.fonte }}</template>
        <template v-if="documento"> · <RouterLink v-if="lettore" :to="lettore">{{ documento }}</RouterLink><template v-else>{{ documento }}</template></template>
      </p>
    </header>

    <blockquote v-if="voce.contesto && !correggendoData" class="passo"><template v-for="(p, i) in voce.contesto" :key="i"><mark v-if="p.ruolo"
      :class="p.ruolo" :title="p.ruolo">{{ p.t }}</mark><template v-else>{{ p.t }}</template></template></blockquote>
    <p v-if="voce.tipo === 'relazione' && voce.contesto" class="legenda small muted">
      <mark class="soggetto">{{ voce.dettaglio.soggetto.label }}</mark> {{ voce.dettaglio.tipo_etichetta }}
      <mark class="oggetto">{{ voce.dettaglio.oggetto.label }}</mark>
      <template v-if="!voce.contesto.some(p => p.ruolo)"> · le due schede non sono marcate in questo tratto del passo</template></p>
    <p v-if="attributo && voce.contesto" class="legenda small muted">
      <mark class="soggetto">{{ attributo.soggetto.label }}</mark> {{ voce.tipo === 'titolo' ? 'è detto' : 'partecipa all\'atto come' }}
      <mark v-if="voce.tipo === 'titolo'" class="titolo">{{ attributo.valore_etichetta }}</mark><strong v-else>{{ attributo.valore_etichetta }}</strong>
      <template v-if="!voce.contesto.some(p => p.ruolo)"> · la scheda non è marcata in questo tratto del passo</template></p>
    <RouterLink v-if="lettore" :to="lettore" class="apri small"><BookOpen :size="14" aria-hidden="true" /> Apri il passo nel Lettore</RouterLink>

    <div v-if="coppia.length" class="coppia">
      <section v-for="(c, i) in coppia" :key="c.doc.id" :aria-label="`Documento ${i ? 'B' : 'A'}`">
        <h4><RouterLink :to="c.lettore">{{ c.nome }}</RouterLink></h4>
        <p class="muted small">{{ c.fonte }} · {{ c.date }}</p>
        <blockquote class="passo">{{ c.estratto || '(nessun testo)' }}</blockquote>
      </section>
    </div>

    <ul v-if="voce.schede.length" class="schede">
      <li v-for="s in voce.schede" :key="s.id">
        <RouterLink :to="`/schede/${s.id}`">{{ s.label }}</RouterLink> <span class="muted small">{{ TIPO_ENTITA[s.kind] ?? s.kind }}</span>
        <button type="button" class="filtra" :title="`Solo le voci di ${s.label}`" :aria-label="`Solo le voci di ${s.label}`"
                @click="emit('scheda', s)"><Filter :size="13" aria-hidden="true" /></button>
      </li>
    </ul>

    <ConfrontoConflitto v-if="voce.tipo === 'conflitto'" :conflitto="voce.dettaglio" />
    <dl v-else class="fatti small">
      <template v-if="voce.tipo === 'relazione'">
        <dt>Origine</dt><dd>{{ ORIGINI_RELAZIONE[voce.dettaglio.origine] ?? voce.dettaglio.origine }} · {{ voce.dettaglio.resp }}</dd>
        <dt>Certezza</dt><dd>{{ CERTEZZA[voce.dettaglio.cert] ?? voce.dettaglio.cert }}</dd>
        <template v-if="voce.dettaglio.azione"><dt>Azione</dt><dd>{{ testoAzione(voce.dettaglio.azione) }}</dd></template>
        <dt>Livelli</dt><dd>{{ voce.dettaglio.livelli.join(', ') || '—' }}</dd>
        <template v-if="voce.dettaglio.date"><dt>Date</dt><dd><TreDate :date="voce.dettaglio.date" /></dd></template>
      </template>
      <template v-else-if="attributo">
        <dt>{{ voce.tipo === 'titolo' ? 'Titolo' : 'Ruolo' }}</dt><dd>{{ attributo.valore_etichetta }}<template v-if="attributo.valore_significato">: {{ attributo.valore_significato }}</template></dd>
        <template v-if="attributo.valore_proposto"><dt>Prima</dt><dd>{{ attributo.valore_proposto }} (lettura del modulo)</dd></template>
        <template v-if="attributo.luogo"><dt>Luogo</dt><dd>{{ attributo.luogo }}</dd></template>
        <template v-if="attributo.not_before"><dt>Data</dt><dd>{{ attributo.not_before }}<template
          v-if="attributo.not_after && attributo.not_after !== attributo.not_before"> – {{ attributo.not_after }}</template> ({{ attributo.date_origine === 'passo' ? 'del passo' : 'del documento' }})</dd></template>
        <dt>Origine</dt><dd>{{ ORIGINI_RELAZIONE[attributo.origine] ?? attributo.origine }} · {{ attributo.resp }}</dd>
        <dt>Certezza</dt><dd>{{ CERTEZZA[attributo.cert] ?? attributo.cert }}</dd>
      </template>
      <template v-else-if="voce.tipo === 'data'">
        <dt>Data</dt><dd>{{ voce.dettaglio.not_before }}<template v-if="voce.dettaglio.not_after !== voce.dettaglio.not_before"> – {{ voce.dettaglio.not_after }}</template>
          (precisione: {{ voce.dettaglio.precisione }})</dd>
        <template v-if="voce.dettaglio.stato === 'accettata' && !voce.dettaglio.del_passo">
          <dt>Nel passo</dt><dd>letta bene, ma non è la data propria del passo: ne ha già un'altra</dd>
        </template>
        <dt>Certezza</dt><dd>{{ CERTEZZA[voce.dettaglio.certezza] ?? voce.dettaglio.certezza }}<template v-if="voce.dettaglio.metodo"> · {{ voce.dettaglio.metodo }}</template></dd>
        <template v-if="voce.dettaglio.evidenza.indizione">
          <dt>Indizione</dt><dd>citata {{ voce.dettaglio.evidenza.indizione.citata }}, attesa {{ attese(voce.dettaglio.evidenza.indizione.attesa) }}
            ({{ voce.dettaglio.evidenza.indizione.stile }}): {{ voce.dettaglio.evidenza.indizione.concorda ? 'concorda' : 'non concorda' }}</dd>
        </template>
        <template v-if="voce.dettaglio.evidenza.stile_anno">
          <dt>Stile dell'anno</dt><dd>{{ stileAnno(voce.dettaglio.evidenza.stile_anno) }}<template
            v-if="voce.dettaglio.evidenza.stile_anno.fonti?.length"><br><span class="muted">Fonti: {{ voce.dettaglio.evidenza.stile_anno.fonti.join('; ') }}</span></template></dd>
        </template>
        <template v-if="voce.dettaglio.evidenza.proposta">
          <dt>Prima</dt><dd>«{{ voce.dettaglio.evidenza.proposta.testo }}», {{ voce.dettaglio.evidenza.proposta.not_before }}<template
            v-if="voce.dettaglio.evidenza.proposta.not_after !== voce.dettaglio.evidenza.proposta.not_before"> – {{ voce.dettaglio.evidenza.proposta.not_after }}</template>
            (lettura del modulo)</dd>
        </template>
      </template>
      <template v-else-if="voce.tipo === 'wikidata'">
        <dt>Dato</dt><dd v-if="voce.dettaglio.tipo === 'identificativo'">identificativo {{ SCHEMA_ID[voce.dettaglio.rapporto] ?? voce.dettaglio.rapporto }}:
          <a :href="urlIdentificativo(voce.dettaglio.rapporto, voce.dettaglio.etichetta)" rel="noopener" target="_blank">{{ voce.dettaglio.etichetta }}</a></dd>
        <dd v-else>{{ voce.dettaglio.tipo }}<template v-if="voce.dettaglio.rapporto && voce.dettaglio.rapporto !== voce.dettaglio.tipo"> ({{ voce.dettaglio.rapporto }})</template>:
          {{ voce.dettaglio.etichetta || voce.dettaglio.oggetto_qid }}<template v-if="periodoEsterno(voce.dettaglio.tempo)"> · {{ periodoEsterno(voce.dettaglio.tempo) }}</template></dd>
        <dt>Da</dt><dd><a :href="urlArchivio(voce.dettaglio.archivio, voce.dettaglio.elemento)" rel="noopener" target="_blank">{{ NOMI_ARCHIVIO[voce.dettaglio.archivio] }} {{ voce.dettaglio.elemento }}</a>,
          proprietà {{ voce.dettaglio.proprieta }}<template v-if="voce.dettaglio.tipo !== 'luogo'"> · {{ voce.dettaglio.riferimenti }} {{ voce.dettaglio.riferimenti === 1 ? 'riferimento' : 'riferimenti' }}</template></dd>
        <ProveLuogo v-if="voce.dettaglio.tipo === 'luogo'" :luogo="voce.dettaglio.tempo" />
      </template>
      <template v-else-if="voce.tipo === 'concordanza'">
        <dt>Relazione</dt><dd>{{ RELAZIONI_CONCORDANZA[voce.dettaglio.relazione] ?? voce.dettaglio.relazione }}</dd>
        <dt>Da</dt><dd>{{ voce.dettaglio.origine === 'tavola' ? 'tavola di concordanza' : 'proposta del portale' }} · {{ voce.dettaglio.tavola }}</dd>
        <template v-if="voce.dettaglio.evidenza.motivo"><dt>Perché</dt><dd>{{ voce.dettaglio.evidenza.motivo }}</dd></template>
        <template v-if="voce.dettaglio.evidenza.data"><dt>Data</dt><dd>{{ voce.dettaglio.evidenza.data }}<template
          v-if="voce.dettaglio.evidenza.giorni != null"> ({{ voce.dettaglio.evidenza.giorni }} giorni di scarto)</template></dd></template>
        <template v-if="voce.dettaglio.evidenza.luogo"><dt>Luogo</dt><dd>{{ voce.dettaglio.evidenza.luogo }}</dd></template>
        <template v-if="voce.dettaglio.evidenza.persone_in_comune?.length"><dt>Persone in comune</dt>
          <dd>{{ voce.dettaglio.evidenza.persone_in_comune.join(', ') }}</dd></template>
        <template v-if="voce.dettaglio.evidenza.contenimento_del_testo != null"><dt>Testo in comune</dt>
          <dd>{{ percento(voce.dettaglio.evidenza.contenimento_del_testo) }} del più breve</dd></template>
      </template>
      <template v-else-if="voce.tipo === 'citazione'">
        <template v-if="voce.dettaglio.prima.length">
          <dt>Marcatura di prima</dt>
          <dd><span v-for="m in voce.dettaglio.prima" :key="m.id" class="prima">«{{ m.surface }}» → {{ m.label }}</span></dd>
        </template>
        <template v-if="omonime">
          <dt>Certezza</dt><dd>{{ CERTEZZA[omonime.certezza] ?? omonime.certezza }} · {{ percento(omonime.probabilita) }}</dd>
          <dt>Schede omonime</dt>
          <dd><ul class="omonime">
            <li v-for="c in omonime.candidate" :key="c.id"><RouterLink :to="`/schede/${c.id}`">{{ c.label }}</RouterLink> {{ percento(c.probabilita) }}
              <span class="muted">{{ c.prove.map(p => `${p.nome}: ${p.valore} (${peso(p.peso)})`).join('; ') }}</span></li>
            <li>Nessuna di queste {{ percento(omonime.nessuna) }}</li>
          </ul></dd>
        </template>
        <template v-if="tipoCitazione">
          <dt>Qui indica</dt><dd>{{ tipoCitazione.tipo === 'group' ? 'un popolo o un gruppo' : tipoCitazione.tipo === 'place' ? 'un luogo' : 'una persona' }} · certezza {{ CERTEZZA[tipoCitazione.certezza] ?? tipoCitazione.certezza }}</dd>
          <dt>Prove</dt><dd>{{ tipoCitazione.prove.join('; ') }}</dd>
          <template v-if="tipoCitazione.wikidata.length">
            <dt>In Wikidata</dt>
            <dd><span v-for="w in tipoCitazione.wikidata" :key="w.id" class="prima">{{ w.scheda }}: {{ TIPO_ENTITA[w.tipo] ?? w.tipo }}
              (<a :href="urlIdentificativo('wikidata', w.id) ?? undefined" target="_blank" rel="noopener">{{ w.id }}</a>)</span></dd>
          </template>
        </template>
        <template v-if="!voce.dettaglio.entita_scheda">
          <dt>Scheda nuova</dt><dd>{{ voce.dettaglio.nuova_label }} ({{ TIPO_ENTITA[voce.dettaglio.nuova_kind] ?? voce.dettaglio.nuova_kind }})</dd>
        </template>
      </template>
    </dl>

    <DataDelFatto v-if="voce.tipo === 'relazione' && amministratore && !['rifiutato', 'rinviato'].includes(voce.dettaglio.status)" :key="voce.voce"
                  :relazione="voce.dettaglio" @datata="emit('datata')" />

    <ul v-if="voce.avvisi.length" class="avvisi small"><li v-for="(a, i) in voce.avvisi" :key="i">{{ a }}</li></ul>
    <p v-if="voce.nota" class="nota small"><strong>Nota di chi propone:</strong> {{ voce.nota }}</p>

    <section v-if="decidibile" class="decidi" aria-label="Decidere">
      <CorreggiData v-if="voce.tipo === 'data' && correggendoData" :key="voce.voce" :data="voce.dettaglio" @cambia="correzione = $event" />
      <label class="motivo">Motivazione <span class="muted small">{{ sempreMotivo ? '(sempre obbligatoria per questo tipo)'
        : '(obbligatoria per rifiutare' + (DAL_PASSO.has(voce.tipo) ? ' o correggere)' : ')') }}</span>
        <textarea ref="campoMotivo" v-model="motivazione" rows="2" @keydown.ctrl.enter.prevent="decidi('accetta')"
                  @keydown.meta.enter.prevent="decidi('accetta')" /></label>
      <div class="pulsanti">
        <button type="button" :disabled="lavoro" :aria-busy="inCorso === 'accetta' || (voce.tipo === 'data' && inCorso === 'correggi')" @click="decidi('accetta')"><Check :size="15" aria-hidden="true" />
          {{ correggendoData && correzione.corretta ? 'Accetta corretta' : verbi(voce.tipo).accetta }} <kbd>A</kbd></button>
        <button type="button" class="secondary" :disabled="lavoro" :aria-busy="inCorso === 'rifiuta'" @click="decidi('rifiuta')"><X :size="15" aria-hidden="true" /> {{ verbi(voce.tipo).rifiuta }} <kbd>R</kbd></button>
        <button v-if="voce.tipo === 'data'" type="button" class="secondary" :disabled="lavoro" :aria-expanded="correggendoData" @click="correggi"><Pencil :size="15" aria-hidden="true" />
          {{ correggendoData ? 'Annulla la correzione' : 'Correggi' }} <kbd>C</kbd></button>
        <label v-if="voce.tipo === 'concordanza'" class="correggi small">accettando, come
          <select v-model="relazioneConcordanza" aria-label="Relazione tra i due documenti">
            <option v-for="r in voce.dettaglio.relazioni_possibili" :key="r.codice" :value="r.codice">{{ r.etichetta }}</option>
          </select></label>
        <span v-if="correzioni.length" class="correggi">
          <select ref="sceltaTipo" v-model="nuovoTipo" :aria-label="DA_CORREGGERE[voce.tipo]?.[1]">
            <option value="">{{ DA_CORREGGERE[voce.tipo]?.[0] }}</option>
            <option v-for="t in correzioni" :key="t.codice" :value="t.codice">{{ t.etichetta }}</option>
          </select>
          <button type="button" class="secondary" :disabled="lavoro || !nuovoTipo" :aria-busy="inCorso === 'correggi'" @click="decidi('correggi')"><Pencil :size="15" aria-hidden="true" /> Correggi <kbd>C</kbd></button>
        </span>
      </div>
      <p v-if="avviso || errore" class="error small" role="alert">{{ avviso || errore }}</p>
      <ul class="effetti small muted">
        <li><strong>{{ verbi(voce.tipo).accettando }}:</strong> {{ EFFETTI[voce.tipo].accetta }}.</li>
        <li><strong>{{ verbi(voce.tipo).rifiutando }}:</strong> {{ EFFETTI[voce.tipo].rifiuta }}.</li>
        <li v-if="EFFETTI[voce.tipo].correggi"><strong>Correggendo:</strong> {{ EFFETTI[voce.tipo].correggi }}.</li>
      </ul>
    </section>

    <section v-else class="decisa">
      <p v-if="voce.stato === 'attesa'" class="muted">In attesa della decisione di un amministratore.</p>
      <p v-else><strong>{{ voce.stato_proprio }}</strong><template v-if="voce.decisa_da"> da {{ voce.decisa_da }}</template><template
        v-if="voce.decisa_il">, {{ giorno(voce.decisa_il) }}</template></p>
      <p v-if="voce.motivazione" class="small">{{ voce.motivazione }}</p>
      <button v-if="voce.tipo === 'citazione' && voce.dettaglio.mia && voce.stato === 'attesa'" type="button" class="secondary"
              :disabled="lavoro" :aria-busy="inCorso === 'ritira'" @click="emit('ritira')"><Undo2 :size="15" aria-hidden="true" /> Ritira la proposta</button>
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
.tipo.wikidata { background: var(--ok-bg); } .tipo.relazione, .tipo.partecipazione { background: var(--highlight); }
.tipo.titolo { background: var(--pers-bg); }
.tipo.concordanza { background: var(--crit-bg, var(--surface)); } .tipo.conflitto { background: var(--warn-bg); }
.coppia { display: grid; grid-template-columns: repeat(auto-fit, minmax(14rem, 1fr)); gap: .6rem; }
.coppia section { display: flex; flex-direction: column; gap: .2rem; min-width: 0; }
.coppia h4 { margin: 0; font-size: .95rem; } .coppia p { margin: 0; }
.coppia .passo { font-size: .9rem; max-height: 9.5rem; overflow: auto; }
.esito.accettata { color: var(--ok); border-color: var(--ok); } .esito.rifiutata { color: var(--crit); border-color: var(--crit); }
.passo { margin: 0; padding: .55rem .75rem; border-left: 3px solid var(--line); background: var(--surface); font-family: var(--font-text);
  line-height: 1.6; white-space: pre-wrap; }
mark { padding: 0 .1rem; border-radius: 2px; background: var(--highlight); color: inherit; }
mark.soggetto { background: var(--pers-bg); box-shadow: inset 0 -2px 0 var(--pers); }
mark.oggetto { background: var(--place-bg); box-shadow: inset 0 -2px 0 var(--place); }
mark.proposta { background: var(--warn-bg); box-shadow: inset 0 -2px 0 var(--warn); }
mark.data, mark.titolo { background: var(--ok-bg); box-shadow: inset 0 -2px 0 var(--ok); }
.legenda { margin: -.25rem 0 0; }
.apri { display: inline-flex; align-items: center; gap: .3rem; align-self: flex-start; }
.schede { list-style: none; margin: 0; padding: 0; display: flex; flex-wrap: wrap; gap: .3rem 1rem; }
.filtra { background: none; border: 0; color: var(--muted); padding: 0 .2rem; min-height: 0; cursor: pointer; vertical-align: middle; }
.filtra:hover { color: var(--link); }
.fatti { display: grid; grid-template-columns: max-content 1fr; gap: .15rem .7rem; margin: 0; }
.fatti dt { color: var(--muted); } .fatti dd { margin: 0; }
.prima { display: block; }
.omonime { list-style: none; margin: 0; padding: 0; } .omonime .muted { display: block; }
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
