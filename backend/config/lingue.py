"""Lingue del portale per i motori di ricerca (REQ-NF-22): indirizzi con il prefisso (/en/esplora), testi delle testate.

L'italiano non ha prefisso: gli indirizzi di sempre restano validi. I testi dell'interfaccia stanno in
frontend/src/lingue; qui ci sono solo i pochi che il server scrive nelle testate, e un test controlla che siano gli stessi.
Per aggiungere una lingua: docs/lingue.md.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
"""
from __future__ import annotations

# lingua → codice Open Graph
LINGUE = {"it": "it_IT", "en": "en_GB", "de": "de_DE", "fr": "fr_FR"}

# pagine che esistono in ogni lingua; le altre sono solo in italiano, anche sotto un prefisso
TRADOTTE = ("/", "/esplora", "/come-citare", "/note-legali", "/privacy")

TESTI = {
    "Medieval Sources Network – reti sociali nelle fonti medievali": {
        "en": "Medieval Sources Network – social networks in medieval sources",
        "de": "Medieval Sources Network – soziale Netzwerke in mittelalterlichen Quellen",
        "fr": "Medieval Sources Network – réseaux sociaux dans les sources médiévales",
    },
    "Persone, luoghi e gruppi nelle cronache e nei documenti del Mezzogiorno medievale: chi compare con chi, dove e quando, in reti da esplorare e citare.": {
        "en": "People, places and groups in the chronicles and documents of medieval southern Italy: who appears with whom, where and when, in networks to explore and cite.",
        "de": "Personen, Orte und Gruppen in Chroniken und Urkunden des mittelalterlichen Süditalien: wer mit wem, wo und wann erscheint, in Netzwerken zum Erkunden.",
        "fr": "Personnes, lieux et groupes dans les chroniques et documents de l’Italie méridionale médiévale : qui apparaît avec qui, où et quand, en réseaux à explorer.",
    },
    "Reti sociali nelle fonti medievali del Mezzogiorno: persone, luoghi e gruppi citati nelle edizioni digitali, con il testo, le schede e le reti esplorabili.": {
        "en": "Social networks in the medieval sources of southern Italy: people, places and groups mentioned in digital editions, with the text, the records and networks to explore.",
        "de": "Soziale Netzwerke in den mittelalterlichen Quellen Süditaliens: Personen, Orte und Gruppen aus digitalen Editionen, mit dem Text, den Einträgen und erkundbaren Netzwerken.",
        "fr": "Réseaux sociaux dans les sources médiévales de l’Italie méridionale : personnes, lieux et groupes cités dans les éditions numériques, avec le texte, les fiches et des réseaux à explorer.",
    },
    "Il progetto": {
        "en": "The project",
        "de": "Das Projekt",
        "fr": "Le projet",
    },
    "Esplora le reti sociali delle fonti": {
        "en": "Explore the social networks of the sources",
        "de": "Die sozialen Netzwerke der Quellen erkunden",
        "fr": "Explorer les réseaux sociaux des sources",
    },
    "Esplora le reti": {
        "en": "Explore the networks",
        "de": "Die Netzwerke erkunden",
        "fr": "Explorer les réseaux",
    },
    "Chi compare con chi nelle fonti medievali: reti di co-presenza nei documenti, per periodo, luogo e fonte, con misure e mappa.": {
        "en": "Who appears with whom in medieval sources: co-occurrence networks in documents, by period, place and source, with measures and a map.",
        "de": "Wer mit wem in mittelalterlichen Quellen vorkommt: Kookkurrenz-Netzwerke in Dokumenten, nach Zeitraum, Ort und Quelle, mit Maßen und Karte.",
        "fr": "Qui apparaît avec qui dans les sources médiévales : réseaux de cooccurrence dans les documents, par période, lieu et source, avec mesures et carte.",
    },
    "Come citare": {
        "en": "How to cite",
        "de": "Zitierweise",
        "fr": "Comment citer",
    },
    "La forma da usare per citare Medieval Sources Network.": {
        "en": "The form to use when citing Medieval Sources Network.",
        "de": "Die Form, in der Medieval Sources Network zu zitieren ist.",
        "fr": "La forme à utiliser pour citer Medieval Sources Network.",
    },
    "Note legali": {
        "en": "Legal notice",
        "de": "Rechtliche Hinweise",
        "fr": "Mentions légales",
    },
    "Crediti e licenze di codice, dati, mappe e caratteri di Medieval Sources Network.": {
        "en": "Credits and licences for the code, data, maps and fonts of Medieval Sources Network.",
        "de": "Nachweise und Lizenzen für Code, Daten, Karten und Schriften von Medieval Sources Network.",
        "fr": "Crédits et licences du code, des données, des cartes et des polices de Medieval Sources Network.",
    },
    "Informativa sulla privacy": {
        "en": "Privacy notice",
        "de": "Datenschutzerklärung",
        "fr": "Politique de confidentialité",
    },
    "Quali dati personali tratta Medieval Sources Network, perché, per quanto tempo e come esercitare i propri diritti.": {
        "en": "What personal data Medieval Sources Network processes, why, for how long and how to exercise your rights.",
        "de": "Welche personenbezogenen Daten Medieval Sources Network verarbeitet, warum, wie lange und wie Sie Ihre Rechte ausüben.",
        "fr": "Quelles données personnelles Medieval Sources Network traite, pourquoi, pendant combien de temps et comment exercer vos droits.",
    },
    "Per consultare il portale serve JavaScript.": {
        "en": "The portal needs JavaScript.",
        "de": "Für das Portal ist JavaScript nötig.",
        "fr": "Le portail a besoin de JavaScript.",
    },
}


def separa(percorso: str) -> tuple[str, str]:
    """Lingua e indirizzo senza prefisso: «/en/esplora» → («en», «/esplora»)."""
    primo, _, resto = percorso.strip("/").partition("/")
    return (primo, f"/{resto}") if primo in LINGUE and primo != "it" else ("it", percorso)


def con_lingua(percorso: str, lingua: str) -> str:
    return percorso if lingua == "it" else f"/{lingua}{percorso}"


def tr(testo: str, lingua: str) -> str:
    """Il testo nella lingua chiesta; senza traduzione resta in italiano."""
    return TESTI.get(testo, {}).get(lingua, testo)
