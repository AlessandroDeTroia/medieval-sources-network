// Le schede di qualità di corpus e reti (REQ-QUA-09): dai numeri del server alle sezioni che la pagina mostra e che si
// scaricano come testo. La scheda di un corpus segue le datasheets (Gebru et al. 2021, doi:10.1145/3458723; per il
// patrimonio culturale Alkemade et al. 2023, doi:10.5334/johd.124), quella di una rete le network cards (Bagrow, Ahn 2022,
// doi:10.1007/s41109-022-00514-7). Una fonte sola per la pagina e per il file: dicono sempre la stessa cosa.
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
import type { IndicatoreAggregato, SchedaQualita } from './api'
import { CITAZIONE_TESTO, CREDITI, CREDITI_TESTO } from './crediti'
import { CERTEZZA, PROVENIENZA, SCHEMA_ID, TIPI_ENTITA } from './etichette'
import { licenza, numero } from './fonti'
import { LOCALE, decimali, percento, tr } from './lingua'

/** Una casella: testo, con un collegamento, un livello da colorare o l'edizione da aprire nel lettore. */
export interface Casella { testo: string; url?: string; livello?: string; versione?: number }
export type Blocco =
  | { tipo: 'testo'; testo: string }
  | { tipo: 'voci'; righe: [string, string][] }
  | { tipo: 'elenco'; voci: string[] }
  | { tipo: 'tabella'; nome: string; colonne: string[]; righe: Casella[][] }
export interface Sezione { id: string; titolo: string; blocchi: Blocco[] }

const c = (testo: string, altro: Omit<Casella, 'testo'> = {}): Casella => ({ testo, ...altro })
/** «12 su 30 (40%)»; senza niente da contare, un trattino. */
export const quota = (parte: number, tutto: number) => tutto ? tr('{0} su {1} ({2})', { 0: numero(parte), 1: numero(tutto), 2: percento(parte / tutto) }) : '–'
const giorno = (iso: string) => new Date(`${iso}T12:00:00`).toLocaleDateString(LOCALE, { dateStyle: 'long' })
export const anni = (dal: number | null, al: number | null) => dal === null && al === null ? '–' : dal === al ? String(dal) : `${dal ?? '…'}–${al ?? '…'}`

// ------------------------------------------------------------------ indicatori
/** Il nome di ogni indicatore; uno nuovo, che qui non c'è ancora, porta quello del server. */
const INDICATORI: Record<string, string> = {
  tracciabilita: tr('Menzioni con il rimando al passo'), integrita: tr('Riferimenti validi'), persone_identificate: tr('Persone identificate'),
  luoghi_identificati: tr('Luoghi identificati'), copertura_profilo: tr('Elementi attesi presenti nell\'edizione'),
  precisione_moduli: tr('Precisione dei moduli'), errori_fonte: tr('Errori della fonte'), anomalie_alte_per_mille: tr('Anomalie gravi ogni 1.000 menzioni'),
  duplicati_sospetti: tr('Duplicati sospetti'), conformita_schema: tr('Conformità allo schema'), ritardo_giorni: tr('Ritardo sulla fonte (giorni)'),
  decisioni_riviste: tr('Decisioni riviste'), metadati_fair: tr('Metadati essenziali (DOI, licenza, versione)'),
}
export const nomeIndicatore = (r: { code: string; label: string }) => INDICATORI[r.code] ?? r.label
export const valore = (r: Pick<IndicatoreAggregato, 'unita'>, v: number | null | undefined) =>
  v === null || v === undefined ? '–' : r.unita === 'ratio' ? percento(v) : v.toLocaleString(LOCALE, { maximumFractionDigits: 2 })
const LIVELLI: Record<string, string> = {
  ok: tr('a posto'), attenzione: tr('attenzione'), critico: tr('critico'), informativo: tr('informativo'), 'non misurato': tr('non misurato'),
}
export const nomeLivello = (l: string) => LIVELLI[l] ?? l

/** Gli indicatori misurati in almeno un'edizione; quelli mai misurati si nominano a parte, perché non passino per buoni. */
export function indicatori(righe: IndicatoreAggregato[], edizioni: number): Blocco[] {
  const misurati = righe.filter(r => r.misurate), mai = righe.filter(r => !r.misurate)
  const conLivello = misurati.some(r => r.livello)
  const piu = edizioni > 1
  return [
    { tipo: 'tabella', nome: tr('Indicatori di qualità'),
      colonne: [tr('Indicatore'), piu ? tr('Media pesata') : tr('Valore'), ...(conLivello ? [tr('Livello')] : []), ...(piu ? [tr('Edizione più debole'), tr('Edizioni misurate')] : [])],
      righe: misurati.map(r => [
        c(nomeIndicatore(r)), c(valore(r, r.media)), ...(conLivello ? [c(nomeLivello(r.livello ?? ''), { livello: r.livello })] : []),
        ...(piu ? [r.misurate > 1 && r.peggiore?.valore === r.media ? c(tr('tutte uguali')) : r.peggiore ? c(`${r.peggiore.titolo}: ${valore(r, r.peggiore.valore)}`, { versione: r.peggiore.id }) : c('–'), c(tr('{0} su {1}', { 0: r.misurate, 1: r.misurate + r.non_misurate }))] : []),
      ]) },
    ...(piu ? [{ tipo: 'testo' as const, testo: tr('Nella media ogni edizione pesa per ciò che l\'indicatore conta. Accanto c\'è l\'edizione con il valore peggiore, perché una media buona può nasconderla.') }] : []),
    ...(mai.length ? [{ tipo: 'testo' as const, testo: tr('Non ancora misurati: {0}.', { 0: mai.map(nomeIndicatore).join(', ') }) }] : []),
  ]
}

// ------------------------------------------------------------------ parti comuni
function contenuto(s: SchedaQualita): Sezione[] {
  const i = s.insieme
  const piu = s.edizioni.length > 1
  const tipi = (s.tipi_documento ?? []).map(t => `${tr(t.tipo)} ${numero(t.n)}`).join(', ')
  const righe: [string, string][] = [
    [tr('Edizioni'), numero(s.edizioni.length)],
    [tr('Documenti'), numero(i.documenti)],
    [tr('Periodo dei documenti'), anni(i.dal, i.al)],
    [tr('Documenti datati'), quota(i.datati, i.documenti)],
    ...(tipi ? [[tr('Tipi di documento'), s.altri_tipi ? tr('{0} e altri {1}', { 0: tipi, 1: s.altri_tipi }) : tipi] as [string, string]] : []),
    [tr('Menzioni'), numero(i.menzioni)],
    [tr('Persone'), numero(i.persone.schede)], [tr('Luoghi'), numero(i.luoghi.schede)], [tr('Gruppi e istituzioni'), numero(i.gruppi.schede)],
  ]
  const sezioni: Sezione[] = [{ id: 'contenuto', titolo: tr('Che cosa contiene'), blocchi: [
    { tipo: 'voci', righe },
    { tipo: 'testo', testo: tr('Persone, luoghi e gruppi sono schede distinte: le schede unite contano una volta sola, anche se citate in più edizioni.') }] }]
  if (piu) sezioni.push({ id: 'insieme', titolo: tr('Quanto le edizioni stanno insieme'), blocchi: [
    { tipo: 'voci', righe: [
      [tr('Persone citate in più edizioni'), quota(i.persone.in_piu_edizioni, i.persone.schede)],
      [tr('Luoghi citati in più edizioni'), quota(i.luoghi.in_piu_edizioni, i.luoghi.schede)],
      [tr('Persone citate una volta sola'), quota(i.persone.citate_una_volta, i.persone.schede)],
      [tr('Menzioni che vengono dall\'edizione maggiore'), i.quota_edizione_maggiore === null ? '–' : percento(i.quota_edizione_maggiore)]] },
    { tipo: 'testo', testo: tr('Se una sola edizione dà gran parte delle menzioni, le reti dell\'insieme descrivono soprattutto quella.') }] })
  return sezioni
}

function marcatura(s: SchedaQualita): Sezione {
  const i = s.insieme
  const archivi = Object.entries(i.archivi).map(([k, n]) => `${SCHEMA_ID[k] ?? k} ${numero(n)}`).join(', ')
  return { id: 'marcatura', titolo: tr('Come sono stati riconosciuti persone e luoghi'), blocchi: [
    { tipo: 'voci', righe: [
      [tr('Da dove vengono le menzioni'), Object.entries(i.provenienza).sort((a, b) => b[1] - a[1]).map(([k, n]) => `${PROVENIENZA[k] ?? k} ${percento(n / i.menzioni)}`).join(', ') || '–'],
      [tr('Certezza delle menzioni'), Object.entries(i.certezza).filter(([, n]) => n).map(([k, n]) => `${CERTEZZA[k] ?? k} ${percento(n / i.menzioni)}`).join(', ') || '–'],
      ...(i.riviste === undefined ? [] : [[tr('Menzioni riviste da uno studioso'), quota(i.riviste, i.menzioni)] as [string, string]]),
      [tr('Persone collegate a un archivio di autorità'), quota(i.persone.identificate, i.persone.schede)],
      [tr('Luoghi collegati a un archivio di autorità'), quota(i.luoghi.identificate, i.luoghi.schede)],
      [tr('Luoghi con coordinate'), quota(i.luoghi.con_coordinate ?? 0, i.luoghi.schede)],
      ...(archivi ? [[tr('Archivi di autorità'), archivi] as [string, string]] : []),
    ] }] }
}

function qualita(s: SchedaQualita): Sezione {
  const r = s.revisione
  const blocchi = indicatori(s.indicatori, s.edizioni.length)
  if (r) blocchi.push({ tipo: 'voci', righe: [
    [tr('Esito delle edizioni'), Object.entries(r.esiti).map(([k, n]) => `${tr(k)} ${numero(n)}`).join(', ')],
    [tr('Versioni nuove in attesa di una decisione'), numero(r.trattenute)],
    [tr('Anomalie da rivedere'), anomalieDaRivedere(r.anomalie)], [tr('Anomalie riviste'), quota(r.anomalie.riviste, r.anomalie.totale)]] })
  return { id: 'qualita', titolo: s.genere === 'rete' ? tr('Qualità delle edizioni da cui viene') : tr('Qualità'), blocchi }
}
const GRAVITA: Record<string, string> = { alta: tr('gravi'), media: tr('medie'), bassa: tr('lievi'), info: tr('informative') }
export function anomalieDaRivedere(a: { da_rivedere: Record<string, number> }): string {
  const voci = Object.entries(a.da_rivedere)
  return voci.length ? `${numero(voci.reduce((t, [, n]) => t + n, 0))} (${voci.map(([k, n]) => `${GRAVITA[k] ?? k} ${numero(n)}`).join(', ')})` : '0'
}

const CONTROLLI: Record<string, string> = {
  doi: tr('Ha un DOI'), descrizione: tr('Dichiara titolo, curatori e data'), indirizzo: tr('Si raggiunge da un indirizzo web'),
  autorita: tr('Rimanda ad archivi di autorità'), licenza: tr('Dichiara una licenza'), licenza_aperta: tr('La licenza permette di ridistribuire il testo'),
  versione: tr('Dichiara la versione'), schema: tr('Il file rispetta lo schema che dichiara'),
}
const MANCANTI = 3
function fair(s: SchedaQualita): Sezione {
  const chi = (m: { titolo: string }[]) => m.length > MANCANTI ? tr('{0} e altre {1}', { 0: m.slice(0, MANCANTI).map(x => x.titolo).join('; '), 1: m.length - MANCANTI }) : m.map(x => x.titolo).join('; ') || '–'
  return { id: 'fair', titolo: tr('Principi FAIR'), blocchi: [
    { tipo: 'tabella', nome: tr('Controlli FAIR sulle edizioni'), colonne: [tr('Controllo'), tr('Principio'), tr('Edizioni'), tr('Mancano')],
      righe: s.fair.map(f => [c(CONTROLLI[f.codice] ?? f.codice), c(f.principio),
        c(tr('{0} su {1}', { 0: f.soddisfatto, 1: f.totale }) + (f.non_verificabile ? ` ${tr('({0} non verificabili)', { 0: f.non_verificabile })}` : '')), c(chi(f.mancano))]) },
    { tipo: 'testo', testo: tr('Un controllo per volta e nessun punteggio unico: così si vede che cosa manca e a quale edizione. Non si giudica ciò che dipende dall\'archivio che conserva ogni edizione, come la durata dei metadati (A2).') }] }
}

function limiti(s: SchedaQualita): Sezione {
  const rete = s.genere === 'rete'
  return { id: 'limiti', titolo: tr('Limiti'), blocchi: [{ tipo: 'elenco', voci: [
    tr('Un\'assenza non prova nulla: chi non compare può mancare dai documenti conservati, dalle edizioni o dal riconoscimento dei nomi.'),
    tr('La co-presenza dice chi è citato con chi, non che rapporto c\'era: va verificata nel testo.'),
    ...(rete ? [tr('Al centro sta anche chi ha lasciato più documenti: confronta le misure con la documentazione accanto alla rete, in Esplora.')] : []),
    ...(rete && s.edizioni.some(e => e.tipo === 'narrativa') ? [tr('Nelle cronache i legami sono quelli che racconta l\'autore.')] : []),
    ...(rete && s.nodi?.inferite ? [tr('Una parte dei nodi si regge su menzioni dedotte da un modulo ({0}).', { 0: percento(s.nodi.inferite / s.nodi.menzioni) })] : []),
    tr('Due omonimi possono essere la stessa persona, e una scheda può riunirne due: prima di contare, controlla le schede non identificate.'),
    tr('Le differenze tra periodi e luoghi dipendono anche da quanti documenti ne restano.'),
  ] }, { tipo: 'testo', testo: tr('I dati riguardano persone del medioevo. Di persone viventi ci sono solo i nomi di chi ha curato le edizioni.') }] }
}

function edizioni(s: SchedaQualita): Sezione {
  return { id: 'edizioni', titolo: tr('Edizioni, versioni e licenze'), blocchi: [
    { tipo: 'tabella', nome: tr('Edizioni, versioni e licenze'),
      colonne: [tr('Edizione'), tr('Curatori'), tr('Periodo'), tr('Documenti'), tr('Licenza'), tr('Versione'), 'DOI', tr('Impronta')],
      righe: s.edizioni.map(e => {
        const l = licenza(e.licenza)
        return [c(e.titolo, { versione: e.id }), c(e.curatori || '–'), c(anni(e.dal, e.al)), c(numero(e.documenti)), c(l.nome || tr('non dichiarata'), l.url ? { url: l.url } : {}),
          c(e.versione || '–'), c(e.doi || '–', e.doi ? { url: `https://doi.org/${e.doi}` } : {}), c(e.sha256.slice(0, 12))]
      }) },
    { tipo: 'testo', testo: tr('Ogni edizione resta sotto la sua licenza e dei suoi curatori. Schede, menzioni e reti ricavate dal portale sono CC BY-NC-SA 4.0.') }] }
}

function manutenzione(s: SchedaQualita, origine: string): Sezione {
  return { id: 'citazione', titolo: tr('Aggiornamenti e citazione'), blocchi: [
    { tipo: 'voci', righe: [
      [tr('Scheda del'), giorno(s.creata)], [tr('Indirizzo'), origine + s.indirizzo], [tr('Impronta'), s.impronta],
      [tr('Citazione del portale'), CITAZIONE_TESTO], [tr('Per segnalare un errore'), CREDITI.email]] },
    { tipo: 'testo', testo: s.rete
      ? tr('La rete salvata non cambia più: resta sulle versioni indicate qui sopra.')
      : tr('I numeri seguono le versioni in uso e le decisioni di chi rivede i dati. Se cambiano, cambia anche l\'impronta: citala con la data.') }] }
}

// ------------------------------------------------------------------ rete
const UNITA: Record<string, string> = { sentence: tr('nella stessa frase'), paragraph: tr('nello stesso paragrafo'), document: tr('nello stesso documento') }
function rete(s: SchedaQualita): Sezione[] {
  const k = s.costruzione!, x = s.struttura!, n = s.nodi!, f = k.filtri
  const troppo = (nome: string, v: string | null) => v ?? (x.non_calcolate.includes(nome) ? tr('non calcolata: rete troppo grande') : '–')
  const accesi = f.livelli?.accesi?.length ?? 0
  const ristrette = Object.values(f.livelli?.relazioni ?? {}).map(x => x.tipo.replace(/-/g, ' '))     // REQ-MOD-05
  const piu = s.ridotta
  return [
    { id: 'rete', titolo: tr('Come è fatta la rete'), blocchi: [{ tipo: 'voci', righe: [
      [tr('Tipo di rete'), tr('non orientata, con pesi')],
      [tr('I nodi sono'), k.tipi.map(t => TIPI_ENTITA[t] ?? t).join(', ')],
      [tr('Un legame vuol dire'), accesi && f.livelli?.copresenza === false ? tr('uniti da una relazione dichiarata') : accesi ? tr('citati insieme {0}, o uniti da una relazione dichiarata', { 0: UNITA[k.unita] ?? k.unita }) : tr('citati insieme {0}', { 0: UNITA[k.unita] ?? k.unita })],
      ...(accesi && ristrette.length ? [[tr('Relazioni ristrette a'), ristrette.join(', ')] as [string, string]] : []),
      [tr('Il peso dice'), accesi ? tr('quante volte, con il peso scelto per ogni relazione') : f.dal != null || f.al != null ? tr('quante volte, contando ogni documento per la parte della sua data che cade nel periodo') : tr('quante volte')],
      [tr('Periodo'), f.dal != null || f.al != null ? anni(f.dal ?? null, f.al ?? null) : tr('tutto')],
      ...(s.persone?.length ? [[tr('Attorno a'), s.persone.join(', ')] as [string, string]] : []),
      [tr('Menzioni dedotte da un modulo'), k.inferenze ? tr('comprese') : tr('escluse')],
      ...(k.vista_personale ? [[tr('Vista'), tr('con le decisioni personali di chi l\'ha calcolata')] as [string, string]] : []),
      ...(s.esclusi?.documenti_non_datati ? [[tr('Fuori perché senza data'), tr('{0} documenti', { 0: numero(s.esclusi.documenti_non_datati) })] as [string, string]] : []),
      ...(s.calcolata ? [[tr('Calcolata il'), giorno(s.calcolata)] as [string, string]] : []),
      [tr('Impronta della rete'), k.sha256]] }] },
    { id: 'struttura', titolo: tr('Struttura'), blocchi: [
      ...(piu ? [{ tipo: 'testo' as const, testo: tr('Le misure valgono per la rete mostrata: i {0} nodi più legati su {1}, con {2} legami su {3}.', { 0: numero(piu.nodi), 1: numero(piu.nodi_totali), 2: numero(piu.archi), 3: numero(piu.archi_totali) }) }] : []),
      { tipo: 'voci', righe: [
        [tr('Nodi'), numero(x.nodi)], [tr('Legami'), numero(x.archi)], [tr('Nodi senza legami'), quota(x.senza_legami, x.nodi)],
        [tr('Legami per nodo'), x.grado ? tr('{0} in media, da {1} a {2}', { 0: x.grado.media.toLocaleString(LOCALE), 1: numero(x.grado.min), 2: numero(x.grado.max) }) : '–'],
        [tr('Densità'), x.densita === null ? '–' : decimali(x.densita, 4)],
        [tr('Coesione locale (clustering medio)'), troppo('coesione', x.coesione === null ? null : decimali(x.coesione, 3))],
        [tr('Parti separate'), numero(x.componenti)], [tr('Nella parte maggiore'), quota(x.componente_maggiore, x.nodi)],
        [tr('Distanza massima nella parte maggiore (diametro)'), troppo('diametro', x.diametro === null ? null : numero(x.diametro))],
        [tr('Assortatività di grado'), x.assortativita === null ? '–' : decimali(x.assortativita, 3)]] }] },
    { id: 'nodi', titolo: tr('Chi sono i nodi'), blocchi: [{ tipo: 'voci', righe: [
      ...Object.entries(n.per_tipo).map(([t, q]) => [(TIPI_ENTITA[t] ?? t).replace(/^./, m => m.toUpperCase()), numero(q)] as [string, string]),
      [tr('Collegati a un archivio di autorità'), quota(n.identificati, x.nodi)],
      [tr('Menzioni nella rete'), numero(n.menzioni)], [tr('di cui dedotte da un modulo'), quota(n.inferite, n.menzioni)]] }] },
  ]
}

// ------------------------------------------------------------------ la scheda
export function titolo(s: Pick<SchedaQualita, 'genere' | 'ambito'>): string {
  if (s.ambito.nome) return s.ambito.nome
  return s.genere === 'rete' ? tr('Rete di Esplora') : s.ambito.tipo === 'portale' ? tr('Tutto il portale') : tr('Fonti scelte')
}
export function sezioni(s: SchedaQualita, origine = ''): Sezione[] {
  const scopo: Sezione = { id: 'scopo', titolo: tr('A che cosa serve'), blocchi: [
    ...(s.ambito.descrizione ? [{ tipo: 'testo' as const, testo: s.ambito.descrizione }] : []),
    { tipo: 'testo', testo: tr('A cercare persone, luoghi e gruppi nelle edizioni digitali di fonti medievali e a studiarne i legami. Non è un campione del passato: contiene ciò che si è conservato, che qualcuno ha edito e che il portale ha importato.') }] }
  const fine = [qualita(s), fair(s), limiti(s), edizioni(s), manutenzione(s, origine)]
  return s.genere === 'rete' ? [...rete(s), ...fine] : [scopo, ...contenuto(s), marcatura(s), ...fine]
}

/** La stessa scheda in Markdown, da scaricare o da allegare a un articolo e a un deposito di dati. */
export function markdown(s: SchedaQualita, origine = ''): string {
  const pulita = (t: string) => t.replace(/\s+/g, ' ').replace(/[\\|]/g, '\\$&').trim()
  const casella = (x: Casella) => x.url ? `[${pulita(x.testo)}](${x.url})` : pulita(x.testo)
  const blocco = (b: Blocco): string => b.tipo === 'testo' ? b.testo
    : b.tipo === 'elenco' ? b.voci.map(v => `- ${v}`).join('\n')
      : b.tipo === 'voci' ? b.righe.map(([k, v]) => `- **${k}:** ${v}`).join('\n')
        : [b.colonne.map(pulita), b.colonne.map(() => '---'), ...b.righe.map(r => r.map(casella))].map(r => `| ${r.join(' | ')} |`).join('\n')
  return [`# ${tr('Scheda di qualità: {0}', { 0: titolo(s) })}`, ...sezioni(s, origine).flatMap(z => [`## ${z.titolo}`, ...z.blocchi.map(blocco)]), '---', CREDITI_TESTO].join('\n\n') + '\n'
}
