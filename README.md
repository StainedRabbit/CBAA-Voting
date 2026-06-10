# JPIA CBAA Voting System

A pure Django voting system for kiosk-based CBAA elections.

## Quick Start

```powershell
pip install -r requirements.txt
py -3.13 manage.py migrate
py -3.13 manage.py createsuperuser
py -3.13 manage.py runserver
```

Open `http://127.0.0.1:8000/kiosk/` for QR scanning and `http://127.0.0.1:8000/dashboard/` for admin results.

Admin setup pages:

- Students: `http://127.0.0.1:8000/students/`
- Positions, candidates, uploads, and election setup: `http://127.0.0.1:8000/positions/`

## CSV Imports

Upload students from the Students page with: `student_id`, `full_name`, `course`, `year_level`

Upload positions from the Positions page with: `name`, `max_selections`, `display_order`

Upload candidates from the Positions page with: `position_name`, `student_id`
