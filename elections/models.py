from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import UniqueConstraint


class Student(models.Model):
    student_id = models.CharField(max_length=50, unique=True)
    last_name = models.CharField(max_length=80, blank=True)
    first_name = models.CharField(max_length=80, blank=True)
    middle_name = models.CharField(max_length=80, blank=True)
    suffix = models.CharField(max_length=30, blank=True)
    year = models.CharField(max_length=30, blank=True)
    course = models.CharField(max_length=80)
    year_level = models.CharField(max_length=30)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["student_id"]

    def save(self, *args, **kwargs):
        self.year_level = self.year
        super().save(*args, **kwargs)

    @property
    def middle_initial(self):
        middle = self.middle_name.strip()
        if not middle:
            return ""
        return f"{middle[0].upper()}."

    @property
    def display_name(self):
        last = self.last_name.strip()
        first = self.first_name.strip()
        middle = self.middle_initial
        suffix = self.suffix.strip()
        if last and first:
            name = f"{last}, {first}{f' {middle}' if middle else ''}"
            return f"{name} {suffix}" if suffix else name
        return last or first or self.student_id

    @property
    def full_name(self):
        return self.display_name

    def __str__(self):
        return f"{self.student_id} - {self.display_name}"


class Election(models.Model):
    title = models.CharField(max_length=150)
    is_active = models.BooleanField(default=False)
    is_closed = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def clean(self):
        if self.is_active and self.is_closed:
            raise ValidationError("A closed election cannot also be active.")

    def save(self, *args, **kwargs):
        self.full_clean()
        if self.is_active:
            Election.objects.exclude(pk=self.pk).update(is_active=False)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title


class Position(models.Model):
    election = models.ForeignKey(Election, on_delete=models.CASCADE, related_name="positions")
    name = models.CharField(max_length=120)
    max_selections = models.PositiveIntegerField(default=1)
    display_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["display_order", "name"]
        constraints = [
            UniqueConstraint(fields=["election", "name"], name="unique_position_per_election"),
        ]

    def clean(self):
        if self.max_selections < 1:
            raise ValidationError("Max selections must be at least 1.")

    def __str__(self):
        return self.name


class Candidate(models.Model):
    position = models.ForeignKey(Position, on_delete=models.CASCADE, related_name="candidates")
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="candidacies")
    display_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["position__display_order", "display_order", "student__last_name", "student__first_name"]
        constraints = [
            UniqueConstraint(fields=["position", "student"], name="unique_candidate_student_per_position"),
        ]

    def __str__(self):
        return self.student.display_name


class BallotReceipt(models.Model):
    election = models.ForeignKey(Election, on_delete=models.CASCADE, related_name="ballot_receipts")
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="ballot_receipts")
    submitted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            UniqueConstraint(fields=["election", "student"], name="unique_ballot_receipt"),
        ]

    def __str__(self):
        return f"{self.student} voted in {self.election}"


class Vote(models.Model):
    election = models.ForeignKey(Election, on_delete=models.CASCADE, related_name="votes")
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="votes")
    candidate = models.ForeignKey(Candidate, on_delete=models.CASCADE, related_name="votes")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            UniqueConstraint(fields=["election", "student", "candidate"], name="unique_student_candidate_vote"),
        ]

    def clean(self):
        if self.candidate.position.election_id != self.election_id:
            raise ValidationError("Candidate does not belong to this election.")

    def __str__(self):
        return f"{self.student} -> {self.candidate}"
