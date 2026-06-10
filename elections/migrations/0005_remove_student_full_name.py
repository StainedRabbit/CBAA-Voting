from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("elections", "0004_student_suffix"),
    ]

    operations = [
        migrations.RemoveField(
            model_name="student",
            name="full_name",
        ),
        migrations.AlterModelOptions(
            name="candidate",
            options={"ordering": ["position__display_order", "display_order", "student__last_name", "student__first_name"]},
        ),
    ]
