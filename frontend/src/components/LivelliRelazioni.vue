<!-- Le relazioni dell'ambito di Esplora per livello: quanti legami ha ogni livello, quanto si sovrappongono, chi tiene
     insieme più livelli, chi è centrale in uno e assente in un altro, e le comunità di ogni livello confrontate
     (REQ-RET-02, REQ-ANA-16, REQ-ARR-19, REQ-ARR-21).
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later. -->
<script setup lang="ts">
import { decimali, LOCALE, tr } from '../lingua'
import { computed, reactive, ref, watch } from 'vue'
import { ORIGINI_RELAZIONE, STATIC, get, type Multilivello } from '../api'
import { CERTEZZA } from '../etichette'
import { SOGLIE, divisiNotevoli, letturaConfronto, letturaDiviso } from '../comunita'
import Rotella from './Rotella.vue'

const props = defineProps<{ parametri: Record<string, string> }>()
const emit = defineEmits<{ scegli: [id: number] }>()

const opzioni = reactive({ copresenza: true, esterni: 'accettati', deduzioni: false })
const dati = ref<Multilivello | null>(null)
const errore = ref('')
const carico = ref(false)

// la rete ego e il limite dei nodi riguardano il disegno, non la raccolta delle relazioni
const ambito = computed(() => {
  const { persona: _p, raggio: _r, limite: _l, ...resto } = props.parametri
  return { ...resto, copresenza: opzioni.copresenza ? '1' : '0', esterni: opzioni.esterni, ...(opzioni.deduzioni ? { deduzioni: '1' } : {}) }
})
let richiesta = 0
async function carica() {
  if (STATIC) return
  const mia = ++richiesta
  errore.value = ''; carico.value = true
  try { const r = await get<Multilivello>('multilivello/', ambito.value); if (mia === richiesta) dati.value = r }
  catch (e) { if (mia === richiesta) { errore.value = (e as Error).message; dati.value = null } }
  finally { if (mia === richiesta) carico.value = false }
}
watch(ambito, carica, { immediate: true, deep: true })

const etichetta = computed(() => Object.fromEntries((dati.value?.livelli ?? []).map(l => [l.codice, l.etichetta])))
const pieni = computed(() => (dati.value?.livelli ?? []).filter(l => l.legami))
const vuoti = computed(() => (dati.value?.livelli ?? []).filter(l => !l.legami).map(l => l.etichetta))
const coppie = computed(() => (dati.value?.sovrapposizione.coppie ?? []).filter(c => c.comuni).sort((a, b) => b.comuni - a.comuni))
const origini = (o: Record<string, number>) => Object.entries(o).map(([k, n]) => `${n} ${ORIGINI_RELAZIONE[k] ?? k}`).join(', ')
const num = (n: number) => n.toLocaleString(LOCALE)
const comunita = computed(() => dati.value?.comunita ?? null)
const confronti = computed(() => (comunita.value?.confronti ?? []).map(c => letturaConfronto(c, etichetta.value)))
const divisi = computed(() => comunita.value ? divisiNotevoli(comunita.value) : [])
</script>

<template>
  <div class="livelli-relazioni">
    <p v-if="STATIC" class="muted">{{ tr('I livelli delle relazioni non sono disponibili nella versione dimostrativa.') }}</p>
    <template v-else>
      <fieldset class="opzioni">
        <legend class="sr-only">{{ tr('Che cosa raccogliere') }}</legend>
        <label><input v-model="opzioni.copresenza" type="checkbox" /> {{ tr('co-presenza come livello') }}</label>
        <label><input v-model="opzioni.deduzioni" type="checkbox" /> {{ tr('deduzioni di parentela') }}</label>
        <label>{{ tr('Archivi esterni') }} <select v-model="opzioni.esterni" :aria-label="tr('Parentele da Wikidata e dal Norman Sicily Project')">
          <option value="accettati">{{ tr('solo accettate') }}</option><option value="tutti">{{ tr('anche da decidere') }}</option><option value="no">{{ tr('nessuna') }}</option>
        </select></label>
      </fieldset>
      <p v-if="carico" class="small"><Rotella :testo="tr('Raccolgo le relazioni…')" /></p>
      <p v-if="errore" class="error">{{ errore }}</p>
      <template v-if="dati">
        <ul v-if="dati.avvertenze.length" class="avvertenze small">
          <li v-for="(a, i) in dati.avvertenze" :key="i">{{ a }}</li>
        </ul>
        <table class="per-livello"><caption class="sr-only">{{ tr('Legami per livello') }}</caption>
          <thead><tr><th>{{ tr('Livello') }}</th><th class="num">{{ tr('legami') }}</th><th class="num">{{ tr('nodi') }}</th><th>{{ tr('da dove') }}</th></tr></thead>
          <tbody>
            <template v-for="l in pieni" :key="l.codice">
              <tr>
                <td>{{ l.etichetta }}</td><td class="num">{{ num(l.legami) }}</td><td class="num">{{ num(l.nodi) }}</td>
                <td class="small muted">{{ origini(l.origini) }}</td></tr>
              <template v-if="(l.gerarchia?.length ?? 0) > 1">
                <tr v-for="t in l.gerarchia" :key="t.codice" class="tipo small">
                  <td colspan="4" :style="{ paddingLeft: `${t.profondita + 1.2}rem` }">{{ t.etichetta }} <strong>{{ num(t.coppie) }}</strong></td></tr>
              </template>
            </template>
          </tbody>
        </table>
        <p v-if="pieni.some(l => (l.gerarchia?.length ?? 0) > 1)" class="muted small">{{ tr('Un tipo generale comprende quelli rientrati sotto di esso e conta ogni coppia una volta sola: il suo numero può essere minore della loro somma.') }}</p>
        <p v-if="vuoti.length" class="muted small">{{ tr('Senza legami: {0}.', { 0: vuoti.join(', ') }) }}</p>
        <p v-if="dati.inferenze_incluse" class="small">{{ tr('Comprese {0} relazioni non ancora riviste.', { 0: num(dati.inferenze_incluse) }) }}</p>

        <template v-if="pieni.length > 1">
          <h3>{{ tr('Sovrapposizione') }}</h3>
          <p class="small">{{ tr('{0} coppie su {1} sono legate in più di un livello; sovrapposizione media {2} (1/{3} = ogni coppia in un solo livello, 1 = in tutti).', { 0: num(dati.sovrapposizione.coppie_in_piu_livelli), 1: num(dati.sovrapposizione.coppie_collegate), 2: decimali(dati.sovrapposizione.media, 2), 3: pieni.length }) }}</p>
          <ul v-if="coppie.length" class="small">
            <li v-for="c in coppie.slice(0, 6)" :key="`${c.a}-${c.b}`">{{ tr('{0} e {1}: {2} coppie in comune', { 0: etichetta[c.a], 1: etichetta[c.b], 2: num(c.comuni) }) }}</li>
          </ul>

          <h3>{{ tr('Chi tiene insieme più livelli') }}</h3>
          <ol v-if="dati.partecipazione.length" class="primi">
            <li v-for="p in dati.partecipazione.slice(0, 10)" :key="p.id">
              <button type="button" class="link" @click="emit('scegli', p.id)">{{ p.nome }}</button>
              <small class="muted">{{ ` ${tr('partecipazione {0} · {1} livelli · {2} legami', { 0: decimali(p.P, 2), 1: p.livelli, 2: p.o })}` }}</small></li>
          </ol>
          <p v-else class="muted small">{{ tr('Nessuna scheda ha legami in più di un livello.') }}</p>

          <template v-if="dati.contrasti.length">
            <h3>{{ tr('Centrali in un livello, assenti in un altro') }}</h3>
            <ul class="small">
              <li v-for="(c, i) in dati.contrasti.slice(0, 8)" :key="i">
                <button type="button" class="link" @click="emit('scegli', c.id)">{{ c.nome }}</button>{{ tr(': {0} legami in «{1}», nessuno in «{2}»', { 0: c.grado, 1: etichetta[c.centrale_in], 2: etichetta[c.senza_legami_in] }) }}
                <span class="muted">{{ tr('(che ha {0} legami tra {1} schede)', { 0: num(c.legami_dell_altro_livello), 1: num(c.nodi_dell_altro_livello) }) }}</span></li>
            </ul>
          </template>
        </template>

        <template v-if="comunita?.livelli.length">
          <h3>{{ tr('Comunità per livello') }}</h3>
          <ul class="gruppi-livelli">
            <li v-for="l in comunita.livelli" :key="l.codice">
              <strong>{{ etichetta[l.codice] ?? l.codice }}</strong>:
              <template v-if="l.calcolate">{{ tr('{0} {1}, modularità {2}.', { 0: num(l.comunita), 1: l.comunita === 1 ? tr('gruppo') : tr('gruppi'), 2: decimali(l.modularita, 2) }) }}
                <span v-if="l.gruppi.length" class="small">{{ tr('I più grandi:') }} <span v-for="(g, i) in l.gruppi.slice(0, 3)"
                  :key="g.gruppo"><template v-if="i">, </template><button type="button" class="link"
                  @click="emit('scegli', g.membri[0].id)">{{ g.membri[0].nome }}</button>{{ ' ' }}<span
                  class="muted">({{ num(g.dimensione) }})</span></span>.</span>
                <span v-else class="small muted">{{ tr('Nessun gruppo di almeno 3 schede.') }}</span>
              </template>
              <span v-else class="small muted">{{ l.motivo }}.</span>
            </li>
          </ul>
          <ul v-if="confronti.length" class="letture small">
            <li v-for="(t, i) in confronti" :key="i">{{ t }}</li>
          </ul>
          <ul v-if="divisi.length" class="letture small">
            <li v-for="d in divisi" :key="`${d.livello}-${d.altro}-${d.gruppo}`">{{ letturaDiviso(d, etichetta) }}</li>
          </ul>
          <p class="muted small">{{ tr('Gruppi di Louvain (Blondel et al. 2008) calcolati su ogni livello, chiamati con la scheda più collegata. Il confronto usa solo le schede presenti in entrambi i livelli: informazione mutua normalizzata (Danon et al. 2005; 0 = i gruppi di un livello non dicono nulla dell\'altro, 1 = uguali) e indice di Rand corretto (Hubert, Arabie 1985; 0 = come per caso). Con molti gruppi piccoli l\'informazione mutua sale anche per caso (Vinh, Epps, Bailey 2010): la frase segue il più prudente dei due indici. I gruppi coincidono da {0} e {1}, si sovrappongono in parte da {2} e {3}: soglie scelte dal portale. Un livello con pochi legami dà gruppi fragili.', { 0: decimali(SOGLIE.nmi[0], 2), 1: decimali(SOGLIE.ari[0], 2), 2: decimali(SOGLIE.nmi[1], 2), 3: decimali(SOGLIE.ari[1], 2) }) }}</p>
        </template>

        <template v-if="opzioni.deduzioni && dati.deduzioni_totale">
          <h3>{{ tr('Dedotte ({0})', { 0: num(dati.deduzioni_totale) }) }}</h3>
          <ul class="small">
            <li v-for="d in dati.deduzioni.slice(0, 10)" :key="`${d.a}-${d.b}-${d.tipo}`">{{ d.nome_a }} – {{ d.nome_b }}:
              {{ d.tipo === 'affine-di' ? tr('affini') : tr('fratelli') }} <span class="muted">{{ tr('({0}; certezza {1})', { 0: dati.regole[d.regola], 1: tr(CERTEZZA[d.certezza] ?? d.certezza) }) }}</span></li>
          </ul>
        </template>
        <p class="muted small">{{ tr('Partecipazione e sovrapposizione come in Battiston, Nicosia e Latora (2014). Un livello senza legami può non riguardare le fonti scelte: le fonti non lo dichiarano ancora. {0}.', { 0: dati.modulo }) }}</p>
      </template>
    </template>
  </div>
</template>

<style scoped>
.opzioni { border: 0; padding: 0; margin: 0 0 .6rem; display: flex; flex-wrap: wrap; gap: .3rem .8rem; }
.opzioni label { margin: 0; font-size: .85rem; }
.avvertenze { padding-left: 1rem; color: var(--warn, #8a5a00); }
.per-livello { width: 100%; font-size: .9rem; }
tr.tipo td { color: var(--muted); border: 0; padding-top: 0; padding-bottom: .15rem; }
.gruppi-livelli { list-style: none; padding: 0; margin: .3rem 0; font-size: .9rem; }
.gruppi-livelli li + li { margin-top: .35rem; }
.link { background: transparent; border: 0; padding: 0; min-height: 0; color: var(--link); cursor: pointer; text-align: left; font: inherit; }
.link:hover, .link:focus-visible { text-decoration: underline; }
.letture { padding-left: 1rem; margin: .4rem 0; font-size: .88rem; }
.letture li + li { margin-top: .2rem; }
h3 { font-size: .95rem; margin: .8rem 0 .3rem; }
</style>
