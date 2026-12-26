// I nomi sul grafo di Esplora: dove si scrivono e quanto sono grandi (REQ-UI-66).
import { describe, expect, it } from 'vitest'
import { corpoNomi, disponiNomi, type Cerchio, type NomeDaPorre, type Riquadro } from '../src/nomi'

const tela = { larghezza: 800, altezza: 500 }
const nome = (id: string, x: number, y: number, extra: Partial<NomeDaPorre> = {}): NomeDaPorre => ({ id, x, y, r: 5, larghezza: 100, altezza: 18, ...extra })
const nodo = (n: NomeDaPorre): Cerchio => ({ id: n.id, x: n.x, y: n.y, r: n.r })
const siToccano = (a: Riquadro, b: Riquadro) => a.x < b.x + b.larghezza && b.x < a.x + a.larghezza && a.y < b.y + b.altezza && b.y < a.y + a.altezza
const copre = (q: Riquadro, c: Cerchio) => Math.hypot(c.x - Math.max(q.x, Math.min(c.x, q.x + q.larghezza)), c.y - Math.max(q.y, Math.min(c.y, q.y + q.altezza))) < c.r * .75

describe('Nomi del grafo', () => {
  it('REQ-UI-66 in una rete fitta nessun nome ne copre un altro, né un nodo o un comando', () => {
    let seme = 7
    const caso = () => { seme = (seme * 16807) % 2147483647; return seme / 2147483647 }
    const nomi = Array.from({ length: 250 }, (_, i) => nome(String(i), caso() * 800, caso() * 500))
    const nodi = nomi.map(nodo), comando = { x: 650, y: 0, larghezza: 150, altezza: 50 }
    const posti = disponiNomi(nomi, nodi, tela, { occupati: [comando] })
    expect(posti.length).toBeGreaterThan(5)
    posti.forEach((p, i) => {
      expect(posti.slice(i + 1).some(q => siToccano(p, q))).toBe(false)
      expect(siToccano(p, comando)).toBe(false)
      expect(nodi.some(c => c.id !== p.id && copre(p, c))).toBe(false)
      expect(p.x >= 0 && p.y >= 0 && p.x + p.larghezza <= 800 && p.y + p.altezza <= 500).toBe(true)
    })
  })

  it('REQ-UI-66 il nome sta a destra se c\'è posto, altrimenti cambia lato; al bordo resta dentro il riquadro', () => {
    const a = nome('a', 300, 200)
    expect(disponiNomi([a], [nodo(a)], tela)[0].lato).toBe(0)
    expect(disponiNomi([a], [nodo(a), { id: 'b', x: 340, y: 200, r: 6 }], tela)[0].lato).toBe(1)
    expect(disponiNomi([nome('c', 780, 200)], [], tela)[0].lato).toBe(1)
    expect(disponiNomi([nome('fuori', -20, 200)], [], tela)).toEqual([])
  })

  it('REQ-UI-66 chi conta di più sceglie per primo; circondato, si legge solo chi deve leggersi sempre', () => {
    const folla: Cerchio[] = []
    for (let x = 150; x <= 450; x += 12) for (let y = 100; y <= 300; y += 12) folla.push({ id: `${x},${y}`, x, y, r: 5 })
    expect(disponiNomi([nome('a', 300, 200)], folla, tela)).toEqual([])
    expect(disponiNomi([nome('a', 300, 200, { sempre: true })], folla, tela)).toHaveLength(1)
    // nemmeno lui, però, copre un nodo in risalto
    expect(disponiNomi([nome('a', 300, 200, { sempre: true })], folla.map(c => ({ ...c, risalto: true })), tela)).toEqual([])
    // nodi in secondo piano: non tolgono posto
    expect(disponiNomi([nome('a', 300, 200)], folla.map(c => ({ ...c, spento: true })), tela)[0].lato).toBe(0)
    const due = disponiNomi([nome('primo', 300, 200), nome('secondo', 300, 206)], [], tela)
    expect(due[0]).toMatchObject({ id: 'primo', lato: 0 })
    expect(due[1].lato).not.toBe(0)
  })

  it('REQ-UI-66 con pochi nomi in vista un nodo grande può coprirne uno piccolo, mai uno in risalto', () => {
    const a = nome('a', 300, 200, { r: 9 })
    const attorno = (extra: Partial<Cerchio> = {}): Cerchio[] => Array.from({ length: 24 }, (_, i) => {
      const t = i * Math.PI / 12
      return { id: String(i), x: 300 + 24 * Math.cos(t), y: 200 + 24 * Math.sin(t), r: 3, ...extra }
    })
    expect(disponiNomi([a], attorno(), tela)).toEqual([])
    expect(disponiNomi([a], attorno(), tela, { almeno: 1 })).toHaveLength(1)
    expect(disponiNomi([a], attorno({ risalto: true }), tela, { almeno: 1 })).toEqual([])
  })

  it('REQ-UI-66 un nome non si scrive attaccato a un altro nodo in risalto: sembrerebbe il suo', () => {
    const a = nome('a', 300, 200, { sempre: true })
    const altro: Cerchio = { id: 'altro', x: 360, y: 184, r: 5, risalto: true }      // sfiora appena il posto a destra
    const folla: Cerchio[] = Array.from({ length: 8 }, (_, i) => ({ id: String(i), x: 200 + i * 12, y: 200, r: 5 }))
    const [p] = disponiNomi([a], [altro, ...folla], tela, { prima: new Map([['a', 0]]) })
    expect(p.lato).not.toBe(0)
  })

  it('REQ-UI-66 un nome resta sul lato di prima finché è libero', () => {
    const a = nome('a', 300, 200)
    expect(disponiNomi([a], [], tela, { prima: new Map([['a', 3]]) })[0].lato).toBe(3)
    expect(disponiNomi([a], [{ id: 'b', x: 300, y: 180, r: 6 }], tela, { prima: new Map([['a', 3]]) })[0].lato).toBe(0)
  })

  it('REQ-UI-66 il testo cresce avvicinandosi, entro un massimo più basso sul telefono, e segue il corpo della pagina', () => {
    expect(corpoNomi(1)).toBe(12.5)
    expect(corpoNomi(.5)).toBe(14)
    expect(corpoNomi(.01)).toBe(17)
    expect(corpoNomi(.01, 16, 370)).toBe(14)
    expect(corpoNomi(4)).toBe(11.5)
    expect(corpoNomi(1, 20)).toBeGreaterThan(corpoNomi(1))
  })
})
