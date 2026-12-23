<!-- Note legali (REQ-UI-52): crediti e licenze di codice, dati, mappe e caratteri. Prima stavano nel piè di pagina.
     Si legge senza accesso in ogni installazione: l'AGPL chiede di offrire il codice a chi usa il portale in rete.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later -->
<script setup lang="ts">
import CreditiPortale from '../components/CreditiPortale.vue'
import { CREDITI as C } from '../crediti'

const CC_BY = 'https://creativecommons.org/licenses/by/4.0/deed.it'
</script>

<template>
  <article class="note-legali">
    <h1>Note legali</h1>

    <h2>Crediti</h2>
    <p><strong>{{ C.portale }}</strong>. <CreditiPortale />.</p>

    <h2>Codice</h2>
    <p>Il codice del portale è libero, con licenza
      <a href="https://www.gnu.org/licenses/agpl-3.0.html">AGPL-3.0-or-later</a>, e si scarica da
      <a href="https://github.com/AlessandroDeTroia/medieval-sources-network">GitHub</a>. Chi offre in rete una versione
      modificata deve renderne disponibile il codice.</p>

    <h2>Testi e dati</h2>
    <p>Le edizioni restano dei rispettivi curatori, che ne hanno la responsabilità scientifica. I dati derivati dalle fonti
      mantengono la licenza delle edizioni di origine:</p>
    <ul>
      <li>Textor e Mezzogiorno medievale:
        <a href="https://creativecommons.org/licenses/by-nc-sa/4.0/deed.it">CC BY-NC-SA 4.0</a>;</li>
      <li>Monumenta Germaniae Historica (openMGH), Regesta Imperii, Norman Sicily Project e GeoNames:
        <a :href="CC_BY">CC BY 4.0</a>.</li>
    </ul>
    <p>Chi riusa i dati cita l'edizione, il curatore e la licenza.</p>

    <h2>Mappe e caratteri</h2>
    <p>Mappe: © contributori di <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>; terre emerse di
      <a href="https://www.naturalearthdata.com/">Natural Earth</a>. I caratteri tipografici inclusi nel portale hanno
      licenza <a href="https://openfontlicense.org">SIL Open Font License</a>.</p>

    <p><RouterLink :to="{ name: 'come-citare' }">Come citare il portale</RouterLink> ·
      <RouterLink :to="{ name: 'privacy' }">Informativa sulla privacy</RouterLink></p>
  </article>
</template>

<style scoped>
.note-legali { max-width: 70ch; margin: 0 auto; }
li { margin-bottom: .4rem; }
</style>
