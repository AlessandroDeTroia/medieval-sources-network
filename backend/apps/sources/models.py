"""Fonti, corpora, versioni importate, documenti e segmenti di testo."""
from pathlib import Path

from django.conf import settings
from django.contrib.postgres.indexes import GinIndex
from django.contrib.postgres.search import SearchVector
from django.db import models


class Corpus(models.Model):
    """Raccolta di fonti di un'area (Mezzogiorno, Comuni, Impero...)."""
    slug = models.SlugField(unique=True)
    name = models.CharField(max_length=200)
    area = models.CharField(max_length=100, blank=True)
    description = models.TextField(blank=True)
    # periodo coperto dalla raccolta: ultimo anello della datazione ereditata (REQ-ARR-26, docs/date-ereditate.md)
    copertura_da = models.DateField(null=True, blank=True, help_text="Primo giorno del periodo coperto dalla raccolta")
    copertura_a = models.DateField(null=True, blank=True, help_text="Ultimo giorno del periodo coperto dalla raccolta")
    datazione_nota = models.TextField(blank=True, help_text="Chi dichiara il periodo coperto, con il riferimento")

    class Meta:
        verbose_name_plural = "corpora"

    def __str__(self):
        return self.name


class GruppoFonti(models.Model):
    """Più fonti che stanno insieme, come i volumi di una serie (es. i Registri della cancelleria angioina): REQ-UI-27.
    Diverso dal corpus, che è una raccolta per area e porta una copertura che entra nella datazione ereditata: il
    gruppo serve a mostrare e a scegliere le fonti insieme, e non cambia le date. Una fonte sta in un solo gruppo."""
    slug = models.SlugField(unique=True)
    nome = models.CharField(max_length=200)
    descrizione = models.TextField(blank=True)
    creato_da = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    creato_il = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["nome"]
        verbose_name = "gruppo di fonti"
        verbose_name_plural = "gruppi di fonti"

    def __str__(self):
        return self.nome


class Source(models.Model):
    """Un'edizione o una collezione di un portale (es. Pseudo-Iamsilla in Textor)."""
    class Kind(models.TextChoices):
        NARRATIVA = "narrativa"
        DOCUMENTARIA = "documentaria"
        EPISTOLARE = "epistolare"

    slug = models.SlugField(max_length=200, unique=True)
    title = models.CharField(max_length=300)
    portal = models.CharField(max_length=100, help_text="Portale di provenienza, es. Textor")
    portal_url = models.URLField(blank=True)
    connector = models.CharField(max_length=100, help_text="Nome del plugin connettore")
    kind = models.CharField(max_length=20, choices=Kind.choices)
    editor = models.CharField(max_length=300, blank=True)
    licence = models.CharField(max_length=100, blank=True)
    corpora = models.ManyToManyField(Corpus, related_name="sources", blank=True)
    # Due tempi diversi dell'opera (REQ-ARR-26, docs/date-ereditate.md). Si eredita solo il tempo coperto, cioè
    # quello dei fatti narrati o degli atti registrati; il tempo di redazione si mostra e non si eredita. La data
    # della pubblicazione moderna dell'edizione non è una data storica e non si eredita mai.
    copertura_da = models.DateField(null=True, blank=True, help_text="Primo giorno del periodo dei fatti o degli atti")
    copertura_a = models.DateField(null=True, blank=True, help_text="Ultimo giorno del periodo dei fatti o degli atti")
    redazione_da = models.DateField(null=True, blank=True, help_text="Primo giorno possibile della redazione")
    redazione_a = models.DateField(null=True, blank=True, help_text="Ultimo giorno possibile della redazione")
    datazione_nota = models.TextField(blank=True, help_text="Chi dichiara copertura e redazione, con il riferimento")

    class OrigineData(models.TextChoices):
        """Da dove vengono copertura e redazione (REQ-ARR-30); una data scritta a mano non si tocca mai."""
        NESSUNA = "", "nessuna"
        MANUALE = "manuale", "scritta a mano"
        TEI = "tei", "intestazione TEI"
        CATALOGO = "catalogo", "catalogo del portale"
        DOCUMENTI = "documenti", "date dei documenti"
        TESTO = "testo", "date marcate nel testo"

    copertura_origine = models.CharField(max_length=10, choices=OrigineData.choices, blank=True, default="")
    # quanto è certa la data di redazione, come per i documenti e i fatti (REQ-MOD-06); vuota: nessuno lo dichiara
    redazione_cert = models.CharField(max_length=10, blank=True, default="", choices=[
        ("high", "alta"), ("medium", "media"), ("low", "bassa")], help_text="Certezza della data di redazione")
    redazione_origine = models.CharField(max_length=10, choices=OrigineData.choices, blank=True, default="")

    # Versione in uso (REQ-AGG-08): vuota vuol dire «l'ultima importata», che è la regola. Un amministratore può
    # fissare una versione precedente, con il motivo; le reti, Esplora e i controlli del portale usano quella.
    versione_in_uso = models.ForeignKey("SourceVersion", null=True, blank=True, on_delete=models.SET_NULL, related_name="+",
                                        help_text="Vuoto: vale l'ultima versione importata")
    versione_motivo = models.TextField(blank=True, help_text="Perché si usa una versione diversa dall'ultima")
    versione_scelta_da = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                           related_name="+")
    versione_scelta_il = models.DateTimeField(null=True, blank=True)

    # Fonte disattivata (REQ-AGG-09): resta nella base con tutte le versioni, ma non conta da nessuna parte (schede,
    # reti, Esplora, mappe, date, controlli) e non si aggiorna più di notte. Solo un amministratore, con il motivo.
    attiva = models.BooleanField(default=True, help_text="Spenta: la fonte non conta da nessuna parte e non si aggiorna di notte")
    disattivata_motivo = models.TextField(blank=True)
    disattivata_da = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    disattivata_il = models.DateTimeField(null=True, blank=True)

    # Gruppo e nome (REQ-UI-27). ``title`` è il nome che il portale mostra ovunque; ``titolo_portale`` è quello che
    # arriva dal portale (catalogo o intestazione TEI). Un amministratore può scegliere un nome diverso e riportarlo
    # al predefinito; finché non lo sceglie, il nome segue il portale.
    gruppo = models.ForeignKey(GruppoFonti, null=True, blank=True, on_delete=models.SET_NULL, related_name="fonti")
    ordine_nel_gruppo = models.PositiveIntegerField(null=True, blank=True, help_text="Posizione nel gruppo, es. il numero del volume")
    titolo_portale = models.CharField(max_length=300, blank=True, help_text="Il titolo dato dal portale")
    nome_scelto = models.BooleanField(default=False, help_text="Il nome mostrato è stato scelto da un amministratore")
    nome_scelto_da = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    nome_scelto_il = models.DateTimeField(null=True, blank=True)

    def save(self, *args, **kwargs):
        if not self.titolo_portale:                  # alla creazione il titolo viene dal portale
            self.titolo_portale = self.title
            if kwargs.get("update_fields") is not None:
                kwargs["update_fields"] = {*kwargs["update_fields"], "titolo_portale"}
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title


class SourceVersion(models.Model):
    """Una versione scaricata di una fonte, con diagnosi, indicatori ed esito."""
    class Outcome(models.TextChoices):
        IN_ATTESA = "in attesa"
        ACCETTATO = "accettato"
        RISERVA = "accettato con riserva"
        QUARANTENA = "in quarantena"
        RIFIUTATO = "rifiutato"

    source = models.ForeignKey(Source, on_delete=models.CASCADE, related_name="versions")
    label = models.CharField(max_length=100, blank=True, help_text="Versione dichiarata dalla fonte")
    doi = models.CharField(max_length=200, blank=True)
    sha256 = models.CharField(max_length=64)
    file_path = models.CharField(max_length=500, help_text="Originale conservato, relativo all'archivio delle fonti (MSN_SOURCE_STORE)")
    retrieved_at = models.DateTimeField(auto_now_add=True)
    meta = models.JSONField(default=dict, blank=True)
    diagnosis = models.JSONField(default=list, blank=True)
    indicators = models.JSONField(default=dict, blank=True)
    evaluation = models.JSONField(default=dict, blank=True)
    # validità rispetto agli schemi dichiarati (REQ-VAL-11) e confronto con la versione precedente (REQ-VAL-16)
    schema = models.JSONField(default=dict, blank=True)
    confronto = models.JSONField(default=dict, blank=True)
    outcome = models.CharField(max_length=30, choices=Outcome.choices, default=Outcome.IN_ATTESA)
    outcome_reason = models.TextField(blank=True, help_text="Motivazione obbligatoria per riammissione o rifiuto")
    outcome_decided_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                           related_name="+", help_text="Chi ha deciso l'esito dell'edizione")
    outcome_decided_at = models.DateTimeField(null=True, blank=True)

    @property
    def stored_path(self) -> Path:
        """Percorso dell'originale: relativo all'archivio delle fonti, così la base di dati si sposta tra installazioni."""
        p = Path(self.file_path)
        return p if p.is_absolute() else Path(settings.SOURCE_STORE) / p

    class Meta:
        ordering = ["-retrieved_at"]
        constraints = [models.UniqueConstraint(fields=["source", "sha256"], name="versione_unica_per_impronta")]

    def __str__(self):
        return f"{self.source} ({self.label or self.sha256[:8]})"


class Document(models.Model):
    """Unità documentaria: una carta, una lettera, una sezione di cronaca."""
    version = models.ForeignKey(SourceVersion, on_delete=models.CASCADE, related_name="documents")
    xml_id = models.CharField(max_length=200)
    title = models.CharField(max_length=500, blank=True)
    doc_type = models.CharField(max_length=50, blank=True, help_text="charta, notitia, cronaca...")
    date_not_before = models.DateField(null=True, blank=True)
    date_not_after = models.DateField(null=True, blank=True)
    date_cert = models.CharField(max_length=10, blank=True)
    attrs = models.JSONField(default=dict, blank=True,
                             help_text="Clausola di datazione, tradizione, luogo di redazione, tipologia della fonte")
    # che cosa il connettore vi ha letto (REQ-AGG-04, apps.sources.mirata): uguale, il documento non si rifà
    impronta = models.CharField(max_length=64, blank=True, default="", editable=False)

    def clean(self):
        from apps.factoids.models import check_interval
        check_interval(self.date_not_before, self.date_not_after, prefix="date_")

    def __str__(self):
        return self.title or self.xml_id


class Segment(models.Model):
    """Segmento di testo (frase o paragrafo) a cui puntano menzioni e factoid."""
    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="segments")
    level = models.CharField(max_length=20, default="sentence")
    division = models.CharField(max_length=100, blank=True)
    paragraph = models.PositiveIntegerField(default=0)
    index = models.PositiveIntegerField()
    text = models.TextField()
    # data propria della frase o del paragrafo, quando il testo la dà (oggi nessun connettore la riempie):
    # senza, il segmento eredita quella del documento, poi della fonte, poi della raccolta (REQ-ARR-26)
    date_not_before = models.DateField(null=True, blank=True)
    date_not_after = models.DateField(null=True, blank=True)
    # dove sta il passo nell'edizione d'origine (REQ-CON-10). Per Textor: «testo» (xml:id del TEI del testo),
    # «ref» (riferimento DTS «sezione.unità»), «p» (quale paragrafo dell'unità, da 0) e «inizio» (dove comincia la
    # frase nel testo del paragrafo, letto come lo legge il connettore). Vuoto per le altre fonti.
    riferimento = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["document", "index"]
        indexes = [models.Index(fields=["document", "index"]),
                   # ricerca per parola nei testi (REQ-NF-16): «simple» non riduce le parole alla radice, perché
                   # PostgreSQL non ha un dizionario per il latino medievale
                   GinIndex(SearchVector("text", config="simple"), name="segmento_parole")]


class Edizione(models.Model):
    """Un'edizione elencata nel catalogo di un portale, importata o no (rfm.portali)."""
    portale = models.CharField(max_length=100, help_text="Connettore del portale: textor o mezzogiorno-medievale")
    codice = models.CharField(max_length=200, help_text="Identificativo dell'edizione nel portale")
    titolo = models.CharField(max_length=500)
    url = models.URLField(max_length=500, help_text="Pagina dell'edizione (Textor) o archivio da scaricare")
    gruppo = models.CharField(max_length=200, blank=True)
    curatori = models.CharField(max_length=500, blank=True)
    periodo = models.CharField(max_length=100, blank=True)
    consistenza = models.CharField(max_length=100, blank=True)
    doi = models.CharField(max_length=200, blank=True)
    dimensione = models.CharField(max_length=50, blank=True)
    note = models.TextField(blank=True)
    tipo = models.CharField(max_length=20, choices=Source.Kind.choices, default=Source.Kind.DOCUMENTARIA,
                            help_text="Tipo di fonte proposto all'importazione")
    presente = models.BooleanField(default=True, help_text="Ancora elencata nell'ultimo controllo del catalogo")
    visto_il = models.DateTimeField(null=True, blank=True)
    fonte = models.ForeignKey(Source, null=True, blank=True, on_delete=models.SET_NULL, related_name="edizioni",
                              help_text="Fonte del portale in cui l'edizione è importata")
    segui = models.BooleanField(default=False, help_text="Controllare ogni notte se c'è una versione nuova")
    controllata_il = models.DateTimeField(null=True, blank=True)
    esito = models.CharField(max_length=500, blank=True, help_text="Esito dell'ultimo scaricamento")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["portale", "codice"], name="edizione_unica_per_portale")]
        ordering = ["portale", "gruppo", "codice"]
        verbose_name_plural = "edizioni"

    def __str__(self):
        return f"{self.titolo} ({self.codice})"

    @property
    def slug_fonte(self) -> str:
        """Slug della fonte creata dall'importazione: mm-<sigla> per Mezzogiorno, mgh-<bsb> per openMGH, il codice
        per Textor."""
        prefisso = {"mezzogiorno-medievale": "mm-", "openmgh": "mgh-"}.get(self.portale, "")
        return f"{prefisso}{self.codice}"


class Concordanza(models.Model):
    """Lo stesso atto in due edizioni: da una tavola di concordanza pubblicata o proposto dal portale (REQ-VAL-32).

    Una proposta resta tale finché un amministratore non la accetta o la rifiuta con una motivazione; una
    riga di tavola è accettata per l'autorità di chi l'ha pubblicata, che resta citata in ``tavola``.
    """

    class Relazione(models.TextChoices):
        STESSO_ATTO = "stesso_atto", "stesso atto"
        REGESTO = "regesto", "regesto dell'atto"
        COPIA = "copia", "copia o inserto"
        CITATO = "citato", "citato nell'altro"

    class Origine(models.TextChoices):
        TAVOLA = "tavola", "tavola di concordanza"
        PROPOSTA = "proposta", "proposta del portale"

    class Stato(models.TextChoices):
        PROPOSTA = "proposta", "proposta"
        ACCETTATA = "accettata", "accettata"
        RIFIUTATA = "rifiutata", "rifiutata"

    documento_a = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="concordanze_a")
    documento_b = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="concordanze_b")
    relazione = models.CharField(max_length=20, choices=Relazione.choices, default=Relazione.STESSO_ATTO)
    origine = models.CharField(max_length=20, choices=Origine.choices)
    tavola = models.CharField(max_length=300, blank=True, help_text="Tavola di concordanza o modulo che l'ha proposta")
    evidenza = models.JSONField(default=dict, blank=True)
    stato = models.CharField(max_length=20, choices=Stato.choices, default=Stato.PROPOSTA)
    motivazione = models.TextField(blank=True)
    decisa_da = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    decisa_il = models.DateTimeField(null=True, blank=True)
    creata_il = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["documento_a", "documento_b"]
        constraints = [models.UniqueConstraint(fields=["documento_a", "documento_b", "relazione"], name="concordanza_unica")]

    def __str__(self):
        return f"{self.documento_a} ↔ {self.documento_b} ({self.get_relazione_display()}, {self.stato})"


class DataNelTesto(models.Model):
    """Una data scritta in un passo e non marcata, trovata da un modulo (REQ-ARR-32, ``rfm.date_nel_testo``).

    È una proposta: se un amministratore la accetta diventa la data propria del passo (``Segment.date_not_before``
    e ``date_not_after``), che i passi ereditano altrimenti dal documento (REQ-ARR-26). Un passo ha una data propria
    sola: le altre che vi si accettano restano registrate come lette bene (``del_passo`` falso) e non la cambiano.
    Accettata o rifiutata, resta con la motivazione e il modulo non la ripropone.
    """

    class Stato(models.TextChoices):
        PROPOSTA = "proposta", "proposta"
        ACCETTATA = "accettata", "accettata"
        RIFIUTATA = "rifiutata", "rifiutata"

    segmento = models.ForeignKey(Segment, on_delete=models.CASCADE, related_name="date_nel_testo")
    start = models.PositiveIntegerField()
    end = models.PositiveIntegerField()
    testo = models.CharField(max_length=500)
    not_before = models.DateField()
    not_after = models.DateField()
    precisione = models.CharField(max_length=10, help_text="anno, mese o giorno")
    certezza = models.CharField(max_length=10, help_text="high, medium o low, come le menzioni")
    metodo = models.CharField(max_length=50, blank=True)
    evidenza = models.JSONField(default=dict, blank=True)
    resp = models.CharField(max_length=200, help_text="Modulo con versione")
    stato = models.CharField(max_length=20, choices=Stato.choices, default=Stato.PROPOSTA)
    del_passo = models.BooleanField(default=True, help_text="Se accettata: è la data propria del passo, o un'altra data "
                                                            "che il passo nomina?")
    motivazione = models.TextField(blank=True)
    decisa_da = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    decisa_il = models.DateTimeField(null=True, blank=True)
    creata_il = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["segmento", "start"]
        # sullo stesso tratto una data si propone una volta sola; una lettura diversa può stare accanto a un rifiuto
        constraints = [models.UniqueConstraint(fields=["segmento", "start", "end", "not_before", "not_after"],
                                               name="data_nel_testo_unica_per_data")]
        verbose_name_plural = "date nel testo"

    def __str__(self):
        return f"{self.testo} ({self.not_before}–{self.not_after}, {self.stato})"


class LavoroNonRitrovato(models.Model):
    """Una decisione presa su un passo che la lettura nuova della fonte non contiene più, o non più così
    (``apps.sources.conservazione``). Non conta da nessuna parte: resta scritta perché qualcuno possa rifarla."""
    versione = models.ForeignKey(SourceVersion, on_delete=models.CASCADE, related_name="lavoro_non_ritrovato",
                                 help_text="La versione in cui la decisione non ha trovato posto")
    dalla_versione = models.ForeignKey(SourceVersion, null=True, blank=True, on_delete=models.SET_NULL, related_name="+",
                                       help_text="La versione su cui era stata presa: la stessa, se è stata riletta")
    tipo = models.CharField(max_length=20, help_text="menzione, relazione, data o concordanza")
    descrizione = models.CharField(max_length=500)
    motivo = models.CharField(max_length=200)
    documento_xml_id = models.CharField(max_length=200, blank=True)
    indice_segmento = models.PositiveIntegerField(null=True, blank=True)
    passo = models.TextField(blank=True, help_text="Il testo del passo com'era")
    dati = models.JSONField(default=dict, help_text="La decisione per intero: stato, nota, chi e quando")
    creato_il = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-creato_il", "-pk"]
        verbose_name = "decisione non ritrovata"
        verbose_name_plural = "decisioni non ritrovate"

    def __str__(self):
        return f"{self.tipo}: {self.descrizione}"


class ChiaveServizio(models.Model):
    """La chiave di un servizio esterno, come quella delle proposte verso Textor (REQ-CON-12), cifrata.

    Si tratta come una password: la inserisce un amministratore, poi nessuno la rilegge per intero, né
    nell'interfaccia né nelle risposte dell'API; resta solo un indizio (inizio e ultime quattro cifre) per
    riconoscerla. La chiave di cifratura non sta nel database (``apps.sources.chiavi``): chi copia il database non
    legge la chiave. Non è registrata nell'amministrazione di Django."""

    class Servizio(models.TextChoices):
        TEXTOR = "textor", "Textor (proposte)"

    servizio = models.CharField(max_length=30, choices=Servizio.choices, unique=True)
    cifrata = models.BinaryField(editable=False)
    indizio = models.CharField(max_length=40, help_text="Inizio e ultime cifre, per riconoscerla senza mostrarla")
    salvata_da = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    salvata_il = models.DateTimeField()
    verificata_il = models.DateTimeField(null=True, blank=True)
    esito_verifica = models.CharField(max_length=20, blank=True)
    messaggio_verifica = models.TextField(blank=True)

    class Meta:
        verbose_name = "chiave di un servizio"
        verbose_name_plural = "chiavi dei servizi"

    def __str__(self):
        return f"{self.get_servizio_display()} ({self.indizio})"

    __repr__ = __str__     # anche nei registri e nei messaggi d'errore, mai il contenuto cifrato


class InvioTextor(models.Model):
    """Una proposta inviata a Textor per un'edizione (REQ-CON-11): la richiesta esatta, mostrata prima
    all'amministratore che l'ha confermata, e la risposta.

    L'identificativo verso Textor (``id_esterno``) resta lo stesso se l'invio si ripete dopo un errore: Textor non
    registra due volte la stessa proposta. Lo stato delle voci si legge poi da Textor (REQ-CON-13)."""

    class Stato(models.TextChoices):
        INVIATO = "inviato", "inviato"                  # Textor l'ha ricevuto (2xx)
        RIFIUTATO = "rifiutato", "rifiutato da Textor"  # 4xx: chiave, permessi o richiesta non valida
        NON_INVIATO = "non_inviato", "non inviato"      # Textor irraggiungibile o errore del server: si può riprovare

    edizione = models.CharField(max_length=200, help_text="Codice dell'edizione in Textor")
    id_esterno = models.CharField(max_length=80, unique=True, help_text="Identificativo della proposta verso Textor")
    id_textor = models.CharField(max_length=80, blank=True, help_text="Identificativo dato da Textor, se lo restituisce")
    richiesta = models.JSONField(help_text="Il corpo inviato, identico all'anteprima confermata")
    stato = models.CharField(max_length=20, choices=Stato.choices, default=Stato.NON_INVIATO)
    codice_http = models.PositiveSmallIntegerField(null=True, blank=True)
    risposta = models.JSONField(null=True, blank=True)
    messaggio = models.TextField(blank=True)
    tentativi = models.PositiveSmallIntegerField(default=0)
    inviato_da = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    creato_il = models.DateTimeField(auto_now_add=True)
    inviato_il = models.DateTimeField(null=True, blank=True)
    stato_letto_il = models.DateTimeField(null=True, blank=True)
    risposta_stato = models.JSONField(null=True, blank=True, help_text="L'ultima risposta di Textor sullo stato, com'era")

    class Meta:
        ordering = ["-creato_il"]
        verbose_name = "invio a Textor"
        verbose_name_plural = "invii a Textor"

    def __str__(self):
        return f"{self.id_esterno} → {self.edizione} ({self.stato})"


class VoceTextor(models.Model):
    """Una voce di un invio a Textor e la decisione dei curatori su di essa. Ogni cosa del portale (una menzione,
    una data, un'unione…) entra in una voce sola per edizione: non si propone due volte."""

    class Esito(models.TextChoices):
        PENDING = "pending", "in attesa dei curatori"
        APPLIED = "applied", "applicata all'edizione"
        ACCEPTED = "accepted", "accettata"
        REJECTED = "rejected", "rifiutata"
        DUPLICATE = "duplicate", "doppia di un'altra proposta"
        ALREADY_APPLIED = "already_applied", "già applicata"
        ALREADY_PRESENT = "already_present", "già presente nell'edizione"

    invio = models.ForeignKey(InvioTextor, on_delete=models.CASCADE, related_name="voci")
    edizione = models.CharField(max_length=200)
    posizione = models.PositiveSmallIntegerField(help_text="Posizione nella richiesta, da 0")
    origine = models.CharField(max_length=20, help_text="citazione, menzione, data, unione o wikidata")
    origine_id = models.PositiveIntegerField()
    tipo = models.CharField(max_length=20, help_text="markup o suggestion")
    voce = models.JSONField(help_text="La voce come inviata")
    descrizione = models.CharField(max_length=500, blank=True)
    esito = models.CharField(max_length=30, blank=True, help_text="Come lo dice Textor; vuoto finché non si legge")
    nota_textor = models.TextField(blank=True)
    esito_il = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["invio", "posizione"]
        constraints = [models.UniqueConstraint(fields=["origine", "origine_id", "edizione"], name="voce_textor_unica")]

    def __str__(self):
        return f"{self.origine}:{self.origine_id} ({self.tipo}, {self.esito or 'non letto'})"
