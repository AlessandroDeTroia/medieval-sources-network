<!-- Chi partecipa a un atto e con quale ruolo, e chi vi è soltanto nominato (REQ-ARR-12, REQ-ARR-14).
     Di un testimone si dice se è della cerchia dell'autore o del beneficiario, quando si sa; un amministratore può scriverlo.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later. -->
<script setup lang="ts">
import { Sparkles } from 'lucide-vue-next'
import { computed, ref, watch } from 'vue'
import { STATIC, post, type Atto, type PartecipanteAtto } from '../api'
import { tr } from '../lingua'
import { aperta, sessione } from '../sessione'

const props = defineProps<{ atto: Atto; /** la scheda da cui si guarda l'atto */ scheda?: number; /** in un elenco la nota si scrive una volta sola */ senzaNota?: boolean }>()
const atto = ref(props.atto)
watch(() => props.atto, a => { atto.value = a })
const CERCHIA: Record<string, string> = { autore: tr('della cerchia dell\'autore'), beneficiario: tr('della cerchia del beneficiario') }
const amministra = computed(() => !STATIC && sessione.value.amministratore)
/** I partecipanti arrivano già in ordine: qui si raccolgono ruolo per ruolo. */
const gruppi = computed(() => {
  const per = new Map<string, { etichetta: string; chi: PartecipanteAtto[] }>()
  for (const p of atto.value.partecipanti) {
    const g = per.get(p.ruolo) ?? { etichetta: p.etichetta, chi: [] }
    g.chi.push(p); per.set(p.ruolo, g)
  }
  return [...per].map(([ruolo, g]) => ({ ruolo, ...g }))
})
const automatica = (p: PartecipanteAtto) => p.provenienza === 'prov-inference' && p.stato !== 'convalidato' && p.stato !== 'corretto'
const inferiti = computed(() => atto.value.partecipanti.some(automatica))

const errore = ref('')
const inCorso = ref(0)
async function scriviCerchia(p: PartecipanteAtto, e: Event) {
  const campo = e.target as HTMLSelectElement
  errore.value = ''; inCorso.value = p.id
  try { atto.value = await post<Atto>(`atti/partecipazioni/${p.id}/cerchia/`, { cerchia: campo.value }) }
  catch (x) { errore.value = (x as Error).message; campo.value = p.cerchia }
  finally { inCorso.value = 0 }
}
</script>

<template>
  <div class="atto small">
    <p v-if="atto.luogo">{{ tr('Dato a') }} <RouterLink v-if="aperta('scheda')" :to="{ name: 'scheda', params: { id: atto.luogo.id } }">{{ atto.luogo.label }}</RouterLink><template v-else>{{ atto.luogo.label }}</template></p>
    <dl v-if="gruppi.length">
      <div v-for="g in gruppi" :key="g.ruolo">
        <dt>{{ g.etichetta }}</dt>
        <dd>
          <span v-for="p in g.chi" :key="p.id" class="chi" :class="{ questa: p.scheda.id === scheda }">
            <RouterLink v-if="aperta('scheda')" :to="{ name: 'scheda', params: { id: p.scheda.id } }">{{ p.scheda.label }}</RouterLink><template v-else>{{ p.scheda.label }}</template>
            <Sparkles v-if="automatica(p)" :size="12" class="inferita" :aria-label="tr('inferita')" />
            <select v-if="amministra && p.ruolo === 'testimone'" :value="p.cerchia" :disabled="!!inCorso" :aria-busy="inCorso === p.id"
                    :aria-label="`Cerchia di ${p.scheda.label}`" title="Sceglierla convalida la partecipazione" @change="scriviCerchia(p, $event)">
              <option value="">cerchia non nota</option><option value="autore">dell'autore</option><option value="beneficiario">del beneficiario</option>
            </select>
            <span v-else-if="CERCHIA[p.cerchia]" class="muted">({{ CERCHIA[p.cerchia] }})</span>
          </span>
        </dd>
      </div>
    </dl>
    <details v-if="atto.nominati.length">
      <summary>{{ tr('Nominati senza un ruolo riconosciuto: {0}', { 0: atto.nominati.length }) }}</summary>
      <p><template v-for="(n, i) in atto.nominati" :key="n.id"><template v-if="i">, </template><RouterLink v-if="aperta('scheda')" :to="{ name: 'scheda', params: { id: n.id } }">{{ n.label }}</RouterLink><template v-else>{{ n.label }}</template></template></p>
    </details>
    <p v-if="inferiti && !senzaNota" class="muted"><Sparkles :size="12" class="inferita" aria-hidden="true" /> {{ tr('Ruoli letti dalle formule del testo, non ancora controllati. Chi manca può avere un ruolo che le regole non riconoscono.') }}</p>
    <p v-if="errore" class="error" role="alert">{{ errore }}</p>
  </div>
</template>

<style scoped>
.atto { margin: 0 0 .6rem; padding: .35rem .6rem; border-left: 3px solid var(--line); }
p { margin: .15rem 0; max-width: none; } dl { margin: 0; }
dl > div { display: grid; grid-template-columns: 9.5rem 1fr; gap: .1rem .6rem; padding: .08rem 0; }
dt { color: var(--muted); font-weight: 400; } dd { margin: 0; display: flex; flex-wrap: wrap; gap: .1rem .8rem; }
.chi { display: inline-flex; align-items: center; gap: .25rem; flex-wrap: wrap; } .questa { font-weight: 600; }
.inferita { color: var(--warn); } select { font-size: .8rem; padding: 0 .2rem; }
@media (max-width: 40rem) { dl > div { grid-template-columns: 1fr; padding: .2rem 0; } }
</style>
