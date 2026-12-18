from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("CompanyInfo", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="companyinfo",
            name="email",
            field=models.EmailField(blank=True, max_length=254),
        ),
    ]
