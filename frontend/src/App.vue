<!-- Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later -->
<script setup lang="ts">
import AttributionBand from './components/AttributionBand.vue'
import { STATIC } from './api'
</script>

<template>
  <AttributionBand />
  <header class="site">
    <RouterLink to="/" class="brand">Medieval Sources Network</RouterLink>
    <nav>
      <RouterLink to="/">Fonti e corpus</RouterLink>
      <RouterLink to="/schede">Schede</RouterLink>
      <RouterLink to="/costruttore">Costruttore di reti</RouterLink>
      <RouterLink to="/analisi">Analisi</RouterLink>
      <RouterLink to="/revisione">Revisione</RouterLink>
      <RouterLink to="/amministrazione">Amministrazione</RouterLink>
    </nav>
  </header>
  <div v-if="STATIC" class="demo">
    Versione dimostrativa in sola lettura: dati della Pseudo-Iamsilla (Textor) importati dal portale.
    Le decisioni di revisione e il calcolo di nuove reti sono disattivati.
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
