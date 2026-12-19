<!-- Revisione delle relazioni dei passi (REQ-ARR-17): quelle trovate dalle formule restano inferenze finché qualcuno
     non le convalida; un amministratore le convalida, ne corregge il tipo o le rifiuta (con una nota). Tutti vedono
     che cosa è stato deciso e da chi. Medieval Sources Network – opera di Alessandro De Troia
     (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later. -->
<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { ORIGINI_RELAZIONE, get, post, type Page, type Relazione, type Vocabolario } from '../api'
import { sessione } from '../sessione'

const filtri = reactive({ stato: 'non verificato', livello: '', origine: '' })
const pagina = ref<Page<Relazione> | null>(null)
const voc = ref<Vocabolario | null>(null)
const note = reactive<Record<number, string>>({})
const nuovoTipo = reactive<Record<number, string>>({})
const errore = ref('')

const parametri = computed(() => Object.fromEntries(Object.entries(filtri).filter(([, v]) => v)))
async function carica(url?: string) {
  errore.value = ''
  try {
    pagina.value = url ? await (await fetch(url, { credentials: 'same-origin' })).json() : await get<Page<Relazione>>('relazioni/', parametri.value)
  } catch (e) { errore.value = (e as Error).message }
}
onMounted(async () => {
  try { voc.value = await get<Vocabolario>('livelli/') } catch { voc.value = null }
  await carica()
})
watch(parametri, () => carica(), { deep: true })

const tipiPer = (r: Relazione) => (voc.value?.tipi ?? []).filter(t => (t.oggetto === 'luogo') === (r.oggetto.kind === 'place') && t.codice !== r.tipo)
async function decidi(r: Relazione, esito: 'convalidato' | 'corretto' | 'rifiutato') {
  errore.value = ''
  if (esito !== 'convalidato' && !(note[r.id] ?? '').trim()) { errore.value = 'Per rifiutare o correggere serve una nota.'; return }
  if (esito === 'corretto' && !nuovoTipo[r.id]) { errore.value = 'Scegli il tipo giusto.'; return }
  try {
    await post(`relazioni/${r.id}/decidi/`, { esito, nota: note[r.id] ?? '', ...(esito === 'corretto' ? { tipo: nuovoTipo[r.id] } : {}) })
    await carica()
  } catch (e) { errore.value = (e as Error).message }
}
const data = (s: string | null) => s ? new Date(s).toLocaleDateString('it-IT') : ''
</script>

<template>
  <section class="card" aria-labelledby="titolo-relazioni">
    <h2 id="titolo-relazioni">Relazioni dei passi</h2>
    <p class="muted small">Parentele, uffici, signorie e origini lette nei passi: dichiarate dalla fonte, trovate dalle formule
      (inferenze, fuori dalle reti finché non si convalidano) o aggiunte da uno studioso dal Lettore. Rifiutare o correggere
      chiede una nota.</p>
    <div class="row filtri">
      <label>Stato <select v-model="filtri.stato">
        <option value="non verificato">da rivedere</option><option value="convalidato">convalidate</option>
        <option value="corretto">corrette</option><option value="rifiutato">rifiutate</option><option value="">tutte</option>
      </select></label>
      <label>Livello <select v-model="filtri.livello">
        <option value="">tutti</option>
        <option v-for="l in (voc?.livelli ?? []).filter(x => x.codice !== 'copresenza')" :key="l.codice" :value="l.codice">{{ l.etichetta }}</option>
      </select></label>
      <label>Da dove <select v-model="filtri.origine">
        <option value="">ovunque</option><option value="fonte">dalla fonte</option><option value="modulo">dalle formule</option><option value="studioso">da uno studioso</option>
      </select></label>
    </div>
    <p v-if="pagina" class="muted small">{{ pagina.count }} relazioni<template v-if="pagina.count > pagina.results.length">, {{ pagina.results.length }} per pagina</template>.</p>
    <table v-if="pagina?.results.length">
      <thead><tr><th>Relazione</th><th>Passo</th><th>Esito</th></tr></thead>
      <tbody>
        <tr v-for="r in pagina.results" :key="r.id">
          <td><RouterLink :to="`/schede/${r.soggetto.id}`">{{ r.soggetto.label }}</RouterLink> <strong>{{ r.tipo_etichetta }}</strong> <RouterLink :to="`/schede/${r.oggetto.id}`">{{ r.oggetto.label }}</RouterLink>
            <div class="muted small">{{ ORIGINI_RELAZIONE[r.origine] }} · certezza {{ r.cert }} · {{ r.resp }}</div></td>
          <td class="passo small">{{ r.contesto }}<div class="muted">{{ r.fonte }} · {{ r.documento }}</div></td>
          <td>
            <template v-if="r.status === 'non verificato' && sessione.amministratore">
              <input v-model="note[r.id]" type="text" placeholder="nota" :aria-label="`Nota per la relazione ${r.id}`" />
              <button type="button" @click="decidi(r, 'convalidato')">Convalida</button>
              <button type="button" class="secondary" @click="decidi(r, 'rifiutato')">Rifiuta</button>
              <div class="correggi">
                <select v-model="nuovoTipo[r.id]" :aria-label="`Tipo corretto per la relazione ${r.id}`">
                  <option value="">correggi il tipo…</option>
                  <option v-for="t in tipiPer(r)" :key="t.codice" :value="t.codice">{{ t.etichetta }}</option>
                </select>
                <button type="button" class="secondary" :disabled="!nuovoTipo[r.id]" @click="decidi(r, 'corretto')">Correggi</button>
              </div>
            </template>
            <template v-else>{{ r.status }}<span v-if="r.decisa_da" class="muted small"> · {{ r.decisa_da }}, {{ data(r.decisa_il) }}</span>
              <div v-if="r.nota" class="muted small">{{ r.nota }}</div></template>
          </td>
        </tr>
      </tbody>
    </table>
    <p v-else-if="pagina" class="muted">Nessuna relazione con questi filtri.</p>
    <div v-if="pagina && (pagina.previous || pagina.next)" class="row">
      <button type="button" class="secondary" :disabled="!pagina.previous" @click="carica(pagina.previous!)">Precedenti</button>
      <button type="button" class="secondary" :disabled="!pagina.next" @click="carica(pagina.next!)">Successive</button>
    </div>
    <p v-if="errore" class="error">{{ errore }}</p>
  </section>
</template>

<style scoped>
.filtri label { margin-right: .8rem; }
.passo { max-width: 30rem; }
td input { width: 10rem; margin-bottom: .25rem; }
td button { font-size: .8rem; padding: .15rem .5rem; margin-right: .2rem; }
.correggi { margin-top: .3rem; }
.correggi select { font-size: .8rem; max-width: 12rem; }
</style>
