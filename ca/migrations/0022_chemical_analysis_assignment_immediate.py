from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("ca", "0021_chemicalcoa_certificate_number"),
    ]

    operations = [
        migrations.AlterField(
            model_name="chemicalanalysisrequest",
            name="assignment_due_at",
            field=models.DateTimeField(
                blank=True,
                db_index=True,
                help_text=(
                    "Compatibility timestamp retained for older records; automatic "
                    "assignment is attempted immediately from the weekly task and "
                    "active Shift Control roster."
                ),
                null=True,
            ),
        ),
    ]
