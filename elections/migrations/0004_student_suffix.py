from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("elections", "0003_student_name_parts"),
    ]

    operations = [
        migrations.AddField(
            model_name="student",
            name="suffix",
            field=models.CharField(blank=True, max_length=30),
        ),
    ]
