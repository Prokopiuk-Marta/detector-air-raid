import django.db.models.deletion
from django.db import migrations, models


def copy_current_levels(apps, schema_editor):
    Alert = apps.get_model("monitoring", "Alert")
    AlertLevelPeriod = apps.get_model("monitoring", "AlertLevelPeriod")
    AlertLevelPeriod.objects.bulk_create(
        AlertLevelPeriod(
            alert=alert,
            level=alert.alert_level,
            started_at=alert.started_at,
            finished_at=alert.finished_at,
        )
        for alert in Alert.objects.all()
    )


class Migration(migrations.Migration):

    dependencies = [
        ("monitoring", "0006_alter_powerreport_status"),
    ]

    operations = [
        migrations.CreateModel(
            name="AlertLevelPeriod",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                (
                    "level",
                    models.CharField(
                        choices=[("yellow", "Жовтий"), ("red", "Червоний")],
                        max_length=10,
                    ),
                ),
                ("started_at", models.DateTimeField()),
                ("finished_at", models.DateTimeField(blank=True, null=True)),
                (
                    "alert",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="levels",
                        to="monitoring.alert",
                    ),
                ),
            ],
            options={
                "ordering": ["started_at"],
            },
        ),
        migrations.RunPython(copy_current_levels, migrations.RunPython.noop),
    ]
