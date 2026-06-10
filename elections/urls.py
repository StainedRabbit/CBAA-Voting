from django.urls import path

from . import views

urlpatterns = [
    path("kiosk/", views.kiosk, name="home"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("dashboard/results.json", views.results_json, name="results_json"),
    path("elections/", views.elections_setup, name="elections_setup"),
    path("students/", views.students_setup, name="students_setup"),
    path("students/list.json", views.students_list_json, name="students_list_json"),
    path("students/voted.csv", views.students_voted_csv, name="students_voted_csv"),
    path("positions/", views.positions_setup, name="positions_setup"),
    path("imports/", views.imports, name="imports"),
    path("setup/", views.setup, name="setup"),
    path("kiosk/", views.kiosk, name="kiosk"),
    path("kiosk/scan/", views.scan_student, name="scan_student"),
    path("vote/submit/", views.submit_vote, name="submit_vote"),
    path("vote/<str:student_id>/", views.vote, name="vote"),
]
