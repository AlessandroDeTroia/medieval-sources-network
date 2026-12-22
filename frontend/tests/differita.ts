/** Una risposta del server che arriva quando lo decide il test: serve a guardare la pagina mentre aspetta (REQ-UI-37). */
export function sospesa<T>() {
  let risolvi!: (v: T) => void, rifiuta!: (e: Error) => void
  const promessa = new Promise<T>((a, b) => { risolvi = a; rifiuta = b })
  return { promessa, risolvi, rifiuta }
}
