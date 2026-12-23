// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
// Prima il vocabolario della lingua dell'indirizzo, poi il resto: gli altri moduli traducono anche le loro costanti
// mentre si caricano (REQ-UI-57, lingua.ts). In italiano non c'è niente da caricare.
import { caricaLingua, versoLaRicordata } from './lingua'

const altrove = versoLaRicordata()
if (altrove) window.location.replace(altrove)
else void caricaLingua().then(() => import('./avvio'))
