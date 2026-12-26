<!-- Registrare un'appartenenza a un gruppo dal passo che si legge, o aggiungere il passo come indizio a una che c'è già
     (REQ-MOD-04). Il passo da solo non la crea: si dice di che natura è l'indizio e che cosa prova.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later. -->
<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { get, post, type Appartenenza, type Mention, type SchedaBreve, type VocabolarioGruppi } from '../api'
import { CERTEZZA } from '../etichette'
import { DATA_NON_VALIDA, VUOTO, estremi, vocabolarioGruppi } from '../gruppi-ed-eventi'
import CercaScheda from './CercaScheda.vue'

const props = defineProps<{ segmento: number; soggetto: Mention; menzioni: Mention[] }>()
const voc = ref<VocabolarioGruppi>(VUOTO)
const altra = ref<SchedaBreve | null>(null)
const esistenti = ref<Appartenenza[]>([])
const quale = ref<number | 'nuova'>('nuova')
const ruolo = ref('membro'), nellaFonte = ref(''), certezza = ref('medium')
const da = ref(''), a = ref(''), periodoNota = ref('')
const tipo = ref(''), nota = ref(''), contrario = ref(false)
const errore = ref(''), fatta = ref(''), occupato = ref(false), aperto = ref(false)

const daPersona = computed(() => props.soggetto.kind === 'person')
const tipi = computed(() => daPersona.value ? ['group', 'institution'] : ['person'])
const nelPasso = computed(() => {
  const viste = new Set<number>()
  return props.menzioni.filter(m => tipi.value.includes(m.kind) && !viste.has(m.entity) && viste.add(m.entity))
})
const spiegato = computed(() => voc.value.indizi.find(x => x.codice === tipo.value))

async function apri(e: Event) {
  aperto.value = (e.target as HTMLDetailsElement).open
  if (aperto.value && !voc.value.ruoli.length) try { voc.value = await vocabolarioGruppi() } catch (x) { errore.value = (x as Error).message }
}
watch(() => [props.segmento, props.soggetto.entity], () => { altra.value = null; fatta.value = ''; errore.value = '' })
let giro = 0
watch(altra, async s => {
  const mio = ++giro
  esistenti.value = []; quale.value = 'nuova'; contrario.value = false
  if (!s) return
  const tutte = await get<Appartenenza[]>('appartenenze/', { scheda: s.id }).catch(() => [])
  const tra = await get<Appartenenza[]>('appartenenze/', { scheda: props.soggetto.entity }).catch(() => [])
  if (mio !== giro) return
  const mie = new Set(tra.map(x => x.id))                    // quelle delle due schede insieme, anche se unite ad altre
  esistenti.value = tutte.filter(x => x.stato === 'attiva' && mie.has(x.id))
  if (esistenti.value.length) quale.value = esistenti.value[0].id
})
async function salva() {
  errore.value = ''; fatta.value = ''
  const indizio = { segmento: props.segmento, tipo: tipo.value, nota: nota.value.trim(), contrario: quale.value !== 'nuova' && contrario.value }
  const tempo = estremi(da.value, a.value)
  if (quale.value === 'nuova' && !tempo) { errore.value = DATA_NON_VALIDA; return }
  if (!altra.value) return
  occupato.value = true
  try {
    const [persona, gruppo] = daPersona.value ? [props.soggetto.entity, altra.value.id] : [altra.value.id, props.soggetto.entity]
    const m = quale.value === 'nuova'
      ? await post<Appartenenza>('appartenenze/', { persona, gruppo, ruolo: ruolo.value, ruolo_nella_fonte: nellaFonte.value.trim(), certezza: certezza.value,
          ...tempo, periodo_nota: periodoNota.value.trim(), indizio })
      : await post<Appartenenza>(`appartenenze/${quale.value}/indizi/`, indizio)
    fatta.value = `${m.persona.label}, ${m.ruolo_etichetta}, ${m.gruppo.label}: ${m.sostegno_etichetta}.`
    altra.value = null; nota.value = ''; nellaFonte.value = ''; da.value = ''; a.value = ''; periodoNota.value = ''
  } catch (e) { errore.value = (e as Error).message } finally { occupato.value = false }
}
</script>

<template>
  <details class="nuova-appartenenza" @toggle="apri">
    <summary>{{ daPersona ? 'Registra l\'appartenenza a un gruppo' : 'Registra un membro del gruppo' }}</summary>
    <form v-if="aperto" @submit.prevent="salva">
      <p v-if="!altra && nelPasso.length" class="small">Nel passo:
        <button v-for="m in nelPasso" :key="m.entity" type="button" class="secondary" @click="altra = { id: m.entity, label: m.label, kind: m.kind }">{{ m.label }}</button></p>
      <CercaScheda v-model="altra" :tipi="tipi" :etichetta="daPersona ? 'Gruppo o istituzione' : 'Persona'" />
      <template v-if="altra">
        <label v-if="esistenti.length">Il passo è un indizio per
          <select v-model="quale"><option v-for="x in esistenti" :key="x.id" :value="x.id">{{ x.ruolo_etichetta }} ({{ x.sostegno_etichetta }})</option>
            <option value="nuova">un'altra appartenenza, con un ruolo o un periodo diverso</option></select></label>
        <template v-if="quale === 'nuova'">
          <label>Ruolo <select v-model="ruolo"><option v-for="r in voc.ruoli" :key="r.codice" :value="r.codice" :title="r.significato">{{ r.etichetta }}</option></select></label>
          <label>Come lo chiama la fonte <input v-model="nellaFonte" type="text" maxlength="200" placeholder="magister, prior, consul…" /></label>
          <label>Dal <input v-model="da" type="text" placeholder="1254, se si sa" /></label>
          <label>al <input v-model="a" type="text" placeholder="1266, se si sa" /></label>
          <label v-if="da.trim() || a.trim()">Da dove viene il periodo <input v-model="periodoNota" type="text" required /></label>
          <label>Certezza <select v-model="certezza"><option v-for="(nome, k) in CERTEZZA" :key="k" :value="k">{{ nome }}</option></select></label>
        </template>
        <label>Che indizio è <select v-model="tipo" required><option value="" disabled>scegli</option>
          <option v-for="t in voc.indizi" :key="t.codice" :value="t.codice">{{ t.etichetta }}</option></select></label>
        <p v-if="spiegato" class="muted small">{{ spiegato.significato }}.<template v-if="!spiegato.basta"> Da solo non basta a provarla.</template></p>
        <label>Che cosa prova il passo <textarea v-model="nota" rows="2" required placeholder="comparire nello stesso passo non basta"></textarea></label>
        <label v-if="quale !== 'nuova'" class="spunta"><input v-model="contrario" type="checkbox" /> il passo la contraddice</label>
        <button type="submit" :disabled="occupato || !tipo || !nota.trim()" :aria-busy="occupato">{{ quale === 'nuova' ? 'Registra' : 'Aggiungi l\'indizio' }}</button>
      </template>
    </form>
    <p v-if="fatta" class="small" role="status">{{ fatta }}</p>
    <p v-if="errore" class="error small" role="alert">{{ errore }}</p>
  </details>
</template>

<style scoped>
.nuova-appartenenza { margin-top: 1rem; border-top: 1px solid var(--line); padding-top: .6rem; }
summary { cursor: pointer; font-weight: 600; font-size: .95rem; } form { margin-top: .5rem; }
label { display: block; margin-bottom: .4rem; font-size: .9rem; } select, input[type=text], textarea { width: 100%; }
.spunta { display: flex; flex-direction: row; align-items: center; gap: .35rem; } .spunta input { width: auto; min-height: 0; }
form .secondary { margin: 0 .3rem .3rem 0; }
</style>
