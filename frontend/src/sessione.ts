// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
// Stato della sessione: chi è collegato e se il portale è riservato (installazioni di prova).
import { computed, ref } from 'vue'
import { STATIC, csrf, get, post } from './api'

export interface Sessione {
  autenticato: boolean
  utente: string | null
  amministratore: boolean
  accesso_riservato: boolean
  /** sezioni aperte a chi non ha fatto l'accesso quando il portale è riservato (REQ-NF-14, REQ-NF-23) */
  sezioni_pubbliche?: string[]
}

const ANONIMA: Sessione = { autenticato: false, utente: null, amministratore: false, accesso_riservato: false }

export const sessione = ref<Sessione>({ ...ANONIMA })

/** Visitatore di un portale riservato che consulta una sezione aperta a tutti (REQ-NF-14, REQ-NF-23): legge e cerca,
 *  senza collegamenti alle sezioni riservate, senza comandi e senza ciò che riguarda la revisione. */
export const visitatore = computed(() => !STATIC && sessione.value.accesso_riservato && !sessione.value.autenticato)
const SEMPRE_APERTE = ['privacy', 'note-legali', 'come-citare', 'suggerimenti']
/** Le pagine che si aprono con la sezione a cui appartengono (REQ-NF-23): la scheda con le schede, il lettore e la qualità dei dati con le fonti. */
const SEZIONE_DI: Record<string, string> = { scheda: 'schede', lettore: 'fonti', qualita: 'fonti' }
/** La sezione si apre anche senza accesso. «Il progetto» (REQ-UI-49) non legge dati: si apre insieme a qualunque
 *  sezione pubblica, e resta chiusa nelle installazioni di prova del tutto riservate. Le pagine del piè di
 *  pagina (REQ-UI-51, REQ-UI-52) si leggono sempre: riguardano anche chi arriva alla sola pagina di accesso. */
export function sezionePubblica(s: Sessione, nome: string): boolean {
  if (SEMPRE_APERTE.includes(nome)) return true
  const aperte = s.sezioni_pubbliche ?? []
  return !s.accesso_riservato || s.autenticato || aperte.includes(SEZIONE_DI[nome] ?? nome) || (nome === 'progetto' && aperte.length > 0)
}
/** Chi sta leggendo può aprire questa pagina? Dove non può, al posto del collegamento si mostra il solo testo. */
export const aperta = (nome: string): boolean => STATIC || sezionePubblica(sessione.value, nome)
let caricata: Promise<Sessione> | null = null

/** Legge lo stato dal server (una volta; `forza` per rileggerlo; una lettura fallita si ripete alla richiesta
 *  successiva). Nella versione dimostrativa non c'è sessione. */
export function caricaSessione(forza = false): Promise<Sessione> {
  if (STATIC) return Promise.resolve(sessione.value)
  if (!caricata || forza) {
    const lettura: Promise<Sessione> = get<Sessione>('sessione/')
      .then(s => (sessione.value = s))
      .catch(() => {
        if (caricata === lettura) caricata = null
        return sessione.value
      })
    caricata = lettura
  }
  return caricata
}

export async function accedi(utente: string, password: string): Promise<Sessione> {
  // l'accesso vuole il cookie CSRF, che arriva con la lettura della sessione: in un browser senza cookie, o dove
  // è stato cancellato dopo, la si aspetta o la si ripete. Una lettura ancora in corso non deve finire dopo
  // l'accesso, perché rimetterebbe lo stato di prima.
  await caricaSessione()
  if (!csrf()) await caricaSessione(true)
  sessione.value = await post<Sessione>('sessione/accedi/', { utente, password })
  caricata = Promise.resolve(sessione.value)
  return sessione.value
}

export async function esci(): Promise<Sessione> {
  sessione.value = await post<Sessione>('sessione/esci/', {})
  caricata = Promise.resolve(sessione.value)
  return sessione.value
}

/** Per i test: torna allo stato iniziale. */
export function azzeraSessione() {
  sessione.value = { ...ANONIMA }
  caricata = null
}
