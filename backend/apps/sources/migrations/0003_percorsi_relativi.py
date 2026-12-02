"""Originali delle fonti con percorso relativo all'archivio (MSN_SOURCE_STORE).

L'archivio è organizzato come <slug della fonte>/<file o cartella dell'originale>: si tengono gli ultimi
due elementi del percorso assoluto, così una copia della base di dati funziona in un'altra installazione
con l'archivio copiato nella sua posizione.
"""
from pathlib import PurePath

from django.db import migrations, models


def relativi(apps, schema_editor):
    SourceVersion = apps.get_model("sources", "SourceVersion")
    for v in SourceVersion.objects.all():
        p = PurePath(v.file_path)
        if p.is_absolute() and len(p.parts) >= 3:
            v.file_path = str(PurePath(*p.parts[-2:]))
            v.save(update_fields=["file_path"])


class Migration(migrations.Migration):
    dependencies = [("sources", "0002_documento_attributi")]
    operations = [
        migrations.AlterField(
            model_name="sourceversion", name="file_path",
            field=models.CharField(max_length=500, help_text="Originale conservato, relativo all'archivio delle fonti "
                                                             "(MSN_SOURCE_STORE)")),
        migrations.RunPython(relativi, migrations.RunPython.noop),
    ]
