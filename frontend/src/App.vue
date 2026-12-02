<!-- Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later -->
<script setup lang="ts">
import AttributionBand from './components/AttributionBand.vue'
import { STATIC } from './api'
import { TEMI, applicaTema, tema, type Tema } from './tema'
</script>

<template>
  <AttributionBand />
  <header class="site">
    <RouterLink to="/" class="brand">Medieval Sources Network</RouterLink>
    <nav>
      <RouterLink to="/">Fonti e corpus</RouterLink>
      <RouterLink to="/schede">Schede</RouterLink>
      <RouterLink to="/esplora">Esplora</RouterLink>
      <RouterLink to="/revisione">Revisione</RouterLink>
      <RouterLink to="/amministrazione">Amministrazione</RouterLink>
    </nav>
    <label class="tema">Tema
      <select :value="tema" aria-label="Tema tipografico" @change="applicaTema(($event.target as HTMLSelectElement).value as Tema)">
        <option v-for="t in TEMI" :key="t.id" :value="t.id" :title="t.descrizione">{{ t.nome }}</option>
      </select>
    </label>
  </header>
  <div v-if="STATIC" class="demo">
    Versione dimostrativa in sola lettura: un'istantanea dei dati del portale.
    Le decisioni di revisione e i controlli sono disattivati; in Esplora si possono aprire le reti salvate e una selezione di combinazioni precalcolate.
  </div>
  <main>
    <RouterView />
  </main>
  <footer class="site">
    <p>
      <strong>Medieval Sources Network</strong> è opera di <strong>Alessandro De Troia</strong>
      (<a href="mailto:alessandrodetroia@gmail.com">alessandrodetroia@gmail.com</a>,
      ORCID <a href="https://orcid.org/0009-0004-0661-6516">0009-0004-0661-6516</a>).
    </p>
    <p>
      Codice: <a href="https://github.com/AlessandroDeTroia/medieval-sources-network">AGPL-3.0-or-later</a>.
      I dati derivati dalle fonti mantengono la licenza delle edizioni di origine (CC BY-NC-SA).
    </p>
  </footer>
</template>
