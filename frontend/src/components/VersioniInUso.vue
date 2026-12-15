<!-- Versioni in uso (REQ-AGG-08): vale l'ultima versione importata di ogni fonte; un amministratore può fissarne una
     precedente, sempre con il motivo. Lo stato si vede sempre (quale versione, chi l'ha scelta e perché) e una versione
     fissata mostra che ne esiste una più recente: visibilità dello stato e prevenzione degli errori (Nielsen e Molich
     1990, doi:10.1145/97243.97281). Ogni versione dice che cosa cambia rispetto alla precedente (REQ-VAL-16).
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). -->
<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { STATIC, get, post, type StatoVersioni } from '../api'
import { sessione } from '../sessione'
import AttivaFonte from './AttivaFonte.vue'
import { cambiamenti, piuRecente } from '../versioni'

const fonti = ref<StatoVersioni[]>([])
const errore = ref('')
const scelta = reactive<Record<number, number | null>>({})
const motivo = reactive<Record<number, string>>({})
const esito = reactive<Record<number, string>>({})
const inviando = ref(0)

const data = (d: string | null) => (d ? new Date(d).toLocaleDateString('it-IT') : '')
const pct = (x: number | null) => (x === null || x === undefined ? '–' : `${Math.round(x * 100)}%`)

onMounted(async () => {
  try {
    fonti.value = await get<StatoVersioni[]>('fonti/versioni-in-uso/')
    for (const f of fonti.value) scelta[f.fonte] = f.in_uso
  } catch (e) { errore.value = (e as Error).message }
})

const amministra = () => !STATIC && sessione.value.amministratore
function aggiorna(nuovo: StatoVersioni) { fonti.value = fonti.value.map(x => (x.fonte === nuovo.fonte ? nuovo : x)) }
const modifica = (f: StatoVersioni) => !STATIC && sessione.value.amministratore && f.versioni.length > 1
const cambiata = (f: StatoVersioni) => scelta[f.fonte] !== f.in_uso
const serveMotivo = (f: StatoVersioni) => scelta[f.fonte] !== f.ultima

async function salva(f: StatoVersioni, versione: number | null) {
  esito[f.fonte] = ''
  inviando.value = f.fonte
  try {
    const nuovo = await post<StatoVersioni>(`fonti/${f.fonte}/versione-in-uso/`,
      { versione, motivo: versione === null ? '' : (motivo[f.fonte] ?? '') })
    fonti.value = fonti.value.map(x => (x.fonte === f.fonte ? nuovo : x))
    scelta[f.fonte] = nuovo.in_uso
    motivo[f.fonte] = ''
    esito[f.fonte] = nuovo.fissata ? 'Versione fissata.' : 'Si usa di nuovo l\'ultima versione.'
  } catch (e) { esito[f.fonte] = (e as Error).message } finally { inviando.value = 0 }
}
</script>

<template>
  <section class="card versioni-in-uso">
    <h2>Fonti e versioni in uso</h2>
    <p class="muted">Reti, Esplora e controlli del portale usano l'ultima versione importata di ogni fonte. Un amministratore
      può fissarne una precedente, per esempio mentre si verifica che cosa ha cambiato la nuova, oppure disattivare
      la fonte del tutto; serve sempre il motivo.
      <template v-if="STATIC">Nella versione dimostrativa si può solo consultare.</template>
      <template v-else-if="!sessione.amministratore">Solo gli amministratori possono cambiarla.</template></p>
    <p v-if="errore" class="error">{{ errore }}</p>
    <article v-for="f in fonti" :key="f.fonte" class="fonte">
      <h3>{{ f.titolo }} <span class="muted">· {{ f.portale }}</span></h3>
      <AttivaFonte :fonte="f" :modifica="amministra()" @cambiata="aggiorna" />
      <p v-if="!f.versioni.length" class="muted">Nessuna versione importata.</p>
      <p v-else-if="f.fissata" class="avviso forte" role="status">
        In uso una versione precedente, scelta da {{ f.scelta_da ?? 'un amministratore' }} il {{ data(f.scelta_il) }}:
        «{{ f.motivo }}». Esiste una versione più recente: <strong>{{ piuRecente(f)?.etichetta }}</strong>
        ({{ data(piuRecente(f)?.importata ?? null) }}).
      </p>
      <p v-else class="muted">In uso l'ultima versione importata.</p>
      <table v-if="f.versioni.length">
        <thead><tr><th v-if="modifica(f)"><span class="sr-only">Scelta</span></th><th>Versione</th><th>Importata</th>
          <th>Esito</th><th class="num">Conformità allo schema</th><th>Rispetto alla precedente</th></tr></thead>
        <tbody>
          <tr v-for="v in f.versioni" :key="v.id" :class="{ 'in-uso': v.id === f.in_uso }">
            <td v-if="modifica(f)"><input :id="`v-${f.fonte}-${v.id}`" v-model="scelta[f.fonte]" type="radio"
                                          :name="`versione-${f.fonte}`" :value="v.id"></td>
            <td><label :for="`v-${f.fonte}-${v.id}`"><code>{{ v.etichetta }}</code></label>
              <span v-if="v.id === f.in_uso" class="tag accettato">in uso</span>
              <span v-if="v.id === f.ultima" class="tag">ultima</span></td>
            <td>{{ data(v.importata) }}</td>
            <td>{{ v.esito }}</td>
            <td class="num">{{ pct(v.conformita_schema) }}</td>
            <td><span v-if="!v.confronto" class="muted">prima versione</span>
              <ul v-else class="cambiamenti"><li v-for="c in cambiamenti(v.confronto)" :key="c">{{ c }}</li></ul></td>
          </tr>
        </tbody>
      </table>
      <form v-if="modifica(f)" class="scelta" @submit.prevent="salva(f, scelta[f.fonte] === f.ultima ? null : scelta[f.fonte])">
        <label v-if="cambiata(f) && serveMotivo(f)">Motivo (obbligatorio)
          <textarea v-model="motivo[f.fonte]" rows="2" required placeholder="Perché si usa questa versione e non l'ultima"></textarea>
        </label>
        <button type="submit" :disabled="!cambiata(f) || (serveMotivo(f) && !(motivo[f.fonte] ?? '').trim()) || inviando === f.fonte">
          {{ serveMotivo(f) ? 'Usa la versione scelta' : 'Torna all\'ultima versione' }}</button>
        <span v-if="esito[f.fonte]" role="status" class="muted"> {{ esito[f.fonte] }}</span>
      </form>
    </article>
  </section>
</template>

<style scoped>
.fonte + .fonte { margin-top: 1.4rem; border-top: 1px solid var(--bordo, #ddd); padding-top: 1rem; }
h3 { margin: 0 0 .4rem; }
tr.in-uso td { font-weight: 600; }
.cambiamenti { margin: 0; padding-left: 1rem; }
.scelta { margin-top: .6rem; display: flex; flex-wrap: wrap; gap: .6rem; align-items: end; }
.scelta label { display: flex; flex-direction: column; flex: 1 1 22rem; }
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); }
</style>
