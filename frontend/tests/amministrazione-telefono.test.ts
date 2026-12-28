// Le schede dell'Amministrazione sul telefono (REQ-UI-68). jsdom non calcola le misure: si controllano le regole di stile
// che tengono in vista icone e nomi; la resa è stata provata in Chromium e in WebKit.
import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'

const leggi = (p: string) => readFileSync(p, 'utf8')

describe('Amministrazione sul telefono', () => {
  it('REQ-UI-68 le icone non si riducono a zero dentro un pulsante flessibile', () => {
    const css = leggi('src/style.css')
    const regola = css.match(/svg\.lucide \{([^}]*)\}/)?.[1] ?? ''
    expect(regola).toContain('max-width: none')
    expect(regola).toContain('flex: none')
  })

  it('REQ-UI-68 sugli schermi stretti le schede vanno su più righe e il nome resta visibile', () => {
    const stretto = leggi('src/views/AmministrazioneView.vue').split('@media (max-width: 899px)')[1]
    expect(stretto).toMatch(/\.schede \{ display: grid/)
    expect(stretto).not.toMatch(/clip: rect|display: none/)
  })
})
