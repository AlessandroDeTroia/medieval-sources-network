// Citazione della vista in testo, BibTeX, RIS e CSL-JSON (REQ-ESP-09).
// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, expect, it } from 'vitest'
import { cita, type VistaCitata } from '../src/citazione'
import { AUTORI, CREDITI, DOI, RILASCIO, VERSIONE_CITATA } from '../src/crediti'

const RADICE = resolve(__dirname, '../..')
const vista = (over: Partial<VistaCitata> = {}): VistaCitata => ({
  titolo: 'Chi sta al centro', scelte: 'Pseudo-Iamsilla, Historia · 1250–1266 · modalità base',
  fonti: ['Pseudo-Iamsilla, Historia (Textor), versione 7'], impronta: 'e'.repeat(64),
  indirizzo: 'https://esempio.it/esplora?fonti=1&dal=1250&al=1266', consultata: new Date(2026, 11, 7, 0, 30), ...over,
})

describe('Citazione della vista', () => {
  it('REQ-ESP-09 versione e data del rilascio coincidono con CITATION.cff e package.json', () => {
    const cff = readFileSync(resolve(RADICE, 'CITATION.cff'), 'utf-8')
    expect([...cff.matchAll(/family-names: "(.+)"\n\s+given-names: "(.+)"/g)].map(m => ({ nome: m[2], cognome: m[1] }))).toEqual(AUTORI)
    expect(cff).toContain(`version: "${RILASCIO.versione}"`)
    expect(DOI ? cff.includes(`\ndoi: "${DOI.replace('https://doi.org/', '')}"`) : !cff.includes('\ndoi:')).toBe(true)
    expect(cff).toContain(`date-released: ${RILASCIO.data}`)
    expect(cff).toContain(`family-names: "${CREDITI.cognome}"`)
    expect(JSON.parse(readFileSync(resolve(RADICE, 'frontend/package.json'), 'utf-8')).version).toBe(RILASCIO.versione)
  })

  it('REQ-ESP-09 testo: portale, versione, fonti, impronta, indirizzo e data', () => {
    expect(cita(vista(), 'testo')).toBe(`Alessandro De Troia e Fulvio Delle Donne, Medieval Sources Network (${VERSIONE_CITATA}), rete «Chi sta al centro», `
      + 'Pseudo-Iamsilla, Historia · 1250–1266 · modalità base, fonti: Pseudo-Iamsilla, Historia (Textor), versione 7, '
      + 'impronta eeeeeeeeeeeeeeee, https://esempio.it/esplora?fonti=1&dal=1250&al=1266, consultata il 7 dicembre 2026.')
  })

  it('REQ-ESP-09 molte fonti: il testo le conta, gli altri formati le elencano tutte', () => {
    const fonti = ['A', 'B', 'C', 'D', 'E']
    expect(cita(vista({ fonti }), 'testo')).toContain('fonti: A; B; C e altre 2 fonti, ')
    expect(cita(vista({ fonti: fonti.slice(0, 4) }), 'testo')).toContain('fonti: A; B; C e un\'altra fonte, ')
    for (const f of ['bibtex', 'ris', 'csl'] as const) expect(cita(vista({ fonti }), f)).toContain('Fonti: A; B; C; D; E. ')
    for (const f of ['testo', 'bibtex', 'ris', 'csl'] as const) expect(cita(vista({ fonti: [], impronta: '' }), f)).not.toMatch(/fonti:|undefined/i)
  })

  it('REQ-ESP-09 BibTeX: caratteri di LaTeX protetti nei testi, indirizzo intatto', () => {
    const b = cita(vista({ scelte: 'A & B_1 {50%} #2 $ ~ ^ \\', indirizzo: 'https://esempio.it/?a=1&q=100%25_{x}' }), 'bibtex')
    expect(b).toMatch(/^@misc\{detroia-msn-eeeeeeeeeeee,\n {2}author = \{De Troia, Alessandro and Delle Donne, Fulvio\},\n/)
    expect(b).toContain('title = {{Chi sta al centro: A \\& B\\_1 \\{50\\%\\} \\#2 \\$ \\textasciitilde{} \\textasciicircum{} \\textbackslash{}}}')
    expect(b).toContain('url = {https://esempio.it/?a=1&q=100%25_%7Bx%7D}')
    expect(b).toContain('urldate = {2026-12-07}')
    expect(b).toContain('year = {2026}')
  })

  it('REQ-ESP-09 RIS: una riga per campo, con TY all\'inizio ed ER alla fine', () => {
    const righe = cita(vista({ fonti: ['Titolo\nsu due righe'] }), 'ris').split('\r\n')
    expect(righe[0]).toBe('TY  - ELEC')
    expect(righe.filter(r => r.startsWith('AU'))).toEqual(['AU  - De Troia, Alessandro', 'AU  - Delle Donne, Fulvio'])
    expect(righe.slice(-2)).toEqual(['ER  - ', ''])
    for (const r of righe.slice(0, -1)) expect(r).toMatch(/^[A-Z][A-Z0-9] {2}- [^\n]*$/)
    expect(righe).toContain('UR  - https://esempio.it/esplora?fonti=1&dal=1250&al=1266')
    expect(righe).toContain('Y2  - 2026/12/07')
    expect(righe).toContain(`N1  - Fonti: Titolo su due righe. Impronta della rete: ${'e'.repeat(64)}. DOI del portale, versione ${RILASCIO.versione}: ${DOI}`)
  })

  it('REQ-ESP-09 CSL-JSON: un elenco con una voce «webpage»', () => {
    const [v, ...resto] = JSON.parse(cita(vista(), 'csl'))
    expect(resto).toEqual([])
    expect(v).toMatchObject({
      type: 'webpage', 'container-title': 'Medieval Sources Network', version: RILASCIO.versione, author: [{ family: 'De Troia', given: 'Alessandro' }, { family: 'Delle Donne', given: 'Fulvio' }],
      title: 'Chi sta al centro: Pseudo-Iamsilla, Historia · 1250–1266 · modalità base',
      issued: { 'date-parts': [RILASCIO.data.split('-').map(Number)] }, accessed: { 'date-parts': [[2026, 12, 7]] },
      URL: 'https://esempio.it/esplora?fonti=1&dal=1250&al=1266',
    })
  })
})
