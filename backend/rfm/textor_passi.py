"""Dal passo del portale al frammento TEI dell'edizione Textor, per proporre una marcatura (REQ-CON-10, REQ-CON-11).

Textor vuole, per ogni voce di una proposta, il passo come nell'API DTS («sezione.unità»), il testo da sostituire così
com'è nel TEI dell'unità (``find``), il nuovo testo (``replace``: per una marcatura lo stesso testo dentro
``persName``, ``placeName`` od ``orgName`` con ``@ref`` allo ``standOff`` dell'edizione) e, se lo stesso testo
compare più volte nell'unità, quale (``occurrence``, da 1).

Il passo si ritrova nell'originale conservato con il riferimento salvato all'importazione (``Segment.riferimento``:
chiave del testo, riferimento, paragrafo dentro l'unità, posizione nel testo del paragrafo). Si percorre il paragrafo
come fa il connettore, saltando note, varianti e rilievi, e si cerca il nodo di testo che contiene il nome. Una
marcatura si propone solo se il nome sta tutto in un nodo di testo e non è già dentro un nome marcato dall'editore:
altrimenti la proposta resta un suggerimento con la nota, perché una sostituzione a cavallo di altri elementi
cambierebbe la struttura del TEI. Le occorrenze si contano nella serializzazione TEI dell'unità, con tutto ciò che vi
compare (anche note e varianti), perché è lì che Textor cerca ``find``.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from xml.sax.saxutils import escape

from lxml import etree
from rfm.errori import DatiNonValidi, ErrorePubblico

#: elemento TEI per tipo di scheda; le istituzioni sono enti come i gruppi
ELEMENTO = {"person": "persName", "place": "placeName", "group": "orgName", "institution": "orgName"}
#: elementi che marcano già un nome: dentro non si propone un'altra marcatura
NOMI = frozenset({"persName", "placeName", "orgName", "name", "rs"})
_SEGNO = "\u2063MSN\u2063"                     # segnaposto invisibile per contare le occorrenze prima del nome


class PassoNonTrovato(ErrorePubblico, LookupError):
    """Il riferimento salvato non porta a un paragrafo dell'originale (originale cambiato o passo senza riferimento)."""


class NonMarcabile(DatiNonValidi):
    """Il nome non si può proporre come marcatura: resta un suggerimento con la nota. ``gia_marcato`` se l'editore lo
    ha già marcato."""

    def __init__(self, motivo: str, gia_marcato: bool = False):
        super().__init__(motivo)
        self.gia_marcato = gia_marcato


@dataclass
class Frammento:
    """Il testo da proporre nel TEI dell'unità."""
    find: str
    occurrence: int
    primo_testo: bool                         # l'API DTS espone le unità solo del primo testo dell'edizione
    unita: str                                # serializzazione TEI dell'unità, per controllare


def _local(el) -> str:
    return etree.QName(el).localname


def _clean(s: str | None) -> str:
    return re.sub(r"\s+", " ", s or "")


def _paragrafo(connettore, root, rif: dict):
    """Il corpo, il paragrafo e se il testo è il primo dell'edizione, dal riferimento salvato."""
    testi = connettore.testi(root)
    scelti = [(i, body) for i, (_, body, chiave) in enumerate(testi) if chiave == rif.get("testo")]
    if not scelti and len(testi) == 1 and not rif.get("testo"):
        scelti = [(0, testi[0][1])]
    if not scelti:
        raise PassoNonTrovato(f"testo «{rif.get('testo')}» assente dall'originale")
    indice, body = scelti[0]
    visti = 0
    for unit in connettore._units(body):                      # lo stesso ordine dell'importazione
        for p in unit.xpath(connettore.cfg["paragraphs"], namespaces=connettore.ns):
            if connettore.riferimento(p, body) != rif.get("ref"):
                continue
            if visti == rif.get("p", 0):
                return body, p, indice == 0
            visti += 1
    raise PassoNonTrovato(f"riferimento {rif.get('ref')} (paragrafo {rif.get('p', 0)}) assente dall'originale")


def _pezzi(connettore, p) -> list[tuple[int, int, object, str, str]]:
    """I nodi di testo del paragrafo nell'ordine in cui il connettore li legge: (inizio, fine nel testo pulito, nodo,
    «text» o «tail», testo grezzo). Si saltano gli stessi elementi del connettore."""
    salta = set(connettore.cfg["skip_elements"])
    out: list = []
    pos = 0

    def aggiungi(nodo, dove: str, grezzo: str | None):
        nonlocal pos
        pulito = _clean(grezzo)
        if pulito:
            out.append((pos, pos + len(pulito), nodo, dove, grezzo))
            pos += len(pulito)

    def cammina(el):
        aggiungi(el, "text", el.text)
        for figlio in el:
            if isinstance(figlio.tag, str) and _local(figlio) not in salta:
                cammina(figlio)
            aggiungi(figlio, "tail", figlio.tail)
    cammina(p)
    return out


def _da_pulito_a_grezzo(grezzo: str, i: int) -> int:
    """La posizione nel testo grezzo che corrisponde a ``i`` nel testo pulito (spazi consecutivi ridotti a uno)."""
    pulito = 0
    j = 0
    while j < len(grezzo) and pulito < i:
        if grezzo[j].isspace():
            while j < len(grezzo) and grezzo[j].isspace():
                j += 1
        else:
            j += 1
        pulito += 1
    return j


def _unita(connettore, p, body):
    """L'elemento dell'unità DTS che contiene il paragrafo: quello che porta il secondo numero del percorso (o il
    primo, se il riferimento ne ha uno solo)."""
    catena = []
    x = p
    while x is not None and x is not body:
        if _local(x) in ("div", "p", "l", "ab") and x.get("n"):
            catena.append(x)
        x = x.getparent()
    catena.reverse()
    return catena[min(1, len(catena) - 1)] if catena else p


def frammento(connettore, root, rif: dict, start: int, end: int, superficie: str | None = None) -> Frammento:
    """Il testo TEI dei caratteri [start, end) del passo (posizioni nel testo del segmento) e la sua occorrenza
    nell'unità. PassoNonTrovato se il riferimento non porta a un paragrafo; NonMarcabile se il tratto attraversa
    altri elementi o sta già in un nome."""
    if not rif or not rif.get("ref"):
        raise PassoNonTrovato("il passo non ha un riferimento DTS: va rielaborata la versione (REQ-CON-10)")
    body, p, primo = _paragrafo(connettore, root, rif)
    a, b = rif.get("inizio", 0) + start, rif.get("inizio", 0) + end
    pezzo = next((x for x in _pezzi(connettore, p) if x[0] <= a and b <= x[1]), None)
    if pezzo is None:
        raise NonMarcabile("il tratto attraversa altri elementi del TEI (a capo, rilievi, note): una marcatura "
                           "cambierebbe la struttura")
    inizio, _, nodo, dove, grezzo = pezzo
    contesto = nodo if dove == "text" else nodo.getparent()
    x = contesto
    while x is not None and x is not p.getparent():
        if _local(x) in NOMI:
            raise NonMarcabile(f"il tratto sta già in un nome marcato dall'editore ({_local(x)})", gia_marcato=True)
        x = x.getparent()
    ra, rb = _da_pulito_a_grezzo(grezzo, a - inizio), _da_pulito_a_grezzo(grezzo, b - inizio)
    while rb > ra and grezzo[rb - 1].isspace():
        rb -= 1
    tratto = grezzo[ra:rb]
    if superficie is not None and _clean(tratto).strip() != _clean(superficie).strip():
        raise PassoNonTrovato(f"nell'originale al posto di «{superficie}» c'è «{_clean(tratto).strip()}»: "
                              "l'originale non corrisponde più ai passi importati")
    find = escape(tratto)
    unita = _unita(connettore, p, body)
    con_segno = grezzo[:ra] + _SEGNO + grezzo[ra:]
    try:
        setattr(nodo, dove, con_segno)
        tei = etree.tostring(unita, encoding="unicode", with_tail=False)
    finally:
        setattr(nodo, dove, grezzo)
    prima = tei[:tei.index(_SEGNO)]
    return Frammento(find=find, occurrence=prima.count(find) + 1, primo_testo=primo, unita=tei.replace(_SEGNO, ""))


def marcatura(find: str, kind: str, ref: str) -> str:
    """Lo stesso testo dentro il nome TEI del tipo della scheda, con il rimando allo standOff."""
    tag = ELEMENTO.get(kind)
    if tag is None:
        raise NonMarcabile(f"nessun elemento TEI per le schede di tipo «{kind}»")
    return f'<{tag} ref="#{escape(ref, {chr(34): "&quot;"})}">{find}</{tag}>'


def conta_in(tei: str, find: str) -> int:
    """Quante volte ``find`` compare in un frammento TEI (per controllare sul TEI che Textor espone con DTS)."""
    return tei.count(find)
