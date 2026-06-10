import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="Election",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("title", models.CharField(max_length=150)),
                ("is_active", models.BooleanField(default=False)),
                ("is_closed", models.BooleanField(default=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
            ],
            options={"ordering": ["-created_at"]},
        ),
        migrations.CreateModel(
            name="Student",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("student_id", models.CharField(max_length=50, unique=True)),
                ("full_name", models.CharField(max_length=150)),
                ("course", models.CharField(max_length=80)),
                ("year_level", models.CharField(max_length=30)),
                ("is_active", models.BooleanField(default=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
            ],
            options={"ordering": ["student_id"]},
        ),
        migrations.CreateModel(
            name="Position",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=120)),
                ("max_selections", models.PositiveIntegerField(default=1)),
                ("display_order", models.PositiveIntegerField(default=0)),
                ("election", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="positions", to="elections.election")),
            ],
            options={"ordering": ["display_order", "name"]},
        ),
        migrations.CreateModel(
            name="Candidate",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=150)),
                ("party", models.CharField(blank=True, max_length=100)),
                ("description", models.TextField(blank=True)),
                ("photo_url", models.URLField(blank=True)),
                ("display_order", models.PositiveIntegerField(default=0)),
                ("is_active", models.BooleanField(default=True)),
                ("position", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="candidates", to="elections.position")),
            ],
            options={"ordering": ["position__display_order", "display_order", "name"]},
        ),
        migrations.CreateModel(
            name="BallotReceipt",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("submitted_at", models.DateTimeField(auto_now_add=True)),
                ("election", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="ballot_receipts", to="elections.election")),
                ("student", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="ballot_receipts", to="elections.student")),
            ],
        ),
        migrations.CreateModel(
            name="Vote",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("candidate", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="votes", to="elections.candidate")),
                ("election", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="votes", to="elections.election")),
                ("student", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="votes", to="elections.student")),
            ],
        ),
        migrations.AddConstraint(
            model_name="position",
            constraint=models.UniqueConstraint(fields=("election", "name"), name="unique_position_per_election"),
        ),
        migrations.AddConstraint(
            model_name="candidate",
            constraint=models.UniqueConstraint(fields=("position", "name"), name="unique_candidate_per_position"),
        ),
        migrations.AddConstraint(
            model_name="ballotreceipt",
            constraint=models.UniqueConstraint(fields=("election", "student"), name="unique_ballot_receipt"),
        ),
        migrations.AddConstraint(
            model_name="vote",
            constraint=models.UniqueConstraint(fields=("election", "student", "candidate"), name="unique_student_candidate_vote"),
        ),
    ]
