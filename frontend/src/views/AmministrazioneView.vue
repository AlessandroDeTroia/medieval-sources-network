<!-- Amministrazione: attribuzione, pannello Django, catalogo delle edizioni, versioni in uso (REQ-AGG-08), arricchimenti (REQ-ARR-25), moduli installati. -->
<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { STATIC, get, type Project } from '../api'
import ArricchimentiPannello from '../components/ArricchimentiPannello.vue'
import CatalogoEdizioni from '../components/CatalogoEdizioni.vue'
import ProposteSchede from '../components/ProposteSchede.vue'
import VersioniInUso from '../components/VersioniInUso.vue'
import { sessione } from '../sessione'

const project = ref<Project | null>(null)
const error = ref('')
onMounted(async () => { try { project.value = await get<Project>('progetto/') } catch (e) { error.value = (e as Error).message } })
</script>

<template>
  <h1>Amministrazione</h1>
  <p v-if="error" class="error">{{ error }}</p>
  <section v-if="project" class="card">
    <h2>{{ project.name }}</h2>
    <p>Opera di <strong>{{ project.author }}</strong> · <a :href="`mailto:${project.email}`">{{ project.email }}</a> ·
      ORCID <a :href="project.orcid">{{ project.orcid.replace('https://orcid.org/', '') }}</a> · licenza {{ project.license }}</p>
  </section>
  <section class="card">
    <h2>Pannello di amministrazione</h2>
    <p>Soglie degli indicatori, esiti dei corpus, regole di corrispondenza e utenti si gestiscono nel pannello Django.
      Ogni modifica di soglia viene registrata con autore, data e motivazione.</p>
    <a v-if="!STATIC" href="/admin/"><button>Apri il pannello</button></a>
    <p v-else class="muted">Il pannello non è disponibile nella versione dimostrativa.</p>
  </section>
  <CatalogoEdizioni v-if="!STATIC && sessione.amministratore" />
  <section v-else-if="!STATIC" class="card">
    <h2>Catalogo delle edizioni</h2>
    <p class="muted">L'elenco delle edizioni dei portali, con l'importazione e gli aggiornamenti notturni, è riservato agli
      amministratori: <RouterLink to="/accedi?dopo=/amministrazione">accedere</RouterLink> con un account di amministratore.</p>
  </section>
  <VersioniInUso />
  <ArricchimentiPannello v-if="!STATIC && sessione.amministratore" />
  <section v-else class="card">
    <h2>Arricchimenti</h2>
    <p class="muted">Relazioni dalle formule, dati da Wikidata, coordinate e GeoNames dei luoghi, proposte di concordanza,
      presenze dai Regesta Imperii: si avviano da qui, in coda, con un registro di chi li ha avviati e com'è andata.
      <template v-if="STATIC">Non disponibili nella versione dimostrativa.</template>
      <template v-else>Riservati agli amministratori: <RouterLink to="/accedi?dopo=/amministrazione">accedere</RouterLink>
        con un account di amministratore.</template></p>
  </section>
  <ProposteSchede v-if="!STATIC && sessione.autenticato" />
  <section v-if="project" class="card">
    <h2>Moduli installati</h2>
    <table>
      <thead><tr><th>Tipo</th><th>Nome</th><th>Versione</th><th>Descrizione</th><th>Riferimenti</th></tr></thead>
      <tbody>
        <tr v-for="p in project.plugins" :key="p.nome">
          <td>{{ p.tipo }}</td><td><code>{{ p.nome }}</code></td><td>{{ p.versione }}</td><td>{{ p.descrizione }}</td>
          <td><ul style="margin:0; padding-left:1rem"><li v-for="r in p.riferimenti" :key="r">{{ r }}</li></ul></td>
        </tr>
      </tbody>
    </table>
  </section>
</template>
