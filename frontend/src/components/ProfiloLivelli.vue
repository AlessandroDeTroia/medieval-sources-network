<!-- Profilo per livello della scheda scelta in Esplora (REQ-ANA-17): parenti, uffici, signorie, rapporti economici,
     ognuno con il passo della fonte da cui viene e un rimando al lettore. Le inferenze (dalle formule, non ancora riviste)
     sono segnate come tali; le parentele di Wikidata non hanno un passo e lo dicono. Un livello spento nel grafo resta
     nel profilo, segnato: il profilo è della scheda, il grafo mostra i livelli scelti.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). -->
<script setup lang="ts">
import { tr } from '../lingua'
import { ArrowUpRight } from 'lucide-vue-next'
import { ORIGINI_RELAZIONE } from '../api'
import { breve } from '../esplora'
import { NOMI_ARCHIVIO } from '../etichette'
import { aperta } from '../sessione'
import type { TreDate as TreDateFatto } from '../tre-date'
import TreDate from './TreDate.vue'

export interface SchedaBreve { id: number; label: string; kind: string }
export interface VoceProfilo {
  chiave: string; soggetto: SchedaBreve; oggetto: SchedaBreve | null; tipo: string; origine: string; stato?: string
  inferita: boolean; contesto?: string; fonte?: string; versione?: number; documento_id?: number; date?: TreDateFatto
}
export interface GruppoProfilo { codice: string; etichetta: string; colore: string; acceso: boolean; voci: VoceProfilo[] }

defineProps<{
  gruppi: GruppoProfilo[]; io: string | null
  /** la scheda è tra i nodi disegnati: si sceglie nel grafo */
  disegnato: (id: number) => boolean
  /** relazioni della scheda oltre quelle mostrate */
  altre?: number
}>()
const emit = defineEmits<{ apri: [x: SchedaBreve] }>()
const STATO_BREVE: Record<string, string> = { 'non verificato': tr('da rivedere'), convalidato: tr('convalidata'), corretto: tr('corretta') }
</script>

<template>
  <div class="profilo-livelli">
    <p class="muted small titolo-primi">{{ tr('Legami per livello') }}</p>
    <section v-for="g in gruppi" :key="g.codice" class="livello" :aria-label="g.etichetta">
      <h3><span class="tratto" :style="{ background: g.colore }" aria-hidden="true"></span>{{ g.etichetta }}<small v-if="!g.acceso" class="muted">{{ ` ${tr('· spento nel grafo')}` }}</small></h3>
      <ul class="primi relazioni-scelta">
        <li v-for="v in g.voci" :key="v.chiave">
          <template v-for="(x, i) in [v.soggetto, v.oggetto]" :key="i">
            <template v-if="x">
              <span v-if="String(x.id) === io" class="io">{{ breve(x.label) }}</span>
              <button v-else-if="disegnato(x.id) || x.kind === 'person' || x.kind === 'place'" type="button" class="link"
                      :title="disegnato(x.id) ? tr('Sceglilo nel grafo') : x.kind === 'person' ? tr('Non è disegnato: stringi la rete intorno a {0}', { 0: x.label }) : tr('Sceglilo sulla mappa')"
                      @click="emit('apri', x)">{{ x.label }}</button>
              <span v-else-if="!aperta('scheda')">{{ x.label }}</span>
              <RouterLink v-else :to="{ name: 'scheda', params: { id: x.id } }">{{ x.label }}</RouterLink>
            </template>
            <template v-if="i === 0">{{ ` ${v.tipo} ` }}</template>
          </template>
          <small class="muted">{{ ` · ${ORIGINI_RELAZIONE[v.origine] ?? v.origine}${v.stato ? `, ${STATO_BREVE[v.stato] ?? v.stato}` : ''}` }}</small>
          <span v-if="v.inferita" class="inferita" :title="tr('Letta dalle formule e non ancora rivista: è un\'inferenza')">{{ tr('inferita') }}</span>
          <template v-if="v.contesto">
            <p class="passo">«{{ v.contesto }}»</p>
            <TreDate v-if="v.date" class="date" :date="v.date" />
            <span v-if="!aperta('lettore')" class="apri small muted">{{ v.fonte ?? tr('fonte') }}</span>
            <RouterLink v-else-if="v.versione && v.documento_id" class="apri small" :title="tr('Apri il passo nel lettore: {0}', { 0: v.fonte ?? '' })"
                        :to="{ name: 'lettore', params: { version: v.versione }, query: { documento: String(v.documento_id) } }">{{ v.fonte ?? tr('fonte') }} <ArrowUpRight :size="12" aria-hidden="true" /></RouterLink>
          </template>
          <p v-else-if="NOMI_ARCHIVIO[v.origine]" class="passo muted">{{ tr('Da {0}, accettata da un amministratore: non viene da un passo delle fonti.', { 0: NOMI_ARCHIVIO[v.origine] }) }}</p>
        </li>
      </ul>
    </section>
    <p v-if="altre" class="muted small">{{ tr('E altre {altre} nella scheda.', { altre }) }}</p>
  </div>
</template>

<style scoped>
.livello h3 { font-size: .85rem; margin: .45rem 0 .15rem; display: flex; align-items: center; gap: .35rem; font-weight: 600; }
.tratto { display: inline-block; width: 1.1rem; height: 4px; border-radius: 2px; }
.relazioni-scelta { padding-left: 0; list-style: none; }
.relazioni-scelta li { margin: .15rem 0 .35rem; }
.io { font-weight: 600; }
.link { background: transparent; border: 0; padding: 0; min-height: 0; color: var(--link); cursor: pointer; text-align: left; font: inherit; }
.link:hover, .link:focus-visible { text-decoration: underline; }
.inferita { font-size: .72rem; border: 1px dashed currentColor; border-radius: 3px; padding: 0 .25rem; margin-left: .3rem; color: var(--warn, #8a5a00); }
.passo { font-size: .8rem; margin: .15rem 0 0 .6rem; padding-left: .45rem; border-left: 2px solid var(--line); max-width: none;
  display: -webkit-box; -webkit-line-clamp: 4; line-clamp: 4; -webkit-box-orient: vertical; overflow: hidden; }
.date { margin: .15rem 0 0 1.05rem; }
.apri { margin-left: 1.05rem; display: inline-flex; align-items: center; gap: .1rem; }
</style>
