import django.db.models.deletion
from django.db import migrations, models


def link_existing_candidates_to_students(apps, schema_editor):
    Candidate = apps.get_model("elections", "Candidate")
    Student = apps.get_model("elections", "Student")

    for candidate in Candidate.objects.all():
        full_name = (candidate.name or f"Candidate {candidate.pk}").strip()
        student = Student.objects.filter(full_name__iexact=full_name).first()
        if not student:
            student, _ = Student.objects.get_or_create(
                student_id=f"CAND-{candidate.pk}",
                defaults={
                    "full_name": full_name,
                    "course": "Candidate",
                    "year_level": "N/A",
                    "is_active": True,
                },
            )
        candidate.student = student
        candidate.save(update_fields=["student"])


class Migration(migrations.Migration):
    dependencies = [
        ("elections", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="candidate",
            name="student",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name="candidacies",
                to="elections.student",
            ),
        ),
        migrations.RunPython(link_existing_candidates_to_students, migrations.RunPython.noop),
        migrations.RemoveConstraint(
            model_name="candidate",
            name="unique_candidate_per_position",
        ),
        migrations.RemoveField(
            model_name="candidate",
            name="description",
        ),
        migrations.RemoveField(
            model_name="candidate",
            name="name",
        ),
        migrations.RemoveField(
            model_name="candidate",
            name="party",
        ),
        migrations.RemoveField(
            model_name="candidate",
            name="photo_url",
        ),
        migrations.AlterField(
            model_name="candidate",
            name="student",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE,
                related_name="candidacies",
                to="elections.student",
            ),
        ),
        migrations.AlterModelOptions(
            name="candidate",
            options={"ordering": ["position__display_order", "display_order", "student__full_name"]},
        ),
        migrations.AddConstraint(
            model_name="candidate",
            constraint=models.UniqueConstraint(
                fields=("position", "student"),
                name="unique_candidate_student_per_position",
            ),
        ),
    ]
