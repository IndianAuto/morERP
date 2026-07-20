import django.core.validators
import django.db.models.deletion
from django.db import migrations, models


def assign_existing_verticals(apps, schema_editor):
    Business = apps.get_model("core", "Business")
    Vertical = apps.get_model("core", "Vertical")
    if not Vertical.objects.exists():
        return
    business, _ = Business.objects.get_or_create(
        code="MOR",
        defaults={"name": "MOR Group", "slug": "mor-group", "is_active": True},
    )
    Vertical.objects.filter(business__isnull=True).update(business=business)


class Migration(migrations.Migration):
    dependencies = [("core", "0001_initial")]

    operations = [
        migrations.CreateModel(
            name="Business",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("name", models.CharField(max_length=150, unique=True)),
                ("slug", models.SlugField(max_length=150, unique=True)),
                ("code", models.CharField(help_text="Short group code, e.g. 'MOR'.", max_length=12, unique=True, validators=[django.core.validators.RegexValidator(message="Code must be uppercase letters/digits only.", regex="^[A-Z0-9]+$")])),
                ("is_active", models.BooleanField(db_index=True, default=True)),
            ],
            options={"verbose_name": "Business", "verbose_name_plural": "Businesses", "ordering": ("name",)},
        ),
        migrations.AlterField(model_name="vertical", name="name", field=models.CharField(max_length=150)),
        migrations.AlterField(model_name="vertical", name="slug", field=models.SlugField(help_text="URL-safe identifier, e.g. 'construction'.", max_length=150)),
        migrations.AlterField(model_name="vertical", name="code", field=models.CharField(help_text="Short code used in document numbering, e.g. 'CON'.", max_length=12, validators=[django.core.validators.RegexValidator(message="Code must be uppercase letters/digits only.", regex="^[A-Z0-9]+$")])),
        migrations.AddField(
            model_name="vertical",
            name="business",
            field=models.ForeignKey(null=True, on_delete=django.db.models.deletion.PROTECT, related_name="verticals", to="core.business"),
        ),
        migrations.RunPython(assign_existing_verticals, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="vertical",
            name="business",
            field=models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="verticals", to="core.business"),
        ),
        migrations.AlterModelOptions(name="vertical", options={"ordering": ("business__name", "name"), "verbose_name": "Vertical", "verbose_name_plural": "Verticals"}),
        migrations.AddConstraint(model_name="vertical", constraint=models.UniqueConstraint(fields=("business", "name"), name="uniq_vertical_name_per_business")),
        migrations.AddConstraint(model_name="vertical", constraint=models.UniqueConstraint(fields=("business", "slug"), name="uniq_vertical_slug_per_business")),
        migrations.AddConstraint(model_name="vertical", constraint=models.UniqueConstraint(fields=("business", "code"), name="uniq_vertical_code_per_business")),
    ]
