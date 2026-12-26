<!-- Il progetto (REQ-UI-49), pagina iniziale del portale: che cos'è il portale, perché esiste, come si legge, chi lo fa e a quali progetti è legato.
     Pagina di soli testi, aperta anche ai visitatori quando il portale riservato ha una parte pubblica: per questo i
     collegamenti alle altre sezioni compaiono solo a chi le può aprire.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later -->
<script setup lang="ts">
import { LINGUA, LOCALE, tr } from '../lingua'
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { CREDITI as C, PROGETTI_COLLEGATI } from '../crediti'
import { RILASCI } from '../rilasci'
import { aperta, sessione } from '../sessione'

/** Con il portale riservato, che cosa si legge senza account (REQ-NF-14, REQ-NF-23). */
const PARTI = [{ sezione: 'esplora', nome: tr('Esplora') }, { sezione: 'schede', nome: tr('le schede') }, { sezione: 'fonti', nome: tr('le fonti con il lettore') }]
const inFila = (nomi: string[]) => {
  const fila = new Intl.ListFormat(LOCALE).format(nomi)
  return LINGUA === 'it' ? fila.replace(/ e (?=[Ee])/, ' ed ') : fila
}
const accessi = computed(() => {
  const pubbliche = sessione.value.sezioni_pubbliche ?? []
  const nomi = [tr('questa pagina'), ...PARTI.filter(p => pubbliche.includes(p.sezione)).map(p => p.nome)]
  return tr('Senza account si leggono {0}. Il resto, come la revisione, richiede un account.', { 0: inFila(nomi) })
})
const inGiorno = (data: string) => new Date(`${data}T12:00:00`).toLocaleDateString(LOCALE, { dateStyle: 'long' })

// L'indice a sinistra: porta alle sezioni e dice quale si sta leggendo
const SEZIONI = [
  { id: 'motivi', nome: tr('Perché questo portale') },
  { id: 'fonti', nome: tr('Le fonti') },
  { id: 'leggere', nome: tr('Come leggere le reti') },
  { id: 'collegati', nome: tr('I progetti collegati') },
  { id: 'autori', nome: tr('Gli autori') },
  { id: 'rilasci', nome: tr('Note di rilascio') },
  { id: 'riuso', nome: tr('Codice, dati e citazione') },
] as const
const route = useRoute()
const corrente = ref('')
/** Dove si è fermata la pagina dopo un clic: finché non si scorre resta segnata la sezione scelta, anche se è
 *  troppo vicina al fondo per arrivare in cima alla finestra. */
let ferma: number | null = null

function segui() {
  if (ferma !== null && Math.abs(window.scrollY - ferma) < 2) return
  ferma = null
  const fondo = window.scrollY > 0 && window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 2
  const lette = SEZIONI.filter(s => (document.getElementById(s.id)?.getBoundingClientRect().top ?? Infinity) <= window.innerHeight * 0.3)
  corrente.value = fondo ? SEZIONI[SEZIONI.length - 1].id : lette[lette.length - 1]?.id ?? ''
}
function scelta(hash: string) {
  const s = SEZIONI.find(x => `#${x.id}` === hash)
  if (!s) return
  corrente.value = s.id
  // due fotogrammi: il router ha già portato la pagina alla sezione
  requestAnimationFrame(() => requestAnimationFrame(() => {
    // tornando indietro la pagina ritrova il punto di prima, che può essere lontano dalla sezione dell'indirizzo
    const y = document.getElementById(s.id)?.getBoundingClientRect().top ?? 0
    if (y < 0 || y > window.innerHeight) { ferma = null; segui() } else { ferma = window.scrollY; corrente.value = s.id }
  }))
}
/** Il fuoco segue il salto, così chi usa la tastiera o un lettore di schermo continua da lì. */
function fuoco(id: string) { document.getElementById(id)?.focus({ preventScroll: true }) }

watch(() => route.hash, scelta)
onMounted(() => {
  window.addEventListener('scroll', segui, { passive: true })
  if (route.hash) scelta(route.hash)
})
onBeforeUnmount(() => window.removeEventListener('scroll', segui))
</script>

<template>
  <article class="progetto">
    <header>
      <h1>{{ tr('Reti sociali nelle fonti medievali') }}</h1>
      <p class="apertura-testo">{{ tr('{0} è un portale per studiare le reti sociali nelle fonti medievali. Legge le edizioni digitali di cronache e documenti, raccoglie le persone, i luoghi e i gruppi che vi sono citati e mostra chi compare con chi, dove e quando.', { 0: C.portale }) }}</p>
      <p v-if="aperta('esplora')"><RouterLink :to="{ name: 'esplora' }">{{ tr('Esplora le reti') }}</RouterLink></p>
    </header>

    <nav class="indice" :aria-label="tr('In questa pagina')">
      <ul>
        <li v-for="s in SEZIONI" :key="s.id">
          <RouterLink :to="{ hash: `#${s.id}` }" :aria-current="corrente === s.id ? 'location' : undefined"
                      @click="fuoco(s.id)">{{ s.nome }}</RouterLink>
        </li>
      </ul>
    </nav>

    <div class="testo">
    <section aria-labelledby="motivi">
      <h2 id="motivi" tabindex="-1">{{ tr('Perché questo portale') }}</h2>
      <div>
        <p><strong>{{ tr('Leggere insieme cronache e documenti.') }}</strong> {{ tr('Un atto, un registro o una lettera sono tracce di azioni, e spesso è la scrittura stessa a creare il legame (') }}<a href="https://doi.org/10.1484/M.RURHE-EB.4.00198">Lemercier
          2015</a>{{ tr('). Una cronaca rappresenta invece la società come la costruisce il suo autore (') }}<a href="https://doi.org/10.55555/is.14.148">Fernández-Aceves 2017</a>{{ tr('). Nel portale le due specie di fonti si possono guardare insieme o separate.') }}</p>
        <p><strong>{{ tr('Capire il potere, i luoghi e i momenti di rottura.') }}</strong> {{ tr('Chi sta al centro, chi collega gruppi diversi, quali luoghi contano, quando la rete cambia: sono domande che si possono fare anche senza essere esperti di analisi delle reti. Chi lo è trova le misure e può esportare i dati.') }}</p>
        <p><strong>{{ tr('Tornare sempre alla fonte.') }}</strong> {{ tr('Ogni dato risale all\'edizione, alla sua versione e al passo da cui viene. Il testo delle edizioni non è mai modificato.') }}</p>
      </div>
    </section>

    <section aria-labelledby="fonti">
      <h2 id="fonti" tabindex="-1">{{ tr('Le fonti') }}</h2>
      <div>
        <p>{{ tr('La prima area di lavoro è il Mezzogiorno medievale, ma il portale è pensato per accogliere fonti di ogni area. Le edizioni vengono soprattutto da Textor e da Mezzogiorno medievale. Il portale sa leggere anche i') }}
          <a href="https://mgh.de/en/digital-mgh/openmgh">Monumenta Germaniae Historica</a> {{ tr('e usa i') }}
          <a href="http://www.regesta-imperii.de/">Regesta Imperii</a> {{ tr('per seguire gli spostamenti dei sovrani.') }}</p>
        <p v-if="aperta('fonti') || aperta('bibliografia')">
          <RouterLink v-if="aperta('fonti')" :to="{ name: 'fonti' }">{{ tr('Le fonti consultabili') }}</RouterLink>
          <template v-if="aperta('fonti') && aperta('bibliografia')"> · </template>
          <RouterLink v-if="aperta('bibliografia')" :to="{ name: 'bibliografia' }">{{ tr('Gli studi su cui si fonda il portale') }}</RouterLink>
        </p>
      </div>
    </section>

    <section aria-labelledby="leggere">
      <h2 id="leggere" tabindex="-1">{{ tr('Come leggere le reti') }}</h2>
      <div>
        <p>{{ tr('Due persone sono unite quando compaiono nello stesso documento o nello stesso passo. È un indizio, non la prova che si conoscessero. Le relazioni dichiarate dalle fonti, come parentele e uffici, si vedono a parte.') }}</p>
        <p>{{ tr('Contano anche le perdite e le sopravvivenze degli archivi: un fondo ricco dà rilievo a chi vi compare. Per questo Esplora aiuta a distinguere un cambiamento della rete da uno della documentazione conservata.') }}</p>
      </div>
    </section>

    <section aria-labelledby="collegati">
      <h2 id="collegati" tabindex="-1">{{ tr('I progetti collegati') }}</h2>
      <dl class="collegati">
        <div v-for="p in PROGETTI_COLLEGATI" :key="p.url">
          <dt><a :href="p.url">{{ p.nome }}</a> <span class="muted">{{ p.sottotitolo }}</span></dt>
          <dd>{{ p.descrizione }}</dd>
          <dd>{{ p.legame }}</dd>
        </div>
      </dl>
    </section>

    <section aria-labelledby="autori">
      <h2 id="autori" tabindex="-1">{{ tr('Gli autori') }}</h2>
      <div>
        <p><strong>{{ C.autore }}</strong>{{ tr(': ideazione, progettazione e sviluppo del portale.') }}
          <a :href="`mailto:${C.email}`">{{ C.email }}</a>, ORCID <a :href="C.orcidUrl">{{ C.orcid }}</a></p>
        <p><strong>Fulvio Delle Donne</strong>{{ tr(': collaborazione al progetto nel contesto di {0}.', { 0: C.progetto }) }}
          <a :href="C.coautoreUrl">fulviodelledonne.it</a></p>
        <p>{{ tr('Le edizioni restano dei rispettivi curatori, che ne hanno la responsabilità scientifica.') }}</p>
      </div>
    </section>

    <section aria-labelledby="rilasci">
      <h2 id="rilasci" tabindex="-1">{{ tr('Note di rilascio') }}</h2>
      <div v-for="r in RILASCI" :key="r.versione" class="rilascio">
        <h3>{{ tr('Versione {0}', { 0: r.versione }) }} <span class="muted"><time :datetime="r.data">{{ inGiorno(r.data) }}</time></span></h3>
        <p>{{ r.presentazione }}</p>
        <template v-for="g in r.gruppi" :key="g.titolo">
          <h4>{{ g.titolo }}</h4>
          <ul><li v-for="v in g.voci" :key="v">{{ v }}</li></ul>
        </template>
        <h4>{{ tr('Da sapere') }}</h4>
        <ul>
          <li v-if="sessione.accesso_riservato">{{ accessi }}</li>
          <li v-for="l in r.limiti" :key="l">{{ l }}</li>
        </ul>
      </div>
      <p>{{ tr('L\'elenco completo, con le note per chi installa il portale, è su') }}
        <a href="https://github.com/AlessandroDeTroia/medieval-sources-network/blob/main/CHANGELOG.md">GitHub</a>.</p>
    </section>

    <section aria-labelledby="riuso">
      <h2 id="riuso" tabindex="-1">{{ tr('Codice, dati e citazione') }}</h2>
      <div>
        <p>{{ tr('Il codice è libero, con licenza AGPL-3.0-or-later, e si legge su') }}
          <a href="https://github.com/AlessandroDeTroia/medieval-sources-network">GitHub</a>{{ tr('. I dati ricavati dalle fonti seguono la licenza delle edizioni di origine: CC BY-NC-SA 4.0 per Textor e Mezzogiorno medievale.') }}</p>
        <p>{{ tr('La forma da usare per citare il portale è in') }} <RouterLink :to="{ name: 'come-citare' }">{{ tr('Come citare') }}</RouterLink>.</p>
        <p>{{ tr('Per segnalare un errore o proporre un miglioramento c\'è la pagina') }} <RouterLink :to="{ name: 'suggerimenti' }">{{ tr('Suggerimenti') }}</RouterLink>.</p>
      </div>
    </section>
    </div>
  </article>
</template>

<style scoped>
.progetto { display: grid; grid-template-columns: 14rem minmax(0, 1fr); gap: 0 3rem; max-width: 62rem; margin: 0 auto; }
header { grid-column: 2; padding-bottom: 1rem; }
.apertura-testo { font-size: 1.2rem; line-height: 1.5; max-width: 60ch; }
.testo { grid-column: 2; }
/* l'indice resta in vista mentre si legge, sotto la testata */
.indice { grid-column: 1; grid-row: 1 / span 2; align-self: start; position: sticky; top: 6.5rem; max-height: calc(100vh - 8rem); overflow-y: auto; }
.indice ul { list-style: none; margin: 0; padding: 0; border-left: 1px solid var(--line); }
.indice a { display: block; padding: .4rem .9rem; margin-left: -1px; border-left: 3px solid transparent; color: var(--muted); text-decoration: none; }
.indice a:hover { color: var(--ink); background: var(--highlight); }
.indice a[aria-current] { color: var(--ink); border-left-color: var(--rubric); }
section { border-top: 1px solid var(--line); padding: 1.4rem 0; }
h2 { margin: 0 0 .7rem; font-size: 1.3rem; }
h2:focus { outline: none; }
section p { max-width: 68ch; margin: 0 0 .8rem; }
section p:last-child { margin-bottom: 0; }
.rilascio { margin-bottom: 1rem; }
h3 { margin: 0 0 .5rem; font-size: 1.1rem; }
h3 .muted { font-weight: 400; margin-left: .4rem; }
h4 { margin: 1rem 0 .3rem; font-size: 1rem; }
.rilascio ul { margin: 0; padding-left: 1.2rem; max-width: 68ch; }
.rilascio li { margin: 0 0 .35rem; }
.collegati { margin: 0; display: grid; gap: 1.3rem; }
.collegati dt a { font-weight: 600; font-size: 1.1rem; margin-right: .4rem; }
.collegati dd { margin: .3rem 0 0; max-width: 68ch; }
/* sul telefono l'indice sta sopra il testo */
@media (max-width: 760px) {
  .progetto { grid-template-columns: minmax(0, 1fr); }
  header, .testo, .indice { grid-column: 1; }
  .indice { grid-row: auto; position: static; max-height: none; margin-bottom: 1.4rem; }
  .collegati dt .muted { display: block; }
}
</style>
