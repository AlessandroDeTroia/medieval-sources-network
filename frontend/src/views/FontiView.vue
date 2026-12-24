<!-- Fonti e corpus (REQ-UI-27): un elenco per tutti, raccolto per gruppi, con le informazioni generali di ogni fonte e
     lo stato della revisione della versione in uso. Prima il riepilogo, poi i dettagli a richiesta (Shneiderman 1996,
     doi:10.1109/VL.1996.545307): i gruppi grandi, come i Registri della cancelleria angioina, restano chiusi finché non
     li si apre o una ricerca non vi trova qualcosa. Gli amministratori creano e cambiano i gruppi e scelgono i nomi.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later -->
<script setup lang="ts">
import { ChevronRight, FolderPlus, Library, Pencil, Search, Sparkles, Ungroup, Unplug } from 'lucide-vue-next'
import { computed, onMounted, ref } from 'vue'
import { STATIC, elimina, get, type FonteInElenco, type GruppoFonti, type Panoramica, type PropostaGruppo, type SourceVersion } from '../api'
import CosaPuoiFare from '../components/CosaPuoiFare.vue'
import FonteRiga from '../components/FonteRiga.vue'
import GruppoFontiEditor from '../components/GruppoFontiEditor.vue'
import IconaAzione from '../components/IconaAzione.vue'
import Rotella from '../components/Rotella.vue'
import QualitaVersione from '../components/QualitaVersione.vue'
import RimuoviFonti from '../components/RimuoviFonti.vue'
import { usaAttesa } from '../attesa'
import { contaStati, filtraFonti, numero, ordinaVolumi, ordineNelGruppo, quotaRivista, riassunto, type FiltroStato } from '../fonti'
import { tr } from '../lingua'
import { PERMESSI_FONTI } from '../permessi'
import { sessione, visitatore } from '../sessione'

const dati = ref<Panoramica>({ fonti: [], gruppi: [] })
const proposte = ref<PropostaGruppo[]>([])
const errore = ref('')
const caricato = ref(false)
const attesa = usaAttesa()
const testo = ref('')
const stato = ref<FiltroStato>('')
const aperti = ref<Set<number>>(new Set())
const editor = ref<{ gruppo: GruppoFonti | null; iniziali?: number[]; nome?: string } | null>(null)
const daSciogliere = ref<number | null>(null)
/** Gruppo di cui si sta decidendo se scollegare o eliminare le fonti (REQ-AGG-10). */
const daRimuovere = ref<number | null>(null)
const qualita = ref<SourceVersion | null>(null)
const qualitaDi = ref<number | null>(null)

const amministra = computed(() => !STATIC && sessione.value.amministratore)
const filtrate = computed(() => filtraFonti(dati.value.fonti, testo.value, stato.value, dati.value.gruppi))
const conti = computed(() => contaStati(dati.value.fonti))
const cercando = computed(() => !!testo.value.trim() || stato.value !== '')
/** Gruppi con le loro fonti filtrate, poi le fonti senza gruppo. */
const blocchi = computed(() => {
  const per = new Map<number, FonteInElenco[]>()
  for (const f of filtrate.value) if (f.gruppo !== null) per.set(f.gruppo, [...(per.get(f.gruppo) ?? []), f])
  return dati.value.gruppi.filter(g => per.has(g.id) || (!cercando.value && amministra.value))
    .map(g => ({ gruppo: g, fonti: ordineNelGruppo(per.get(g.id) ?? []), tutte: dati.value.fonti.filter(f => f.gruppo === g.id) }))
})
const senzaGruppo = computed(() => filtrate.value.filter(f => f.gruppo === null))
const nomeFonte = (id: number) => dati.value.fonti.find(f => f.id === id)?.nome ?? ''
const FILTRI: { valore: FiltroStato; nome: string }[] = [
  { valore: '', nome: tr('Tutte') }, { valore: 'da rivedere', nome: tr('Da rivedere') }, { valore: 'rivista', nome: tr('Riviste') },
  { valore: 'senza anomalie', nome: tr('Senza anomalie') }, { valore: 'non importata', nome: tr('Non importate') }, { valore: 'disattivate', nome: tr('Disattivate') },
]

const aperto = (id: number) => cercando.value || aperti.value.has(id)
function apriChiudi(id: number) {
  const s = new Set(aperti.value); if (s.has(id)) s.delete(id); else s.add(id); aperti.value = s
}
async function carica() {
  errore.value = ''
  try { dati.value = await attesa.durante('elenco', () => get<Panoramica>('fonti/panoramica/')) } catch (e) { errore.value = (e as Error).message }
  caricato.value = true
  if (amministra.value) {
    try { proposte.value = await get<PropostaGruppo[]>('gruppi/proposte/') } catch { proposte.value = [] }
  }
}
async function apriQualita(fonte: number) {
  if (qualitaDi.value === fonte) { qualitaDi.value = null; qualita.value = null; return }
  const v = dati.value.fonti.find(f => f.id === fonte)?.in_uso
  if (!v) return
  try { qualita.value = await attesa.durante(`qualita-${fonte}`, () => get<SourceVersion>(`versioni/${v.id}/`)); qualitaDi.value = fonte } catch (e) { errore.value = (e as Error).message }
}
function nuovoGruppo(p?: PropostaGruppo) {
  editor.value = p
    ? { gruppo: null, iniziali: ordinaVolumi(p.fonti.map(id => ({ id, nome: nomeFonte(id) }))).map(x => x.id), nome: p.gruppo_catalogo }
    : { gruppo: null }
}
async function gruppoSalvato(g: GruppoFonti) {
  editor.value = null
  aperti.value = new Set([...aperti.value, g.id])
  await carica()
}
async function sciogli(id: number) {
  try { await attesa.durante('sciogli', () => elimina(`gruppi/${id}/`)); daSciogliere.value = null; await carica() } catch (e) { errore.value = (e as Error).message }
}
const fmt = numero

onMounted(carica)
</script>

<template>
  <div class="testa-pagina">
    <h1>{{ tr('Fonti e corpus') }}</h1>
    <p v-if="caricato" class="muted conto">{{ fmt(dati.fonti.length) }} {{ dati.fonti.length === 1 ? tr('fonte') : tr('fonti') }}<template v-if="dati.gruppi.length">, {{ dati.gruppi.length }} {{ dati.gruppi.length === 1 ? tr('gruppo') : tr('gruppi') }}</template></p>
    <RouterLink v-if="!STATIC && dati.fonti.length" class="conto" :to="{ name: 'qualita' }">{{ tr('Qualità dei dati') }}</RouterLink>
  </div>
  <p v-if="visitatore" class="muted">{{ tr('Le edizioni digitali da cui vengono schede e reti: che cosa contengono, chi le cura e con quale licenza. Dove la licenza lo permette il testo si legge qui, altrimenti nel portale di origine.') }}</p>
  <p v-else class="muted">{{ tr('Le edizioni importate dai portali: che cosa contengono, quale versione si usa e a che punto è la revisione.') }}</p>
  <CosaPuoiFare v-if="!visitatore" sezione="fonti" :voci="PERMESSI_FONTI" />
  <p v-if="errore" class="error" role="alert">{{ errore }}</p>

  <div class="cerca">
    <Search :size="18" aria-hidden="true" />
    <input v-model="testo" type="search" :placeholder="tr('Cerca per nome, portale, curatore o gruppo')" :aria-label="tr('Cerca tra le fonti')" />
  </div>
  <div v-if="!visitatore" class="barra">
    <div class="filtri" role="group" :aria-label="tr('Stato della revisione')">
      <button v-for="x in FILTRI" v-show="x.valore === '' || conti[x.valore]" :key="x.valore || 'tutte'" type="button" class="chip"
              :aria-pressed="stato === x.valore" @click="stato = x.valore">{{ x.nome }} <span class="n">{{ caricato ? conti[x.valore] : '…' }}</span></button>
    </div>
    <IconaAzione v-if="amministra" :icona="FolderPlus" testo="Nuovo gruppo" etichetta="Raccogli più fonti in un gruppo, come i volumi di una serie"
                 lato="destra" :premuto="!!editor && !editor.gruppo" @click="editor ? (editor = null) : nuovoGruppo()" />
  </div>

  <ul v-if="amministra && proposte.length && !editor" class="proposte">
    <li v-for="p in proposte" :key="`${p.portale}-${p.gruppo_catalogo}`">
      <Sparkles :size="15" aria-hidden="true" />
      <span>Il catalogo del portale raccoglie <strong>{{ p.fonti.length }}</strong> fonti importate in «{{ p.gruppo_catalogo }}».</span>
      <button type="button" class="link" @click="nuovoGruppo(p)">Crea il gruppo</button>
    </li>
  </ul>

  <GruppoFontiEditor v-if="editor" :key="editor.gruppo?.id ?? 'nuovo'" :fonti="dati.fonti" :gruppo="editor.gruppo" :iniziali="editor.iniziali"
                     :nome-proposto="editor.nome" @fatto="gruppoSalvato" @chiudi="editor = null" />

  <p v-if="!caricato"><Rotella :testo="tr('Carico le fonti…')" /></p>
  <div class="attende" :aria-busy="caricato && attesa.di('elenco')">
  <p v-if="caricato && !filtrate.length" class="muted vuoto">{{ cercando ? tr('Nessuna fonte con questi criteri.') : tr('Nessuna fonte.') }}</p>

  <section v-for="b in blocchi" :key="b.gruppo.id" class="gruppo" :aria-labelledby="`gruppo-${b.gruppo.id}`">
    <div class="testa-gruppo">
      <button :id="`gruppo-${b.gruppo.id}`" type="button" class="apri" :aria-expanded="aperto(b.gruppo.id)" @click="apriChiudi(b.gruppo.id)">
        <ChevronRight :size="18" aria-hidden="true" class="freccia" />
        <Library :size="18" aria-hidden="true" />
        <span class="nome-gruppo">{{ b.gruppo.nome }}</span>
        <span class="muted n">{{ cercando ? tr('{0} di {1}', { 0: b.fonti.length, 1: b.tutte.length }) : b.tutte.length }} {{ b.tutte.length === 1 ? tr('fonte') : tr('fonti') }}</span>
      </button>
      <span v-if="riassunto(b.tutte).totale" class="riassunto" :title="tr('{0} anomalie riviste su {1}', { 0: riassunto(b.tutte).riviste, 1: riassunto(b.tutte).totale })">
        <span class="barra-mini" aria-hidden="true"><span :style="{ width: `${quotaRivista(riassunto(b.tutte)) * 100}%` }"></span></span>
        <span class="n">{{ tr('{0} da rivedere', { 0: fmt(riassunto(b.tutte).da_rivedere) }) }}</span>
      </span>
      <template v-if="amministra">
        <IconaAzione :icona="Pencil" :etichetta="`Cambia il gruppo: ${b.gruppo.nome}`" lato="destra" variante="tenue" @click="editor = { gruppo: b.gruppo }" />
        <IconaAzione :icona="Ungroup" :etichetta="`Sciogli il gruppo: ${b.gruppo.nome}`" lato="destra" variante="tenue" :premuto="daSciogliere === b.gruppo.id"
                     @click="daSciogliere = daSciogliere === b.gruppo.id ? null : b.gruppo.id" />
        <IconaAzione v-if="b.tutte.length" :icona="Unplug" :etichetta="`Scollega o elimina tutte le fonti del gruppo: ${b.gruppo.nome}`" lato="destra"
                     variante="tenue" :premuto="daRimuovere === b.gruppo.id" @click="daRimuovere = daRimuovere === b.gruppo.id ? null : b.gruppo.id" />
      </template>
    </div>
    <p v-if="daSciogliere === b.gruppo.id" class="conferma" role="alert">
      Sciogliere «{{ b.gruppo.nome }}»? Le fonti restano, senza gruppo.
      <button type="button" class="pericolo" :disabled="attesa.di('sciogli')" :aria-busy="attesa.di('sciogli')" @click="sciogli(b.gruppo.id)">Sciogli</button>
      <button type="button" class="tenue" @click="daSciogliere = null">Annulla</button>
    </p>
    <RimuoviFonti v-if="daRimuovere === b.gruppo.id" tipo="gruppo" :id="b.gruppo.id" :nome="b.gruppo.nome"
                  :versione="b.tutte.find(f => f.in_uso && f.attiva)?.in_uso?.id ?? null" @cambiata="carica" @chiudi="daRimuovere = null" />
    <template v-if="aperto(b.gruppo.id)">
      <p v-if="b.gruppo.descrizione" class="muted descrizione">{{ b.gruppo.descrizione }}</p>
      <ul v-if="b.fonti.length" class="elenco">
        <FonteRiga v-for="f in b.fonti" :key="f.id" :fonte="f" :amministra="amministra" :gruppi="dati.gruppi" :qualita-aperta="qualitaDi === f.id" :qualita-in-arrivo="attesa.di(`qualita-${f.id}`)"
                   @qualita="apriQualita" @cambiata="carica">
          <QualitaVersione v-if="qualitaDi === f.id && qualita" :versione="qualita" :nome="f.nome" :etichetta="f.in_uso?.etichetta ?? ''" @chiudi="apriQualita(f.id)" />
        </FonteRiga>
      </ul>
      <p v-else class="muted descrizione">Nessuna fonte nel gruppo: aggiungile con <Pencil :size="13" aria-hidden="true" /> «Cambia il gruppo».</p>
    </template>
  </section>

  <section v-if="senzaGruppo.length" class="gruppo libere" aria-labelledby="senza-gruppo">
    <h2 id="senza-gruppo" class="titolo-libere">{{ dati.gruppi.length ? tr('Senza gruppo') : tr('Fonti') }} <span class="muted n">{{ senzaGruppo.length }}</span></h2>
    <ul class="elenco">
      <FonteRiga v-for="f in senzaGruppo" :key="f.id" :fonte="f" :amministra="amministra" :gruppi="dati.gruppi" :qualita-aperta="qualitaDi === f.id" :qualita-in-arrivo="attesa.di(`qualita-${f.id}`)"
                 @qualita="apriQualita" @cambiata="carica">
        <QualitaVersione v-if="qualitaDi === f.id && qualita" :versione="qualita" :nome="f.nome" :etichetta="f.in_uso?.etichetta ?? ''" @chiudi="apriQualita(f.id)" />
      </FonteRiga>
    </ul>
  </section>
  </div>
</template>

<style scoped>
.testa-pagina { display: flex; align-items: baseline; gap: .8rem; flex-wrap: wrap; }
.testa-pagina h1 { margin-bottom: .3rem; }
.conto { margin: 0; }
.cerca { display: flex; align-items: center; gap: .5rem; background: var(--surface); border: 1px solid var(--line); border-radius: 999px;
  padding: .2rem .4rem .2rem 1rem; margin: .4rem 0 .6rem; color: var(--muted); }
.cerca:focus-within { border-color: var(--accent); box-shadow: 0 0 0 2px color-mix(in srgb, var(--accent) 25%, transparent); }
.cerca input { flex: 1; border: 0; background: transparent; font-size: 1.05rem; padding: .45rem 0; min-width: 0; color: var(--ink); }
.cerca input:focus { outline: none; }
.barra { display: flex; flex-wrap: wrap; gap: .5rem; align-items: center; justify-content: space-between; margin-bottom: .8rem; }
.filtri { display: flex; flex-wrap: wrap; gap: .3rem; }
.chip { display: inline-flex; align-items: center; gap: .35rem; border: 1px solid var(--line); background: var(--surface); color: var(--ink);
  border-radius: 999px; padding: .2rem .65rem; font: inherit; font-size: .85rem; cursor: pointer; min-height: 0; }
.chip[aria-pressed='true'] { background: var(--accent); color: var(--accent-ink); border-color: var(--accent); }
.chip:hover { border-color: var(--accent); }
.n { font-family: var(--font-data); font-size: .78rem; }
.proposte { list-style: none; margin: 0 0 .8rem; padding: 0; display: grid; gap: .3rem; }
.proposte li { display: flex; align-items: center; gap: .45rem; flex-wrap: wrap; max-width: none; background: var(--highlight);
  border-radius: var(--radius); padding: .35rem .6rem; font-size: .9rem; }
.link { background: none; border: 0; color: var(--link); cursor: pointer; font: inherit; padding: 0; min-height: 0; text-decoration: underline; }
.gruppo { margin: 0 0 1rem; }
.testa-gruppo { display: flex; align-items: center; gap: .4rem; flex-wrap: wrap; border-bottom: 1px solid var(--line); padding-bottom: .2rem; }
.apri { flex: 1; min-width: 14rem; display: flex; align-items: center; gap: .45rem; background: none; border: 0; color: var(--ink);
  font: inherit; font-size: 1.08rem; font-weight: 700; text-align: left; cursor: pointer; padding: .35rem .1rem; min-height: 0; }
.apri:hover .nome-gruppo { color: var(--link); }
.freccia { transition: transform .15s; flex: none; }
.apri[aria-expanded='true'] .freccia { transform: rotate(90deg); }
.apri .n, .riassunto .n { font-weight: 400; font-size: .82rem; font-family: var(--font-body); }
@media (max-width: 600px) { .apri { flex-basis: 100%; min-width: 0; } }
.riassunto { display: inline-flex; align-items: center; gap: .4rem; color: var(--muted); }
.barra-mini { width: 5rem; height: 6px; background: var(--highlight); border-radius: 3px; overflow: hidden; }
.barra-mini span { display: block; height: 100%; background: var(--ok); }
.descrizione { margin: .4rem 0 0; font-size: .9rem; }
.conferma { display: flex; flex-wrap: wrap; align-items: center; gap: .5rem; background: var(--warn-bg); color: var(--ink); padding: .4rem .6rem;
  border-radius: var(--radius); margin: .4rem 0 0; font-size: .9rem; }
.pericolo { background: var(--crit); color: #fff; border-color: var(--crit); }
.elenco { list-style: none; margin: .5rem 0 0; padding: 0; display: grid; gap: .45rem; }
.titolo-libere { font-size: 1.08rem; margin: 0; padding-bottom: .2rem; border-bottom: 1px solid var(--line); }
.titolo-libere::before { content: none; }
.vuoto { margin: 1rem 0; }
</style>
