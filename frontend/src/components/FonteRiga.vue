<!-- Una fonte nell'elenco di «Fonti e corpus» (REQ-UI-27): le informazioni generali per tutti (portale, tipo, curatori,
     periodo, versione in uso, contenuto) e lo stato della revisione come barra e numeri, con le azioni a icone.
     Chi visita un portale riservato vede le informazioni e, se la licenza lo permette, apre il testo (REQ-NF-23).
     Le azioni degli amministratori (correzioni per i curatori, nome, gruppo, scollegare o eliminare) compaiono solo a loro.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later -->
<script setup lang="ts">
import {
  AtSign, BookOpen, CircleCheck, ClipboardCheck, ExternalLink, FileOutput, FileText, Flag, FolderInput, Gauge, Info, MapPin, OctagonAlert,
  Pencil, Pin, PowerOff, TriangleAlert, Unplug, User,
} from 'lucide-vue-next'
import { computed, ref } from 'vue'
import { post, type FonteInElenco, type GruppoFonti } from '../api'
import { datazione, licenza, numero, quotaRivista, statoRevisione } from '../fonti'
import { tr } from '../lingua'
import { visitatore } from '../sessione'
import CorrezioniCuratori from './CorrezioniCuratori.vue'
import IconaAzione from './IconaAzione.vue'
import RimuoviFonti from './RimuoviFonti.vue'
import RinominaFonte from './RinominaFonte.vue'

const props = defineProps<{ fonte: FonteInElenco; amministra: boolean; gruppi: GruppoFonti[]; qualitaAperta?: boolean
  /** gli indicatori di qualità di questa fonte stanno arrivando */
  qualitaInArrivo?: boolean }>()
const emit = defineEmits<{ qualita: [number]; cambiata: [] }>()

const f = computed(() => props.fonte)
const stato = computed(() => statoRevisione(f.value))
const diritti = computed(() => licenza(f.value.licenza ?? ''))
/** Periodo coperto e redazione con l'origine (REQ-ARR-30); la nota completa nel suggerimento. */
const periodo = computed(() => datazione(f.value))
const pannello = ref<'' | 'nome' | 'gruppo' | 'rimuovi' | 'correzioni'>('')
const gruppoScelto = ref<number | ''>(f.value.gruppo ?? '')
const errore = ref('')
const occupato = ref(false)
const fmt = numero
const apri = (p: 'nome' | 'gruppo' | 'rimuovi' | 'correzioni') => { pannello.value = pannello.value === p ? '' : p; gruppoScelto.value = f.value.gruppo ?? '' }

async function sposta() {
  errore.value = ''; occupato.value = true
  try {
    await post(`fonti/${f.value.id}/gruppo/`, { gruppo: gruppoScelto.value || null })
    pannello.value = ''; emit('cambiata')
  } catch (e) { errore.value = (e as Error).message } finally { occupato.value = false }
}
</script>

<template>
  <li class="fonte" :class="[f.revisione && stato.replace(' ', '-'), { spenta: !f.attiva }]">
    <div class="principale">
      <h3>
        <span class="nome">{{ f.nome }}</span>
        <span v-if="f.nome_scelto" class="tag tenue" :title="tr('Nome scelto da un amministratore. Dal portale: «{0}»', { 0: f.titolo_portale })">{{ tr('nome scelto') }}</span>
        <span v-if="!f.attiva" class="tag rifiutato segno" :title="tr('Disattivata: {0}', { 0: f.disattivata_motivo })"><PowerOff :size="12" aria-hidden="true" /> {{ tr('disattivata') }}</span>
      </h3>
      <p class="riga">{{ f.portale }} · {{ tr(f.tipo) }}<template v-if="periodo.testo"> · <span class="periodo" :title="periodo.nota || undefined">{{ periodo.testo }}</span></template><template v-if="f.curatori"> · {{ f.curatori }}</template><template v-if="f.licenza"> · <a v-if="diritti.url" :href="diritti.url" target="_blank" rel="noopener license">{{ diritti.nome }}</a><template v-else>{{ diritti.nome }}</template></template></p>
      <p v-if="f.in_uso" class="riga">
        <span v-if="f.in_uso.esito" class="tag segno" :class="{ accettato: f.in_uso.esito === 'accettato', riserva: f.in_uso.esito === 'accettato con riserva', quarantena: f.in_uso.esito === 'in quarantena', rifiutato: f.in_uso.esito === 'rifiutato' }"
              :title="tr('Esito della versione in uso')">{{ tr(f.in_uso.esito) }}</span>
        {{ tr('versione') }} <code>{{ f.in_uso.etichetta }}</code>
        <span v-if="f.in_uso.fissata" class="segno" :title="tr('Fissata da un amministratore al posto dell\'ultima')"><Pin :size="12" aria-hidden="true" /> {{ tr('fissata') }}</span>
        <span v-if="(f.versioni ?? 0) > 1" class="muted"> · {{ tr('{0} versioni', { 0: f.versioni }) }}</span>
      </p>
      <p v-else class="riga muted">{{ tr('Non ancora importata.') }}</p>
      <p v-if="f.in_uso" class="contenuto" :aria-label="tr('Che cosa contiene la versione in uso')">
        <span :title="tr('Documenti')"><FileText :size="14" aria-hidden="true" /> {{ fmt(f.contenuto.documenti) }}<span class="sr-only">{{ ' ' }}{{ tr('documenti') }}</span></span>
        <span :title="tr('Menzioni')"><AtSign :size="14" aria-hidden="true" /> {{ fmt(f.contenuto.menzioni) }}<span class="sr-only">{{ ' ' }}{{ tr('menzioni') }}</span></span>
        <span :title="tr('Persone')"><User :size="14" aria-hidden="true" /> {{ fmt(f.contenuto.persone) }}<span class="sr-only">{{ ' ' }}{{ tr('persone') }}</span></span>
        <span :title="tr('Luoghi')"><MapPin :size="14" aria-hidden="true" /> {{ fmt(f.contenuto.luoghi) }}<span class="sr-only">{{ ' ' }}{{ tr('luoghi') }}</span></span>
      </p>
    </div>

    <div v-if="f.in_uso && f.revisione" class="revisione" :aria-label="tr('Revisione: {0}', { 0: tr(stato) })">
      <template v-if="f.revisione.totale">
        <div class="barra" role="img" :aria-label="tr('{0} anomalie riviste su {1}', { 0: f.revisione.riviste, 1: f.revisione.totale })">
          <span :style="{ width: `${quotaRivista(f.revisione) * 100}%` }"></span></div>
        <p class="riga"><strong>{{ fmt(f.revisione.riviste) }}</strong> {{ tr('di {0} anomalie riviste', { 0: fmt(f.revisione.totale) }) }}</p>
        <p v-if="f.revisione.da_rivedere" class="gravita">
          <span v-if="f.revisione.alta" class="alta" :title="tr('Da rivedere, gravità alta')"><OctagonAlert :size="13" aria-hidden="true" /> {{ f.revisione.alta }}<span class="sr-only">{{ ' ' }}{{ tr('di gravità alta') }}</span></span>
          <span v-if="f.revisione.media" class="media" :title="tr('Da rivedere, gravità media')"><TriangleAlert :size="13" aria-hidden="true" /> {{ f.revisione.media }}<span class="sr-only">{{ ' ' }}{{ tr('di gravità media') }}</span></span>
          <span v-if="f.revisione.bassa" :title="tr('Da rivedere, gravità bassa')"><Info :size="13" aria-hidden="true" /> {{ f.revisione.bassa }}<span class="sr-only">{{ ' ' }}{{ tr('di gravità bassa') }}</span></span>
          <span v-if="f.revisione.segnalate" :title="tr('Con una segnalazione in attesa')"><Flag :size="13" aria-hidden="true" /> {{ f.revisione.segnalate }}<span class="sr-only">{{ ' ' }}{{ tr('segnalate') }}</span></span>
        </p>
        <p v-else class="gravita ok"><CircleCheck :size="13" aria-hidden="true" /> {{ tr('tutte riviste') }}</p>
      </template>
      <p v-else class="gravita ok"><CircleCheck :size="13" aria-hidden="true" /> {{ tr('nessuna anomalia') }}</p>
    </div>

    <div class="azioni">
      <template v-if="f.in_uso">
        <IconaAzione v-if="!visitatore" :icona="Gauge" :etichetta="tr('Indicatori di qualità: {0}', { 0: f.nome })" lato="destra" :premuto="!!qualitaAperta" :occupato="qualitaInArrivo" @click="emit('qualita', f.id)" />
        <IconaAzione v-if="!visitatore || f.testo_aperto" :icona="BookOpen" :testo="visitatore ? tr('Leggi') : undefined" :etichetta="tr('Leggi il testo: {0}', { 0: f.nome })" lato="destra" :to="{ name: 'lettore', params: { version: f.in_uso.id } }" />
        <IconaAzione v-if="!visitatore" :icona="ClipboardCheck" :etichetta="tr('Revisione: {0}', { 0: f.nome })" lato="destra" :to="{ name: 'revisione', query: { versione: f.in_uso.id } }" />
      </template>
      <a v-if="f.indirizzo" class="esterno" :href="f.indirizzo" target="_blank" rel="noopener" :title="tr('Apri nel portale: {0}', { 0: f.portale })"
         :aria-label="tr('Apri «{0}» nel portale {1} (nuova scheda)', { 0: f.nome, 1: f.portale })"><ExternalLink :size="16" aria-hidden="true" /></a>
      <template v-if="amministra">
        <IconaAzione v-if="f.in_uso" :icona="FileOutput" :etichetta="`Correzioni per i curatori: ${f.nome}`" lato="destra" :premuto="pannello === 'correzioni'" @click="apri('correzioni')" />
        <IconaAzione :icona="Pencil" :etichetta="`Cambia il nome: ${f.nome}`" lato="destra" :premuto="pannello === 'nome'" @click="apri('nome')" />
        <IconaAzione :icona="FolderInput" :etichetta="`Metti in un gruppo: ${f.nome}`" lato="destra" :premuto="pannello === 'gruppo'" @click="apri('gruppo')" />
        <IconaAzione :icona="Unplug" :etichetta="`Scollega o elimina: ${f.nome}`" lato="destra" :premuto="pannello === 'rimuovi'" @click="apri('rimuovi')" />
      </template>
    </div>

    <CorrezioniCuratori v-if="pannello === 'correzioni'" :id="f.id" class="sotto" :nome="f.nome" @chiudi="pannello = ''" />
    <RimuoviFonti v-if="pannello === 'rimuovi'" class="sotto" tipo="fonte" :id="f.id" :nome="f.nome" @cambiata="emit('cambiata')" @chiudi="pannello = ''" />
    <RinominaFonte v-if="pannello === 'nome'" class="sotto" :fonte="f" @fatto="pannello = ''; emit('cambiata')" @chiudi="pannello = ''" />
    <form v-if="pannello === 'gruppo'" class="sotto sposta" @submit.prevent="sposta">
      <label :for="`gruppo-${f.id}`">Gruppo</label>
      <select :id="`gruppo-${f.id}`" v-model="gruppoScelto">
        <option value="">nessun gruppo</option>
        <option v-for="g in gruppi" :key="g.id" :value="g.id">{{ g.nome }}</option>
      </select>
      <button type="submit" :disabled="occupato || gruppoScelto === (f.gruppo ?? '')" :aria-busy="occupato">Sposta</button>
      <button type="button" class="tenue" @click="pannello = ''">Annulla</button>
      <p v-if="!gruppi.length" class="muted piccolo">Non ci sono ancora gruppi: creane uno con «Nuovo gruppo».</p>
      <p v-if="errore" class="error" role="alert">{{ errore }}</p>
    </form>
    <slot />
  </li>
</template>

<style scoped>
.fonte { display: grid; grid-template-columns: minmax(0, 1fr) 13rem 10.5rem; gap: .3rem 1rem; align-items: start; max-width: none;
  background: var(--surface); border: 1px solid var(--line); border-left: 4px solid var(--line); border-radius: 8px; padding: .6rem .7rem; }
.fonte.da-rivedere { border-left-color: var(--warn); }
.fonte.rivista, .fonte.senza-anomalie { border-left-color: var(--ok); }
.fonte.spenta { opacity: .72; border-style: dashed; }
h3 { margin: 0; font-size: 1rem; line-height: 1.3; font-family: var(--font-body); display: flex; flex-wrap: wrap; align-items: center; gap: .3rem; }
h3::before { content: none; }
.nome { overflow-wrap: anywhere; }
.riga { margin: .1rem 0 0; font-size: .85rem; color: var(--muted); }
.riga strong { color: var(--ink); font-family: var(--font-data); }
.tag.tenue { background: var(--highlight); color: var(--ink); font-weight: 400; }
.segno { display: inline-flex; align-items: center; gap: .2rem; }
.contenuto { display: flex; flex-wrap: wrap; gap: .8rem; margin: .3rem 0 0; font-size: .82rem; font-family: var(--font-data); color: var(--muted); }
.contenuto span { display: inline-flex; align-items: center; gap: .2rem; }
.barra { height: 7px; background: var(--highlight); border-radius: 4px; overflow: hidden; margin-top: .3rem; }
.barra span { display: block; height: 100%; background: var(--ok); }
.gravita { display: flex; flex-wrap: wrap; gap: .55rem; margin: .15rem 0 0; font-size: .8rem; font-family: var(--font-data); color: var(--muted); }
.gravita span { display: inline-flex; align-items: center; gap: .15rem; }
.gravita .alta { color: var(--crit); }
.gravita .media { color: var(--warn); }
.gravita.ok { color: var(--ok); align-items: center; gap: .2rem; }
.azioni { grid-column: 3; display: flex; gap: .25rem; align-items: center; flex-wrap: wrap; justify-content: flex-end; }
.esterno { display: inline-grid; place-items: center; width: 2.2rem; height: 2.2rem; color: var(--link); border-radius: var(--radius); }
.esterno:hover, .esterno:focus-visible { background: var(--highlight); }
.sotto { grid-column: 1 / -1; }
.sposta { display: flex; flex-wrap: wrap; gap: .4rem; align-items: center; }
.piccolo { font-size: .82rem; margin: 0; flex-basis: 100%; }
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
@media (max-width: 760px) {
  .fonte { grid-template-columns: minmax(0, 1fr); }
  .azioni { grid-column: auto; justify-content: flex-start; }
}
</style>
