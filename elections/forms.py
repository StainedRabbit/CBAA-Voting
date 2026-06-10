from django import forms

from .models import Candidate, Election, Position, Student


class CsvUploadForm(forms.Form):
    csv_file = forms.FileField()


class ElectionForm(forms.ModelForm):
    class Meta:
        model = Election
        fields = ["title"]


class StudentForm(forms.ModelForm):
    class Meta:
        model = Student
        fields = ["student_id", "last_name", "first_name", "middle_name", "suffix", "year", "is_active"]
        labels = {
            "student_id": "Student number",
            "last_name": "Last name",
            "first_name": "First name",
            "middle_name": "Middle name",
            "suffix": "Suffix",
            "year": "Year",
            "is_active": "Eligible to vote",
        }


class PositionForm(forms.ModelForm):
    class Meta:
        model = Position
        fields = ["name", "max_selections", "display_order"]
        labels = {
            "max_selections": "Maximum votes allowed",
            "display_order": "Display order",
        }


class CandidateForm(forms.ModelForm):
    class Meta:
        model = Candidate
        fields = ["position", "student", "display_order", "is_active"]
        labels = {
            "student": "Student",
            "display_order": "Display order",
            "is_active": "Show on ballot",
        }

    def __init__(self, *args, election=None, student_queryset=None, **kwargs):
        super().__init__(*args, **kwargs)
        positions = Position.objects.none()
        if election:
            positions = election.positions.all()
        self.fields["position"].queryset = positions
        if student_queryset is None:
            student_queryset = Student.objects.filter(is_active=True)
        self.fields["student"].queryset = student_queryset
