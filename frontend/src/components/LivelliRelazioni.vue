<!-- Le relazioni dell'ambito di Esplora per livello: quanti legami ha ogni livello, quanto si sovrappongono, chi tiene
     insieme più livelli, chi è centrale in uno e assente in un altro, e le comunità di ogni livello confrontate
     (REQ-RET-02, REQ-ANA-16, REQ-ARR-19, REQ-ARR-21).
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later. -->
<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { ORIGINI_RELAZIONE, STATIC, get, type Multilivello } from '../api'
import { divisiNotevoli, letturaConfronto, letturaDiviso } from '../comunita'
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
const num = (n: number) => n.toLocaleString('it-IT')
const comunita = computed(() => dati.value?.comunita ?? null)
const confronti = computed(() => (comunita.value?.confronti ?? []).map(c => letturaConfronto(c, etichetta.value)))
const divisi = computed(() => comunita.value ? divisiNotevoli(comunita.value) : [])
</script>

<template>
  <div class="livelli-relazioni">
    <p v-if="STATIC" class="muted">I livelli delle relazioni non sono disponibili nella versione dimostrativa.</p>
    <template v-else>
      <fieldset class="opzioni">
        <legend class="sr-only">Che cosa raccogliere</legend>
        <label><input v-model="opzioni.copresenza" type="checkbox" /> co-presenza come livello</label>
        <label><input v-model="opzioni.deduzioni" type="checkbox" /> deduzioni di parentela</label>
        <label>Archivi esterni <select v-model="opzioni.esterni" aria-label="Parentele da Wikidata e dal Norman Sicily Project">
          <option value="accettati">solo accettate</option><option value="tutti">anche da decidere</option><option value="no">nessuna</option>
        </select></label>
      </fieldset>
      <p v-if="carico" class="small"><Rotella testo="Raccolgo le relazioni…" /></p>
      <p v-if="errore" class="error">{{ errore }}</p>
      <template v-if="dati">
        <ul v-if="dati.avvertenze.length" class="avvertenze small">
          <li v-for="(a, i) in dati.avvertenze" :key="i">{{ a }}</li>
        </ul>
        <table class="per-livello"><caption class="sr-only">Legami per livello</caption>
          <thead><tr><th>Livello</th><th class="num">legami</th><th class="num">nodi</th><th>da dove</th></tr></thead>
          <tbody>
            <tr v-for="l in pieni" :key="l.codice">
              <td>{{ l.etichetta }}</td><td class="num">{{ num(l.legami) }}</td><td class="num">{{ num(l.nodi) }}</td>
              <td class="small muted">{{ origini(l.origini) }}</td></tr>
          </tbody>
        </table>
        <p v-if="vuoti.length" class="muted small">Senza legami: {{ vuoti.join(', ') }}.</p>
        <p v-if="dati.inferenze_incluse" class="small">Comprese {{ num(dati.inferenze_incluse) }} relazioni non ancora riviste.</p>

        <template v-if="pieni.length > 1">
          <h3>Sovrapposizione</h3>
          <p class="small">{{ num(dati.sovrapposizione.coppie_in_piu_livelli) }} coppie su {{ num(dati.sovrapposizione.coppie_collegate) }}
            sono legate in più di un livello; sovrapposizione media {{ dati.sovrapposizione.media.toFixed(2) }}
            (1/{{ pieni.length }} = ogni coppia in un solo livello, 1 = in tutti).</p>
          <ul v-if="coppie.length" class="small">
            <li v-for="c in coppie.slice(0, 6)" :key="`${c.a}-${c.b}`">{{ etichetta[c.a] }} e {{ etichetta[c.b] }}: {{ num(c.comuni) }} coppie in comune</li>
          </ul>

          <h3>Chi tiene insieme più livelli</h3>
          <ol v-if="dati.partecipazione.length" class="primi">
            <li v-for="p in dati.partecipazione.slice(0, 10)" :key="p.id">
              <button type="button" class="link" @click="emit('scegli', p.id)">{{ p.nome }}</button>
              <small class="muted"> partecipazione {{ p.P.toFixed(2) }} · {{ p.livelli }} livelli · {{ p.o }} legami</small></li>
          </ol>
          <p v-else class="muted small">Nessuna scheda ha legami in più di un livello.</p>

          <template v-if="dati.contrasti.length">
            <h3>Centrali in un livello, assenti in un altro</h3>
            <ul class="small">
              <li v-for="(c, i) in dati.contrasti.slice(0, 8)" :key="i">
                <button type="button" class="link" @click="emit('scegli', c.id)">{{ c.nome }}</button>:
                {{ c.grado }} legami in «{{ etichetta[c.centrale_in] }}», nessuno in «{{ etichetta[c.senza_legami_in] }}»
                <span class="muted">(che ha {{ num(c.legami_dell_altro_livello) }} legami tra {{ num(c.nodi_dell_altro_livello) }} schede)</span></li>
            </ul>
          </template>
        </template>

        <template v-if="comunita?.livelli.length">
          <h3>Comunità per livello</h3>
          <ul class="gruppi-livelli">
            <li v-for="l in comunita.livelli" :key="l.codice">
              <strong>{{ etichetta[l.codice] ?? l.codice }}</strong>:
              <template v-if="l.calcolate">{{ num(l.comunita) }} {{ l.comunita === 1 ? 'gruppo' : 'gruppi' }},
                modularità {{ l.modularita.toFixed(2) }}.
                <span v-if="l.gruppi.length" class="small">I più grandi: <span v-for="(g, i) in l.gruppi.slice(0, 3)"
                  :key="g.gruppo"><template v-if="i">, </template><button type="button" class="link"
                  @click="emit('scegli', g.membri[0].id)">{{ g.membri[0].nome }}</button>{{ ' ' }}<span
                  class="muted">({{ num(g.dimensione) }})</span></span>.</span>
                <span v-else class="small muted">Nessun gruppo di almeno 3 schede.</span>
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
          <p class="muted small">Gruppi di Louvain (Blondel et al. 2008) calcolati su ogni livello, chiamati con la scheda più
            collegata. Il confronto usa solo le schede presenti in entrambi i livelli: informazione mutua normalizzata
            (Danon et al. 2005; 0 = i gruppi di un livello non dicono nulla dell'altro, 1 = uguali) e indice di Rand
            corretto (Hubert, Arabie 1985; 0 = come per caso). Con molti gruppi piccoli l'informazione mutua sale anche per
            caso (Vinh, Epps, Bailey 2010): la frase segue il più prudente dei due indici, con soglie indicative. Un
            livello con pochi legami dà gruppi fragili.</p>
        </template>

        <template v-if="opzioni.deduzioni && dati.deduzioni_totale">
          <h3>Dedotte ({{ num(dati.deduzioni_totale) }})</h3>
          <ul class="small">
            <li v-for="d in dati.deduzioni.slice(0, 10)" :key="`${d.a}-${d.b}-${d.tipo}`">{{ d.nome_a }} – {{ d.nome_b }}:
              {{ d.tipo === 'affine-di' ? 'affini' : 'fratelli' }} <span class="muted">({{ dati.regole[d.regola] }}; certezza {{ d.certezza }})</span></li>
          </ul>
        </template>
        <p class="muted small">Partecipazione e sovrapposizione come in Battiston, Nicosia e Latora (2014). Un livello senza
          legami può non riguardare le fonti scelte: le fonti non lo dichiarano ancora. {{ dati.modulo }}.</p>
      </template>
    </template>
  </div>
</template>

<style scoped>
.opzioni { border: 0; padding: 0; margin: 0 0 .6rem; display: flex; flex-wrap: wrap; gap: .3rem .8rem; }
.opzioni label { margin: 0; font-size: .85rem; }
.avvertenze { padding-left: 1rem; color: var(--warn, #8a5a00); }
.per-livello { width: 100%; font-size: .9rem; }
.gruppi-livelli { list-style: none; padding: 0; margin: .3rem 0; font-size: .9rem; }
.gruppi-livelli li + li { margin-top: .35rem; }
.link { background: transparent; border: 0; padding: 0; min-height: 0; color: var(--link); cursor: pointer; text-align: left; font: inherit; }
.link:hover, .link:focus-visible { text-decoration: underline; }
.letture { padding-left: 1rem; margin: .4rem 0; font-size: .88rem; }
.letture li + li { margin-top: .2rem; }
h3 { font-size: .95rem; margin: .8rem 0 .3rem; }
</style>
