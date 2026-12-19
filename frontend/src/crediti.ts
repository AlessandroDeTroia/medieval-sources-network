// Crediti del portale, in un posto solo (REQ-NF-12): chi l'ha implementato, con chi e in quale progetto.
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
export const CREDITI = {
  portale: 'Medieval Sources Network',
  autore: 'Alessandro De Troia',
  email: 'alessandrodetroia@gmail.com',
  orcid: '0009-0004-0661-6516',
  orcidUrl: 'https://orcid.org/0009-0004-0661-6516',
  collaborazione: 'prof. Fulvio Delle Donne',
  collaborazioneUrl: 'https://www.fulviodelledonne.it',
  progetto: 'CESURA',
  progettoUrl: 'https://cesura.info',
} as const

/** I crediti in una frase, per esportazioni, citazioni e testi senza collegamenti. */
export const CREDITI_TESTO = `${CREDITI.portale}, implementato da ${CREDITI.autore} (${CREDITI.email}, ORCID ${CREDITI.orcid}) `
  + `con la collaborazione del ${CREDITI.collaborazione} (${CREDITI.collaborazioneUrl}) nel contesto del progetto `
  + `${CREDITI.progetto} (${CREDITI.progettoUrl})`
