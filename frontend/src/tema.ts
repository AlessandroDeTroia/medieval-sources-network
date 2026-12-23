// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
// Temi tipografici dell'interfaccia: caratteri liberi (SIL Open Font License) inclusi nel portale,
// nessun servizio esterno. Il tema scelto resta nel browser di chi consulta.
import { tr } from './lingua'
import { ref } from 'vue'

// solo alfabeto latino ed esteso (lingue romanze, latino medievale, nomi tedeschi e slavi): file più leggeri
import '@fontsource/alegreya-sans/latin-400.css'
import '@fontsource/alegreya-sans/latin-ext-400.css'
import '@fontsource/alegreya-sans/latin-400-italic.css'
import '@fontsource/alegreya-sans/latin-ext-400-italic.css'
import '@fontsource/alegreya-sans/latin-500.css'
import '@fontsource/alegreya-sans/latin-ext-500.css'
import '@fontsource/alegreya-sans/latin-700.css'
import '@fontsource/alegreya-sans/latin-ext-700.css'
import '@fontsource/alegreya-sans-sc/latin-500.css'
import '@fontsource/alegreya-sans-sc/latin-ext-500.css'
import '@fontsource/alegreya-sans-sc/latin-700.css'
import '@fontsource/alegreya-sans-sc/latin-ext-700.css'
import '@fontsource/atkinson-hyperlegible-next/latin-400.css'
import '@fontsource/atkinson-hyperlegible-next/latin-ext-400.css'
import '@fontsource/atkinson-hyperlegible-next/latin-400-italic.css'
import '@fontsource/atkinson-hyperlegible-next/latin-ext-400-italic.css'
import '@fontsource/atkinson-hyperlegible-next/latin-700.css'
import '@fontsource/atkinson-hyperlegible-next/latin-ext-700.css'
import '@fontsource/source-sans-3/latin-400.css'
import '@fontsource/source-sans-3/latin-ext-400.css'
import '@fontsource/source-sans-3/latin-400-italic.css'
import '@fontsource/source-sans-3/latin-ext-400-italic.css'
import '@fontsource/source-sans-3/latin-600.css'
import '@fontsource/source-sans-3/latin-ext-600.css'
import '@fontsource/ibm-plex-mono/latin-400.css'
import '@fontsource/ibm-plex-mono/latin-ext-400.css'

export const TEMI = [
  { id: 'rubrica', nome: tr('Rubrica'), descrizione: tr('Alegreya Sans; titoli in maiuscoletto rubricati') },
  { id: 'leggibile', nome: tr('Leggibile'), descrizione: tr('Atkinson Hyperlegible Next, corpo grande, collegamenti sottolineati') },
  { id: 'notturno', nome: tr('Notturno'), descrizione: tr('Fondo scuro, Source Sans 3') },
  { id: 'classico', nome: tr('Classico'), descrizione: tr('Georgia per i titoli, caratteri di sistema') },
] as const
export type Tema = (typeof TEMI)[number]['id']

const KEY = 'msn-tema'
const isTema = (v: unknown): v is Tema => TEMI.some(t => t.id === v)

/** Tema iniziale: quello scelto in precedenza; altrimenti Notturno se il sistema chiede colori scuri. */
export function temaIniziale(): Tema {
  try {
    const saved = localStorage.getItem(KEY)
    if (isTema(saved)) return saved
  } catch { /* archivio del browser non disponibile */ }
  try {
    if (window.matchMedia?.('(prefers-color-scheme: dark)').matches) return 'notturno'
  } catch { /* nessuna media query */ }
  return 'rubrica'
}

export const tema = ref<Tema>(temaIniziale())

export function applicaTema(t: Tema) {
  tema.value = t
  document.documentElement.dataset.tema = t
  try { localStorage.setItem(KEY, t) } catch { /* resta per questa visita */ }
}

/** Valore di una variabile CSS del tema in uso, con un ripiego quando manca (test, vecchi browser). */
export function cssVar(name: string, fallback: string): string {
  const v = getComputedStyle(document.documentElement).getPropertyValue(name).trim()
  return v || fallback
}
