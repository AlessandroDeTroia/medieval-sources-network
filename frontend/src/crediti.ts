// Crediti del portale, in un posto solo (REQ-NF-12): chi l'ha implementato, con chi e in quale progetto.
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
import { LOCALE, tr } from './lingua'
export const CREDITI = {
  portale: 'Medieval Sources Network',
  autore: 'Alessandro De Troia',
  nome: 'Alessandro',
  cognome: 'De Troia',
  email: 'alessandrodetroia@gmail.com',
  orcid: '0009-0004-0661-6516',
  orcidUrl: 'https://orcid.org/0009-0004-0661-6516',
  collaborazione: 'prof. Fulvio Delle Donne',
  collaborazioneUrl: 'https://www.fulviodelledonne.it',
  progetto: 'CESURA',
  progettoUrl: 'https://www.cesura.info',
} as const

/** Gli autori con cui si cita il portale, nell'ordine: gli stessi di CITATION.cff (un test lo verifica). */
export const AUTORI = [
  { nome: CREDITI.nome, cognome: CREDITI.cognome },
  { nome: 'Fulvio', cognome: 'Delle Donne' },
] as const

/** Come si cita il portale nella pagina «Come citare», sul modello di Textor (REQ-UI-48). */
export const CITAZIONE = {
  autori: AUTORI.map(a => `${a.nome} ${a.cognome}`).join(` ${tr('e')} `),
  ente: tr('CESURA – Centro Europeo di Studi su Umanesimo e Rinascimento Aragonese'),
  descrizione: tr('Portale per l\'analisi delle reti sociali nelle fonti medievali, narrative e documentarie'),
  url: 'https://network.cesura.info',
} as const

/** Chi risponde dei dati personali di chi usa il portale (REQ-UI-51; scelta del 23 dicembre 2026). «aggiornata» è la data
 *  del testo in PrivacyView.vue: va cambiata con lui. */
export const PRIVACY = {
  titolare: CREDITI.autore,
  contatto: CREDITI.email,
  aggiornata: new Date('2026-12-23T12:00:00').toLocaleDateString(LOCALE, { dateStyle: 'long' }),
} as const

/** Il rilascio che si cita: versione e data sono quelle di CITATION.cff e di package.json (un test lo verifica). */
export const RILASCIO = { versione: '0.5.0', data: '2026-12-23' } as const

/** Il DOI di quel rilascio, assegnato da Zenodo dopo la pubblicazione: per un rilascio nuovo resta vuoto finché non c'è,
 *  e le citazioni ne fanno a meno. Quello di tutte le versioni è in CITATION.cff. */
export const DOI: string = 'https://doi.org/10.5281/zenodo.25577767'
/** La versione con il suo DOI, come si scrive nelle citazioni. */
export const VERSIONE_CITATA = tr('versione {0}{1}', { 0: RILASCIO.versione, 1: DOI && `, ${DOI}` })

/** La citazione del portale in una riga, da copiare (REQ-UI-55): le stesse parole della pagina «Come citare». */
export const CITAZIONE_TESTO = tr('{0}. {1}, ideato e realizzato per {2} da {3}, {VERSIONE_CITATA}, {5}', { 0: CREDITI.portale, 1: CITAZIONE.descrizione, 2: CITAZIONE.ente, 3: CITAZIONE.autori, VERSIONE_CITATA, 5: CITAZIONE.url })

/** I crediti in una frase, per esportazioni, citazioni e testi senza collegamenti. */
export const CREDITI_TESTO = tr('{0}, implementato da {1} ({2}, ORCID {3}) con la collaborazione del {4} ({5}) nel contesto del progetto {6} ({7})', { 0: CREDITI.portale, 1: CREDITI.autore, 2: CREDITI.email, 3: CREDITI.orcid, 4: CREDITI.collaborazione, 5: CREDITI.collaborazioneUrl, 6: CREDITI.progetto, 7: CREDITI.progettoUrl })

/** I progetti a cui il portale è legato, nella pagina «Il progetto» (REQ-UI-49): testi ricavati dai loro siti. */
export const PROGETTI_COLLEGATI = [
  {
    nome: 'CESURA', url: 'https://www.cesura.info', sottotitolo: tr('Centro Europeo di Studi su Umanesimo e Rinascimento Aragonese'),
    descrizione: tr('Associazione senza scopo di lucro, costituita nel 2017, che promuove convegni, seminari, progetti di ricerca e pubblicazioni sull\'Umanesimo, sul Rinascimento e sul Regno di Napoli in età aragonese.'),
    legame: tr('Medieval Sources Network nasce nel suo contesto ed è realizzato per il Centro.'),
  },
  {
    nome: 'Textor', url: 'https://www.cesura.info/textor/', sottotitolo: tr('Edizioni digitali di CESURA'),
    descrizione: tr('Ambiente per pubblicare edizioni critiche digitali di testi medievali e umanistici in TEI-XML, ideato da Fulvio Delle Donne: testo, traduzione, apparato, commento e manoscritti si leggono affiancati.'),
    legame: tr('Da Textor il portale legge soprattutto le cronache. A sua volta la ricerca integrata di Textor interroga le persone e i passi di Medieval Sources Network.'),
  },
  {
    nome: 'Mezzogiorno medievale', url: 'https://mezzogiornomedievale.unina.it/', sottotitolo: tr('Sistema informativo a cura di Roberto Delle Donne'),
    descrizione: tr('Raccoglie e rende interrogabile la documentazione sulla storia del Mezzogiorno d\'Italia dal secolo VIII al XVI, a partire dalle edizioni che ricostruiscono i documenti angioini distrutti nel 1943.'),
    legame: tr('Da qui vengono i documenti: registri, codici diplomatici, cartulari, con date e luoghi già normalizzati.'),
  },
  {
    nome: 'Gens Capitanatae APS', url: 'https://www.genscapitanatae.it', sottotitolo: tr('Associazione di promozione sociale di Lucera'),
    descrizione: tr('Associazione culturale senza scopo di lucro, costituita nel 2022, che studia e ricostruisce la storia medievale della Capitanata, in particolare il Duecento svevo, con rievocazioni, convegni, mostre e incontri. Si occupa anche di umanistica digitale.'),
    legame: tr('Collabora a Medieval Sources Network.'),
  },
] as const
