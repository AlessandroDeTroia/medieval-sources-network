// Logica del banco di lavoro di Esplora: domande, letture, connessione comune, «senza…», persone e luoghi,
// matrice, cronologia (REQ-UI-12, 16, 17; REQ-ANA-22, 25; REQ-CMP-01, 10).
import { describe, expect, it } from 'vitest'
import type * as api from '../src/api'
import type { GraphData } from '../src/api'
import {
  Cronologia, breve, connessioneComune, effettoSenza, legamiPersonaLuogo, lettura, luoghiDi, matrice, matriceAmmessa,
  misuraDellaDomanda, personeDi, senzaNodo, vistaDaIndirizzo, vistaEffettiva, vistaInIndirizzo,
  COPRESENZA_LUOGO, descriviTipi, luoghiInVista, luoghiPerTipo, personePerTipo, tipoPrincipale,
} from '../src/esplora'
import * as d from './dati'

// Una stella attorno ad A (1), un ponte B (2) verso un secondo gruppo C, D, E (3, 4, 5), e F isolato (6).
const rete: GraphData = {
  sha256: 'x',
  nodes: [[1, 'Arrigo di Sicilia', 9, 'person', 0], [2, 'Bonifacio', 4, 'person', 0], [3, 'Corrado', 3, 'person', 0],
    [4, 'Dino', 2, 'person', 0], [5, 'Enrico', 2, 'person', 0], [6, 'Filippo', 1, 'person', 0], [7, 'Gualtiero', 1, 'person', 0]],
  edges: [[1, 2, 2], [1, 6, 1], [1, 7, 1], [2, 3, 1], [3, 4, 3], [3, 5, 1], [4, 5, 1]],
  measures: {
    1: { grado: 3, forza: 4, betweenness: 0.5, comunita: 0 }, 2: { grado: 2, forza: 3, betweenness: 0.6, comunita: 0 },
    3: { grado: 3, forza: 5, betweenness: 0.4, comunita: 1 }, 4: { grado: 2, forza: 4, betweenness: 0, comunita: 1 },
    5: { grado: 2, forza: 2, betweenness: 0, comunita: 1 }, 6: { grado: 1, forza: 1, betweenness: 0, comunita: 0 },
    7: { grado: 1, forza: 1, betweenness: 0, comunita: 0 },
  },
}
const ctx = { unita: 'sentence', persone: true }

describe('Domande, viste e indirizzo', () => {
  it('REQ-UI-12 la matrice nella base solo con «Quali gruppi»; la vista non ammessa ricade su rete e mappa', () => {
    expect(matriceAmmessa('base', 'centro')).toBe(false)
    expect(matriceAmmessa('base', 'gruppi')).toBe(true)
    expect(matriceAmmessa('avanzata', 'centro')).toBe(true)
    expect(vistaEffettiva('matrice', 'base', 'ponte')).toBe('insieme')
    expect(vistaEffettiva('matrice', 'avanzata', 'ponte')).toBe('matrice')
    expect(vistaEffettiva('mappa', 'base', 'ponte')).toBe('mappa')
  })
  it('REQ-UI-14 nella base la misura dei nodi la decide la domanda', () => {
    expect(misuraDellaDomanda('ponte')).toBe('ponte')
    expect(misuraDellaDomanda('tempo')).toBe('grado')
    expect(misuraDellaDomanda('centro')).toBe('grado')
  })
  it('REQ-ANA-11 modalità, domanda e vista nell\'indirizzo, solo se diverse dal predefinito (REQ-UI-56: rete e mappa)', () => {
    expect(vistaDaIndirizzo({})).toEqual({ modo: 'base', domanda: 'centro', mostra: 'insieme', tipiLuogo: null, reteLuoghi: null })
    expect(vistaDaIndirizzo({ domanda: 'dove' })).toEqual({ modo: 'base', domanda: 'dove', mostra: 'insieme', tipiLuogo: null, reteLuoghi: null })
    expect(vistaDaIndirizzo({ modo: ['avanzata'], domanda: 'xx', mostra: 'yy' })).toEqual({ modo: 'avanzata', domanda: 'centro', mostra: 'insieme', tipiLuogo: null, reteLuoghi: null })
    expect(vistaDaIndirizzo({ mostra: 'grafo' }).mostra).toBe('grafo')
    expect(vistaInIndirizzo({ modo: 'base', domanda: 'centro', mostra: 'insieme', tipiLuogo: null, reteLuoghi: null })).toEqual({})
    expect(vistaInIndirizzo({ modo: 'base', domanda: 'centro', mostra: 'grafo', tipiLuogo: null, reteLuoghi: null })).toEqual({ mostra: 'grafo' })
    expect(vistaInIndirizzo({ modo: 'avanzata', domanda: 'dove', mostra: 'insieme', tipiLuogo: null, reteLuoghi: null })).toEqual({ modo: 'avanzata', domanda: 'dove' })
    expect(vistaInIndirizzo({ modo: 'base', domanda: 'dove', mostra: 'grafo', tipiLuogo: null, reteLuoghi: null })).toEqual({ domanda: 'dove', mostra: 'grafo' })
    // REQ-UI-15 tipi di legame persona–luogo accesi sulla mappa; un valore estraneo si scarta
    expect(vistaDaIndirizzo({ tipiluogo: 'ufficio-in,presenza,<x>' }).tipiLuogo).toEqual(['ufficio-in', 'presenza'])
    expect(vistaDaIndirizzo({ tipiluogo: '' }).tipiLuogo).toEqual([])
    expect(vistaInIndirizzo({ modo: 'base', domanda: 'dove', mostra: 'insieme', tipiLuogo: ['copresenza'], reteLuoghi: null })).toEqual({ domanda: 'dove', tipiluogo: 'copresenza' })
    // la rete tra luoghi (REQ-ANA-04): automatica o con la soglia scelta; un valore senza senso la lascia spenta
    expect(['auto', '5', '0', '-1', 'x', ''].map(r => vistaDaIndirizzo({ reteluoghi: r }).reteLuoghi)).toEqual(['auto', 5, null, null, null, null])
    expect(vistaInIndirizzo({ modo: 'base', domanda: 'dove', mostra: 'insieme', tipiLuogo: null, reteLuoghi: 5 })).toEqual({ domanda: 'dove', reteluoghi: '5' })
  })
  it('nome breve per le etichette strette', () => {
    expect(breve('Manfredi di Svevia')).toBe('Manfredi')
    expect(breve('Pietro de Bellomonte')).toBe('Pietro')
    expect(breve('Galvano Lancia')).toBe('Galvano Lancia')
  })
})

/** La lettura con le sole parole delle frasi; su che cosa poggiano si prova in prove.test.ts. */
const leggiTesti = (...a: Parameters<typeof lettura>) => { const l = lettura(...a); return { ...l, frasi: l.frasi.map(f => f.testo) } }

describe('Letture in parole (REQ-CMP-02, REQ-CMP-10)', () => {
  it('REQ-ANA-15 REQ-ANA-16 REQ-CMP-10 «Relazioni»: stati, relazioni dei livelli accesi che coincidono o no con la co-presenza', () => {
    const leggi = (relazioni: Parameters<typeof lettura>[2]['relazioni'], persone = true) => leggiTesti('legami', rete, { ...ctx, persone, relazioni })
    expect(leggi(null).frasi).toEqual(['Raccolgo le relazioni dichiarate nell\'ambito…'])
    expect(leggi('carico').frasi).toEqual(['Raccolgo le relazioni dichiarate nell\'ambito…'])
    expect(leggi('spenti').frasi[0]).toBe('Nessun livello delle relazioni è acceso: accendi parentela, uffici o signorie in «Legami», il pannello sul disegno della rete.')
    expect(leggi('assenti').frasi[0]).toMatch(/^La versione dimostrativa non contiene/)
    const l = (a: number, b: number, strati: Record<string, number> = { parentela: 1 }) =>
      ({ a, b, strati, tipi: ['x'], origini: { fonte: 1 }, certezze: ['high'], validato: true })
    const livelli = { parentela: 'parentela e matrimonio', feudale: 'feudale' }
    const amb = (archi: ReturnType<typeof l>[], coppie: Record<string, number>, copresenza = true) =>
      ({ archi, livelli, accesi: Object.keys(coppie), copresenza, coppie })
    // tutte le coppie legate compaiono anche insieme; una relazione lega chi non è disegnato
    const tutte = leggi(amb([l(1, 2, { copresenza: 2, parentela: 1 }), l(3, 4, { copresenza: 1, feudale: 1 }), l(1, 99)], { parentela: 2, feudale: 1 }))
    expect(tutte.titolo).toBe('Che relazioni dichiarano le fonti')
    expect(tutte.frasi).toEqual([
      'Le fonti dichiarano 2 relazioni tra 4 persone della rete: 1 parentela e matrimonio, 1 feudale. Un\'altra lega persone o luoghi non disegnati.',
      'Tutte le coppie legate compaiono anche nella stessa frase.'])
    expect(tutte.primi.map(p => p.label)).toEqual(['Arrigo di Sicilia', 'Bonifacio', 'Corrado', 'Dino'])
    // nessuna compare insieme, e più di una fuori dalla rete
    const nessuna = leggi(amb([l(1, 5), l(6, 7), l(1, 98), l(2, 99)], { parentela: 4 }), false)
    expect(nessuna.frasi[0]).toBe('Le fonti dichiarano 2 relazioni tra 4 nodi della rete: 2 parentela e matrimonio. Altre 2 legano persone o luoghi non disegnati.')
    expect(nessuna.frasi[1]).toBe('Nessuna coppia legata compare nella stessa frase: la sola co-presenza non vedrebbe queste relazioni.')
    expect(nessuna.titoloPrimi).toBe('I nodi con più relazioni dichiarate')
    // parte sì e parte no; una coppia in due livelli conta per entrambi
    const parte = leggi(amb([l(1, 2, { copresenza: 1, parentela: 1, feudale: 1 }), l(1, 5), l(6, 7), l(3, 4, { copresenza: 3, parentela: 2 })], { parentela: 4, feudale: 1 }))
    expect(parte.frasi[0]).toBe('Le fonti dichiarano 4 relazioni tra 7 persone della rete: 4 parentela e matrimonio, 1 feudale.')
    expect(parte.frasi[1]).toBe('2 su 4 (50%) compaiono anche nella stessa frase; le altre 2 sono legate senza essere citate insieme: la sola co-presenza non le vedrebbe.')
    expect(parte.primi[0]).toEqual({ id: 1, label: 'Arrigo di Sicilia', valore: '2 relazioni: parentela e matrimonio, feudale' })
    // co-presenza spenta: niente confronto con il testo
    expect(leggi(amb([l(1, 2)], { parentela: 1 }, false)).frasi[1]).toMatch(/^La co-presenza è spenta: la rete e le sue misure seguono solo/)
    // relazioni solo fuori dalla rete disegnata, o nessuna nei livelli accesi
    expect(leggi(amb([l(97, 98), l(98, 99)], { parentela: 2 }), false).frasi)
      .toEqual(['Nell\'ambito ci sono 2 relazioni dichiarate, ma nessuna tra i nodi disegnati: legano persone o luoghi che questa rete non mostra.'])
    expect(leggi(amb([], { parentela: 0 })).frasi[0]).toMatch(/^Le fonti dell'ambito non dichiarano relazioni/)
  })

  it('REQ-ANA-15 con i livelli accesi il legame non è solo la citazione insieme', () => {
    expect(leggiTesti('centro', rete, { ...ctx, legami: 'entrambi' }).frasi[0]).toContain('compare nella stessa frase o in una relazione dichiarata con 3 persone')
    expect(leggiTesti('centro', rete, { ...ctx, legami: 'relazioni' }).frasi[0]).toContain('compare in una relazione dichiarata con 3 persone')
  })

  it('chi sta al centro: il primo per legami, centro condiviso o netto', () => {
    const l = leggiTesti('centro', rete, ctx)
    expect(l.titolo).toBe('Chi sta al centro')
    expect(l.frasi[0]).toBe('Al centro c\'è Arrigo di Sicilia: compare nella stessa frase con 3 persone, il 50% di quelle con almeno un legame.')
    expect(l.frasi[1]).toBe('Il primo non stacca gli altri: seguono Corrado (3), Bonifacio (2).')
    expect(l.primi.slice(0, 2).map(p => [p.label, p.valore])).toEqual([['Arrigo di Sicilia', '3 persone'], ['Corrado', '3 persone']])
    const stella: GraphData = { ...rete, nodes: rete.nodes.slice(0, 6), edges: [[1, 2, 1], [1, 3, 1], [1, 4, 1], [1, 5, 1], [1, 6, 1]] }
    expect(leggiTesti('centro', stella, { ...ctx, unita: 'document', persone: false }).frasi)
      .toEqual(['Al centro c\'è Arrigo di Sicilia: compare nello stesso documento con 5 nodi, il 100% di quelli con almeno un legame.',
        'Il primo stacca gli altri: il secondo è Bonifacio (1).'])
  })
  it('REQ-ANA-36 chi fa da ponte: chi unisce i gruppi accanto al centro, e il centro a parte', () => {
    const l = leggiTesti('ponte', rete, ctx)
    expect(l.frasi[0]).toBe('Il primo ponte tra gruppi è Bonifacio: con 2 legami mette in contatto 2 gruppi e sta a un passo da Corrado. '
      + 'Una coppia di persone di gruppi diversi si raggiunge in due passi solo da lì.')
    expect(l.frasi).toContain('Bonifacio è anche la prima porta verso il centro: 1 persona arriva a un nodo centrale, in due passi, solo da lì.')
    expect(l.frasi).toContain("Il nodo centrale (Corrado) resta fuori dall'elenco: collega molti perché ha molti legami.")
    expect(l.primi).toEqual([{ id: 2, label: 'Bonifacio', valore: '2 gruppi · a un passo da Corrado' }])
  })
  it('quali gruppi: comunità e parti separate', () => {
    const l = leggiTesti('gruppi', rete, ctx)
    expect(l.frasi[0]).toBe('Si distinguono 2 gruppi di persone citate più spesso insieme. Il maggiore (4) ruota attorno a Arrigo di Sicilia; il secondo (3) attorno a Corrado.')
    expect(l.frasi[1]).toBe('Tutte le persone sono collegate tra loro, direttamente o per tramite.')
    const spezzata = { ...rete, edges: rete.edges.filter(([a, b]) => !(a === 2 && b === 3)) }
    expect(leggiTesti('gruppi', spezzata, ctx).frasi[1]).toContain('La rete ha 2 parti non collegate tra loro: la maggiore ne raccoglie 4')
    expect(l.primi[0].valore).toBe('gruppo 1, 4 persone')
  })
  it('che cosa cambia nel tempo: date, periodo e persone scelte; senza date lo dice', () => {
    const e = d.esplorazione({ persona_nel_tempo: [{ anno: 1250, menzioni: 1 }, { anno: 1266, menzioni: 4 }] })
    const l = leggiTesti('tempo', rete, { ...ctx, esplorazione: e, dal: 1260, al: null, scelte: [11] })
    expect(l.frasi[0]).toBe('4 documenti datati tra il 1250 e il 1270; l\'anno con più documenti è il 1250 (2). 1 documento non ha data.')
    expect(l.frasi[1]).toBe('Nel periodo 1260–… al centro c\'è Arrigo di Sicilia, con 3 persone.')
    expect(l.frasi[2]).toBe('Le menzioni della persona scelta vanno dal 1250 al 1266, con il massimo nel 1266.')
    expect(leggiTesti('tempo', rete, { ...ctx, esplorazione: e }).frasi[1]).toMatch(/^Tocca un anno/)
    expect(leggiTesti('tempo', { ...rete, edges: [] }, { ...ctx, esplorazione: e, al: 1250 }).frasi[1]).toBe('Nel periodo …–1250 non ci sono legami.')
    const senza = d.esplorazione()
    senza.disponibili = { ...senza.disponibili, anni: null, linea_del_tempo: [] }
    expect(leggiTesti('tempo', rete, { ...ctx, esplorazione: senza }).frasi[0]).toMatch(/^Le fonti scelte non hanno documenti datati/)
  })
  it('dove: luoghi più citati e portata del legame; senza coordinate lo dice', () => {
    const e = d.esplorazione({ luoghi: [{ id: 21, label: 'Lucera', lat: 41, lon: 15, weight: 2 }, { id: 22, label: 'Napoli', lat: 40, lon: 14, weight: 5 }] })
    const l = leggiTesti('dove', rete, { ...ctx, esplorazione: e })
    expect(l.frasi[0]).toBe('I luoghi più citati sono Napoli, Lucera.')
    expect(l.frasi[1]).toBe('Il legame tra persona e luogo qui è la citazione nella stessa frase: non dice che la persona vi sia stata.')
    expect(l.primi).toEqual([{ id: 22, label: 'Napoli', valore: '5 menzioni', luogo: true }, { id: 21, label: 'Lucera', valore: '2 menzioni', luogo: true }])
    expect(leggiTesti('dove', rete, { ...ctx, esplorazione: d.esplorazione({ luoghi: [] }) }).frasi[0]).toMatch(/^Nessun luogo dell'ambito ha coordinate/)
    // REQ-UI-15 con altri tipi di legame: si dice quali, con quante coppie, e che il dato esterno è esterno
    const tipi: api.TipoLegameLuogo[] = [
      { codice: 'ufficio-in', etichetta: 'ha un ufficio in', significato: 's', origine: 'fonte', coppie: 2 },
      { codice: 'signore-di', etichetta: 'è signore di', significato: 's', origine: 'fonte', coppie: 0 },
      { codice: 'presenza', etichetta: 'presenza (Regesta Imperii)', significato: 's', origine: 'esterno', coppie: 1 }]
    const conTipi = leggiTesti('dove', rete, { ...ctx, esplorazione: { ...e, legami_luoghi: { tipi, legami: [], totale: 3, luoghi: [], senza_coordinate: 0, fuori: {}, persone: {} } } })
    expect(conTipi.frasi[1]).toBe('Oltre alla citazione nella stessa frase, che non dice che la persona vi sia stata, le fonti scelte legano persone e '
      + 'luoghi con ha un ufficio in (2 coppie), presenza (Regesta Imperii) (1 coppia, dato esterno): sulla mappa ogni tipo ha il suo colore '
      + 'e il suo significato, e si accende dalla legenda.')
  })
  it('REQ-UI-63 quali luoghi contano: persone legate, luoghi uniti, chi è legato a più luoghi', () => {
    const e = d.esplorazione({ luoghi: [{ id: 21, label: 'Lucera', lat: 41, lon: 15, weight: 2 }, { id: 22, label: 'Napoli', lat: 40, lon: 14, weight: 5 }] })
    const nome = (id: number) => id === 21 ? 'Lucera' : 'Napoli'
    const leggi = (persone: [number, number][], n: number, luoghi = 2) => leggiTesti('dove', rete, { ...ctx, esplorazione: e,
      luoghi: { persone: new Map(persone), legami: [[21, 22, n]], nome, chi: [{ id: 1, label: 'Arrigo di Sicilia', luoghi }] } })
    const l = leggi([[21, 4], [22, 3]], 2)
    expect(l.frasi.slice(0, 3)).toEqual(['Il luogo legato a più persone è Lucera: 4 persone. Il più citato è invece Napoli, con 5 menzioni.',
      'I due luoghi più uniti sono Lucera e Napoli: 2 persone legate a entrambi.', 'Legami con più luoghi: Arrigo di Sicilia (2).'])
    expect(l.primi[0]).toEqual({ id: 21, label: 'Lucera', valore: '4 persone', luogo: true })
    const m = leggi([[21, 1], [22, 3]], 1, 1)
    expect(m.frasi.slice(0, 2)).toEqual(['Il luogo legato a più persone è Napoli: 3 persone. È anche il più citato.', 'Nessuna coppia di luoghi ha più di una persona in comune.'])
    expect(m.frasi[2]).toMatch(/^Il legame tra persona e luogo/)
  })
  it('rete vuota', () => {
    expect(leggiTesti('centro', { ...rete, edges: [] }, ctx).frasi).toEqual(['Nessun legame visibile con le scelte attuali.'])
  })
})

describe('Strutture per le domande', () => {
  it('REQ-ANA-25 connessione comune: chi compare con tutte le persone scelte', () => {
    expect(connessioneComune(rete, [2, 4])).toEqual([3])
    expect(connessioneComune(rete, [6, 7])).toEqual([1])
    expect(connessioneComune(rete, [1, 4])).toEqual([])
    expect(connessioneComune(rete, [1])).toEqual([])
    expect(connessioneComune(rete, [1, 99])).toEqual([])
  })
  it('«che cosa succede senza…»: parti separate e isolati, i dati non cambiano', () => {
    expect(senzaNodo(rete, null)).toBe(rete)
    expect(senzaNodo(rete, 99)).toBe(rete)
    expect(senzaNodo(rete, 2).edges).toHaveLength(5)
    expect(effettoSenza(rete, 2)).toEqual({ prima: { parti: 1, maggiore: 7 }, dopo: { parti: 2, maggiore: 3 }, isolati: 0 })
    expect(effettoSenza(rete, 1)).toEqual({ prima: { parti: 1, maggiore: 7 }, dopo: { parti: 1, maggiore: 4 }, isolati: 2 })
    expect(rete.edges).toHaveLength(7)
  })
  it('REQ-ANA-22 legami persona–luogo dalla rete a due tipi di nodi', () => {
    const due: GraphData = { sha256: '', measures: {},
      nodes: [[1, 'A', 1, 'person', 0], [2, 'B', 1, 'person', 0], [21, 'Lucera', 1, 'place', 0], [22, 'Napoli', 1, 'place', 0]],
      edges: [[1, 21, 2], [22, 1, 1], [2, 21, 3], [1, 2, 4], [21, 22, 1]] }
    const l = legamiPersonaLuogo(due)
    expect(l).toEqual([[1, 21, 2], [1, 22, 1], [2, 21, 3]])
    expect(legamiPersonaLuogo(null)).toEqual([])
    expect([...luoghiDi(l, [1])]).toEqual([[21, 2], [22, 1]])
    expect([...luoghiDi(l, [1, 2])]).toEqual([[21, 5], [22, 1]])
    expect([...personeDi(l, 21)]).toEqual([[2, 3], [1, 2]])
  })
  it('REQ-UI-12 matrice: le più collegate, nell\'ordine scelto, con quante su quante', () => {
    const g = matrice(rete, 'gruppo', 4)
    expect(g.mostrate).toBe(4)
    expect(g.totale).toBe(7)
    expect(g.righe.map(r => r.label)).toEqual(['Arrigo di Sicilia', 'Bonifacio', 'Corrado', 'Dino'])
    expect(g.celle[0]).toEqual([0, 2, 0, 0])
    expect(matrice(rete, 'nome', 3).righe.map(r => r.label)).toEqual(['Arrigo di Sicilia', 'Bonifacio', 'Corrado'])
    expect(matrice(rete, 'grado').righe.map(r => r.id).slice(0, 2)).toEqual([1, 3])
  })
})

describe('Cronologia dei passi (REQ-UI-17)', () => {
  it('indietro e avanti; un passo nuovo cancella il futuro; i doppioni non si registrano', () => {
    const c = new Cronologia<number>(3)
    expect(c.indietro(0)).toBeNull()
    expect(c.avanti(0)).toBeNull()
    c.registra(1); c.registra(1); c.registra(2)
    expect(c.storia).toEqual([1, 2])
    expect(c.indietro(3)).toBe(2)
    expect(c.futuro).toEqual([3])
    expect(c.avanti(2)).toBe(3)
    c.indietro(3)
    c.registra(9)
    expect(c.futuro).toEqual([])
    c.registra(10); c.registra(11)
    expect(c.storia).toEqual([9, 10, 11])          // al massimo tre passi
  })
})

describe('Tipi di legame persona–luogo (REQ-ARR-23, REQ-UI-15)', () => {
  const pl: [number, number, number][] = [[1, 10, 3], [1, 11, 1], [2, 10, 2]]
  const tip: api.LegameLuogo[] = [[1, 11, 'ufficio-in', 2, 2, ['f1']], [1, 12, 'origine-da', 1, 0, ['f2']], [2, 10, 'presenza', 4, 0, ['e1']]]
  it('REQ-ARR-23 luoghi e persone per tipo, solo con i tipi accesi; prima chi dice più della co-presenza', () => {
    const tutti = new Set(['copresenza', 'ufficio-in', 'origine-da', 'presenza'])
    const l = luoghiPerTipo(pl, tip, [1], tutti)
    expect([...l.keys()]).toEqual([11, 12, 10])
    expect(Object.fromEntries(l.get(11)!)).toEqual({ copresenza: 1, 'ufficio-in': 2 })
    expect([...luoghiPerTipo(pl, tip, [1], new Set(['copresenza'])).keys()]).toEqual([10, 11])
    expect([...luoghiPerTipo(pl, tip, [1, 2], new Set()).keys()]).toEqual([])
    const p = personePerTipo(pl, tip, 10, tutti)
    expect([...p.keys()]).toEqual([2, 1])
    expect(Object.fromEntries(p.get(2)!)).toEqual({ copresenza: 2, presenza: 4 })
  })
  it('REQ-ANA-33 luoghi sulla mappa: tutto l\'ambito, le persone in vista, i soli tipi accesi', () => {
    const l = (id: number, weight?: number) => ({ id, label: `L${id}`, lat: 41, lon: 15, ...(weight ? { weight } : {}) })
    const citati = [l(1, 9), l(2, 4)], coordinate = [l(1), l(2), l(3)]
    const pl: [number, number, number][] = [[10, 1, 2], [11, 2, 1]]
    const tip: api.LegameLuogo[] = [[10, 3, 'ufficio-in', 2, 0, []], [12, 3, 'origine-da', 1, 0, []], [10, 4, 'ufficio-in', 1, 0, []]]
    const tutti = new Set([COPRESENZA_LUOGO, 'ufficio-in', 'origine-da'])
    const pesi = (...a: Parameters<typeof luoghiInVista>) => luoghiInVista(...a).map(x => [x.id, x.weight])
    expect(pesi(citati, coordinate, pl, tip, tutti, null, true)).toEqual([[1, 9], [2, 4], [3, 3]])     // il 4 non ha coordinate
    expect(pesi(citati, coordinate, pl, tip, tutti, new Set([11]), true)).toEqual([[1, 9], [2, 4]])    // ego: niente uffici d'altri
    expect(pesi(citati, coordinate, pl, tip, tutti, new Set([10]), false)).toEqual([[1, 2], [3, 2]])   // filtri del disegno
    expect(pesi(citati, coordinate, pl, tip, new Set(['origine-da']), null, false)).toEqual([[3, 1]])
    expect(pesi(citati, coordinate, pl, tip, new Set(), null, false)).toEqual([])
  })

  it('REQ-UI-15 il tipo che dà il colore e la descrizione, dal più forte', () => {
    expect(tipoPrincipale(new Map([['copresenza', 5], ['origine-da', 1], ['ufficio-in', 1]]))).toBe('ufficio-in')
    expect(tipoPrincipale(new Map([['ufficio-in', 5], ['possesso-di', 2], ['presenza-in', 1]]))).toBe('presenza-in')
    expect(tipoPrincipale(new Map([['origine-da', 5], ['possesso-di', 1]]))).toBe('possesso-di')
    expect(tipoPrincipale(new Map([['copresenza', 5], ['nuovo-tipo', 1]]))).toBe('nuovo-tipo')
    expect(tipoPrincipale(new Map([['copresenza', 5]]))).toBe('copresenza')
    const t = new Map([['copresenza', 3], ['origine-da', 1], ['presenza', 2]])
    expect(descriviTipi(t, { presenza: 'presenza', 'origine-da': 'è detto «de»' }, n => `in ${n} frasi`)).toBe('presenza (2) · è detto «de» · in 3 frasi')
  })
})
