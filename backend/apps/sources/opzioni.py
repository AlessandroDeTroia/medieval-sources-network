"""Opzioni dei moduli (REQ-UI-30): leggere, salvare e riportare ai valori predefiniti.

Ogni modulo dichiara in ``rfm.plugins`` le sue opzioni con il valore predefinito. Qui si conservano solo quelle che
un amministratore ha cambiato; :func:`valori` restituisce sempre l'insieme completo, predefinite comprese, così chi
usa le opzioni non deve sapere che cosa è stato cambiato. Ogni cambiamento resta con chi l'ha fatto e quando.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later.
"""
from __future__ import annotations

from apps.prosopography.models import OpzioniModulo
from rfm import plugins
from rfm.errori import DatiNonValidi


def valori(tipo: str, nome: str) -> dict:
    """Le opzioni in vigore: le predefinite, con sopra quelle salvate ancora valide."""
    info = plugins.get(tipo, nome)
    out = info.predefinite()
    salvate = OpzioniModulo.objects.filter(tipo=tipo, nome=nome).values_list("valori", flat=True).first() or {}
    for o in info.opzioni:
        if o.chiave in salvate:
            v = salvate[o.chiave]
            if o.tipo == "ordine" and isinstance(v, list):    # voci aggiunte o tolte dopo: l'ordine scelto resta
                v = [x for x in v if x in o.scelte]
                v += [x for x in o.predefinito if x not in v]
            try:
                out[o.chiave] = o.pulisci(v)
            except ValueError:                        # un valore non più valido (opzione cambiata): vale il predefinito
                pass
    return out


def salva(tipo: str, nome: str, dati: dict, user=None) -> dict:
    """Salva le opzioni date (solo quelle dichiarate); ``ValueError`` con il primo errore, senza salvare nulla."""
    info = plugins.get(tipo, nome)
    per_chiave = {o.chiave: o for o in info.opzioni}
    sconosciute = sorted(set(dati) - set(per_chiave))
    if sconosciute:
        raise DatiNonValidi(f"opzioni non previste: {', '.join(sconosciute)}")
    puliti = {k: per_chiave[k].pulisci(v) for k, v in dati.items()}
    riga, _ = OpzioniModulo.objects.get_or_create(tipo=tipo, nome=nome)
    riga.valori = {**riga.valori, **puliti}
    riga.valori = {k: v for k, v in riga.valori.items() if k in per_chiave and v != per_chiave[k].predefinito}
    riga.aggiornate_da = user if getattr(user, "is_authenticated", False) else None
    riga.save()
    return valori(tipo, nome)


def ripristina(tipo: str, nome: str, chiavi: list[str] | None = None) -> dict:
    """Riporta ai valori predefiniti tutte le opzioni del modulo, o solo quelle indicate."""
    plugins.get(tipo, nome)
    riga = OpzioniModulo.objects.filter(tipo=tipo, nome=nome).first()
    if riga:
        riga.valori = {} if chiavi is None else {k: v for k, v in riga.valori.items() if k not in chiavi}
        riga.save()
    return valori(tipo, nome)


def scheda(info: plugins.PluginInfo) -> dict:
    """Un modulo per il pannello: descrizione, bibliografia, documentazione, opzioni con il valore in vigore."""
    riga = OpzioniModulo.objects.filter(tipo=info.kind, nome=info.name).select_related("aggiornate_da").first()
    in_vigore = valori(info.kind, info.name)
    return {
        "tipo": info.kind, "nome": info.name, "versione": info.version, "descrizione": info.description,
        "riferimenti": info.references, "documentazione": info.documentazione,
        "opzioni": [{**o.come_dict(), "valore": in_vigore[o.chiave], "cambiata": in_vigore[o.chiave] != o.predefinito}
                    for o in info.opzioni],
        "aggiornate_da": riga.aggiornate_da.get_username() if riga and riga.aggiornate_da and riga.valori else None,
        "aggiornate_il": riga.aggiornate_il if riga and riga.valori else None,
    }


def connettore(nome: str):
    """Il connettore con le opzioni in vigore applicate (se ne dichiara)."""
    info = plugins.get("connector", nome)
    c = info.factory()
    if info.opzioni and hasattr(c, "configura"):
        c.configura(valori("connector", nome))
    return c
