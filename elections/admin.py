from django.contrib import admin

from .models import BallotReceipt, Candidate, Election, Position, Student, Vote


class PositionInline(admin.TabularInline):
    model = Position
    extra = 0


class CandidateInline(admin.TabularInline):
    model = Candidate
    extra = 0


@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = ("student_id", "display_name", "year", "is_active")
    list_filter = ("year", "is_active")
    search_fields = ("student_id", "last_name", "first_name", "middle_name", "suffix", "year")


@admin.register(Election)
class ElectionAdmin(admin.ModelAdmin):
    list_display = ("title", "is_active", "is_closed", "created_at")
    list_filter = ("is_active", "is_closed")
    inlines = [PositionInline]


@admin.register(Position)
class PositionAdmin(admin.ModelAdmin):
    list_display = ("name", "election", "max_selections", "display_order")
    list_filter = ("election",)
    search_fields = ("name",)
    inlines = [CandidateInline]


@admin.register(Candidate)
class CandidateAdmin(admin.ModelAdmin):
    list_display = ("student", "position", "is_active", "display_order")
    list_filter = ("position__election", "position", "is_active")
    search_fields = ("student__student_id", "student__last_name", "student__first_name", "student__middle_name")


@admin.register(BallotReceipt)
class BallotReceiptAdmin(admin.ModelAdmin):
    list_display = ("student", "election", "submitted_at")
    list_filter = ("election",)
    search_fields = ("student__student_id", "student__last_name", "student__first_name", "student__middle_name")
    readonly_fields = ("submitted_at",)


@admin.register(Vote)
class VoteAdmin(admin.ModelAdmin):
    list_display = ("student", "candidate", "election", "created_at")
    list_filter = ("election", "candidate__position")
    search_fields = (
        "student__student_id",
        "student__last_name",
        "student__first_name",
        "student__middle_name",
        "candidate__student__last_name",
        "candidate__student__first_name",
    )
    readonly_fields = ("created_at",)
