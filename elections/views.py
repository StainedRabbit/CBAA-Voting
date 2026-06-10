import csv

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db.models import Count, Exists, OuterRef, Q
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_POST

from .forms import CsvUploadForm, ElectionForm, PositionForm, StudentForm
from .models import BallotReceipt, Candidate, Election, Position, Student
from .services import get_active_election, import_csv, submit_ballot

STUDENT_PAGE_SIZE = 20


@login_required
def dashboard(request):
    election = _selected_election(request)
    context = {
        "election": election,
        "elections": Election.objects.all(),
        "has_elections": Election.objects.exists(),
        "stats": _dashboard_stats(election),
        "ranked_results": _ranked_results(election),
    }
    return render(request, "elections/dashboard.html", context)


@login_required
def results_json(request):
    election = _selected_election(request)
    return JsonResponse({"positions": _ranked_results(election)})


@login_required
def imports(request):
    return redirect("students_setup")


@login_required
def setup(request):
    return redirect("positions_setup")


@login_required
def elections_setup(request):
    return redirect("positions_setup")


@login_required
def students_setup(request):
    selected_election = _selected_election(request)
    student_form = StudentForm(prefix="student")
    upload_form = CsvUploadForm(prefix="students_upload")

    if request.method == "POST":
        form_type = request.POST.get("form_type")
        if form_type == "student":
            student_form = StudentForm(request.POST, prefix="student")
            if student_form.is_valid():
                student_form.save()
                messages.success(request, "Student added.")
                return redirect("students_setup")
        elif form_type == "students_upload":
            upload_form = CsvUploadForm(request.POST, request.FILES, prefix="students_upload")
            if upload_form.is_valid():
                if _run_import(request, upload_form.cleaned_data["csv_file"], "students", None):
                    return redirect("students_setup")
        elif form_type == "nominate_candidate":
            selected_election = _posted_election(request) or selected_election
            position = get_object_or_404(Position, id=request.POST.get("position_id"), election=selected_election)
            student = get_object_or_404(Student, id=request.POST.get("student_id"), is_active=True)
            Candidate.objects.update_or_create(
                position=position,
                student=student,
                defaults={"is_active": True},
            )
            messages.success(request, f"{student.display_name} was nominated for {position.name}.")
            return redirect(f"{request.path}?election_id={selected_election.id}")
        elif form_type == "toggle_student":
            student = get_object_or_404(Student, id=request.POST.get("student_id"))
            student.is_active = request.POST.get("is_active") == "true"
            student.save(update_fields=["is_active"])
            status = "activated" if student.is_active else "deactivated"
            messages.success(request, f"{student.display_name} was {status}.")
            redirect_url = request.path
            if selected_election:
                redirect_url = f"{redirect_url}?election_id={selected_election.id}"
            return redirect(redirect_url)

    query = request.GET.get("q", "").strip()
    voted_filter = request.GET.get("voted", "all")
    students_queryset = _students_queryset(query, selected_election, voted_filter)
    students = list(students_queryset[:STUDENT_PAGE_SIZE])
    positions = Position.objects.filter(election=selected_election) if selected_election else Position.objects.none()

    context = {
        "election": selected_election,
        "elections": Election.objects.all(),
        "positions": positions,
        "positions_data": [{"id": position.id, "name": position.name} for position in positions],
        "student_form": student_form,
        "upload_form": upload_form,
        "query": query,
        "voted_filter": voted_filter,
        "students": students,
        "page_size": STUDENT_PAGE_SIZE,
        "has_more_students": students_queryset.count() > STUDENT_PAGE_SIZE,
        "students_count": students_queryset.count(),
    }
    return render(request, "elections/students_setup.html", context)


@login_required
def students_list_json(request):
    query = request.GET.get("q", "").strip()
    voted_filter = request.GET.get("voted", "all")
    selected_election = _selected_election(request)
    page = max(int(request.GET.get("page", "1") or 1), 1)
    start = (page - 1) * STUDENT_PAGE_SIZE
    end = start + STUDENT_PAGE_SIZE
    students_queryset = _students_queryset(query, selected_election, voted_filter)
    students = students_queryset[start:end]
    return JsonResponse(
        {
            "students": [
                {
                    "id": student.id,
                    "student_id": student.student_id,
                    "full_name": student.display_name,
                    "last_name": student.last_name,
                    "first_name": student.first_name,
                    "middle_name": student.middle_name,
                    "suffix": student.suffix,
                    "year": student.year,
                    "is_active": student.is_active,
                    "has_voted": _student_has_voted(student, selected_election),
                }
                for student in students
            ],
            "count": students_queryset.count(),
            "has_next": students_queryset.count() > end,
            "next_page": page + 1,
        }
    )


@login_required
def students_voted_csv(request):
    selected_election = _selected_election(request)
    query = request.GET.get("q", "").strip()
    voted_filter = request.GET.get("voted", "all")
    students = _students_queryset(query, selected_election, voted_filter)

    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="student-voting-status.csv"'
    writer = csv.writer(response)
    writer.writerow(
        ["student_number", "last_name", "first_name", "middle_name", "suffix", "year", "full_name", "is_active", "voted"]
    )
    for student in students:
        writer.writerow(
            [
                student.student_id,
                student.last_name,
                student.first_name,
                student.middle_name,
                student.suffix,
                student.year,
                student.display_name,
                "yes" if student.is_active else "no",
                "yes" if _student_has_voted(student, selected_election) else "no",
            ]
        )
    return response


@login_required
def positions_setup(request):
    selected_election = _selected_election(request)
    election_form = ElectionForm(prefix="election")
    position_form = PositionForm(prefix="position")
    positions_upload_form = CsvUploadForm(prefix="positions_upload")

    if request.method == "POST":
        form_type = request.POST.get("form_type")
        if form_type == "election":
            election_form = ElectionForm(request.POST, prefix="election")
            if election_form.is_valid():
                saved_election = election_form.save()
                if saved_election.is_active and not saved_election.is_closed:
                    messages.success(request, "Election created and activated.")
                else:
                    messages.success(request, "Election created.")
                return redirect(f"{request.path}?election_id={saved_election.id}")
        elif form_type == "activate_election":
            selected_election = get_object_or_404(Election, id=request.POST.get("election_id"))
            selected_election.is_active = True
            selected_election.is_closed = False
            selected_election.save()
            messages.success(request, f"{selected_election.title} is now active.")
            return redirect(f"{request.path}?election_id={selected_election.id}")
        elif form_type == "close_election":
            selected_election = get_object_or_404(Election, id=request.POST.get("election_id"))
            selected_election.is_active = False
            selected_election.is_closed = True
            selected_election.save()
            messages.success(request, f"{selected_election.title} has been closed.")
            return redirect(f"{request.path}?election_id={selected_election.id}")
        elif form_type == "reopen_election":
            selected_election = get_object_or_404(Election, id=request.POST.get("election_id"))
            selected_election.is_closed = False
            selected_election.save()
            messages.success(request, f"{selected_election.title} has been reopened.")
            return redirect(f"{request.path}?election_id={selected_election.id}")
        elif form_type == "position":
            position_form = PositionForm(request.POST, prefix="position")
            if not selected_election:
                messages.error(request, "Create or select an election before adding positions.")
            elif position_form.is_valid():
                position = position_form.save(commit=False)
                position.election = selected_election
                position.save()
                messages.success(request, "Position added.")
                return redirect(f"{request.path}?election_id={selected_election.id}")
        elif form_type == "edit_position":
            position = get_object_or_404(Position, id=request.POST.get("position_id"), election=selected_election)
            edit_form = PositionForm(request.POST, instance=position, prefix=f"position_{position.id}")
            if edit_form.is_valid():
                edit_form.save()
                messages.success(request, "Position updated.")
                return redirect(f"{request.path}?election_id={selected_election.id}")
        elif form_type == "positions_upload":
            positions_upload_form = CsvUploadForm(request.POST, request.FILES, prefix="positions_upload")
            if not selected_election:
                messages.error(request, "Create or select an election before uploading positions.")
            elif positions_upload_form.is_valid() and _run_import(
                request,
                positions_upload_form.cleaned_data["csv_file"], "positions", selected_election
            ):
                return redirect(f"{request.path}?election_id={selected_election.id}")

    context = {
        "active_election": get_active_election(),
        "election": selected_election,
        "election_form": election_form,
        "elections": Election.objects.all(),
        "position_form": position_form,
        "positions_upload_form": positions_upload_form,
        "positions": (
            Position.objects.filter(election=selected_election).prefetch_related("candidates__student")
            if selected_election
            else []
        ),
    }
    return render(request, "elections/positions_setup.html", context)


def _run_import(request, csv_file, import_type, election):
    try:
        result = import_csv(csv_file, import_type, election)
    except ValidationError as exc:
        messages.error(request, exc.message)
        return False
    messages.success(request, f"Import complete: {result['created']} created, {result['updated']} updated.")
    for error in result["errors"]:
        messages.warning(request, error)
    return True


def _students_queryset(query, election=None, voted_filter="all"):
    students = Student.objects.all()
    if query:
        students = students.filter(
            Q(student_id__icontains=query)
            | Q(last_name__icontains=query)
            | Q(first_name__icontains=query)
            | Q(middle_name__icontains=query)
            | Q(suffix__icontains=query)
            | Q(year__icontains=query)
        )
    if election:
        receipt_query = BallotReceipt.objects.filter(election=election, student=OuterRef("pk"))
        students = students.annotate(has_voted=Exists(receipt_query))
        if voted_filter == "voted":
            students = students.filter(has_voted=True)
        elif voted_filter == "not_voted":
            students = students.filter(has_voted=False)
    return students.order_by("student_id")


def _student_has_voted(student, election):
    if not election:
        return False
    if hasattr(student, "has_voted"):
        return student.has_voted
    return BallotReceipt.objects.filter(election=election, student=student).exists()


def _selected_election(request):
    election_id = request.POST.get("election_id") or request.GET.get("election_id")
    if election_id:
        return get_object_or_404(Election, id=election_id)
    return get_active_election() or Election.objects.first()


def _posted_election(request):
    election_id = request.POST.get("election_id")
    if election_id:
        return get_object_or_404(Election, id=election_id)
    return None


@ensure_csrf_cookie
def kiosk(request):
    return render(request, "elections/kiosk.html", {"election": get_active_election()})


@require_POST
def scan_student(request):
    student_id = request.POST.get("student_id", "").strip()
    is_async = request.headers.get("x-requested-with") == "XMLHttpRequest"
    if not student_id:
        message = "Scan or enter a student number."
        if is_async:
            return JsonResponse({"ok": False, "message": message}, status=400)
        messages.error(request, message)
        return redirect("kiosk")
    student = Student.objects.filter(student_id=student_id, is_active=True).first()
    if not student:
        message = "This student number is not registered for voting."
        if is_async:
            return JsonResponse({"ok": False, "message": message}, status=404)
        messages.error(request, message)
        return redirect("kiosk")
    election = get_active_election()
    blocker = _vote_blocker(election, student)
    if blocker:
        if is_async:
            return JsonResponse({"ok": False, "message": blocker}, status=403)
        messages.error(request, blocker)
        return redirect("kiosk")
    if is_async:
        return JsonResponse({"ok": True, "redirect_url": reverse("vote", args=[student.student_id])})
    return redirect("vote", student_id=student_id)


@ensure_csrf_cookie
def vote(request, student_id):
    election = get_active_election()
    student = Student.objects.filter(student_id=student_id, is_active=True).first()
    blocker = _vote_blocker(election, student)

    if blocker:
        return render(
            request,
            "elections/vote_blocked.html",
            {"message": blocker, "student_id": student_id, "election": election},
            status=403,
        )

    positions = election.positions.prefetch_related("candidates")
    return render(
        request,
        "elections/vote.html",
        {"election": election, "student": student, "positions": positions},
    )


@require_POST
def submit_vote(request):
    election = get_active_election()
    student = get_object_or_404(Student, student_id=request.POST.get("student_id", ""), is_active=True)
    blocker = _vote_blocker(election, student)
    if blocker:
        messages.error(request, blocker)
        return redirect("kiosk")

    selections = {}
    for key in request.POST:
        if key.startswith("position_"):
            position_id = key.replace("position_", "", 1)
            selections[position_id] = request.POST.getlist(key)

    try:
        submit_ballot(election, student, selections)
    except ValidationError as exc:
        messages.error(request, exc.message)
        return redirect("vote", student_id=student.student_id)

    return render(request, "elections/thanks.html", {"student": student, "election": election})


def _vote_blocker(election, student):
    if not election:
        return "Voting is not open right now."
    if not student:
        return "This student number is not registered for voting."
    if BallotReceipt.objects.filter(election=election, student=student).exists():
        return "This student has already voted."
    return ""


def _dashboard_stats(election):
    if not election:
        return {"students": 0, "voted": 0, "remaining": 0}
    students = Student.objects.filter(is_active=True).count()
    voted = BallotReceipt.objects.filter(election=election).count()
    return {"students": students, "voted": voted, "remaining": max(students - voted, 0)}


def _result_rows(election):
    if not election:
        return []
    candidates = (
        Candidate.objects.filter(position__election=election, is_active=True)
        .select_related("position", "student")
        .annotate(total_votes=Count("votes"))
        .order_by("position__display_order", "position__name", "-total_votes", "student__last_name", "student__first_name")
    )
    return [
        {
            "position": candidate.position.name,
            "candidate": candidate.student.display_name,
            "votes": candidate.total_votes,
        }
        for candidate in candidates
    ]


def _ranked_results(election):
    if not election:
        return []

    ranked_positions = []
    positions = election.positions.prefetch_related("candidates__student", "candidates__votes")
    for position in positions:
        candidates = (
            position.candidates.filter(is_active=True)
            .select_related("student")
            .annotate(total_votes=Count("votes"))
            .order_by("-total_votes", "student__last_name", "student__first_name")
        )
        rows = []
        previous_votes = None
        previous_rank = 0
        for index, candidate in enumerate(candidates, start=1):
            rank = previous_rank if candidate.total_votes == previous_votes else index
            rows.append(
                {
                    "rank": rank,
                    "candidate": candidate.student.display_name,
                    "student_id": candidate.student.student_id,
                    "votes": candidate.total_votes,
                    "is_winner": rank <= position.max_selections,
                }
            )
            previous_rank = rank
            previous_votes = candidate.total_votes
        ranked_positions.append(
            {
                "position": position.name,
                "max_selections": position.max_selections,
                "candidates": rows,
            }
        )
    return ranked_positions
