<!-- Ordine di importanza degli archivi esterni (REQ-ARR-35): se le date di vita non concordano vale quella del primo; gli
     altri servono dove il primo tace. L'ordine si prova con le frecce e vale quando si salva; le schede mostrano sempre
     i dati di tutti. È l'opzione della regola «gerarchia-archivi», qui accanto ai moduli che leggono gli archivi.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later -->
<script setup lang="ts">
import { ArrowDown, ArrowUp, Check } from 'lucide-vue-next'
import { computed, onMounted, ref } from 'vue'
import { get, post, type GerarchiaArchivi } from '../api'
import { usaAttesa } from '../attesa'
import IconaAzione from './IconaAzione.vue'
import Rotella from './Rotella.vue'

const dati = ref<GerarchiaArchivi | null>(null)
const ordine = ref<string[]>([])
const errore = ref('')
const salvato = ref(false)
const attesa = usaAttesa()
const inVigore = computed(() => dati.value?.archivi.map(a => a.archivio) ?? [])
const cambiato = computed(() => ordine.value.join() !== inVigore.value.join())
const voci = computed(() => ordine.value.flatMap(x => dati.value?.archivi.filter(a => a.archivio === x) ?? []))
const persone = (n: number) => (n === 1 ? '1 persona' : `${n.toLocaleString('it-IT')} persone`)

async function carica() {
  dati.value = await get<GerarchiaArchivi>('arricchimenti/gerarchia/')
  ordine.value = [...inVigore.value]
}
onMounted(async () => {
  try { await attesa.durante('carica', carica) } catch (e) { errore.value = (e as Error).message }
})
function sposta(i: number, d: -1 | 1) {
  const v = [...ordine.value]; [v[i], v[i + d]] = [v[i + d], v[i]]
  ordine.value = v
  salvato.value = false
}
async function salva() {
  errore.value = ''
  try {
    await attesa.durante('salva', async () => {
      await post('moduli/rule/gerarchia-archivi/', { ordine: ordine.value })
      await carica()
    })
    salvato.value = true
  } catch (e) { errore.value = (e as Error).message }
}
</script>

<template>
  <section class="card gerarchia" aria-labelledby="titolo-gerarchia">
    <h3 id="titolo-gerarchia">Ordine degli archivi esterni</h3>
    <p class="muted">Se due archivi danno date di nascita, morte o attività diverse, vale quella del primo. Gli altri servono
      dove il primo non ha la data. Le schede mostrano sempre i dati di tutti.</p>
    <p v-if="attesa.di('carica')"><Rotella testo="Carico l'ordine…" /></p>
    <template v-if="dati">
      <ol>
        <li v-for="(a, i) in voci" :key="a.archivio">
          <span class="posto" aria-hidden="true">{{ i + 1 }}</span>
          <span class="che"><strong>{{ a.nome }}</strong>
            <span class="muted piccolo">{{ a.persone ? `date per ${persone(a.persone)}` : 'nessuna data letta: per ora non conta' }}</span></span>
          <IconaAzione :icona="ArrowUp" variante="tenue" lato="destra" :etichetta="`Più importante: ${a.nome}`" :disabilitato="i === 0 || attesa.di('salva')" @click="sposta(i, -1)" />
          <IconaAzione :icona="ArrowDown" variante="tenue" lato="destra" :etichetta="`Meno importante: ${a.nome}`" :disabilitato="i === voci.length - 1 || attesa.di('salva')" @click="sposta(i, 1)" />
        </li>
      </ol>
      <p class="piccolo discordi">{{ dati.discordi ? `${persone(dati.discordi)} con date che non concordano.` : 'Oggi nessuna persona ha date che non concordano.' }}</p>
      <div v-if="cambiato" class="azioni">
        <IconaAzione :icona="Check" variante="primaria" testo="Salva l'ordine" etichetta="Salva l'ordine degli archivi" :occupato="attesa.di('salva')" @click="salva" />
        <button type="button" class="secondary" :disabled="attesa.di('salva')" @click="ordine = [...inVigore]">Annulla</button>
      </div>
      <p v-else-if="salvato" class="piccolo" role="status">Ordine salvato. Esplora lo usa subito, la Revisione dai prossimi controlli.</p>
      <p v-if="dati.aggiornata_da && dati.aggiornata_il" class="muted piccolo">Ultima modifica: {{ dati.aggiornata_da }}, {{ new Date(dati.aggiornata_il).toLocaleDateString('it-IT') }}</p>
    </template>
    <p v-if="errore" class="error" role="alert">{{ errore }}</p>
  </section>
</template>

<style scoped>
section.gerarchia { padding: .7rem .8rem .8rem; }
h3 { margin: 0; }
p { margin: .3rem 0 0; max-width: none; }
ol { list-style: none; margin: .6rem 0 0; padding: 0; }
li { display: flex; align-items: center; gap: .6rem; max-width: none; padding: .4rem 0; border-top: 1px solid var(--line); }
.posto { flex: none; width: 1.5rem; text-align: center; font-weight: 700; font-variant-numeric: tabular-nums; }
.che { flex: 1; min-width: 0; display: flex; flex-direction: column; line-height: 1.35; }
.piccolo { font-size: .84rem; }
.azioni { display: flex; flex-wrap: wrap; gap: .5rem; align-items: center; margin-top: .6rem; }
</style>
