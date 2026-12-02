<!-- Disegno della rete con Sigma.js (WebGL, adatto a reti grandi) e disposizione ForceAtlas2. -->
<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import Graph from 'graphology'
import Sigma from 'sigma'
import forceAtlas2 from 'graphology-layout-forceatlas2'
import type { GraphData } from '../api'
import { cssVar, tema } from '../tema'

const props = defineProps<{ run: GraphData; sizeBy: string; colorBy: string; focus?: number | null }>()
const emit = defineEmits<{ select: [id: string] }>()
const el = ref<HTMLDivElement | null>(null)
let renderer: Sigma | null = null

// colori dal tema in uso (variabili CSS), con i valori della prima veste come ripiego
const DEFAULT_PALETTE = '#7a2e1d,#1d5b7a,#2f6b3a,#a06a00,#5b3d7a,#7a5b1d,#1d7a6b,#7a1d4f'
function colours() {
  return {
    palette: cssVar('--graph-palette', DEFAULT_PALETTE).split(',').map(c => c.trim()),
    kind: { person: cssVar('--pers', '#7a2e1d'), place: cssVar('--place', '#1d5b7a'), group: cssVar('--group', '#2f6b3a') } as Record<string, string>,
    edge: cssVar('--graph-edge', '#d6cfc2'), label: cssVar('--graph-label', '#1f1d1a'),
    muted: cssVar('--graph-muted', '#c9c1b4'), inferred: cssVar('--graph-inferred', '#c9643f'),
    other: cssVar('--muted', '#6b655c'), font: cssVar('--font-body', 'system-ui'),
  }
}

function draw() {
  renderer?.kill()
  if (!el.value) return
  const g = new Graph({ type: 'undirected' })
  const c = colours()
  const values = props.run.nodes.map(([id]) => props.run.measures[String(id)]?.[props.sizeBy] ?? 0)
  const max = Math.max(...values, 1e-9)
  props.run.nodes.forEach(([id, label, menzioni, tipo, inferite], i) => {
    const m = props.run.measures[String(id)] ?? {}
    const angle = (2 * Math.PI * i) / props.run.nodes.length    // posizione iniziale deterministica
    g.addNode(String(id), {
      label, menzioni, x: Math.cos(angle), y: Math.sin(angle),
      size: 3 + 14 * Math.sqrt((m[props.sizeBy] ?? 0) / max),
      ...(props.focus === id ? { forceLabel: true, highlighted: true } : {}),
      color: props.colorBy === 'tipo' ? c.kind[tipo] ?? c.other
        : props.colorBy === 'inferenze' ? (inferite ? c.inferred : c.muted)
        : c.palette[(m.comunita ?? 0) % c.palette.length],
    })
  })
  for (const [a, b, w] of props.run.edges) g.addEdge(String(a), String(b), { weight: w, size: Math.max(0.5, Math.min(1 + Math.log2(w), 6)), color: c.edge })  // pesi aoristici anche < 1
  if (g.order > 1) forceAtlas2.assign(g, { iterations: 300, settings: { ...forceAtlas2.inferSettings(g), edgeWeightInfluence: 1 } })
  renderer = new Sigma(g, el.value, {
    labelRenderedSizeThreshold: 8, labelFont: c.font, labelColor: { color: c.label },
  })
  renderer.on('clickNode', ({ node }) => emit('select', node))
}

onMounted(draw)
watch(() => [props.run.sha256, props.sizeBy, props.colorBy, props.focus, tema.value], draw)
onBeforeUnmount(() => renderer?.kill())
</script>

<template>
  <div ref="el" class="grafo-canvas"></div>
</template>

<style scoped>
.grafo-canvas { height: clamp(320px, 62vh, 560px); background: var(--surface); border: 1px solid var(--line); border-radius: var(--radius); touch-action: none; }
</style>
