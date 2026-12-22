// Attese (REQ-UI-37): quali richieste al server sono in corso in un componente, per dirlo sull'elemento che aspetta
// (il pulsante premuto, il campo in cui si scrive, la tabella che si ricarica) e non in un punto generico della pagina.
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
//
//   const attesa = usaAttesa()
//   const salva = () => attesa.durante('salva', async () => { … })
//   <button :aria-busy="attesa.di('salva')" :disabled="attesa.qualcuna.value">Salva</button>
//
// L'aspetto lo dà style.css a partire da aria-busy: pulsanti e campi mostrano la rotellina da sé; un elenco o una tabella
// la mostra se il contenitore ha la classe «attende». Dove non c'è ancora niente da mostrare si usa Rotella.vue.
import { computed, reactive, ref } from 'vue'

type Chiave = string | number

export function usaAttesa() {
  // si contano, perché la stessa richiesta può ripartire prima che la precedente finisca
  const vive = reactive(new Map<Chiave, number>())
  const qualcuna = computed(() => vive.size > 0)
  /** È in corso la richiesta con questa chiave? */
  const di = (k: Chiave) => vive.has(k)
  /** Esegue la richiesta e la segna in corso finché non finisce, anche con un errore (che passa a chi chiama). */
  async function durante<T>(k: Chiave, fn: () => Promise<T>): Promise<T> {
    vive.set(k, (vive.get(k) ?? 0) + 1)
    try { return await fn() } finally {
      const n = (vive.get(k) ?? 1) - 1
      if (n > 0) vive.set(k, n); else vive.delete(k)
    }
  }
  return { di, durante, qualcuna }
}

/** Si sta aprendo un'altra pagina (codice della vista e sessione): lo imposta il router, lo mostra App.vue. */
export const navigando = ref(false)
