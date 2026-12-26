"""Menzioni e factoid: ogni affermazione porta fonte, passo, provenienza e certezza.

Riferimenti: Bradley e Short 2005; Pasin e Bradley 2015.
"""
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from apps.prosopography.models import Entity, Membership
from apps.sources.models import Document, Segment, SourceVersion


class Provenance(models.TextChoices):
    EDITION = "prov-edition", "testo della fonte"
    EDITORIAL = "prov-editorial", "intervento editoriale"
    TRADITION = "prov-tradition", "tradizione"
    NORMALIZATION = "prov-normalization", "normalizzazione"
    INFERENCE = "prov-inference", "inferenza automatica"
    INTERPRETATION = "prov-interpretation", "interpretazione dello studioso"
    EXTERNAL = "prov-external", "fonte esterna"


class Cert(models.TextChoices):
    HIGH = "high", "alta"
    MEDIUM = "medium", "media"
    LOW = "low", "bassa"


class ReviewStatus(models.TextChoices):
    UNREVIEWED = "non verificato"
    VALIDATED = "convalidato"
    CORRECTED = "corretto"
    REJECTED = "rifiutato"
    DEFERRED = "rinviato"             # in sospeso: fuori dalle reti finché non si decide (REQ-VAL-D7)


#: stati che tengono il dato fuori da reti e analisi (REQ-VAL-D7)
FUORI_DALLE_RETI = (ReviewStatus.REJECTED, ReviewStatus.DEFERRED)


class DateOrigine(models.TextChoices):
    """Da dove viene la data del fatto (REQ-MOD-06, ``apps.factoids.date_dei_fatti``)."""
    DOCUMENTO = "documento", "la data del documento che lo attesta"
    PASSO = "passo", "la data propria del passo"
    PRIMA = "prima", "prima della data del passo o del documento, che ne parla al passato"
    STUDIOSO = "studioso", "scritta da uno studioso"


class NelleReti(models.QuerySet):
    def nelle_reti(self):
        """Senza ciò che uno studioso ha rifiutato o rinviato (REQ-VAL-D7)."""
        return self.exclude(status__in=FUORI_DALLE_RETI)


class Mention(models.Model):
    segment = models.ForeignKey(Segment, on_delete=models.CASCADE, related_name="mentions")
    entity = models.ForeignKey(Entity, on_delete=models.CASCADE, related_name="mentions")
    start = models.PositiveIntegerField()
    end = models.PositiveIntegerField()
    surface = models.CharField(max_length=500)
    source_key = models.CharField(max_length=300, blank=True, help_text="Chiave o riferimento usato dalla fonte")
    provenance = models.CharField(max_length=30, choices=Provenance.choices)
    resp = models.CharField(max_length=200, help_text="Curatore o modulo con versione")
    cert = models.CharField(max_length=10, choices=Cert.choices, default=Cert.HIGH)
    status = models.CharField(max_length=20, choices=ReviewStatus.choices, default=ReviewStatus.UNREVIEWED)

    objects = NelleReti.as_manager()

    class Meta:
        indexes = [models.Index(fields=["entity"]), models.Index(fields=["segment"])]


def check_interval(not_before, not_after, prefix: str = "") -> None:
    """Un intervallo di date (notBefore/notAfter) deve avere l'inizio non successivo alla fine."""
    if not_before and not_after and not_before > not_after:
        raise ValidationError({f"{prefix}not_after": "La data finale precede quella iniziale"})


class RelationType(models.Model):
    """Vocabolario controllato e gerarchico, con un nucleo comune ed estensioni per area."""
    code = models.SlugField(unique=True)
    label = models.CharField(max_length=200)
    parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.PROTECT, related_name="children")
    core_category = models.CharField(max_length=50, help_text="Categoria comune: parentela, ufficio, conflitto...")
    symmetric = models.BooleanField(default=False)
    area = models.CharField(max_length=100, blank=True)
    inverse_label = models.CharField(max_length=200, blank=True, help_text="Lettura dal lato dell'oggetto")
    livelli = models.JSONField(default=list, blank=True,
                               help_text="Livelli semantici del tipo (REQ-ARR-18): parentela, politico, feudale...")
    oggetto = models.CharField(max_length=20, blank=True, help_text="persona o luogo")

    def __str__(self):
        return self.label


class Event(models.Model):
    """Evento con più partecipanti: un atto, oppure una battaglia, un'assemblea, un giuramento (REQ-MOD-04).

    Un evento che non è un atto lo registra uno studioso (``apps.factoids.eventi``) e non ha documento: i suoi passi, anche
    di fonti diverse, sono quelli dei partecipanti. Un atto della cancelleria è un evento legato al suo documento, con il luogo di emissione e i
    partecipanti con il loro ruolo (fattoidi di partecipazione); chi l'ha prodotto lo dichiara.
    """
    event_type = models.CharField(max_length=100)
    label = models.CharField(max_length=300, blank=True)
    place = models.ForeignKey(Entity, null=True, blank=True, on_delete=models.SET_NULL, related_name="events_here")
    not_before = models.DateField(null=True, blank=True)
    not_after = models.DateField(null=True, blank=True)
    document = models.ForeignKey(Document, null=True, blank=True, on_delete=models.CASCADE, related_name="events")
    provenance = models.CharField(max_length=30, choices=Provenance.choices, blank=True)
    resp = models.CharField(max_length=200, blank=True)
    cert = models.CharField(max_length=10, choices=Cert.choices, blank=True)

    def clean(self):
        check_interval(self.not_before, self.not_after)


class Factoid(models.Model):
    """Affermazione di un passo di una fonte su una o due entità."""
    class Kind(models.TextChoices):
        RELATION = "relazione"
        PARTICIPATION = "partecipazione"
        ATTRIBUTE = "attributo"

    kind = models.CharField(max_length=20, choices=Kind.choices)
    segment = models.ForeignKey(Segment, on_delete=models.CASCADE, related_name="factoids")
    subject = models.ForeignKey(Entity, on_delete=models.CASCADE, related_name="factoids_as_subject")
    obj = models.ForeignKey(Entity, null=True, blank=True, on_delete=models.CASCADE, related_name="factoids_as_object")
    relation_type = models.ForeignKey(RelationType, null=True, blank=True, on_delete=models.PROTECT)
    tipo_proposto = models.ForeignKey(RelationType, null=True, blank=True, on_delete=models.PROTECT, related_name="+",
                                      help_text="Il tipo di prima, se qualcuno l'ha corretto: il modulo non lo ripropone")
    valore_proposto = models.CharField(max_length=300, blank=True, help_text="Il ruolo o il titolo di prima, se qualcuno "
                                       "l'ha corretto: il modulo non lo ripropone (REQ-MOD-03)")
    event = models.ForeignKey(Event, null=True, blank=True, on_delete=models.CASCADE, related_name="participations")
    role = models.CharField(max_length=100, blank=True)
    sign = models.SmallIntegerField(default=1, help_text="1 positivo, -1 negativo")
    value = models.CharField(max_length=300, blank=True, help_text="Per gli attributi: titolo, ufficio...")
    not_before = models.DateField(null=True, blank=True)
    not_after = models.DateField(null=True, blank=True)
    date_cert = models.CharField(max_length=10, choices=Cert.choices, blank=True)
    # la data del fatto non è quella del documento: se è solo copiata da lì, lo si dice (REQ-MOD-06)
    date_origine = models.CharField(max_length=10, choices=DateOrigine.choices, default=DateOrigine.DOCUMENTO)
    date_nota = models.TextField(blank=True, help_text="Per una data scritta da uno studioso: da dove viene")
    date_da = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    date_il = models.DateTimeField(null=True, blank=True)
    provenance = models.CharField(max_length=30, choices=Provenance.choices)
    resp = models.CharField(max_length=200)
    cert = models.CharField(max_length=10, choices=Cert.choices, default=Cert.HIGH)
    status = models.CharField(max_length=20, choices=ReviewStatus.choices, default=ReviewStatus.UNREVIEWED)
    # revisione delle relazioni (REQ-ARR-17): chi ha deciso, quando e perché; per le relazioni aggiunte a mano, la nota
    nota = models.TextField(blank=True)
    decisa_da = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                  related_name="+")
    decisa_il = models.DateTimeField(null=True, blank=True)

    objects = NelleReti.as_manager()

    def clean(self):
        check_interval(self.not_before, self.not_after)


class Indizio(models.Model):
    """Un passo che sostiene un'appartenenza, o che la contraddice (REQ-MOD-04, ``apps.factoids.appartenenze``).

    Segue il passo nella versione in uso della fonte. Se una lettura nuova non lo contiene più resta scritto con il testo
    di quando fu scelto, e non conta."""
    appartenenza = models.ForeignKey(Membership, on_delete=models.CASCADE, related_name="indizi")
    tipo = models.CharField(max_length=20, help_text="Voce di rfm/config/appartenenze.json")
    contrario = models.BooleanField(default=False, help_text="Il passo la contraddice")
    segment = models.ForeignKey(Segment, null=True, blank=True, on_delete=models.SET_NULL, related_name="indizi")
    fattoide = models.ForeignKey(Factoid, null=True, blank=True, on_delete=models.SET_NULL, related_name="indizi",
                                 help_text="La relazione letta nel passo da cui viene, se c'è: rifiutata, l'indizio non conta")
    passo = models.TextField(help_text="Il testo del passo quando fu scelto")
    riferimento = models.CharField(max_length=500, help_text="Fonte e documento quando fu scelto")
    nota = models.TextField(help_text="Che cosa prova il passo")
    aggiunto_da = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    aggiunto_il = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = "indizi"
        ordering = ["pk"]

    def __str__(self):
        return f"{self.tipo}{' (contrario)' if self.contrario else ''}: {self.riferimento}"


class PropostaMenzione(models.Model):
    """Proposta di marcatura su un passo, da decidere per la base comune (REQ-MOD-13).

    Chi ha un account sceglie un tratto del testo (anche più lungo o più corto di una menzione già marcata, o non
    marcato affatto) e la scheda a cui ricondurlo, di qualunque tipo, oppure una scheda nuova da creare. Un
    amministratore accetta o rifiuta; solo l'accettazione cambia le menzioni. Le menzioni toccate dal tratto
    sono fotografate quando si propone (``prima``) e quando si accetta (``sostituite``), così la decisione si
    rilegge e si può rifare a mano. Il passo è ritrovato anche dopo una rielaborazione con documento e indice.
    """
    class Stato(models.TextChoices):
        IN_ATTESA = "in attesa"
        ACCETTATA = "accettata"
        RIFIUTATA = "rifiutata"

    autore = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="proposte_menzioni")
    versione = models.ForeignKey(SourceVersion, on_delete=models.CASCADE, related_name="proposte_menzioni")
    segmento = models.ForeignKey(Segment, null=True, blank=True, on_delete=models.SET_NULL, related_name="proposte_menzioni")
    documento_xml_id = models.CharField(max_length=200, help_text="Chiave stabile del documento nella versione")
    indice_segmento = models.PositiveIntegerField()
    start = models.PositiveIntegerField()
    end = models.PositiveIntegerField()
    testo = models.CharField(max_length=500)
    entita = models.ForeignKey(Entity, null=True, blank=True, on_delete=models.CASCADE, related_name="proposte_menzioni")
    nuova_label = models.CharField(max_length=300, blank=True, help_text="Scheda nuova da creare all'accettazione")
    nuova_kind = models.CharField(max_length=20, blank=True, choices=Entity.Kind.choices)
    menzione = models.ForeignKey(Mention, null=True, blank=True, on_delete=models.SET_NULL, related_name="+",
                                 help_text="La menzione da cui si è partiti, se c'era")
    prima = models.JSONField(default=list, blank=True, help_text="Menzioni toccate dal tratto quando si propone")
    avvisi = models.JSONField(default=list, blank=True)
    nota = models.TextField(blank=True)
    stato = models.CharField(max_length=10, choices=Stato.choices, default=Stato.IN_ATTESA)
    motivazione = models.TextField(blank=True)
    sostituite = models.JSONField(default=list, blank=True, help_text="Menzioni tolte all'accettazione")
    menzione_creata = models.ForeignKey(Mention, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    decisa_da = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                  related_name="proposte_menzioni_decise")
    decisa_il = models.DateTimeField(null=True, blank=True)
    creata_il = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = "proposte sulle menzioni"
        ordering = ["-creata_il"]
        indexes = [models.Index(fields=["stato"]), models.Index(fields=["versione", "documento_xml_id", "indice_segmento"])]

    def __str__(self):
        return f"«{self.testo}» → {self.entita or self.nuova_label} ({self.stato})"


class Conflitto(models.Model):
    """Una decisione presa su un passo e la fonte aggiornata, che in quel punto ora dice un'altra cosa (REQ-AGG-05,
    ``apps.sources.conflitti``).

    C'è conflitto solo se la fonte è cambiata proprio dove qualcuno aveva deciso, e non come aveva deciso. Finché un
    amministratore non sceglie, ``vale`` dice che cosa conta intanto. ``decisione``, ``fonte_prima`` e ``fonte_ora``
    sono fotografie: restano leggibili anche quando la scelta è fatta."""

    class Tipo(models.TextChoices):
        MENZIONE = "menzione", "menzione"
        RELAZIONE = "relazione", "relazione"
        DATA = "data", "data nel testo"

    class Caso(models.TextChoices):
        ALTRA_SCHEDA = "altra_scheda", "la fonte ora riconduce le stesse parole a un'altra scheda"
        NON_MARCATA = "non_marcata", "la fonte non marca più queste parole"
        MARCATURA = "marcatura", "la fonte ora marca queste parole in un altro modo"
        SCHEDE_DEL_PASSO = "schede_del_passo", "la fonte ora riconduce i nomi del passo ad altre schede"
        TESTO = "testo", "è cambiato il testo su cui si basava la decisione"
        DATA_DOCUMENTO = "data_documento", "la fonte ha cambiato la data del documento, e quella del passo ne resta fuori"

    class Vale(models.TextChoices):
        DECISIONE = "decisione", "la decisione"
        FONTE = "fonte", "la fonte"

    class Stato(models.TextChoices):
        APERTO = "da decidere"
        TENUTA = "tenuta la decisione"
        SEGUITA = "seguita la fonte"
        ALTROVE = "risolto altrove"      # corretto dal Lettore, dalle relazioni o unendo due schede: non c'è più nulla da scegliere

    versione = models.ForeignKey(SourceVersion, on_delete=models.CASCADE, related_name="conflitti",
                                 help_text="La versione che dice un'altra cosa")
    dalla_versione = models.ForeignKey(SourceVersion, null=True, blank=True, on_delete=models.SET_NULL, related_name="+",
                                       help_text="La versione su cui era stata presa la decisione: la stessa, se è stata riletta")
    tipo = models.CharField(max_length=20, choices=Tipo.choices)
    caso = models.CharField(max_length=20, choices=Caso.choices)
    descrizione = models.CharField(max_length=500)
    segmento = models.ForeignKey(Segment, null=True, blank=True, on_delete=models.SET_NULL, related_name="conflitti",
                                 help_text="Il passo nella versione nuova; vuoto se una rilettura non lo ritrova")
    start = models.PositiveIntegerField(null=True, blank=True)
    end = models.PositiveIntegerField(null=True, blank=True)
    fattoide = models.ForeignKey(Factoid, null=True, blank=True, on_delete=models.CASCADE, related_name="conflitti")
    data = models.ForeignKey("sources.DataNelTesto", null=True, blank=True, on_delete=models.CASCADE, related_name="conflitti")
    passo_prima = models.TextField(blank=True, help_text="Il testo del passo quando si è deciso")
    decisione = models.JSONField(default=dict, help_text="Che cosa si era deciso, chi, quando e perché")
    fonte_prima = models.JSONField(null=True, blank=True, help_text="Che cosa diceva la fonte; nullo se non è registrato")
    fonte_ora = models.JSONField(default=list, blank=True, help_text="Che cosa dice adesso")
    vale = models.CharField(max_length=10, choices=Vale.choices, help_text="Che cosa conta finché non si sceglie")
    stato = models.CharField(max_length=20, choices=Stato.choices, default=Stato.APERTO)
    motivazione = models.TextField(blank=True)
    decisa_da = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    decisa_il = models.DateTimeField(null=True, blank=True)
    creato_il = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "conflitto tra fonte e decisione"
        verbose_name_plural = "conflitti tra fonte e decisioni"
        ordering = ["-creato_il", "-pk"]
        indexes = [models.Index(fields=["versione", "stato"])]

    def __str__(self):
        return f"{self.descrizione} ({self.stato})"
