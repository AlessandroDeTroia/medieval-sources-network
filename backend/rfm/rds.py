"""Lettore minimo dei file ``.rds`` di R che contengono una tabella (data.frame).

Serve a leggere ``regesta_raw.rds`` dei dati di replica dei Regesta Imperii senza dipendenze in più: il
formato di serializzazione di R (versioni 2 e 3, XDR, compresso con gzip) è descritto nel manuale
«R Internals», sezione 1.8 «Serialization formats». Si leggono solo i tipi che compaiono nelle tabelle:
vettori di testo, numeri interi, reali e logici, liste, attributi, simboli e le forme compatte ALTREP
che R 3.5 e successivi scrivono (sequenze di interi e di reali, vettori «wrap» e testi differiti).
Ogni altro tipo ferma la lettura con un errore che lo nomina.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import gzip
import math
import struct
from pathlib import Path

NA_INT = -2 ** 31
NILVALUE, GLOBALENV, EMPTYENV, BASEENV, MISSINGARG, BASENAMESPACE = 254, 253, 242, 241, 251, 247
REF, ALTREP, ATTRLIST = 255, 238, 239
SYM, LIST, CHAR, LGL, INT, REAL, STR, VEC = 1, 2, 9, 10, 13, 14, 16, 19
VUOTI = {NILVALUE, GLOBALENV, EMPTYENV, BASEENV, MISSINGARG, BASENAMESPACE}


class FormatoNonSupportato(ValueError):
    pass


class _Simbolo(str):
    pass


class _Lettore:
    def __init__(self, dati: bytes):
        self.d, self.i, self.rif = dati, 0, []

    def int(self) -> int:
        v = struct.unpack_from(">i", self.d, self.i)[0]
        self.i += 4
        return v

    def interi(self, n: int) -> list:
        v = struct.unpack_from(f">{n}i", self.d, self.i)
        self.i += 4 * n
        return [None if x == NA_INT else x for x in v]

    def reali(self, n: int) -> list[float]:
        v = struct.unpack_from(f">{n}d", self.d, self.i)
        self.i += 8 * n
        return list(v)

    def intestazione(self):
        if self.d[:2] != b"X\n":
            raise FormatoNonSupportato("serve il formato XDR (file salvato con saveRDS)")
        self.i = 2
        versione = self.int()
        self.int(), self.int()
        if versione == 3:
            n = self.int()
            self.i += n                                   # codifica nativa, non serve: i testi dicono la loro
        elif versione != 2:
            raise FormatoNonSupportato(f"versione di serializzazione {versione}")

    def attributi(self, flags: int) -> dict:
        return self._lista_coppie(self.voce()) if flags & (1 << 9) else {}

    @staticmethod
    def _lista_coppie(p) -> dict:
        return dict(p) if isinstance(p, list) and all(isinstance(x, tuple) for x in p) else {}

    def voce(self):
        flags = self.int()
        tipo = flags & 0xFF
        if tipo in VUOTI:
            return None
        if tipo == REF:
            indice = flags >> 8 or self.int()
            return self.rif[indice - 1]
        if tipo == SYM:
            s = _Simbolo(self.voce() or "")
            self.rif.append(s)
            return s
        if tipo in (LIST, ATTRLIST):                       # lista di coppie (attributi): [(nome, valore), ...]
            out = []
            while True:
                if flags & (1 << 9):
                    self.voce()
                nome = self.voce() if flags & (1 << 10) else None
                out.append((nome, self.voce()))
                flags = self.int()
                if flags & 0xFF in VUOTI:
                    return out
                if flags & 0xFF not in (LIST, ATTRLIST):
                    raise FormatoNonSupportato(f"lista di coppie che finisce con il tipo {flags & 0xFF}")
        if tipo == CHAR:
            n = self.int()
            if n == -1:
                return None
            s = self.d[self.i:self.i + n]
            self.i += n
            return s.decode("latin-1" if flags & (1 << 14) else "utf-8")   # LATIN1_MASK; altrimenti UTF-8 o ASCII
        if tipo in (LGL, INT):
            v = self.interi(self.int())
            v = [None if x is None else bool(x) for x in v] if tipo == LGL else v
        elif tipo == REAL:
            v = self.reali(self.int())
        elif tipo == STR:
            v = [self.voce() for _ in range(self.int())]
        elif tipo == VEC:
            v = [self.voce() for _ in range(self.int())]
        elif tipo == ALTREP:
            info, stato, attr = self.voce(), self.voce(), self.voce()
            return _Valore(self._altrep(info, stato), self._lista_coppie(attr))
        else:
            raise FormatoNonSupportato(f"tipo R {tipo}")
        return _Valore(v, self.attributi(flags))

    @staticmethod
    def _altrep(info, stato) -> list:
        classe = info[0][1] if isinstance(info, list) and info else ""
        if classe == "compact_intseq":
            n, inizio, passo = (int(x) for x in _grezzo(stato))
            return [inizio + k * passo for k in range(n)]
        if classe == "compact_realseq":
            n, inizio, passo = _grezzo(stato)
            return [inizio + k * passo for k in range(int(n))]
        if str(classe).startswith("wrap_"):
            return list(_grezzo(_grezzo(stato)[0]))
        if classe == "deferred_string":
            originale = _grezzo(stato[0][1] if isinstance(stato, list) and stato and isinstance(stato[0], tuple)
                                else stato)
            return [None if x is None or (isinstance(x, float) and math.isnan(x)) else
                    (str(int(x)) if isinstance(x, float) and x.is_integer() else str(x)) for x in originale]
        raise FormatoNonSupportato(f"forma compatta di R non riconosciuta: {classe}")


class _Valore:
    def __init__(self, valori, attributi: dict):
        self.valori, self.attributi = valori, attributi


def _grezzo(v):
    return v.valori if isinstance(v, _Valore) else v


def leggi_tabella(percorso: str | Path) -> dict[str, list]:
    """Colonne di un data.frame salvato con ``saveRDS``: nome → valori (None per NA nei testi e negli interi)."""
    dati = Path(percorso).read_bytes()
    if dati[:2] == b"\x1f\x8b":
        dati = gzip.decompress(dati)
    elif dati[:3] in (b"BZh", b"\xfd7z"):
        raise FormatoNonSupportato("file compresso con bzip2 o xz: salvarlo con saveRDS(compress = 'gzip')")
    r = _Lettore(dati)
    r.intestazione()
    tabella = r.voce()
    if not isinstance(tabella, _Valore) or "names" not in tabella.attributi:
        raise FormatoNonSupportato("il file non contiene una tabella con nomi di colonna")
    nomi = _grezzo(tabella.attributi["names"])
    return {n: list(_grezzo(c)) for n, c in zip(nomi, tabella.valori)}


def righe(percorso: str | Path):
    colonne = leggi_tabella(percorso)
    nomi = list(colonne)
    for valori in zip(*colonne.values()):
        yield dict(zip(nomi, valori))
