from django.db import migrations, models


def chiudi_quelli_a_posto(apps, schema_editor):
    """I conflitti rimasti aperti anche se il punto era già stato messo a posto, o nati per errore da una rilettura."""
    Conflitto = apps.get_model("factoids", "Conflitto")
    if not Conflitto.objects.filter(stato="da decidere").exists():
        return                                             # anche una base nuova: il codice di adesso non serve
    from apps.sources.conflitti import chiudi_superati
    padre = dict(apps.get_model("prosopography", "Entity").objects.filter(merged_into__isnull=False).values_list("pk", "merged_into"))

    def principali():
        out = {}
        for pk in padre:
            j, visti = pk, set()
            while j in padre and j not in visti:
                visti.add(j)
                j = padre[j]
            out[pk] = j
        return out
    chiudi_superati(Menzioni=apps.get_model("factoids", "Mention"), padri=principali, tra=Conflitto.objects.all())


class Migration(migrations.Migration):

    dependencies = [
        ("factoids", "0011_indizi"),
        ("prosopography", "0011_appartenenze"),
        ("sources", "0022_impronta_dei_documenti"),
    ]

    operations = [
        migrations.AlterField(
            model_name="conflitto",
            name="stato",
            field=models.CharField(
                choices=[
                    ("da decidere", "Aperto"),
                    ("tenuta la decisione", "Tenuta"),
                    ("seguita la fonte", "Seguita"),
                    ("risolto altrove", "Altrove"),
                ],
                default="da decidere",
                max_length=20,
            ),
        ),
        migrations.RunPython(chiudi_quelli_a_posto, migrations.RunPython.noop),
    ]
