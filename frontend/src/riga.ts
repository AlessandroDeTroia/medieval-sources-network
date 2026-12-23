// Dalle notifiche e dalle attività alla riga di cui parlano (REQ-UI-44): si apre la sezione, la riga si porta al centro
// dello schermo, prende il fuoco e resta evidenziata (stile «riga-cercata») finché l'indirizzo la nomina.
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
import { nextTick } from 'vue'
import type { Router } from 'vue-router'

/** Apre un collegamento interno; se si è già lì lo riapre, perché la riga torni in vista a ogni clic. */
export async function vaiAllaRiga(router: Router, collegamento: string) {
  const { path, query, hash, fullPath } = router.resolve(collegamento)
  const giaQui = router.currentRoute.value.fullPath === fullPath
  await router.push({ path, query, hash, ...(giaQui ? { force: true, replace: true } : {}) })
}

/** Porta in vista la riga con questo id e le dà il fuoco; dice se c'è. */
export async function mostraRiga(id: string): Promise<boolean> {
  await nextTick()
  const riga = document.getElementById(id)
  if (!riga) return false
  riga.scrollIntoView?.({ block: 'center' })
  riga.focus({ preventScroll: true })
  return true
}
