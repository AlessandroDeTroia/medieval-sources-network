<!-- Catalogo delle edizioni dei portali: aggiornare l'elenco, importare, seguire ogni notte (REQ-CON-07, REQ-CON-08).
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later -->
<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { get, post } from '../api'

export interface Edizione {
  id: number; portale: string; codice: string; titolo: string; url: string; gruppo: string; curatori: string
  periodo: string; consistenza: string; doi: string; dimensione: string; note: string; tipo: string
  presente: boolean; fonte: number | null; fonte_slug: string | null; versioni: number; segui: boolean
  controllata_il: string | null; esito: string
}

const NOMI: Record<string, string> = { textor: 'Textor', 'mezzogiorno-medievale': 'Mezzogiorno medievale' }

const edizioni = ref<Edizione[]>([])
const errore = ref('')
const messaggio = ref('')
const inCorso = ref<Set<number | 'catalogo'>>(new Set())
const portale = ref('')
const gruppo = ref('')
const stato = ref('')
const testo = ref('')

async function carica() {
  try { edizioni.value = await get<Edizione[]>('catalogo/') } catch (e) { errore.value = (e as Error).message }
}
onMounted(carica)

const gruppi = computed(() => [...new Set(edizioni.value.filter(e => !portale.value || e.portale === portale.value).map(e => e.gruppo))])
const visibili = computed(() => edizioni.value.filter(e =>
  (!portale.value || e.portale === portale.value) && (!gruppo.value || e.gruppo === gruppo.value)
  && (!stato.value || (stato.value === 'importate' ? e.fonte !== null : stato.value === 'seguite' ? e.segui : e.fonte === null))
  && (!testo.value || `${e.titolo} ${e.codice} ${e.curatori}`.toLowerCase().includes(testo.value.toLowerCase()))))

async function lavoro(chiave: number | 'catalogo', fn: () => Promise<string>) {
  errore.value = ''; messaggio.value = ''
  inCorso.value = new Set([...inCorso.value, chiave])
  try { messaggio.value = await fn() } catch (e) { errore.value = (e as Error).message } finally {
    const s = new Set(inCorso.value); s.delete(chiave); inCorso.value = s
  }
}

function aggiornaCatalogo() {
  return lavoro('catalogo', async () => {
    const r = await post<{ esito?: Record<string, { edizioni: number; nuove: number; cambiate: number; non_piu_elencate: number }> }>('catalogo/aggiorna/', {})
    await carica()
    if (!r.esito) return 'Aggiornamento del catalogo in coda: ricaricare la pagina tra poco.'
    return Object.entries(r.esito).map(([p, x]) => `${NOMI[p] ?? p}: ${x.edizioni} edizioni, ${x.nuove} nuove, ${x.cambiate} cambiate, ${x.non_piu_elencate} non più elencate`).join(' · ')
  })
}

function importa(e: Edizione) {
  return lavoro(e.id, async () => {
    const r = await post<{ esito?: { versione: number; nuova: boolean } }>(`catalogo/${e.id}/importa/`, {})
    await carica()
    if (!r.esito) return `«${e.titolo}»: importazione in coda; l'esito compare nella tabella.`
    return r.esito.nuova ? `«${e.titolo}»: importata la versione ${r.esito.versione}.` : `«${e.titolo}»: nessuna novità rispetto alla versione ${r.esito.versione}.`
  })
}

function segui(e: Edizione, valore: boolean) {
  return lavoro(e.id, async () => {
    const r = await post<Edizione>(`catalogo/${e.id}/segui/`, { segui: valore })
    Object.assign(e, r)
    return valore ? `«${e.titolo}» sarà controllata ogni notte.` : `«${e.titolo}» non sarà più controllata.`
  })
}
</script>

<template>
  <section class="card catalogo">
    <h2>Catalogo delle edizioni</h2>
    <p class="muted">Le edizioni elencate da Textor e da Mezzogiorno medievale. «Importa» scarica l'edizione dal portale
      con gli authority file aggiornati e crea una versione nuova solo se il contenuto è cambiato; le edizioni seguite
      si controllano ogni notte.</p>
    <div class="filtri">
      <button type="button" :disabled="inCorso.has('catalogo')" @click="aggiornaCatalogo">
        {{ inCorso.has('catalogo') ? 'Aggiornamento…' : 'Aggiorna il catalogo dai portali' }}</button>
      <label>Portale <select v-model="portale" @change="gruppo = ''"><option value="">tutti</option>
        <option v-for="(n, k) in NOMI" :key="k" :value="k">{{ n }}</option></select></label>
      <label>Gruppo <select v-model="gruppo"><option value="">tutti</option>
        <option v-for="g in gruppi" :key="g" :value="g">{{ g }}</option></select></label>
      <label>Stato <select v-model="stato"><option value="">tutte</option><option value="importate">importate</option>
        <option value="da-importare">da importare</option><option value="seguite">seguite</option></select></label>
      <label>Cerca <input v-model="testo" type="search" placeholder="titolo, sigla, curatore"></label>
    </div>
    <p v-if="messaggio" class="ok" role="status">{{ messaggio }}</p>
    <p v-if="errore" class="error" role="alert">{{ errore }}</p>
    <p v-if="!edizioni.length && !errore" class="muted">Il catalogo è vuoto: aggiornarlo dai portali.</p>
    <p v-else class="muted">{{ visibili.length }} edizioni su {{ edizioni.length }}</p>
    <div class="tabella">
      <table v-if="visibili.length">
        <thead><tr><th>Edizione</th><th>Periodo</th><th>Consistenza</th><th>Nel portale</th><th>Segui</th><th></th></tr></thead>
        <tbody>
          <tr v-for="e in visibili" :key="e.id" :class="{ assente: !e.presente }">
            <td><a :href="e.url">{{ e.titolo }}</a> <code>{{ e.codice }}</code>
              <div class="muted">{{ NOMI[e.portale] }} · {{ e.gruppo }}<template v-if="e.curatori"> · {{ e.curatori }}</template>
                <template v-if="e.doi"> · DOI <a :href="`https://doi.org/${e.doi}`">{{ e.doi }}</a></template>
                <template v-if="e.note"> · {{ e.note }}</template><template v-if="!e.presente"> · non più elencata dal portale</template></div>
            </td>
            <td>{{ e.periodo }}</td>
            <td>{{ e.consistenza }}<template v-if="e.dimensione"> · {{ e.dimensione }}</template></td>
            <td>
              <template v-if="e.fonte_slug"><code>{{ e.fonte_slug }}</code>, {{ e.versioni }} {{ e.versioni === 1 ? 'versione' : 'versioni' }}</template>
              <span v-else class="muted">non importata</span>
              <div v-if="e.esito" class="muted esito">{{ e.esito }}</div>
            </td>
            <td><input type="checkbox" :checked="e.segui" :disabled="inCorso.has(e.id)" :aria-label="`Segui ${e.titolo}`"
              @change="segui(e, ($event.target as HTMLInputElement).checked)"></td>
            <td><button type="button" :disabled="inCorso.has(e.id) || !e.presente" @click="importa(e)">
              {{ inCorso.has(e.id) ? 'In corso…' : e.fonte ? 'Aggiorna' : 'Importa' }}</button></td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>
</template>

<style scoped>
.filtri { display: flex; flex-wrap: wrap; gap: .6rem 1rem; align-items: end; margin: .8rem 0; }
.tabella { overflow-x: auto; }
.esito { font-size: .85rem; }
tr.assente { opacity: .6; }
.ok { color: var(--ok); background: var(--ok-bg); padding: .4rem .6rem; border-radius: var(--radius); }
</style>
