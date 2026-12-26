"""Il file delle correzioni per i curatori di un'edizione (REQ-ARR-06, docs/correzioni-curatori.md), senza Django.

Le stesse righe in due forme: una tabella CSV, per chi le lavora in un foglio di calcolo, e una pagina HTML da leggere o
stampare, con in testa l'edizione e la versione a cui si riferiscono.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import csv
import io
from collections.abc import Iterable
from dataclasses import dataclass
from html import escape

from rfm.errori import DatiNonValidi

FORMATI = {"csv": "text/csv; charset=utf-8", "html": "text/html; charset=utf-8"}

#: che cosa si corregge, nell'ordine in cui si legge
TIPI = {
    "marcatura": ("Nomi da marcare o da marcare in un altro modo", "Il testo resta com'è: cambia che cosa è marcato e a quale voce rimanda."),
    "togliere": ("Marcature da togliere", "Queste parole non nominano la voce a cui l'edizione le riconduce."),
    "data": ("Date scritte nel testo", "Date lette in un passo e accettate, che l'edizione può marcare."),
    "unione": ("Voci dell'indice per la stessa persona, luogo o gruppo", "Il passo è un esempio."),
    "identificazione": ("Voci e nomi identificati", "Con una voce dell'indice o con Wikidata. Il passo è un esempio."),
    "tipo": ("Voci del tipo sbagliato", "Per esempio un luogo marcato come persona. Il passo è un esempio."),
    "relazione": ("Relazioni marcate nell'edizione", "Relazioni che l'edizione marca, da correggere o da togliere."),
    "segnalazione": ("Date e marcature da controllare", "Segnalate dai controlli del portale e viste da chi amministra. La correzione spetta a chi cura l'edizione."),
}


@dataclass
class Correzione:
    chiave: str                    # stabile finché la decisione resta: serve a parlarne con il portale
    tipo: str                      # uno di TIPI
    nell_edizione: str
    proposta: str
    documento: str = ""
    titolo: str = ""
    passo: str = ""
    prima: str = ""                # il passo intorno alle parole
    parole: str = ""
    dopo: str = ""
    occorrenza: int | None = None  # quale volta, da 1, se le parole si ripetono nel passo
    certezza: str = ""
    motivo: str = ""
    origine: str = ""
    decisa_il: str = ""
    textor: str = ""               # l'esito, se è già stata inviata a Textor


COLONNE = {
    "chiave": lambda c: c.chiave,
    "tipo": lambda c: c.tipo,
    "documento": lambda c: c.documento,
    "titolo_documento": lambda c: c.titolo,
    "passo": lambda c: c.passo,
    "parole": lambda c: c.parole,
    "occorrenza": lambda c: "" if c.occorrenza is None else c.occorrenza,
    "contesto": lambda c: " ".join(f"{c.prima}{c.parole}{c.dopo}".split()),
    "nell_edizione": lambda c: c.nell_edizione,
    "proposta": lambda c: c.proposta,
    "certezza": lambda c: c.certezza,
    "motivo": lambda c: c.motivo,
    "origine": lambda c: c.origine,
    "decisa_il": lambda c: c.decisa_il,
    "inviata_a_textor": lambda c: c.textor,
}


def scrivi(testata: dict[str, str], righe: Iterable[Correzione], formato: str) -> bytes:
    """Le correzioni nel ``formato`` chiesto; ``testata`` dice di quale edizione e versione sono."""
    if formato not in FORMATI:
        raise DatiNonValidi(f"formato non previsto: {formato} (disponibili: {', '.join(FORMATI)})")
    return (_csv if formato == "csv" else _html)(testata, list(righe))


def _cella(v):
    """Un foglio di calcolo eseguirebbe come formula un testo che comincia così: l'apostrofo lo tiene testo."""
    return f"'{v}" if isinstance(v, str) and v[:1] in ("=", "+", "-", "@", "\t", "\r") else v


def _csv(testata: dict[str, str], righe: list[Correzione]) -> bytes:
    buf = io.StringIO()
    w = csv.writer(buf)
    fisse = ("edizione", "versione")                 # su ogni riga: le tabelle di più edizioni si possono unire
    w.writerow([*fisse, *COLONNE])
    w.writerows([_cella(x) for x in (*(testata.get(k, "") for k in fisse), *(f(c) for f in COLONNE.values()))] for c in righe)
    return buf.getvalue().encode("utf-8-sig")        # con il BOM Excel legge gli accenti


STILE = """body{font:16px/1.5 Georgia,serif;max-width:52rem;margin:2rem auto;padding:0 1rem;color:#222}
h1{font-size:1.6rem}h2{font-size:1.2rem;margin-top:2rem;border-bottom:1px solid #bbb}
dl{display:grid;grid-template-columns:max-content 1fr;gap:.1rem .8rem;margin:.3rem 0}dt{color:#666}dd{margin:0;overflow-wrap:anywhere}
article{padding:.6rem 0;border-bottom:1px solid #ddd;break-inside:avoid}article h3{font-size:1rem;margin:0}
.passo{margin:.3rem 0}.nota,.chiave{color:#666;font-size:.85rem}mark{background:#fbe9a9}"""


def _html(testata: dict[str, str], righe: list[Correzione]) -> bytes:
    e = escape
    out = ["<!DOCTYPE html>", '<html lang="it"><head><meta charset="utf-8">',
           '<meta name="viewport" content="width=device-width,initial-scale=1">',
           f"<title>Correzioni per i curatori: {e(testata['edizione'])}</title><style>{STILE}</style></head><body>",
           f"<h1>Correzioni per i curatori</h1><dl>{_voci((k.replace('_', ' '), v) for k, v in testata.items())}</dl>",
           "<p>Ogni voce viene da una decisione presa nel portale leggendo questa edizione. Il testo della fonte non si "
           "corregge: si propongono marcature, date, voci dell'indice e relazioni, e chi cura l'edizione decide.</p>"]
    if not righe:
        out.append("<p>Nessuna correzione.</p>")
    for tipo, (titolo, nota) in TIPI.items():
        qui = [c for c in righe if c.tipo == tipo]
        if not qui:
            continue
        out.append(f"<section><h2>{e(titolo)} ({len(qui)})</h2><p class=\"nota\">{e(nota)}</p>")
        for c in qui:
            dove = ", ".join(x for x in (c.titolo or c.documento, c.documento if c.titolo and c.titolo != c.documento else "",
                                         c.passo) if x)
            passo = f'<p class="passo">{e(c.prima)}<mark>{e(c.parole)}</mark>{e(c.dopo)}</p>' if c.parole else ""
            volta = f"{c.occorrenza}ª volta nel passo" if c.occorrenza and c.occorrenza > 1 else ""
            out.append(f"<article><h3>{e(dove or 'Tutta l’edizione')}</h3>{passo}<dl>" + _voci((
                ("parole", f"«{c.parole}», {volta}" if volta else ""), ("nell'edizione", c.nell_edizione),
                ("proposta", c.proposta), ("motivo", c.motivo), ("certezza", c.certezza), ("origine", c.origine),
                ("decisa il", c.decisa_il), ("Textor", c.textor))) + f'</dl><p class="chiave">{e(c.chiave)}</p></article>')
        out.append("</section>")
    return "\n".join([*out, "</body></html>"]).encode("utf-8")


def _voci(coppie) -> str:
    return "".join(f"<dt>{escape(k)}</dt><dd>{escape(v)}</dd>" for k, v in coppie if v)
