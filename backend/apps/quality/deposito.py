"""Le anomalie trovate da un controllo, tenute su disco finché non si confrontano con quelle registrate.

I controlli sull'intera base ne trovano decine di migliaia, ognuna con le sue prove: tutte insieme in memoria
occupavano centinaia di MB. Qui si scrivono a blocchi in un file temporaneo, che sparisce da solo, e si rileggono in
ordine quante volte serve. Si calcola tutto prima di scrivere nel database, così le righe delle anomalie restano
bloccate solo per il tempo della scrittura, e non per tutta la durata del controllo.

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516). AGPL-3.0-or-later.
"""
from __future__ import annotations

import pickle
import tempfile
from collections.abc import Iterable, Iterator
from itertools import islice

BLOCCO = 500


class Deposito:
    def __init__(self, elementi: Iterable = ()):
        self._file = tempfile.TemporaryFile(prefix="msn-anomalie-")
        self._posizioni: list[int] = []
        self._n = 0
        self.aggiungi(elementi)

    def aggiungi(self, elementi: Iterable) -> None:
        resto = iter(elementi)
        while blocco := list(islice(resto, BLOCCO)):
            self._posizioni.append(self._file.seek(0, 2))
            pickle.dump(blocco, self._file, pickle.HIGHEST_PROTOCOL)
            self._n += len(blocco)

    def __len__(self) -> int:
        return self._n

    def __iter__(self) -> Iterator:
        for posizione in self._posizioni:
            self._file.seek(posizione)
            yield from pickle.load(self._file)
