// Collegamenti fuori dal portale: sempre in una nuova finestra, così chi consulta non perde la pagina (REQ-UI-46).
// Una regola sola per tutta l'interfaccia, anche per i collegamenti scritti da librerie (attribuzioni della mappa) e per
// quelli futuri: il collegamento si prepara nel momento in cui lo si usa.
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later

/** Un indirizzo http(s) di un altro sito; posta, ancore, pagine ed esportazioni del portale no. */
export function esterno(href: string, qui: string = window.location.href): boolean {
  try {
    const u = new URL(href, qui)
    return /^https?:$/.test(u.protocol) && u.origin !== new URL(qui).origin
  } catch { return false }
}

function prepara(e: Event) {
  const a = e.target instanceof Element ? e.target.closest<HTMLAnchorElement>('a[href]') : null
  if (!a || !esterno(a.href)) return
  a.target = '_blank'
  a.relList.add('noopener')
}

/** In cattura, prima di chi ferma la propagazione (la mappa); anche Invio su un collegamento è un clic. */
export function apriFuoriGliEsterni(doc: Document = document): () => void {
  doc.addEventListener('click', prepara, true)
  return () => doc.removeEventListener('click', prepara, true)
}
