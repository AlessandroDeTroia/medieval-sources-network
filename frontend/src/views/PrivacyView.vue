<!-- Informativa sulla privacy (REQ-UI-51): che cosa il portale fa davvero con i dati di chi lo usa. Ogni affermazione
     viene dal codice, e docs/privacy.md dice da dove: chi cambia un cookie, un servizio esterno, i registri o le copie
     aggiorna questo testo e la data in crediti.ts. Si legge senza accesso in ogni installazione.
     Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later -->
<script setup lang="ts">
import { LINGUA, conLingua, tr } from '../lingua'
import { CREDITI as C, PRIVACY as P } from '../crediti'

const ITALIANO = conLingua('/privacy', 'it')
</script>

<template>
  <article class="informativa">
    <h1>{{ tr('Informativa sulla privacy') }}</h1>
    <p v-if="LINGUA !== 'it'" class="muted">{{ tr('Questa è una traduzione: fa fede il testo italiano.') }} <a :href="ITALIANO">{{ tr('Testo italiano') }}</a></p>
    <p>{{ tr('Questa pagina spiega quali dati personali tratta {0} quando lo si consulta o lo si usa con un account, ai sensi dell\'articolo 13 del Regolamento (UE) 2016/679 (GDPR). Riguarda chi usa il portale, non le persone medievali citate nelle fonti.', { 0: C.portale }) }}</p>

    <h2>{{ tr('Titolare del trattamento') }}</h2>
    <p>{{ tr('Il titolare è') }} <strong>{{ P.titolare }}</strong>{{ tr('. Per ogni domanda e per esercitare i propri diritti si scrive a') }}
      <a :href="`mailto:${P.contatto}`">{{ P.contatto }}</a>.</p>

    <h2>{{ tr('In breve') }}</h2>
    <ul>
      <li>{{ tr('Il portale non usa pubblicità, statistiche di visita né strumenti di profilazione.') }}</li>
      <li>{{ tr('I cookie sono solo tecnici, quindi non serve un consenso.') }}</li>
      <li>{{ tr('Quando si apre la mappa, il browser la scarica da OpenStreetMap.') }}</li>
    </ul>

    <h2>{{ tr('Quali dati, e perché') }}</h2>
    <h3>{{ tr('Chi consulta il portale') }}</h3>
    <p>{{ tr('Il portale tiene un registro delle richieste con data e ora, pagina o dato richiesto, esito, tipo di browser e pagina di provenienza, senza l\'indirizzo IP. L\'indirizzo IP serve a rispondere e a contare per un minuto le richieste e i tentativi di accesso, e per un\'ora i suggerimenti inviati, per fermare gli abusi; può comparire nei messaggi d\'errore del server. La base giuridica è il legittimo interesse a tenere il portale sicuro e funzionante (art. 6, par. 1, lett. f).') }}</p>
    <h3>{{ tr('Chi ha un account') }}</h3>
    <p>{{ tr('Gli account li crea un amministratore. Il portale conserva nome utente, password in forma cifrata non reversibile, date di creazione e dell\'ultimo accesso e, se indicati, nome e indirizzo email. Conserva anche ciò che si fa con l\'account: decisioni, proposte e segnalazioni con le loro motivazioni, lavori avviati, notifiche e preferenze. Il nome utente resta accanto alle decisioni e alle proposte, perché si sappia chi ha stabilito un dato, e può vederlo chi consulta quei dati. La base giuridica è la fornitura del servizio richiesto con l\'account (art. 6, par. 1, lett. b) e, per la storia delle decisioni, il legittimo interesse a documentare la ricerca (lett. f).') }}</p>
    <h3>{{ tr('Chi ha una chiave dell\'API') }}</h3>
    <p>{{ tr('Si conservano nome, indirizzo email e uso dichiarato di chi risponde della chiave, con le date di rilascio, scadenza, revoca e ultimo uso e il numero di richieste del giorno. Servono a fornire il servizio e a contattare il responsabile (art. 6, par. 1, lett. b).') }}</p>
    <h3>{{ tr('Chi invia un suggerimento') }}</h3>
    <p>{{ tr('Si conservano nome, cognome, indirizzo email, istituto di riferimento se indicato, testo e data. Li leggono solo gli amministratori, per valutare il suggerimento e rispondere; non si pubblicano. La base giuridica è il legittimo interesse a migliorare il portale con le osservazioni di chi lo usa (art. 6, par. 1, lett. f).') }}</p>
    <h3>{{ tr('Chi scrive un\'email') }}</h3>
    <p>{{ tr('L\'indirizzo e il contenuto del messaggio si usano per rispondere (art. 6, par. 1, lett. f).') }}</p>
    <p>{{ tr('Consultare le parti pubbliche non richiede di fornire dati oltre a quelli tecnici. Per avere un account o una chiave, o per inviare un suggerimento, servono quelli indicati qui sopra. Nessuna decisione che riguarda gli utenti è presa in modo automatizzato.') }}</p>

    <h2>{{ tr('Cookie e memoria del browser') }}</h2>
    <div class="scorri">
      <table>
        <thead><tr><th scope="col">{{ tr('Nome') }}</th><th scope="col">{{ tr('A che cosa serve') }}</th><th scope="col">{{ tr('Durata') }}</th></tr></thead>
        <tbody>
          <tr><td><code>csrftoken</code></td><td>{{ tr('Cookie che protegge l\'accesso e le modifiche da richieste inviate da altri siti') }}</td><td>{{ tr('un anno') }}</td></tr>
          <tr><td><code>sessionid</code></td><td>{{ tr('Cookie che mantiene l\'accesso; c\'è solo per chi entra con un account') }}</td><td>{{ tr('due settimane, o fino all\'uscita') }}</td></tr>
          <tr><td><code>msn-tema</code></td><td>{{ tr('Tema grafico, nella memoria del browser; non viene inviato al server') }}</td><td>{{ tr('finché non si cancella dal browser') }}</td></tr>
          <tr><td><code>msn-lingua</code></td><td>{{ tr('Lingua scelta dal menu, nella memoria del browser; non viene inviata al server') }}</td><td>{{ tr('finché non si cancella dal browser') }}</td></tr>
          <tr><td><code>msn-esplora</code></td><td>{{ tr('Spazio dato alle sezioni di Esplora e pannelli aperti o chiusi, nella memoria del browser, solo se li cambi; non viene inviato al server') }}</td><td>{{ tr('finché non si cancella dal browser') }}</td></tr>
        </tbody>
      </table>
    </div>
    <p>{{ tr('Il pannello riservato agli amministratori può usare un altro cookie tecnico,') }} <code>messages</code>{{ tr(', per mostrare l\'esito di un\'operazione.') }}</p>

    <h2>{{ tr('Servizi esterni') }}</h2>
    <ul>
      <li><strong>{{ tr('OpenStreetMap.') }}</strong> {{ tr('Quando si apre la mappa, il browser chiede le immagini ai server della OpenStreetMap Foundation, che ricevono l\'indirizzo IP, i dati del browser, l\'indirizzo del portale e la zona della mappa guardata. La fondazione ha sede nel Regno Unito e distribuisce le mappe con una rete di server in vari Paesi (') }}<a href="https://osmfoundation.org/wiki/Privacy_Policy">{{ tr('la sua informativa') }}</a>).</li>
      <li><strong>{{ tr('Archivi di ricerca.') }}</strong> {{ tr('È il server a interrogare Textor, Mezzogiorno medievale, Wikidata, GeoNames e gli altri archivi storici: a questi non arrivano dati di chi consulta il portale.') }}</li>
      <li><strong>{{ tr('Collegamenti.') }}</strong> {{ tr('I siti a cui il portale rimanda hanno le loro informative.') }}</li>
    </ul>
    <p>{{ tr('I caratteri tipografici sono inclusi nel portale e non si scaricano da altri siti.') }}</p>

    <h2>{{ tr('Chi può vedere i dati') }}</h2>
    <p>{{ tr('I dati sono accessibili a chi amministra il portale e, per quanto serve al servizio, ai fornitori tecnici: Aruba, per il server in Italia, e Google, quando le copie di sicurezza si conservano su Google Drive. Google può trattare dati anche fuori dallo Spazio economico europeo, con le garanzie previste dal capo V del GDPR. I dati non si vendono e non si cedono ad altri, salvo gli obblighi di legge.') }}</p>

    <h2>{{ tr('Per quanto tempo') }}</h2>
    <ul>
      <li><strong>{{ tr('Registro delle richieste:') }}</strong> {{ tr('senza indirizzi IP; si cancella quando il servizio che lo scrive viene ricreato, di solito a un aggiornamento del portale.') }}</li>
      <li><strong>{{ tr('Account:') }}</strong> {{ tr('finché l\'account esiste. Se viene eliminato, si eliminano anche le decisioni personali, le proposte, le segnalazioni e le notifiche; il nome utente può restare nella storia dei dati a cui ha contribuito.') }}</li>
      <li><strong>{{ tr('Notifiche:') }}</strong> {{ tr('di quelle già lette si tengono le 200 più recenti.') }}</li>
      <li><strong>{{ tr('Chiavi dell\'API:') }}</strong> {{ tr('finché un amministratore non le cancella, dopo la revoca o la scadenza.') }}</li>
      <li><strong>{{ tr('Suggerimenti:') }}</strong> {{ tr('finché servono a valutarli e a rispondere, poi li cancella un amministratore; si può chiederlo in ogni momento.') }}</li>
      <li><strong>{{ tr('Copie di sicurezza:') }}</strong> {{ tr('contengono anche gli account, le chiavi e i suggerimenti. Su Google Drive restano quelle degli ultimi 14 giorni e la prima di ogni mese per 12 mesi, poi altri 30 giorni nel cestino. Un dato cancellato dal portale può quindi restare nelle copie fino a quel termine.') }}</li>
    </ul>

    <h2>{{ tr('I propri diritti') }}</h2>
    <p>{{ tr('Si può chiedere di accedere ai propri dati, correggerli, cancellarli, limitarne l\'uso o riceverli in un formato riutilizzabile, e ci si può opporre ai trattamenti fondati sul legittimo interesse (articoli 15-22 del GDPR). Basta scrivere a') }} <a :href="`mailto:${P.contatto}`">{{ P.contatto }}</a>{{ tr('. Si può anche presentare un reclamo al') }}
      <a href="https://www.garanteprivacy.it">{{ tr('Garante per la protezione dei dati personali') }}</a>.</p>

    <p class="muted">{{ tr('Ultimo aggiornamento: {0}.', { 0: P.aggiornata }) }}</p>
  </article>
</template>

<style scoped>
.informativa { max-width: 70ch; margin: 0 auto; }
h3 { margin: 1rem 0 .2rem; font-size: 1rem; }
li { margin-bottom: .4rem; }
.scorri { overflow-x: auto; }
</style>
