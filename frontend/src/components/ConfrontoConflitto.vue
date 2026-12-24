<!-- Un conflitto tra la fonte aggiornata e una decisione già presa (REQ-AGG-05): che cosa diceva la fonte, che cosa si
     era deciso e che cosa dice la fonte adesso, uno sotto l'altro, con ciò che conta finché non si sceglie. Se il testo
     del passo è cambiato si legge anche com'era.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later -->
<script setup lang="ts">
import type { Conflitto, LetturaFonte } from '../api'

defineProps<{ conflitto: Conflitto }>()
const giorno = (s: string) => (s ? new Date(s).toLocaleDateString('it-IT') : '')
const righe = (c: Conflitto): { nome: string; letture: LetturaFonte[] | null; vuoto: string; classe: string }[] => [
  { nome: 'La fonte diceva', letture: c.fonte_prima, vuoto: 'nessuna marcatura su queste parole', classe: 'prima' },
  { nome: 'La fonte ora dice', letture: c.fonte_ora, vuoto: 'queste parole non sono più marcate', classe: 'ora' },
]
</script>

<template>
  <div class="a-confronto">
    <p class="perche"><strong>Perché è un conflitto:</strong> {{ conflitto.perche }}.</p>
    <dl class="confronto">
      <template v-for="(r, i) in righe(conflitto)" :key="r.classe">
        <template v-if="i"><dt>Si era deciso</dt>
          <dd class="deciso"><template v-if="conflitto.decisione.parole">«{{ conflitto.decisione.parole }}» → </template>{{ conflitto.decisione.etichetta }}
            <span class="stato">{{ conflitto.decisione.stato }}</span>
            <span v-if="conflitto.decisione.chi || conflitto.decisione.quando" class="muted small chi">{{ [conflitto.decisione.chi, giorno(conflitto.decisione.quando)].filter(Boolean).join(', ') }}</span>
            <span v-if="conflitto.decisione.nota" class="small nota">«{{ conflitto.decisione.nota }}»</span></dd></template>
        <dt>{{ r.nome }}</dt>
        <dd :class="r.classe">
          <span v-if="r.letture === null" class="muted">non registrato</span>
          <span v-else-if="!r.letture.length" class="muted">{{ r.vuoto }}</span>
          <span v-for="(l, k) in r.letture ?? []" :key="k" class="lettura"><template v-if="'testo' in l">{{ l.testo }}</template><template
            v-else>«{{ l.parole }}» → <RouterLink v-if="l.scheda" :to="`/schede/${l.scheda.id}`">{{ l.scheda.label }}</RouterLink><template v-else>{{ l.etichetta }}</template></template></span>
        </dd>
      </template>
    </dl>
    <details v-if="conflitto.passo_prima" class="small"><summary>Il passo com'era</summary><blockquote>{{ conflitto.passo_prima }}</blockquote></details>
    <p class="intanto small"><strong>Finché non si sceglie</strong> conta {{ conflitto.vale === 'fonte' ? 'ciò che la fonte dice ora' : 'la decisione già presa' }}.</p>
  </div>
</template>

<style scoped>
.a-confronto { display: flex; flex-direction: column; gap: .45rem; }
.a-confronto p { margin: 0; }
.confronto { display: grid; grid-template-columns: max-content minmax(0, 1fr); margin: 0; border: 1px solid var(--line); border-radius: var(--radius); }
.confronto dt, .confronto dd { margin: 0; padding: .4rem .6rem; }
.confronto dt { color: var(--muted); }
.confronto dt:not(:first-of-type), .confronto dd:not(:first-of-type) { border-top: 1px solid var(--line); }
.deciso { background: var(--highlight); }
.lettura, .chi, .nota { display: block; }
.stato { font-size: .75rem; padding: .05rem .45rem; border-radius: 999px; border: 1px solid var(--line); }
blockquote { margin: .3rem 0 0; padding: .4rem .6rem; border-left: 3px solid var(--line); font-family: var(--font-text); white-space: pre-wrap; }
@media (max-width: 480px) {
  .confronto { grid-template-columns: minmax(0, 1fr); }
  .confronto dt { padding-bottom: 0; }
  .confronto dd { padding-top: .1rem; }
  .confronto dd:not(:first-of-type) { border-top: 0; }
}
</style>
