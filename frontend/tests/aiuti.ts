// Montaggio delle viste con router in memoria e API simulata.
import { flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import type { Component } from 'vue'
import { vi } from 'vitest'

export const routes = [
  { path: '/', name: 'progetto', component: { template: '<div/>' } },
  { path: '/fonti', name: 'fonti', component: { template: '<div/>' } },
  { path: '/lettore/:version', name: 'lettore', component: { template: '<div/>' } },
  { path: '/qualita', name: 'qualita', component: { template: '<div/>' } },
  { path: '/schede', name: 'schede', component: { template: '<div/>' } },
  { path: '/schede/:id', name: 'scheda', component: { template: '<div/>' } },
  { path: '/esplora', name: 'esplora', component: { template: '<div/>' } },
  { path: '/bibliografia', name: 'bibliografia', component: { template: '<div/>' } },
  { path: '/come-citare', name: 'come-citare', component: { template: '<div/>' } },
  { path: '/note-legali', name: 'note-legali', component: { template: '<div/>' } },
  { path: '/privacy', name: 'privacy', component: { template: '<div/>' } },
  { path: '/suggerimenti', name: 'suggerimenti', component: { template: '<div/>' } },
  { path: '/revisione', name: 'revisione', component: { template: '<div/>' } },
  { path: '/amministrazione', name: 'amministrazione', component: { template: '<div/>' } },
  { path: '/accedi', name: 'accedi', component: { template: '<div/>' } },
]

/** Risposte dell'API simulata: percorso → valore o funzione dei parametri. */
export type Risposte = Record<string, unknown>

export function simulaApi(api: { get: ReturnType<typeof vi.fn> }, risposte: Risposte) {
  api.get.mockImplementation(async (path: string, params?: Record<string, unknown>) => {
    if (!(path in risposte)) throw new Error(`404 – ${path}`)
    const r = risposte[path]
    return typeof r === 'function' ? r(params ?? {}) : structuredClone(r)
  })
}

/** «stubs» cambia i sostituti predefiniti: { GraphCanvas: false } monta il grafo vero (con Sigma finto, da setup.ts). */
export async function monta(component: Component, props: Record<string, unknown> = {}, path = '/', stubs: Record<string, boolean> = {}) {
  const router = createRouter({ history: createMemoryHistory(), routes })
  await router.push(path)
  await router.isReady()
  const wrapper = mount(component, { props, global: { plugins: [router], stubs: { GraphCanvas: true, PlacesMap: true, NetworkChecks: true, ...stubs } } })
  await flushPromises()
  return { wrapper, router }
}

/** Esplora: cerca una fonte per nome e la aggiunge alle scelte (REQ-UI-26). */
export async function aggiungiFonte(w: { find: (s: string) => { setValue: (v: string) => Promise<void>; trigger: (e: string) => Promise<void> } }, testo: string) {
  await w.find('.scegli-fonti input').setValue(testo)
  await w.find('.scegli-fonti .trovate button').trigger('click')
}
