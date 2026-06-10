from django.db import migrations, models


def split_existing_student_names(apps, schema_editor):
    Student = apps.get_model("elections", "Student")
    for student in Student.objects.all():
        full_name = (student.full_name or "").strip()
        parts = full_name.split()
        if not student.first_name and parts:
            student.first_name = parts[0]
        if not student.last_name and len(parts) > 1:
            student.last_name = parts[-1]
        if not student.middle_name and len(parts) > 2:
            student.middle_name = " ".join(parts[1:-1])
        if not student.year:
            student.year = student.year_level or ""
        if student.last_name and student.first_name:
            middle_initial = f" {student.middle_name[0].upper()}." if student.middle_name else ""
            student.full_name = f"{student.last_name}, {student.first_name}{middle_initial}"
        student.save()


class Migration(migrations.Migration):
    dependencies = [
        ("elections", "0002_candidate_student"),
    ]

    operations = [
        migrations.AddField(
            model_name="student",
            name="first_name",
            field=models.CharField(blank=True, max_length=80),
        ),
        migrations.AddField(
            model_name="student",
            name="last_name",
            field=models.CharField(blank=True, max_length=80),
        ),
        migrations.AddField(
            model_name="student",
            name="middle_name",
            field=models.CharField(blank=True, max_length=80),
        ),
        migrations.AddField(
            model_name="student",
            name="year",
            field=models.CharField(blank=True, max_length=30),
        ),
        migrations.RunPython(split_existing_student_names, migrations.RunPython.noop),
    ]
