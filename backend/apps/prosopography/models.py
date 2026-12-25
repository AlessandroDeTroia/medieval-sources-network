"""Indice prosopografico unico: persone, luoghi, gruppi, istituzioni."""
from collections.abc import Callable

from django.conf import settings
from django.db import models


class Entity(models.Model):
    class Kind(models.TextChoices):
        PERSON = "person", "persona"
        PLACE = "place", "luogo"
        GROUP = "group", "gruppo"
        INSTITUTION = "institution", "istituzione"

    kind = models.CharField(max_length=20, choices=Kind.choices)
    label = models.CharField(max_length=300, help_text="Forma preferita del nome")
    attrs = models.JSONField(default=dict, blank=True)
    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)
    provisional = models.BooleanField(default=True, help_text="Creata da un'importazione e non ancora rivista")
    merged_into = models.ForeignKey("self", null=True, blank=True, on_delete=models.SET_NULL,
                                    related_name="merged", help_text="Ricondotta a un'altra entità")

    class Meta:
        verbose_name_plural = "entities"
        indexes = [models.Index(fields=["kind", "label"])]

    def __str__(self):
        return self.label


class ExternalId(models.Model):
    """Identificativo in un authority file (Wikidata, VIAF, GeoNames, GND...) o nella fonte."""
    entity = models.ForeignKey(Entity, on_delete=models.CASCADE, related_name="external_ids")
    scheme = models.CharField(max_length=30)
    value = models.CharField(max_length=300)
    cert = models.CharField(max_length=10, default="high")
    ignored = models.BooleanField(default=False, help_text="Messo da parte da una decisione di validazione")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["entity", "scheme", "value"], name="id_esterno_unico")]

    def __str__(self):
        return f"{self.scheme}:{self.value}"


class NameVariant(models.Model):
    entity = models.ForeignKey(Entity, on_delete=models.CASCADE, related_name="variants")
    form = models.CharField(max_length=300)
    lang = models.CharField(max_length=20, blank=True)

    def __str__(self):
        return self.form


class Membership(models.Model):
    """Appartenenza di una persona a un gruppo o a un'istituzione: un'affermazione di uno studioso (REQ-MOD-04).

    Ha un ruolo, un periodo, una certezza e gli indizi che la sostengono (``factoids.Indizio``), ciascuno con il suo
    passo. Nessun modulo ne crea: né il comparire insieme né una comunità calcolata sono un'appartenenza. Una ritirata
    resta scritta, con il motivo, e non conta (``apps.factoids.appartenenze``).
    """
    class Stato(models.TextChoices):
        ATTIVA = "attiva"
        RITIRATA = "ritirata"

    person = models.ForeignKey(Entity, on_delete=models.CASCADE, related_name="memberships")
    group = models.ForeignKey(Entity, on_delete=models.CASCADE, related_name="members")
    ruolo = models.CharField(max_length=20, default="membro", help_text="Voce di rfm/config/appartenenze.json")
    ruolo_nella_fonte = models.CharField(max_length=200, blank=True, help_text="Come lo chiama la fonte: «magister militum»")
    # il periodo scritto da uno studioso; se manca, si mostra quello dei passi che la attestano
    not_before = models.DateField(null=True, blank=True)
    not_after = models.DateField(null=True, blank=True)
    periodo_nota = models.TextField(blank=True, help_text="Da dove viene il periodo")
    cert = models.CharField(max_length=10, default="medium", help_text="high, medium o low")
    motivazione = models.TextField(blank=True)
    stato = models.CharField(max_length=10, choices=Stato.choices, default=Stato.ATTIVA)
    creata_da = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    creata_il = models.DateTimeField(auto_now_add=True, null=True)
    storia = models.JSONField(default=list, blank=True, help_text="Chi ha cambiato che cosa, quando e perché")

    class Meta:
        verbose_name = "appartenenza"
        verbose_name_plural = "appartenenze"

    def __str__(self):
        return f"{self.person} → {self.group} ({self.ruolo})"


class DecisionePersonale(models.Model):
    """Decisione di un utente sulle schede, valida solo nella sua vista (REQ-MOD-08).

    La base comune resta com'è: le decisioni si sovrappongono a essa quando l'utente sceglie «le mie decisioni»
    in Esplora o nelle schede, e una rete salvata con la vista personale ne registra una copia nei filtri.
    Una decisione per scheda e per ambito: l'identità (unire o separare) e la presenza nelle reti (escludere o
    reincludere).
    """
    class Tipo(models.TextChoices):
        UNISCI = "unisci", "ricondurre a un'altra scheda"
        SEPARA = "separa", "annullare un'unione della base comune"
        ESCLUDI = "escludi", "togliere dalle reti"
        INCLUDI = "includi", "rimettere nelle reti"

    AMBITO = {"unisci": "identita", "separa": "identita", "escludi": "reti", "includi": "reti"}

    utente = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="decisioni_personali")
    entita = models.ForeignKey(Entity, on_delete=models.CASCADE, related_name="decisioni_personali")
    ambito = models.CharField(max_length=10, editable=False)
    tipo = models.CharField(max_length=10, choices=Tipo.choices)
    bersaglio = models.ForeignKey(Entity, null=True, blank=True, on_delete=models.CASCADE, related_name="+",
                                  help_text="La scheda a cui ricondurre, per «unisci»")
    nota = models.TextField(blank=True)
    avvisi = models.JSONField(default=list, blank=True, help_text="Problemi segnalati quando la decisione è stata presa")
    creata_il = models.DateTimeField(auto_now_add=True)
    aggiornata_il = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = "decisioni personali"
        constraints = [models.UniqueConstraint(fields=["utente", "entita", "ambito"], name="una_decisione_per_ambito")]

    def save(self, *args, **kwargs):
        self.ambito = self.AMBITO[self.tipo]
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.utente} · {self.tipo} {self.entita_id}" + (f" → {self.bersaglio_id}" if self.bersaglio_id else "")


class Proposta(models.Model):
    """Una decisione personale proposta per la base comune: la accetta o la rifiuta un amministratore, motivando."""
    class Stato(models.TextChoices):
        IN_ATTESA = "in attesa"
        ACCETTATA = "accettata"
        RIFIUTATA = "rifiutata"

    autore = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="proposte")
    entita = models.ForeignKey(Entity, on_delete=models.CASCADE, related_name="proposte")
    tipo = models.CharField(max_length=10, choices=DecisionePersonale.Tipo.choices)
    bersaglio = models.ForeignKey(Entity, null=True, blank=True, on_delete=models.CASCADE, related_name="+")
    nota = models.TextField(blank=True)
    avvisi = models.JSONField(default=list, blank=True)
    stato = models.CharField(max_length=10, choices=Stato.choices, default=Stato.IN_ATTESA)
    motivazione = models.TextField(blank=True)
    decisa_da = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                  related_name="proposte_decise")
    decisa_il = models.DateTimeField(null=True, blank=True)
    creata_il = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = "proposte"
        ordering = ["-creata_il"]


class DatoEsterno(models.Model):
    """Un dato su una scheda letto da un archivio esterno (Wikidata, Regesta Imperii, GeoNames), tenuto distinto dalle fonti.

    Non è un fattoide: non viene da un passo di una fonte primaria. Serve a confrontare (REQ-VAL-G7) e a
    proporre aggiunte (REQ-ARR-21). Una proposta entra nella base comune solo se un amministratore la
    accetta, con motivazione; le decisioni restano quando i dati si rileggono (REQ-ARR-20).
    """
    class Tipo(models.TextChoices):
        NASCITA = "nascita"
        MORTE = "morte"
        FLORUIT = "floruit"
        CARICA = "carica"
        EVENTO = "evento"
        PARENTELA = "parentela"
        PRESENZA = "presenza"        # il sovrano in un luogo in certi giorni (luogo di emissione di un regesto)
        LUOGO = "luogo"              # quale luogo di un gazetteer (GeoNames) è la scheda
        IDENTIFICATIVO = "identificativo"    # il codice della persona in un archivio di autorità (VIAF, GND)

    class Stato(models.TextChoices):
        INFORMATIVO = "informativo"
        PROPOSTA = "proposta"
        ACCETTATO = "accettato"
        RIFIUTATO = "rifiutato"

    entita = models.ForeignKey(Entity, on_delete=models.CASCADE, related_name="dati_esterni")
    archivio = models.CharField(max_length=30, default="wikidata")
    elemento = models.CharField(max_length=80, help_text="Identificativo dell'elemento letto, es. Q123 o il codice "
                                                         "di un regesto")
    revisione = models.BigIntegerField(null=True, blank=True)
    letto_il = models.DateTimeField()
    proprieta = models.CharField(max_length=20)
    tipo = models.CharField(max_length=20, choices=Tipo.choices)
    rapporto = models.CharField(max_length=100, blank=True, help_text="padre, coniuge, carica...")
    oggetto_qid = models.CharField(max_length=30, blank=True)
    oggetto = models.ForeignKey(Entity, null=True, blank=True, on_delete=models.SET_NULL, related_name="+",
                                help_text="La scheda del portale con lo stesso identificativo, se c'è")
    etichetta = models.CharField(max_length=300, blank=True)
    anno_da = models.IntegerField(null=True, blank=True)
    anno_a = models.IntegerField(null=True, blank=True)
    tempo = models.JSONField(default=dict, blank=True, help_text="Intervalli con precisione e calendario")
    rango = models.CharField(max_length=20, blank=True)
    riferimenti = models.PositiveIntegerField(default=0)
    stato = models.CharField(max_length=20, choices=Stato.choices, default=Stato.INFORMATIVO)
    motivazione = models.TextField(blank=True)
    decisa_da = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                  related_name="+")
    decisa_il = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name_plural = "dati esterni"
        indexes = [models.Index(fields=["entita", "tipo"]), models.Index(fields=["stato"])]

    def chiave(self, scheda: Callable[[int], int] = int) -> tuple:
        """Che cosa dice il dato, per riconoscerlo a una rilettura. ``scheda`` dà la scheda principale: una decisione vale
        anche dopo che la scheda è stata ricondotta a un'altra."""
        # di un identificativo conta il codice, che sta nell'etichetta: VIAF ne ha spesso più d'uno per persona
        oggetto = self.etichetta if self.tipo == self.Tipo.IDENTIFICATIVO else self.oggetto_qid
        return (scheda(self.entita_id), self.archivio, self.elemento, self.proprieta, oggetto, self.anno_da, self.anno_a)


class SchedaEliminata(models.Model):
    """Una scheda tolta dalla pulizia notturna (REQ-AGG-11): che cosa conteneva, per ritrovarla o ripristinarla.

    Il numero della scheda non si riusa: chi l'aveva annotato (anche dall'API pubblica) non trova un'altra persona."""
    scheda = models.BigIntegerField(db_index=True, help_text="Il numero che aveva la scheda")
    kind = models.CharField(max_length=20, choices=Entity.Kind.choices)
    label = models.CharField(max_length=300)
    dati = models.JSONField(default=dict, help_text="Attributi, coordinate, identificativi, forme, unione")
    eliminata_il = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "scheda eliminata"
        verbose_name_plural = "schede eliminate"
        ordering = ["-eliminata_il", "-pk"]

    def __str__(self):
        return f"{self.label} ({self.scheda})"


class Arricchimento(models.Model):
    """Un'esecuzione di un modulo di arricchimento avviata da un amministratore dal pannello (REQ-ARR-25).

    Registra chi l'ha avviata, con quali parametri e quale file, quando è partita e finita e com'è andata: gli
    stessi conteggi che il modulo scrive dal terminale, oppure l'errore. Il modulo gira in una sola transazione:
    se si interrompe o va in errore, non resta nulla di ciò che aveva scritto (REQ-ARR-29).
    """
    class Stato(models.TextChoices):
        IN_CODA = "in coda"
        IN_CORSO = "in corso"
        FINITO = "finito"
        ERRORE = "errore"
        INTERROTTO = "interrotto"

    modulo = models.CharField(max_length=60)
    parametri = models.JSONField(default=dict, blank=True)
    file = models.CharField(max_length=500, blank=True, help_text="File caricato, relativo all'archivio delle fonti")
    nome_file = models.CharField(max_length=300, blank=True)
    task_id = models.CharField(max_length=100, blank=True, help_text="Lavoro in coda che lo esegue (REQ-ARR-29)")
    stato = models.CharField(max_length=10, choices=Stato.choices, default=Stato.IN_CODA)
    esito = models.JSONField(default=dict, blank=True)
    errore = models.TextField(blank=True)
    avviato_da = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                   related_name="+")
    creato_il = models.DateTimeField(auto_now_add=True)
    iniziato_il = models.DateTimeField(null=True, blank=True)
    finito_il = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name_plural = "arricchimenti"
        ordering = ["-creato_il", "-pk"]

    def __str__(self):
        return f"{self.modulo} · {self.stato}"


class OpzioniModulo(models.Model):
    """Le opzioni scelte per un modulo (connettore, arricchimento, regola, misura): REQ-UI-30. Solo quelle cambiate:
    le altre valgono come dichiarate dal modulo (``rfm.plugins.Opzione``)."""
    tipo = models.CharField(max_length=20)
    nome = models.CharField(max_length=100)
    valori = models.JSONField(default=dict, blank=True)
    aggiornate_da = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    aggiornate_il = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tipo", "nome"], name="opzioni_uniche_per_modulo")]
        verbose_name = "opzioni di un modulo"
        verbose_name_plural = "opzioni dei moduli"

    def __str__(self):
        return f"{self.tipo}/{self.nome}"
