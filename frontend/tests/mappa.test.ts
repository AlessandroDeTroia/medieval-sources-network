// Grandezza dei cerchi della mappa secondo lo zoom (REQ-ANA-34).
import { describe, expect, it } from 'vitest'
import { daInquadrare, distanzaTipica, raggioLuoghi } from '../src/mappa'

describe('Cerchi della mappa', () => {
  const griglia = (n: number, passo: number) => Array.from({ length: n }, (_, i) => ({ lat: 41, lon: 10 + i * passo }))

  it('REQ-ANA-34 distanza tipica tra luoghi vicini, senza contare chi sta nello stesso punto', () => {
    expect(distanzaTipica(griglia(20, 1))).toBeCloseTo(256 / 360)
    expect(distanzaTipica([...griglia(20, 1), ...griglia(20, 1)])).toBeCloseTo(256 / 360)
    expect(distanzaTipica(griglia(3000, .01))).toBeCloseTo(256 / 36000)               // a campione
    expect(distanzaTipica(griglia(1, 1))).toBe(Infinity)
    expect(distanzaTipica([])).toBe(Infinity)
  })
  it('REQ-ANA-34 piccoli con la mappa larga, grandi da vicino, sempre in ordine di peso', () => {
    const pesi = [500, 40, ...Array(50).fill(2)] as number[], d = 0.12
    const [largo, medio, vicino] = [4, 6, 9].map(z => raggioLuoghi(pesi, d, z))
    expect(largo(500)).toBeLessThan(7.5)
    expect(medio(500)).toBeGreaterThan(largo(500))
    expect(vicino(500)).toBeCloseTo(18, 0)
    for (const r of [largo, medio, vicino]) { expect(r(500)).toBeGreaterThan(r(40)); expect(r(40)).toBeGreaterThan(r(2)); expect(r(2)).toBeGreaterThan(1.5) }
  })
  it('REQ-UI-60 la mappa si apre sul grosso dei luoghi: pochi lontanissimi non la allargano', () => {
    const vicini = griglia(60, .1), lontano = { lat: 9, lon: 39 }
    expect(daInquadrare([...vicini, lontano])).not.toContain(lontano)
    expect(daInquadrare([...vicini, lontano]).length).toBeGreaterThan(50)
    expect(daInquadrare([...griglia(5, 1), lontano])).toContain(lontano)               // con pochi luoghi contano tutti
  })
  it('REQ-ANA-34 pesi uguali: nessuno è enorme; un luogo solo o nessuno senza errori', () => {
    expect(raggioLuoghi([3, 3, 3], 1, 9)(3)).toBeLessThan(11)
    expect(raggioLuoghi([3], Infinity, 6)(3)).toBeLessThan(11)
    expect(raggioLuoghi([], Infinity, 6)(0)).toBeGreaterThan(0)
  })
})
