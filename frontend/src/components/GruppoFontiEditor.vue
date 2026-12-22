<!-- Creare o cambiare un gruppo di fonti (REQ-UI-27), es. i Registri della cancelleria angioina. Le fonti si cercano e
     si aggiungono come nel filtro di Esplora; l'ordine si propone per numero di volume e si può cambiare con le frecce.
     Solo amministratori. Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later -->
<script setup lang="ts">
import { ArrowDown, ArrowUp, Check, ListOrdered, X } from 'lucide-vue-next'
import { computed, ref } from 'vue'
import { modifica, post, type FonteInElenco, type GruppoFonti } from '../api'
import { ordinaVolumi } from '../fonti'
import IconaAzione from './IconaAzione.vue'
import ScegliFonti from './ScegliFonti.vue'

const props = defineProps<{ fonti: FonteInElenco[]; gruppo?: GruppoFonti | null; iniziali?: number[]; nomeProposto?: string }>()
const emit = defineEmits<{ fatto: [GruppoFonti]; chiudi: [] }>()

const nome = ref(props.gruppo?.nome ?? props.nomeProposto ?? '')
const descrizione = ref(props.gruppo?.descrizione ?? '')
const perId = computed(() => new Map(props.fonti.map(f => [f.id, f])))
const scelte = ref<number[]>(props.iniziali ?? (props.gruppo
  ? props.fonti.filter(f => f.gruppo === props.gruppo?.id).sort((a, b) => (a.ordine ?? 0) - (b.ordine ?? 0)).map(f => f.id) : []))
const edizioni = computed(() => props.fonti.map(f => ({ id: f.id, titolo: f.nome, portale: f.portale, tipo: f.tipo })))
/** Fonti che oggi stanno in un altro gruppo: entrando qui lo lasciano. */
const daAltri = computed(() => scelte.value.filter(id => { const g = perId.value.get(id)?.gruppo; return g !== null && g !== undefined && g !== props.gruppo?.id }).length)
const errore = ref('')
const occupato = ref(false)

const nomeDi = (id: number) => perId.value.get(id)?.nome ?? `fonte ${id}`
function sposta(i: number, d: -1 | 1) {
  const s = [...scelte.value]; [s[i], s[i + d]] = [s[i + d], s[i]]; scelte.value = s
}
function ordinaPerVolume() {
  scelte.value = ordinaVolumi(scelte.value.map(id => ({ id, nome: nomeDi(id) }))).map(x => x.id)
}
async function salva() {
  errore.value = ''; occupato.value = true
  try {
    const corpo = { nome: nome.value, descrizione: descrizione.value, fonti: scelte.value }
    emit('fatto', await (props.gruppo
      ? modifica<GruppoFonti>(`gruppi/${props.gruppo.id}/`, corpo)
      : post<GruppoFonti>('gruppi/', corpo)))
  } catch (e) { errore.value = (e as Error).message } finally { occupato.value = false }
}
</script>

<template>
  <form class="card editor" :aria-label="gruppo ? `Cambia il gruppo ${gruppo.nome}` : 'Nuovo gruppo di fonti'" @submit.prevent="salva">
    <div class="testa">
      <h2>{{ gruppo ? `Cambia «${gruppo.nome}»` : 'Nuovo gruppo di fonti' }}</h2>
      <IconaAzione :icona="X" etichetta="Chiudi senza salvare" variante="tenue" lato="destra" @click="emit('chiudi')" />
    </div>
    <label>Nome <input v-model="nome" required maxlength="200" placeholder="es. Registri della cancelleria angioina" /></label>
    <label>Descrizione <span class="muted">(facoltativa)</span><textarea v-model="descrizione" rows="2"></textarea></label>
    <fieldset>
      <legend>Fonti del gruppo, nell'ordine <span class="muted">({{ scelte.length }})</span></legend>
      <ol v-if="scelte.length" class="ordine">
        <li v-for="(id, i) in scelte" :key="id">
          <span class="n">{{ i + 1 }}</span><span class="titolo">{{ nomeDi(id) }}</span>
          <IconaAzione :icona="ArrowUp" :etichetta="`Sposta su: ${nomeDi(id)}`" variante="tenue" :disabilitato="i === 0" @click="sposta(i, -1)" />
          <IconaAzione :icona="ArrowDown" :etichetta="`Sposta giù: ${nomeDi(id)}`" variante="tenue" :disabilitato="i === scelte.length - 1" @click="sposta(i, 1)" />
          <IconaAzione :icona="X" :etichetta="`Togli dal gruppo: ${nomeDi(id)}`" variante="tenue" lato="destra" @click="scelte = scelte.filter(x => x !== id)" />
        </li>
      </ol>
      <ScegliFonti :edizioni="edizioni" :scelte="scelte" :quante="10" segnaposto="cerca una fonte da aggiungere" nascondi-scelte
                   @aggiungi="id => scelte = [...scelte, id]" @togli="id => scelte = scelte.filter(x => x !== id)" />
      <p v-if="daAltri" class="muted piccolo">{{ daAltri === 1 ? 'Una fonte lascia' : `${daAltri} fonti lasciano` }} il gruppo in cui {{ daAltri === 1 ? 'è' : 'sono' }} ora: una fonte sta in un solo gruppo.</p>
    </fieldset>
    <div class="azioni">
      <IconaAzione :icona="ListOrdered" testo="Ordina per volume" etichetta="Ordina le fonti per numero di volume (romano o arabo) e poi per nome" :disabilitato="scelte.length < 2" @click="ordinaPerVolume" />
      <IconaAzione :icona="Check" :testo="gruppo ? 'Salva il gruppo' : 'Crea il gruppo'" :etichetta="gruppo ? 'Salva il gruppo' : 'Crea il gruppo'" tipo="submit" variante="primaria" :disabilitato="!nome.trim()" :occupato="occupato" />
    </div>
    <p v-if="errore" class="error" role="alert">{{ errore }}</p>
  </form>
</template>

<style scoped>
.editor { display: grid; gap: .6rem; margin: .8rem 0 1.2rem; }
.testa { display: flex; align-items: center; gap: .5rem; }
.testa h2 { margin: 0; flex: 1; font-size: 1.1rem; }
label { display: grid; gap: .2rem; }
fieldset { border: 1px solid var(--line); border-radius: var(--radius); padding: .5rem .7rem; margin: 0; }
.ordine { list-style: none; margin: 0 0 .5rem; padding: 0; max-height: 18rem; overflow-y: auto; }
.ordine li { display: flex; align-items: center; gap: .3rem; padding: .1rem 0; max-width: none; }
.ordine li + li { border-top: 1px solid var(--line); }
.n { font-family: var(--font-data); font-size: .78rem; color: var(--muted); min-width: 1.8rem; text-align: right; }
.titolo { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: .92rem; }
.azioni { display: flex; flex-wrap: wrap; gap: .5rem; justify-content: flex-end; }
.piccolo { font-size: .82rem; margin: .3rem 0 0; }
</style>
