import csv
from io import StringIO

from django.core.exceptions import ValidationError
from django.db import transaction

from .models import BallotReceipt, Candidate, Election, Position, Student, Vote


def get_active_election():
    return Election.objects.filter(is_active=True, is_closed=False).first()


def import_csv(uploaded_file, import_type, election):
    content = _decode_uploaded_csv(uploaded_file)
    decoded = StringIO(content, newline="")
    reader = csv.DictReader(decoded, dialect=_detect_csv_dialect(content))
    rows = list(reader)
    if not rows:
        return {"created": 0, "updated": 0, "errors": ["CSV file is empty."]}

    handlers = {
        "students": _import_students,
        "positions": _import_positions,
        "candidates": _import_candidates,
    }
    return handlers[import_type](rows, election)


def _detect_csv_dialect(content):
    sample = content[:4096]
    try:
        return csv.Sniffer().sniff(sample, delimiters=",\t;|")
    except csv.Error:
        return csv.excel


def _decode_uploaded_csv(uploaded_file):
    raw = uploaded_file.read()
    for encoding in ("utf-8-sig", "utf-16", "cp1252", "latin-1"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise ValidationError("CSV file could not be read. Save it as a CSV file and try again.")


def submit_ballot(election, student, selections_by_position):
    if BallotReceipt.objects.filter(election=election, student=student).exists():
        raise ValidationError("This student has already voted.")

    positions = election.positions.prefetch_related("candidates")
    candidate_ids = []

    for position in positions:
        selected = selections_by_position.get(str(position.id), [])
        if len(selected) > position.max_selections:
            raise ValidationError(
                f"{position.name} allows only {position.max_selections} selection(s)."
            )
        allowed_ids = {str(candidate.id) for candidate in position.candidates.filter(is_active=True)}
        if any(candidate_id not in allowed_ids for candidate_id in selected):
            raise ValidationError(f"Invalid candidate selected for {position.name}.")
        candidate_ids.extend(selected)

    with transaction.atomic():
        if BallotReceipt.objects.select_for_update().filter(election=election, student=student).exists():
            raise ValidationError("This student has already voted.")
        candidates = Candidate.objects.filter(id__in=candidate_ids, position__election=election)
        Vote.objects.bulk_create(
            [Vote(election=election, student=student, candidate=candidate) for candidate in candidates]
        )
        BallotReceipt.objects.create(election=election, student=student)


def _import_students(rows, election):
    required = ["student_number", "last_name", "first_name", "middle_name", "year"]
    rows = [_normalize_student_row(row) for row in rows]
    _require_columns(rows[0], required)
    created = updated = 0
    errors = []

    for index, row in enumerate(rows, start=2):
        student_id = row.get("student_number", "").strip()
        if not student_id:
            errors.append(f"Line {index}: student_number is required.")
            continue
        _, was_created = Student.objects.update_or_create(
            student_id=student_id,
            defaults={
                "last_name": row.get("last_name", "").strip(),
                "first_name": row.get("first_name", "").strip(),
                "middle_name": row.get("middle_name", "").strip(),
                "suffix": row.get("suffix", "").strip(),
                "year": row.get("year", "").strip(),
                "course": "",
                "is_active": True,
            },
        )
        created += int(was_created)
        updated += int(not was_created)
    return {"created": created, "updated": updated, "errors": errors}


def _normalize_student_row(row):
    column_aliases = {
        "student num": "student_number",
        "student no": "student_number",
        "student number": "student_number",
        "student_num": "student_number",
        "student_no": "student_number",
        "student_id": "student_number",
        "student_number": "student_number",
        "last name": "last_name",
        "last_name": "last_name",
        "firstname": "first_name",
        "first name": "first_name",
        "first_name": "first_name",
        "middle name": "middle_name",
        "middle_name": "middle_name",
        "suffix": "suffix",
        "year": "year",
        "year / grade": "year",
        "year/grade": "year",
        "year grade": "year",
        "grade": "year",
    }
    normalized = {}
    for key, value in row.items():
        normalized_key = column_aliases.get(_normalize_column_name(key), key)
        normalized[normalized_key] = value
    return normalized


def _normalize_column_name(name):
    return " ".join((name or "").strip().lower().split())


def _import_positions(rows, election):
    if not election:
        raise ValidationError("Create or activate an election before importing positions.")
    required = ["name", "max_selections", "display_order"]
    _require_columns(rows[0], required)
    created = updated = 0
    errors = []

    for index, row in enumerate(rows, start=2):
        name = row.get("name", "").strip()
        if not name:
            errors.append(f"Line {index}: name is required.")
            continue
        try:
            max_selections = int(row.get("max_selections", "1"))
            display_order = int(row.get("display_order", "0"))
        except ValueError:
            errors.append(f"Line {index}: max_selections and display_order must be numbers.")
            continue
        _, was_created = Position.objects.update_or_create(
            election=election,
            name=name,
            defaults={"max_selections": max_selections, "display_order": display_order},
        )
        created += int(was_created)
        updated += int(not was_created)
    return {"created": created, "updated": updated, "errors": errors}


def _import_candidates(rows, election):
    if not election:
        raise ValidationError("Create or activate an election before importing candidates.")
    required = ["position_name", "student_number"]
    _require_columns(rows[0], required)
    created = updated = 0
    errors = []

    for index, row in enumerate(rows, start=2):
        position_name = row.get("position_name", "").strip()
        student_id = row.get("student_number", "").strip()
        try:
            position = Position.objects.get(election=election, name=position_name)
        except Position.DoesNotExist:
            errors.append(f"Line {index}: position '{position_name}' was not found.")
            continue
        try:
            student = Student.objects.get(student_id=student_id, is_active=True)
        except Student.DoesNotExist:
            errors.append(f"Line {index}: student '{student_id}' was not found or is inactive.")
            continue
        _, was_created = Candidate.objects.update_or_create(
            position=position,
            student=student,
            defaults={"is_active": True},
        )
        created += int(was_created)
        updated += int(not was_created)
    return {"created": created, "updated": updated, "errors": errors}


def _require_columns(row, columns):
    missing = [column for column in columns if column not in row]
    if missing:
        raise ValidationError(f"Missing required column(s): {', '.join(missing)}")
