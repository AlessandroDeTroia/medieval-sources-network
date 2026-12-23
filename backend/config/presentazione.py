"""Presentazione del portale nella pagina iniziale, per chi la legge senza JavaScript (REQ-NF-13, REQ-UI-49, REQ-NF-22).

I testi sono quelli della pagina «Il progetto» in ogni lingua, che il browser compone con JavaScript. Django non può
leggerli da lì, perché l'interfaccia sta in un'altra immagine: presentazione.json ne è una copia, ricavata dalla pagina
stessa. Un test dell'interfaccia (frontend/tests/presentazione.test.ts) si ferma se le due non coincidono; per rifarla,
nella cartella frontend: npx vitest run tests/presentazione.test.ts -u

Medieval Sources Network – opera di Alessandro De Troia (ORCID 0009-0004-0661-6516), AGPL-3.0-or-later
"""
from __future__ import annotations

import json
from pathlib import Path

# lingua → titolo, apertura, sezioni (titolo e paragrafi), titolo dei progetti collegati e le loro voci
TESTI: dict[str, dict] = json.loads(Path(__file__).with_name("presentazione.json").read_text(encoding="utf-8"))
