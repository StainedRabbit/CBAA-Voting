from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from .models import BallotReceipt, Candidate, Election, Position, Student, Vote
from .services import submit_ballot


class VotingModelTests(TestCase):
    def setUp(self):
        self.election = Election.objects.create(title="CBAA Election", is_active=True)
        self.student = Student.objects.create(
            student_id="2026-001",
            last_name="Dela Cruz",
            first_name="Juan",
            middle_name="Santos",
            suffix="Jr.",
            year="1st Year",
        )
        self.position = Position.objects.create(
            election=self.election,
            name="President",
            max_selections=1,
        )
        self.candidate_student = Student.objects.create(
            student_id="2026-101",
            last_name="Candidate",
            first_name="A",
            year="3rd Year",
        )
        self.other_candidate_student = Student.objects.create(
            student_id="2026-102",
            last_name="Candidate",
            first_name="B",
            year="3rd Year",
        )
        self.candidate = Candidate.objects.create(position=self.position, student=self.candidate_student)
        self.other_candidate = Candidate.objects.create(position=self.position, student=self.other_candidate_student)

    def test_student_can_vote_only_once(self):
        submit_ballot(self.election, self.student, {str(self.position.id): [str(self.candidate.id)]})

        with self.assertRaises(ValidationError):
            submit_ballot(self.election, self.student, {str(self.position.id): [str(self.other_candidate.id)]})

    def test_position_max_selections_are_enforced(self):
        with self.assertRaises(ValidationError):
            submit_ballot(
                self.election,
                self.student,
                {str(self.position.id): [str(self.candidate.id), str(self.other_candidate.id)]},
            )

    def test_votes_are_saved_with_receipt(self):
        submit_ballot(self.election, self.student, {str(self.position.id): [str(self.candidate.id)]})

        self.assertEqual(Vote.objects.count(), 1)
        self.assertEqual(BallotReceipt.objects.count(), 1)


class VotingViewTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user("admin", password="password", is_staff=True)
        self.election = Election.objects.create(title="CBAA Election", is_active=True)
        self.student = Student.objects.create(
            student_id="2026-001",
            last_name="Dela Cruz",
            first_name="Juan",
            middle_name="Santos",
            suffix="Jr.",
            year="1st Year",
        )
        self.position = Position.objects.create(election=self.election, name="President", max_selections=1)
        self.candidate_student = Student.objects.create(
            student_id="2026-101",
            last_name="Candidate",
            first_name="A",
            year="3rd Year",
        )
        self.candidate = Candidate.objects.create(position=self.position, student=self.candidate_student)

    def test_valid_qr_student_id_opens_ballot(self):
        response = self.client.get(reverse("vote", args=[self.student.student_id]))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Welcome, Dela Cruz, Juan S. Jr.")
        self.assertContains(response, 'class="topbar kiosk-topbar"')
        self.assertNotContains(response, "Admin Login")
        self.assertContains(response, "President")
        self.assertContains(response, "Candidate, A")

    def test_kiosk_uses_scan_first_layout(self):
        response = self.client.get(reverse("kiosk"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "CBAA Voting Kiosk")
        self.assertContains(response, "CBAA Election")
        self.assertContains(response, "Click Start Camera to scan a student QR code.")
        self.assertContains(response, "Ready to scan.")
        self.assertContains(response, "Start Camera")
        self.assertContains(response, "Open Ballot")
        self.assertContains(response, 'name="student_id"')
        self.assertContains(response, 'class="kiosk-stage"')
        self.assertContains(response, 'class="kiosk-nav-event"')
        self.assertContains(response, 'class="scanner-status is-info"')
        self.assertContains(response, 'class="topbar kiosk-topbar"')
        self.assertNotContains(response, 'class="kiosk-title-line"')
        self.assertNotContains(response, "<nav>")
        self.assertNotContains(response, "Admin Login")
        self.assertNotContains(response, "Student Ballot")

    def test_kiosk_async_scan_shows_invalid_student_inline(self):
        response = self.client.post(
            reverse("scan_student"),
            {"student_id": "UNKNOWN"},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )

        self.assertEqual(response.status_code, 404)
        self.assertEqual(
            response.json(),
            {"ok": False, "message": "This student number is not registered for voting."},
        )

    def test_kiosk_async_scan_returns_ballot_redirect_for_valid_student(self):
        response = self.client.post(
            reverse("scan_student"),
            {"student_id": self.student.student_id},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {"ok": True, "redirect_url": reverse("vote", args=[self.student.student_id])},
        )

    def test_kiosk_async_scan_shows_already_voted_inline(self):
        BallotReceipt.objects.create(election=self.election, student=self.student)

        response = self.client.post(
            reverse("scan_student"),
            {"student_id": self.student.student_id},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json(), {"ok": False, "message": "This student has already voted."})

    def test_student_can_submit_ballot_from_vote_page(self):
        response = self.client.post(
            reverse("submit_vote"),
            {
                "student_id": self.student.student_id,
                f"position_{self.position.id}": str(self.candidate.id),
            },
            HTTP_HOST="127.0.0.1",
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Thank you, Dela Cruz, Juan S. Jr.")
        self.assertContains(response, "Returning to the voting kiosk")
        self.assertContains(response, reverse("kiosk"))
        self.assertTrue(BallotReceipt.objects.filter(election=self.election, student=self.student).exists())
        self.assertTrue(Vote.objects.filter(election=self.election, student=self.student, candidate=self.candidate).exists())

    def test_already_voted_student_is_blocked(self):
        BallotReceipt.objects.create(election=self.election, student=self.student)

        response = self.client.get(reverse("vote", args=[self.student.student_id]))

        self.assertEqual(response.status_code, 403)
        self.assertContains(response, "already voted", status_code=403)

    def test_closed_election_blocks_voting(self):
        self.election.is_active = False
        self.election.is_closed = True
        self.election.save()

        response = self.client.get(reverse("vote", args=[self.student.student_id]))

        self.assertEqual(response.status_code, 403)
        self.assertContains(response, "not open", status_code=403)

    def test_admin_results_are_login_protected(self):
        response = self.client.get(reverse("dashboard"))

        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response["Location"])

    def test_dashboard_groups_and_ranks_results_by_position(self):
        self.client.login(username="admin", password="password")
        other_student = Student.objects.create(
            student_id="2026-999",
            last_name="Winner",
            first_name="Candidate",
            year="4th Year",
        )
        other_candidate = Candidate.objects.create(position=self.position, student=other_student)
        Vote.objects.create(election=self.election, student=self.student, candidate=other_candidate)

        response = self.client.get(reverse("dashboard"), {"election_id": str(self.election.id)})

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "Manage Ballot")
        self.assertNotContains(response, "Open Kiosk")
        self.assertContains(response, "President")
        self.assertContains(response, "Winner, Candidate")
        self.assertContains(response, "#1")
        self.assertContains(response, "Ranked by votes")
        self.assertNotContains(response, "Winning")

    def test_results_json_returns_ranked_positions_for_selected_election(self):
        self.client.login(username="admin", password="password")

        response = self.client.get(reverse("results_json"), {"election_id": str(self.election.id)})

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["positions"][0]["position"], "President")
        self.assertEqual(payload["positions"][0]["candidates"][0]["rank"], 1)

    def test_navigation_marks_current_page_active(self):
        self.client.login(username="admin", password="password")

        response = self.client.get(reverse("students_setup"))

        self.assertContains(response, 'aria-current="page"')
        self.assertContains(response, ">Student Records</a>")

    def test_admin_setup_pages_are_login_protected(self):
        for route_name in ["elections_setup", "students_setup", "positions_setup"]:
            response = self.client.get(reverse(route_name))

            self.assertEqual(response.status_code, 302)
            self.assertIn("/accounts/login/", response["Location"])

    def test_old_setup_and_import_urls_redirect(self):
        self.client.login(username="admin", password="password")

        response = self.client.get(reverse("setup"))
        imports_response = self.client.get(reverse("imports"))

        self.assertRedirects(response, reverse("positions_setup"))
        self.assertRedirects(imports_response, reverse("students_setup"))

    def test_split_setup_pages_render_for_admin(self):
        self.client.login(username="admin", password="password")

        elections_response = self.client.get(reverse("elections_setup"))
        students_response = self.client.get(reverse("students_setup"))
        positions_response = self.client.get(reverse("positions_setup"))

        self.assertRedirects(elections_response, reverse("positions_setup"))
        self.assertContains(students_response, "Add Student")
        self.assertContains(students_response, "Upload Students")
        self.assertContains(students_response, "Student List")
        self.assertContains(students_response, "student-list-toolbar")
        self.assertContains(students_response, "Download CSV")
        self.assertContains(students_response, "auto-submit-select")
        self.assertContains(positions_response, "Create Election")
        self.assertContains(positions_response, "Add Position")
        self.assertNotContains(positions_response, "Add Candidate")
        self.assertContains(positions_response, "auto-submit-select")
        self.assertNotContains(positions_response, "Switch")
        self.assertNotContains(positions_response, 'for="tab-candidate"')
        self.assertNotContains(positions_response, 'for="tab-upload"')
        self.assertContains(positions_response, "positions-upload-modal")

    def test_admin_can_add_individual_student(self):
        self.client.login(username="admin", password="password")

        response = self.client.post(
            reverse("students_setup"),
            {
                "form_type": "student",
                "student-student_id": "2026-002",
                "student-last_name": "Santos",
                "student-first_name": "Maria",
                "student-middle_name": "",
                "student-suffix": "Sr.",
                "student-year": "2nd Year",
                "student-is_active": "on",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(Student.objects.filter(student_id="2026-002").exists())

    def test_admin_can_search_students(self):
        self.client.login(username="admin", password="password")
        Student.objects.create(
            student_id="2026-002",
            last_name="Santos",
            first_name="Maria",
            year="2nd Year",
        )

        response = self.client.get(reverse("students_setup"), {"q": "Maria"})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Santos, Maria")
        self.assertNotContains(response, "Dela Cruz, Juan")

    def test_students_page_uses_clickable_rows_and_detail_modals(self):
        self.client.login(username="admin", password="password")

        response = self.client.get(reverse("students_setup"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'class="clickable-row"')
        self.assertContains(response, 'data-modal-target="student-modal-')
        self.assertContains(response, "Nominate")
        self.assertContains(response, "Deactivate")
        self.assertContains(response, "Student Number")
        self.assertContains(response, "Suffix")
        self.assertContains(response, self.student.display_name)

    def test_students_json_search_and_pagination(self):
        self.client.login(username="admin", password="password")
        for index in range(25):
            Student.objects.create(
                student_id=f"2026-X{index:02d}",
                last_name="Scroll",
                first_name=f"Student {index:02d}",
                year="1st Year",
            )

        response = self.client.get(reverse("students_list_json"), {"q": "Scroll", "page": "1"})

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(len(payload["students"]), 20)
        self.assertEqual(payload["count"], 25)
        self.assertTrue(payload["has_next"])

    def test_students_page_can_filter_voted_status(self):
        self.client.login(username="admin", password="password")
        BallotReceipt.objects.create(election=self.election, student=self.student)

        voted_response = self.client.get(
            reverse("students_setup"),
            {"election_id": str(self.election.id), "voted": "voted"},
        )
        not_voted_response = self.client.get(
            reverse("students_setup"),
            {"election_id": str(self.election.id), "voted": "not_voted"},
        )

        self.assertContains(voted_response, "Dela Cruz, Juan S. Jr.")
        self.assertNotContains(not_voted_response, "Dela Cruz, Juan S. Jr.")

    def test_students_voted_csv_download(self):
        self.client.login(username="admin", password="password")
        BallotReceipt.objects.create(election=self.election, student=self.student)

        response = self.client.get(
            reverse("students_voted_csv"),
            {"election_id": str(self.election.id), "voted": "voted"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "text/csv")
        content = response.content.decode()
        self.assertIn("student_number,last_name,first_name,middle_name,suffix,year,full_name,is_active,voted", content)
        self.assertIn("2026-001,Dela Cruz,Juan,Santos,Jr.,1st Year,\"Dela Cruz, Juan S. Jr.\",yes,yes", content)

    def test_admin_can_upload_students_csv(self):
        self.client.login(username="admin", password="password")
        csv_file = SimpleUploadedFile(
            "students.csv",
            b"student_number,last_name,first_name,middle_name,suffix,year\n2026-003,Reyes,Ana,Mendoza,II,1st Year\n",
            content_type="text/csv",
        )

        response = self.client.post(
            reverse("students_setup"),
            {"form_type": "students_upload", "students_upload-csv_file": csv_file},
        )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(
            Student.objects.filter(student_id="2026-003", last_name="Reyes", first_name="Ana", suffix="II").exists()
        )

    def test_admin_can_upload_students_csv_with_windows_encoding(self):
        self.client.login(username="admin", password="password")
        content = "student_number,last_name,first_name,middle_name,suffix,year\n2026-004,Muñoz,Ana,,Jr.,1st Year\n"
        csv_file = SimpleUploadedFile(
            "students.csv",
            content.encode("cp1252"),
            content_type="text/csv",
        )

        response = self.client.post(
            reverse("students_setup"),
            {"form_type": "students_upload", "students_upload-csv_file": csv_file},
        )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(Student.objects.filter(student_id="2026-004", last_name="Muñoz").exists())

    def test_admin_can_upload_students_csv_with_windows_newlines(self):
        self.client.login(username="admin", password="password")
        csv_file = SimpleUploadedFile(
            "students.csv",
            b"student_number,last_name,first_name,middle_name,suffix,year\r\n2026-005,Cruz,Ana,,,1st Year\r\n",
            content_type="text/csv",
        )

        response = self.client.post(
            reverse("students_setup"),
            {"form_type": "students_upload", "students_upload-csv_file": csv_file},
        )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(Student.objects.filter(student_id="2026-005", last_name="Cruz").exists())

    def test_admin_can_upload_students_csv_with_human_readable_headers(self):
        self.client.login(username="admin", password="password")
        csv_file = SimpleUploadedFile(
            "students.csv",
            b"Student Num,Last Name,First Name,Middle Name,suffix,Year / Grade\r\n251112,Abainza,Miles,Bacolor,,I\r\n",
            content_type="text/csv",
        )

        response = self.client.post(
            reverse("students_setup"),
            {"form_type": "students_upload", "students_upload-csv_file": csv_file},
        )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(
            Student.objects.filter(
                student_id="251112",
                last_name="Abainza",
                first_name="Miles",
                middle_name="Bacolor",
                year="I",
            ).exists()
        )

    def test_admin_can_upload_students_csv_with_tab_delimiter(self):
        self.client.login(username="admin", password="password")
        csv_file = SimpleUploadedFile(
            "students.csv",
            b"student_num\tlast_name\tfirst_name\tmiddle_name\tsuffix\tyear\r\n251112\tAbainza\tMiles\tBacolor\t\tI\r\n",
            content_type="text/csv",
        )

        response = self.client.post(
            reverse("students_setup"),
            {"form_type": "students_upload", "students_upload-csv_file": csv_file},
        )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(
            Student.objects.filter(
                student_id="251112",
                last_name="Abainza",
                first_name="Miles",
                middle_name="Bacolor",
                year="I",
            ).exists()
        )

    def test_admin_can_activate_and_deactivate_student_from_students_page(self):
        self.client.login(username="admin", password="password")

        deactivate_response = self.client.post(
            reverse("students_setup"),
            {
                "form_type": "toggle_student",
                "student_id": str(self.student.id),
                "is_active": "false",
            },
        )
        self.student.refresh_from_db()
        activate_response = self.client.post(
            reverse("students_setup"),
            {
                "form_type": "toggle_student",
                "student_id": str(self.student.id),
                "is_active": "true",
            },
        )
        self.student.refresh_from_db()

        self.assertEqual(deactivate_response.status_code, 302)
        self.assertEqual(activate_response.status_code, 302)
        self.assertTrue(self.student.is_active)

    def test_admin_can_add_individual_position(self):
        self.client.login(username="admin", password="password")

        response = self.client.post(
            reverse("positions_setup"),
            {
                "form_type": "position",
                "position-name": "Vice President",
                "position-max_selections": "1",
                "position-display_order": "2",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(Position.objects.filter(name="Vice President").exists())


class AdminSetupWorkflowTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user("admin", password="password", is_staff=True)
        self.student = Student.objects.create(
            student_id="2026-010",
            last_name="Santos",
            first_name="Maria",
            year="2nd Year",
        )
        self.client.login(username="admin", password="password")

    def test_admin_can_create_election_from_setup(self):
        response = self.client.post(
            reverse("positions_setup"),
            {
                "form_type": "election",
                "election-title": "CBAA Election 2026",
            },
        )

        self.assertEqual(response.status_code, 302)
        election = Election.objects.get(title="CBAA Election 2026")
        self.assertIn(f"election_id={election.id}", response["Location"])
        self.assertFalse(election.is_active)
        self.assertFalse(election.is_closed)

    def test_activating_one_election_deactivates_others(self):
        first = Election.objects.create(title="First Election", is_active=True)
        second = Election.objects.create(title="Second Election")

        response = self.client.post(
            reverse("positions_setup"),
            {
                "form_type": "activate_election",
                "election_id": str(second.id),
            },
        )

        self.assertEqual(response.status_code, 302)
        first.refresh_from_db()
        second.refresh_from_db()
        self.assertFalse(first.is_active)
        self.assertTrue(second.is_active)
        self.assertFalse(second.is_closed)

    def test_admin_can_create_election_then_add_position(self):
        self.client.post(
            reverse("positions_setup"),
            {
                "form_type": "election",
                "election-title": "Setup Election",
                "election-is_active": "on",
            },
        )
        self.client.post(
            reverse("positions_setup"),
            {
                "form_type": "position",
                "position-name": "Auditor",
                "position-max_selections": "1",
                "position-display_order": "4",
            },
        )

        self.assertTrue(Position.objects.filter(name="Auditor").exists())

    def test_admin_can_upload_positions_csv(self):
        Election.objects.create(title="Import Election", is_active=True)
        positions_file = SimpleUploadedFile(
            "positions.csv",
            b"name,max_selections,display_order\nTreasurer,1,3\n",
            content_type="text/csv",
        )
        position_response = self.client.post(
            reverse("positions_setup"),
            {"form_type": "positions_upload", "positions_upload-csv_file": positions_file},
        )

        self.assertEqual(position_response.status_code, 302)
        self.assertTrue(Position.objects.filter(name="Treasurer").exists())

    def test_admin_can_add_position_to_selected_inactive_election(self):
        active = Election.objects.create(title="Active Election", is_active=True)
        selected = Election.objects.create(title="Selected Draft")

        response = self.client.post(
            reverse("positions_setup"),
            {
                "form_type": "position",
                "election_id": str(selected.id),
                "position-name": "Secretary",
                "position-max_selections": "1",
                "position-display_order": "5",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(Position.objects.filter(election=selected, name="Secretary").exists())
        self.assertFalse(Position.objects.filter(election=active, name="Secretary").exists())

    def test_ballot_positions_show_candidate_details(self):
        election = Election.objects.create(title="Detail Election", is_active=True)
        position = Position.objects.create(election=election, name="President", max_selections=1)
        Candidate.objects.create(position=position, student=self.student)

        response = self.client.get(reverse("positions_setup"), {"election_id": str(election.id)})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "President")
        self.assertContains(response, 'class="clickable-row"')
        self.assertContains(response, 'data-modal-target="position-modal-')
        self.assertContains(response, "View")
        self.assertContains(response, "Edit")
        self.assertContains(response, self.student.student_id)
        self.assertContains(response, self.student.display_name)

    def test_admin_can_edit_position_from_ballot_positions(self):
        election = Election.objects.create(title="Edit Election", is_active=True)
        position = Position.objects.create(election=election, name="Old Name", max_selections=1)

        response = self.client.post(
            reverse("positions_setup"),
            {
                "form_type": "edit_position",
                "election_id": str(election.id),
                "position_id": str(position.id),
                f"position_{position.id}-name": "New Name",
                f"position_{position.id}-max_selections": "2",
                f"position_{position.id}-display_order": "3",
            },
        )
        position.refresh_from_db()

        self.assertEqual(response.status_code, 302)
        self.assertEqual(position.name, "New Name")
        self.assertEqual(position.max_selections, 2)

    def test_admin_can_nominate_candidate_from_students_page(self):
        election = Election.objects.create(title="Nomination Election", is_active=True)
        position = Position.objects.create(election=election, name="President", max_selections=1)

        response = self.client.post(
            reverse("students_setup"),
            {
                "form_type": "nominate_candidate",
                "election_id": str(election.id),
                "student_id": str(self.student.id),
                "position_id": str(position.id),
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(Candidate.objects.filter(position=position, student=self.student).exists())
