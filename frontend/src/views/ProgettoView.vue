<!-- Il progetto (REQ-UI-49): che cos'è il portale, perché esiste, come si legge, chi lo fa e a quali progetti è legato.
     Pagina di soli testi, aperta anche ai visitatori quando il portale riservato ha una parte pubblica: per questo i
     collegamenti alle altre sezioni compaiono solo a chi le può aprire.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later -->
<script setup lang="ts">
import { CREDITI as C, PROGETTI_COLLEGATI } from '../crediti'
import { sessione, sezionePubblica } from '../sessione'

const aperta = (nome: string) => sezionePubblica(sessione.value, nome)
</script>

<template>
  <article class="progetto">
    <header>
      <h1>Il progetto</h1>
      <p class="apertura-testo">{{ C.portale }} è un portale per studiare le reti sociali nelle fonti medievali. Legge le
        edizioni digitali di cronache e documenti, raccoglie le persone, i luoghi e i gruppi che vi sono citati e mostra
        chi compare con chi, dove e quando.</p>
      <p v-if="aperta('esplora')"><RouterLink :to="{ name: 'esplora' }">Esplora le reti</RouterLink></p>
    </header>

    <section aria-labelledby="motivi">
      <h2 id="motivi">Perché questo portale</h2>
      <div>
        <p><strong>Leggere insieme cronache e documenti.</strong> Un atto, un registro o una lettera sono tracce di azioni,
          e spesso è la scrittura stessa a creare il legame (<a href="https://doi.org/10.1484/M.RURHE-EB.4.00198">Lemercier
          2015</a>). Una cronaca rappresenta invece la società come la costruisce il suo autore
          (<a href="https://doi.org/10.55555/is.14.148">Fernández-Aceves 2017</a>). Nel portale le due
          specie di fonti si possono guardare insieme o separate.</p>
        <p><strong>Capire il potere, i luoghi e i momenti di rottura.</strong> Chi sta al centro, chi collega gruppi
          diversi, quali luoghi contano, quando la rete cambia: sono domande che si possono fare anche senza essere esperti
          di analisi delle reti. Chi lo è trova le misure e può esportare i dati.</p>
        <p><strong>Tornare sempre alla fonte.</strong> Ogni dato risale all'edizione, alla sua versione e al passo da cui
          viene. Il testo delle edizioni non è mai modificato.</p>
      </div>
    </section>

    <section aria-labelledby="fonti">
      <h2 id="fonti">Le fonti</h2>
      <div>
        <p>La prima area di lavoro è il Mezzogiorno medievale, ma il portale è pensato per accogliere fonti di ogni area.
          Le edizioni vengono soprattutto da Textor e da Mezzogiorno medievale. Il portale sa leggere anche i
          <a href="https://mgh.de/en/digital-mgh/openmgh">Monumenta Germaniae Historica</a> e usa i
          <a href="http://www.regesta-imperii.de/">Regesta Imperii</a> per seguire gli spostamenti dei sovrani.</p>
        <p v-if="aperta('fonti') || aperta('bibliografia')">
          <RouterLink v-if="aperta('fonti')" :to="{ name: 'fonti' }">Le fonti consultabili</RouterLink>
          <template v-if="aperta('fonti') && aperta('bibliografia')"> · </template>
          <RouterLink v-if="aperta('bibliografia')" :to="{ name: 'bibliografia' }">Gli studi su cui si fonda il portale</RouterLink>
        </p>
      </div>
    </section>

    <section aria-labelledby="leggere">
      <h2 id="leggere">Come leggere le reti</h2>
      <div>
        <p>Due persone sono unite quando compaiono nello stesso documento o nello stesso passo. È un indizio, non la prova
          che si conoscessero. Le relazioni dichiarate dalle fonti, come parentele e uffici, si vedono a parte.</p>
        <p>Contano anche le perdite e le sopravvivenze degli archivi: un fondo ricco dà rilievo a chi vi compare. Per questo
          Esplora aiuta a distinguere un cambiamento della rete da uno della documentazione conservata.</p>
      </div>
    </section>

    <section aria-labelledby="collegati">
      <h2 id="collegati">I progetti collegati</h2>
      <dl class="collegati">
        <div v-for="p in PROGETTI_COLLEGATI" :key="p.url">
          <dt><a :href="p.url">{{ p.nome }}</a> <span class="muted">{{ p.sottotitolo }}</span></dt>
          <dd>{{ p.descrizione }}</dd>
          <dd>{{ p.legame }}</dd>
        </div>
      </dl>
    </section>

    <section aria-labelledby="autori">
      <h2 id="autori">Gli autori</h2>
      <div>
        <p><strong>{{ C.autore }}</strong>: ideazione, progettazione e sviluppo del portale.
          <a :href="`mailto:${C.email}`">{{ C.email }}</a>, ORCID <a :href="C.orcidUrl">{{ C.orcid }}</a></p>
        <p><strong>Fulvio Delle Donne</strong>: collaborazione al progetto nel contesto di {{ C.progetto }}.
          <a :href="C.collaborazioneUrl">fulviodelledonne.it</a></p>
        <p>Le edizioni restano dei rispettivi curatori, che ne hanno la responsabilità scientifica.</p>
      </div>
    </section>

    <section aria-labelledby="riuso">
      <h2 id="riuso">Codice, dati e citazione</h2>
      <div>
        <p>Il codice è libero, con licenza AGPL-3.0-or-later, e si legge su
          <a href="https://github.com/AlessandroDeTroia/medieval-sources-network">GitHub</a>. I dati ricavati dalle
          fonti seguono la licenza delle edizioni di origine: CC BY-NC-SA 4.0 per Textor e Mezzogiorno medievale.</p>
        <p>La forma da usare per citare il portale è in <RouterLink :to="{ name: 'come-citare' }">Come citare</RouterLink>.</p>
      </div>
    </section>
  </article>
</template>

<style scoped>
.progetto { max-width: 62rem; margin: 0 auto; }
.apertura-testo { font-size: 1.2rem; line-height: 1.5; max-width: 60ch; }
section { display: grid; grid-template-columns: 14rem minmax(0, 1fr); gap: 0 2rem; border-top: 1px solid var(--line); padding: 1.4rem 0; }
header { padding-bottom: 1rem; }
h2 { margin: 0; font-size: 1.2rem; }
section p { max-width: 68ch; margin: 0 0 .8rem; }
section p:last-child { margin-bottom: 0; }
.collegati { margin: 0; display: grid; gap: 1.3rem; }
.collegati dt a { font-weight: 600; font-size: 1.1rem; margin-right: .4rem; }
.collegati dd { margin: .3rem 0 0; max-width: 68ch; }
@media (max-width: 760px) {
  section { grid-template-columns: minmax(0, 1fr); gap: .6rem; }
  .collegati dt .muted { display: block; }
}
</style>
