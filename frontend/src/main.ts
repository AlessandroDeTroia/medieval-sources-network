// Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
import { createApp } from 'vue'
import App from './App.vue'
import { router } from './router'
import './style.css'
import { applicaTema, tema } from './tema'

applicaTema(tema.value)

createApp(App).use(router).mount('#app')
