import accounting.models
import django.core.validators
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("accounting", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="DocumentAttachment",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("file", models.FileField(upload_to=accounting.models.attachment_upload_path, validators=[django.core.validators.FileExtensionValidator(("pdf", "png", "jpg", "jpeg", "webp", "heic", "heif", "tif", "tiff"))])),
                ("original_name", models.CharField(max_length=255)),
                ("content_type", models.CharField(blank=True, max_length=100)),
                ("bill", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name="attachments", to="accounting.bill")),
                ("expense", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name="attachments", to="accounting.expense")),
                ("uploaded_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="document_attachments", to=settings.AUTH_USER_MODEL)),
                ("vertical", models.ForeignKey(db_index=True, help_text="The tenant (business vertical) this row belongs to.", on_delete=django.db.models.deletion.CASCADE, related_name="%(class)ss", to="core.vertical")),
            ],
            options={"ordering": ("created_at",)},
        ),
        migrations.AddConstraint(
            model_name="documentattachment",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    models.Q(("bill__isnull", True), ("expense__isnull", False)),
                    models.Q(("bill__isnull", False), ("expense__isnull", True)),
                    _connector="OR",
                ),
                name="attachment_has_exactly_one_document",
            ),
        ),
    ]
