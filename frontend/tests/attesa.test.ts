// Attese visibili (REQ-UI-37): ogni richiesta asincrona si vede sull'elemento che l'aspetta.
import { flushPromises, mount } from '@vue/test-utils'
import { Check } from 'lucide-vue-next'
import { describe, expect, it } from 'vitest'
import { usaAttesa } from '../src/attesa'
import IconaAzione from '../src/components/IconaAzione.vue'
import Rotella from '../src/components/Rotella.vue'

/** Una risposta del server che arriva quando lo decide il test. */
export function sospesa<T>() {
  let risolvi!: (v: T) => void, rifiuta!: (e: Error) => void
  const promessa = new Promise<T>((a, b) => { risolvi = a; rifiuta = b })
  return { promessa, risolvi, rifiuta }
}

describe('attese', () => {
  it('REQ-UI-37 una richiesta è in corso finché non finisce, anche se ripartita o fallita', async () => {
    const a = usaAttesa(), uno = sospesa<number>(), due = sospesa<number>()
    const p1 = a.durante('x', () => uno.promessa), p2 = a.durante('x', () => due.promessa)
    expect(a.di('x')).toBe(true); expect(a.di('y')).toBe(false); expect(a.qualcuna.value).toBe(true)
    uno.risolvi(1); expect(await p1).toBe(1)
    expect(a.di('x')).toBe(true)
    due.rifiuta(new Error('500'))
    await expect(p2).rejects.toThrow('500')
    expect(a.qualcuna.value).toBe(false)
  })
  it('REQ-UI-37 la rotellina ha sempre un testo per i lettori di schermo', () => {
    expect(mount(Rotella).get('[role=status]').text()).toBe('Caricamento in corso')
    expect(mount(Rotella, { props: { testo: 'Carico le fonti…' } }).text()).toBe('Carico le fonti…')
  })
  it('REQ-UI-37 un\'azione con icona occupata lo dice e non si ripreme', async () => {
    const w = mount(IconaAzione, { props: { icona: Check, etichetta: 'Salva', occupato: true } })
    expect(w.get('button').attributes('aria-busy')).toBe('true')
    expect(w.find('button svg').exists()).toBe(false)
    await w.get('button').trigger('click'); await flushPromises()
    expect(w.emitted('click')).toBeUndefined()
    await w.setProps({ occupato: false })
    expect(w.get('button').attributes('aria-busy')).toBeUndefined()
    expect(w.find('button svg').exists()).toBe(true)
  })
})
