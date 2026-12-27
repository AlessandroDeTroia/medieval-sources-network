"""Lingue del portale per i motori di ricerca (REQ-NF-22): indirizzi con il prefisso (/en/esplora), testi delle testate.

L'italiano non ha prefisso: gli indirizzi di sempre restano validi. I testi dell'interfaccia stanno in
frontend/src/lingue; qui ci sono solo i pochi che il server scrive nelle testate, e un test controlla che siano gli stessi.
Per aggiungere una lingua: docs/lingue.md.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
"""
from __future__ import annotations

import re

# lingua → codice Open Graph
LINGUE = {"it": "it_IT", "en": "en_GB", "de": "de_DE", "fr": "fr_FR"}

# pagine che esistono in ogni lingua; le altre sono solo in italiano, anche sotto un prefisso
TRADOTTE = ("/", "/fonti", "/qualita", "/schede", "/esplora", "/come-citare", "/note-legali", "/privacy", "/suggerimenti")
# una scheda o un testo: nomi e passi sono gli stessi in ogni lingua e cambia solo la cornice. Si leggono in ogni lingua,
# ma per i motori vale l'indirizzo italiano: quattro copie di ogni scheda sarebbero pagine quasi uguali
SOLO_CANONICO_ITALIANO = re.compile(r"/(schede|lettore)/\d{1,12}")

#: testi che scrive solo il server; quelli di TESTI stanno anche nei vocabolari dell'interfaccia
SOLO_SERVER = {
    "Per consultare il portale serve JavaScript.": {
        "en": "The portal needs JavaScript.",
        "de": "Für das Portal ist JavaScript nötig.",
        "fr": "Le portail a besoin de JavaScript.",
    },
    "{0} fonti consultabili.": {
        "en": "{0} sources to consult.",
        "de": "{0} Quellen verfügbar.",
        "fr": "{0} sources consultables.",
    },
    "persone, luoghi e relazioni nelle fonti medievali": {
        "en": "people, places and relationships in medieval sources",
        "de": "Personen, Orte und Beziehungen in mittelalterlichen Quellen",
        "fr": "personnes, lieux et relations dans les sources médiévales",
    },
    "Menzioni di persone, luoghi, gruppi e istituzioni ricavate da edizioni digitali di fonti medievali, con le schede che le riuniscono e le reti di co-presenza nei documenti.": {
        "en": "Mentions of people, places, groups and institutions drawn from digital editions of medieval sources, with the records that bring them together and the co-occurrence networks in the documents.",
        "de": "Erwähnungen von Personen, Orten, Gruppen und Institutionen aus digitalen Editionen mittelalterlicher Quellen, mit den Einträgen, die sie zusammenführen, und den Kookkurrenz-Netzwerken in den Dokumenten.",
        "fr": "Mentions de personnes, de lieux, de groupes et d’institutions tirées d’éditions numériques de sources médiévales, avec les fiches qui les réunissent et les réseaux de cooccurrence dans les documents.",
    },
    "Tutte le schede": {
        "en": "All records",
        "de": "Alle Einträge",
        "fr": "Toutes les fiches",
    },
    "{nome}: {tipo} citata in {fonti}. Testi, varianti del nome e legami.": {
        "en": "{nome}: {tipo} mentioned in {fonti}. Texts, name variants and ties.",
        "de": "{nome}: {tipo}, erwähnt in {fonti}. Texte, Namensvarianten und Verbindungen.",
        "fr": "{nome} : {tipo} citée dans {fonti}. Textes, variantes du nom et liens.",
    },
    "{nome}: {tipo} citato in {fonti}. Testi, varianti del nome e legami.": {
        "en": "{nome}: {tipo} mentioned in {fonti}. Texts, name variants and ties.",
        "de": "{nome}: {tipo}, erwähnt in {fonti}. Texte, Namensvarianten und Verbindungen.",
        "fr": "{nome} : {tipo} cité dans {fonti}. Textes, variantes du nom et liens.",
    },
    "{0} e altre": {
        "en": "{0} and others",
        "de": "{0} und weiteren",
        "fr": "{0} et d’autres",
    },
    "{nome}: {tipo} nelle fonti medievali di Medieval Sources Network.": {
        "en": "{nome}: {tipo} in the medieval sources of Medieval Sources Network.",
        "de": "{nome}: {tipo} in den mittelalterlichen Quellen von Medieval Sources Network.",
        "fr": "{nome} : {tipo} dans les sources médiévales de Medieval Sources Network.",
    },
    "gruppo (famiglia, fazione o comunità) citato nelle fonti": {
        "en": "group (family, faction or community) mentioned in the sources",
        "de": "in den Quellen erwähnte Gruppe (Familie, Partei oder Gemeinschaft)",
        "fr": "groupe (famille, faction ou communauté) cité dans les sources",
    },
    "Testo di {0}": {
        "en": "Text of {0}",
        "de": "Text von {0}",
        "fr": "Texte de {0}",
    },
    ", dall'edizione digitale {0}": {
        "en": ", from the digital edition {0}",
        "de": ", aus der digitalen Edition {0}",
        "fr": ", d’après l’édition numérique {0}",
    },
    ", con persone e luoghi citati evidenziati e collegati alle schede.": {
        "en": ", with the people and places mentioned highlighted and linked to their records.",
        "de": ", mit hervorgehobenen und mit den Einträgen verknüpften Personen und Orten.",
        "fr": ", avec les personnes et les lieux cités mis en évidence et reliés aux fiches.",
    },
    "La scheda richiesta non esiste.": {
        "en": "The requested record does not exist.",
        "de": "Der angeforderte Eintrag existiert nicht.",
        "fr": "La fiche demandée n’existe pas.",
    },
    "Scheda non disponibile": {
        "en": "Record not available",
        "de": "Eintrag nicht verfügbar",
        "fr": "Fiche non disponible",
    },
    "La scheda richiesta non è consultabile.": {
        "en": "The requested record cannot be consulted.",
        "de": "Der angeforderte Eintrag ist nicht einsehbar.",
        "fr": "La fiche demandée n’est pas consultable.",
    },
    "Fonte non disponibile": {
        "en": "Source not available",
        "de": "Quelle nicht verfügbar",
        "fr": "Source non disponible",
    },
    "La fonte richiesta non è consultabile.": {
        "en": "The requested source cannot be consulted.",
        "de": "Die angeforderte Quelle ist nicht einsehbar.",
        "fr": "La source demandée n’est pas consultable.",
    },
    "Testo non aperto": {
        "en": "Text not open",
        "de": "Text nicht frei zugänglich",
        "fr": "Texte non ouvert",
    },
    "Portale ad accesso riservato: la consultazione completa richiede un account.": {
        "en": "Restricted-access portal: full consultation requires an account.",
        "de": "Portal mit beschränktem Zugang: Für die vollständige Nutzung ist ein Konto nötig.",
        "fr": "Portail à accès réservé : la consultation complète demande un compte.",
    },
}

TESTI = {
    **SOLO_SERVER,
    "Qualità dei dati": {
        "en": "Data quality",
        "de": "Datenqualität",
        "fr": "Qualité des données",
    },
    "Che cosa contengono i corpus del portale, quanto sono completi e con quali limiti: indicatori, licenze e versioni delle edizioni.": {
        "en": "What the corpora of the portal contain, how complete they are and within what limits: indicators, licences and versions of the editions.",
        "de": "Was die Korpora des Portals enthalten, wie vollständig sie sind und wo ihre Grenzen liegen: Indikatoren, Lizenzen und Versionen der Editionen.",
        "fr": "Ce que contiennent les corpus du portail, à quel point ils sont complets et avec quelles limites : indicateurs, licences et versions des éditions.",
    },
    "Medieval Sources Network · Reti sociali nelle fonti medievali di CESURA": {
        "en": "Medieval Sources Network · Social networks in medieval sources, by CESURA",
        "de": "Medieval Sources Network · Soziale Netzwerke in mittelalterlichen Quellen, von CESURA",
        "fr": "Medieval Sources Network · Réseaux sociaux dans les sources médiévales, par CESURA",
    },
    "Medieval Sources Network di CESURA: persone, luoghi e gruppi nelle cronache e nei documenti del Mezzogiorno medievale, chi compare con chi, dove e quando.": {
        "en": "Medieval Sources Network by CESURA: people, places and groups in the chronicles and documents of medieval southern Italy, who appears with whom, where and when.",
        "de": "Medieval Sources Network von CESURA: Personen, Orte und Gruppen in Chroniken und Urkunden des mittelalterlichen Süditalien, wer mit wem, wo und wann erscheint.",
        "fr": "Medieval Sources Network, par CESURA : personnes, lieux et groupes des chroniques et documents de l’Italie du Sud médiévale, qui apparaît avec qui, où et quand.",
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
    "Suggerimenti": {
        "en": "Suggestions",
        "de": "Anregungen",
        "fr": "Suggestions",
    },
    "Scrivere a chi cura Medieval Sources Network per segnalare un errore, proporre una fonte o un miglioramento.": {
        "en": "Write to the people behind Medieval Sources Network to report an error or suggest a source or an improvement.",
        "de": "An die Verantwortlichen von Medieval Sources Network schreiben, um einen Fehler zu melden oder eine Quelle oder Verbesserung vorzuschlagen.",
        "fr": "Écrire aux responsables de Medieval Sources Network pour signaler une erreur, proposer une source ou une amélioration.",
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
    "Fonti e corpus": {
        "en": "Sources and corpus",
        "de": "Quellen und Korpus",
        "fr": "Sources et corpus",
    },
    "Schede di persone, luoghi e gruppi": {
        "en": "Records of people, places and groups",
        "de": "Einträge zu Personen, Orten und Gruppen",
        "fr": "Fiches de personnes, de lieux et de groupes",
    },
    "Le schede che riuniscono le menzioni di persone, luoghi, gruppi e istituzioni nelle fonti medievali: nomi, varianti, documenti e legami.": {
        "en": "The records that bring together the mentions of people, places, groups and institutions in medieval sources: names, variants, documents and ties.",
        "de": "Die Einträge, die Erwähnungen von Personen, Orten, Gruppen und Institutionen in mittelalterlichen Quellen zusammenführen: Namen, Varianten, Dokumente und Verbindungen.",
        "fr": "Les fiches qui réunissent les mentions de personnes, de lieux, de groupes et d’institutions dans les sources médiévales : noms, variantes, documents et liens.",
    },
    "persona": {
        "en": "person",
        "de": "Person",
        "fr": "personne",
    },
    "luogo": {
        "en": "place",
        "de": "Ort",
        "fr": "lieu",
    },
    "gruppo": {
        "en": "group",
        "de": "Gruppe",
        "fr": "groupe",
    },
    "istituzione": {
        "en": "institution",
        "de": "Institution",
        "fr": "institution",
    },
    "scheda": {
        "en": "record",
        "de": "Eintrag",
        "fr": "fiche",
    },
    "Scheda non trovata": {
        "en": "Record not found",
        "de": "Eintrag nicht gefunden",
        "fr": "Fiche introuvable",
    },
    "Il testo di questa edizione non è aperto a tutti.": {
        "en": "The text of this edition is not open to everyone.",
        "de": "Der Text dieser Edition ist nicht frei zugänglich.",
        "fr": "Le texte de cette édition n’est pas ouvert à tous.",
    },
    "lettore del testo": {
        "en": "text reader",
        "de": "Lesebereich",
        "fr": "lecteur du texte",
    },
    ", a cura di {0}": {
        "en": ", edited by {0}",
        "de": ", herausgegeben von {0}",
        "fr": ", édité par {0}",
    },
    "Tutte le fonti": {
        "en": "All sources",
        "de": "Alle Quellen",
        "fr": "Toutes les sources",
    },
}


def separa(percorso: str) -> tuple[str, str]:
    """Lingua e indirizzo senza prefisso: «/en/esplora» → («en», «/esplora»)."""
    primo, _, resto = percorso.strip("/").partition("/")
    return (primo, f"/{resto}") if primo in LINGUE and primo != "it" else ("it", percorso)


def con_lingua(percorso: str, lingua: str) -> str:
    return percorso if lingua == "it" else f"/{lingua}{percorso}"


def tr(testo: str, lingua: str, *posti, **valori) -> str:
    """Il testo nella lingua chiesta, con i valori al posto di ``{0}`` o ``{nome}``; senza traduzione resta in italiano."""
    t = TESTI.get(testo, {}).get(lingua, testo)
    if not posti and not valori:
        return t
    valori = {**{str(i): v for i, v in enumerate(posti)}, **valori}
    if lingua == "fr":                 # come nell'interfaccia: «Texte d’Alexandre»
        t = re.sub(r"\bde \{(\w+)\}", lambda m: f"d’{{{m[1]}}}" if re.match(r"[aeiouàâéèêëîïôûy]", str(valori[m[1]]), re.I) else m[0], t)
    return re.sub(r"\{(\w+)\}", lambda m: str(valori[m[1]]), t)
