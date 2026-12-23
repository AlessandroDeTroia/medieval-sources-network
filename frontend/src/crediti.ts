// Crediti del portale, in un posto solo (REQ-NF-12): chi l'ha implementato, con chi e in quale progetto.
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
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

/** Come si cita il portale nel piè di pagina, sul modello di Textor (REQ-UI-48). */
export const CITAZIONE = {
  autori: 'Alessandro De Troia e Fulvio Delle Donne',
  ente: 'CESURA – Centro Europeo di Studi su Umanesimo e Rinascimento Aragonese',
  descrizione: "Portale per l'analisi delle reti sociali nelle fonti medievali, narrative e documentarie",
  url: 'https://network.cesura.info',
} as const

/** Il rilascio che si cita: versione e data sono quelle di CITATION.cff e di package.json (un test lo verifica). */
export const RILASCIO = { versione: '0.0.1', data: '2026-12-01' } as const

/** I crediti in una frase, per esportazioni, citazioni e testi senza collegamenti. */
export const CREDITI_TESTO = `${CREDITI.portale}, implementato da ${CREDITI.autore} (${CREDITI.email}, ORCID ${CREDITI.orcid}) `
  + `con la collaborazione del ${CREDITI.collaborazione} (${CREDITI.collaborazioneUrl}) nel contesto del progetto `
  + `${CREDITI.progetto} (${CREDITI.progettoUrl})`
