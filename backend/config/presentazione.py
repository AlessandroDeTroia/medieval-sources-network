"""Presentazione del portale nella pagina iniziale, per chi la legge senza JavaScript (REQ-NF-13, REQ-UI-49).

I testi sono quelli della pagina «Il progetto» (frontend/src/views/ProgettoView.vue e frontend/src/crediti.ts), che il
browser compone con JavaScript. Django non può leggerli da lì, perché l'interfaccia sta in un'altra immagine: qui se ne
tiene una copia e un test verifica che ogni frase sia ancora nella pagina. Chi cambia la pagina cambia anche questi.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
"""
from __future__ import annotations

TITOLO = "Reti sociali nelle fonti medievali"

APERTURA = ("è un portale per studiare le reti sociali nelle fonti medievali. Legge le edizioni digitali di cronache e "
            "documenti, raccoglie le persone, i luoghi e i gruppi che vi sono citati e mostra chi compare con chi, dove e "
            "quando.")

# titolo della sezione e paragrafi
SEZIONI: list[tuple[str, list[str]]] = [
    ("Perché questo portale", [
        "Leggere insieme cronache e documenti. Un atto, un registro o una lettera sono tracce di azioni, e spesso è la "
        "scrittura stessa a creare il legame (Lemercier 2015). Una cronaca rappresenta invece la società come la "
        "costruisce il suo autore (Fernández-Aceves 2017). Nel portale le due specie di fonti si possono guardare insieme "
        "o separate.",
        "Capire il potere, i luoghi e i momenti di rottura. Chi sta al centro, chi collega gruppi diversi, quali luoghi "
        "contano, quando la rete cambia: sono domande che si possono fare anche senza essere esperti di analisi delle "
        "reti. Chi lo è trova le misure e può esportare i dati.",
        "Tornare sempre alla fonte. Ogni dato risale all'edizione, alla sua versione e al passo da cui viene. Il testo "
        "delle edizioni non è mai modificato.",
    ]),
    ("Le fonti", [
        "La prima area di lavoro è il Mezzogiorno medievale, ma il portale è pensato per accogliere fonti di ogni area. Le "
        "edizioni vengono soprattutto da Textor e da Mezzogiorno medievale. Il portale sa leggere anche i Monumenta "
        "Germaniae Historica e usa i Regesta Imperii per seguire gli spostamenti dei sovrani.",
    ]),
    ("Come leggere le reti", [
        "Due persone sono unite quando compaiono nello stesso documento o nello stesso passo. È un indizio, non la prova "
        "che si conoscessero. Le relazioni dichiarate dalle fonti, come parentele e uffici, si vedono a parte.",
        "Contano anche le perdite e le sopravvivenze degli archivi: un fondo ricco dà rilievo a chi vi compare. Per questo "
        "Esplora aiuta a distinguere un cambiamento della rete da uno della documentazione conservata.",
    ]),
    ("Gli autori", [
        "Alessandro De Troia: ideazione, progettazione e sviluppo del portale.",
        "Fulvio Delle Donne: collaborazione al progetto nel contesto di CESURA.",
        "Le edizioni restano dei rispettivi curatori, che ne hanno la responsabilità scientifica.",
    ]),
]

# progetti collegati: nome, indirizzo, descrizione, legame con il portale
PROGETTI: list[tuple[str, str, str, str]] = [
    ("CESURA", "https://www.cesura.info",
     "Associazione senza scopo di lucro, costituita nel 2017, che promuove convegni, seminari, progetti di ricerca e "
     "pubblicazioni sull'Umanesimo, sul Rinascimento e sul Regno di Napoli in età aragonese.",
     "Medieval Sources Network nasce nel suo contesto ed è realizzato per il Centro."),
    ("Textor", "https://www.cesura.info/textor/",
     "Ambiente per pubblicare edizioni critiche digitali di testi medievali e umanistici in TEI-XML, ideato da Fulvio Delle "
     "Donne: testo, traduzione, apparato, commento e manoscritti si leggono affiancati.",
     "Da Textor il portale legge soprattutto le cronache. A sua volta la ricerca integrata di Textor interroga le persone e "
     "i passi di Medieval Sources Network."),
    ("Mezzogiorno medievale", "https://mezzogiornomedievale.unina.it/",
     "Raccoglie e rende interrogabile la documentazione sulla storia del Mezzogiorno d'Italia dal secolo VIII al XVI, a "
     "partire dalle edizioni che ricostruiscono i documenti angioini distrutti nel 1943.",
     "Da qui vengono i documenti: registri, codici diplomatici, cartulari, con date e luoghi già normalizzati."),
    ("Gens Capitanatae APS", "https://www.genscapitanatae.it",
     "Associazione culturale senza scopo di lucro, costituita nel 2022, che studia e ricostruisce la storia medievale della "
     "Capitanata, in particolare il Duecento svevo, con rievocazioni, convegni, mostre e incontri. Si occupa anche di "
     "umanistica digitale.",
     "Collabora a Medieval Sources Network."),
]
