// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
// Stato della sessione: chi è collegato e se il portale è riservato (installazioni di prova).
import { ref } from 'vue'
import { STATIC, get, post } from './api'

export interface Sessione {
  autenticato: boolean
  utente: string | null
  amministratore: boolean
  accesso_riservato: boolean
}

const ANONIMA: Sessione = { autenticato: false, utente: null, amministratore: false, accesso_riservato: false }

export const sessione = ref<Sessione>({ ...ANONIMA })
let caricata: Promise<Sessione> | null = null

/** Legge lo stato dal server (una volta; `forza` per rileggerlo). Nella versione dimostrativa non c'è sessione. */
export function caricaSessione(forza = false): Promise<Sessione> {
  if (STATIC) return Promise.resolve(sessione.value)
  if (!caricata || forza) {
    caricata = get<Sessione>('sessione/')
      .then(s => (sessione.value = s))
      .catch(() => sessione.value)
  }
  return caricata
}

export async function accedi(utente: string, password: string): Promise<Sessione> {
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
