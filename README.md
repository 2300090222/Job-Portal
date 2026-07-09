# AI-Powered Job Portal & Recruitment Management System

A full-stack recruitment platform where candidates apply for jobs, recruiters manage hiring pipelines, and AI assists with resume screening, job matching, and interview preparation.

**Live demo:** _add your deployed URL here after deploying (see Deployment section)_
**Demo credentials:** see [Demo Accounts](#demo-accounts) below

---

## Features

**Candidates**
- Register/login, profile with skills/education/experience
- Resume upload (PDF/DOCX) with automatic text extraction
- AI Resume Analyzer — ATS score, missing sections, keyword extraction
- AI Job Matching — match % against any job, with missing-skills breakdown
- AI-generated interview questions (technical/behavioral/HR/project) + AI-scored practice answers
- AI cover letter generator
- AI job recommendations based on profile skills
- Job search with filters (title, location, type, work mode), saved jobs, application tracking

**Recruiters**
- Post/edit/pause/close/duplicate/delete jobs
- Applicant management with AI match scores, filtering, sorting
- Drag-style pipeline board (Applied → Review → Shortlisted → Interview → Selected/Rejected)
- Interview scheduling with candidate notification
- Company profile management
- Analytics dashboard (applications by status, chart.js)

**Admin**
- Platform-wide dashboard (users, jobs, companies, applications)
- User management (activate/deactivate)
- Job moderation
- Reports (charts) and audit log viewer

**Engineering**
- Role-based access control (candidate / recruiter / admin)
- Password hashing with bcrypt
- SQLAlchemy ORM with a normalized schema (14 tables), indexes on hot query paths
- Explainable AI: every AI score shows *why* (matched/missing skills), not just a number, and runs fully offline (no API key required) — see `app/services/ai_service.py`
- Docker + docker-compose (app + MySQL) for one-command setup
- Seed script with realistic demo data

---

## Tech Stack

| Layer | Technology |
|---|---|
| Backend | Python, Flask, Flask-Login, Flask-Bcrypt, Flask-Migrate |
| Database | SQLAlchemy ORM — SQLite by default, MySQL via `DATABASE_URL` |
| Frontend | Jinja2, Bootstrap 5, Chart.js |
| AI | Rule-based/keyword NLP engine (offline, zero-dependency); pluggable OpenAI hook |
| Resume Parsing | pdfplumber, python-docx |
| Deployment | Docker, Gunicorn, Render/Railway-ready |

---

## Local Setup

### Option A — Plain Python

```bash
git clone <your-repo-url>
cd jobportal
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env            # edit if needed (defaults work out of the box)

python seed.py                  # creates jobportal.db with demo data
python run.py                   # runs on http://localhost:5000
```

### Option B — Docker (app + MySQL)

```bash
docker-compose up --build
```

Then in a second terminal, seed the database:
```bash
docker-compose exec web python seed.py
```

App will be available at `http://localhost:5000`.

---

## Demo Accounts

Created by `seed.py`:

| Role | Email | Password |
|---|---|---|
| Admin | admin@jobportal.com | Admin@123 |
| Recruiter | recruiter1@jobportal.com | Recruiter@123 |
| Candidate | candidate1@jobportal.com | Candidate@123 |

(`recruiter2/3` and `candidate2`–`candidate8` also exist with the same password patterns.)

---

## Project Structure

```
jobportal/
├── app/
│   ├── __init__.py          # app factory
│   ├── models.py            # SQLAlchemy models
│   ├── extensions.py        # db, login_manager, bcrypt, migrate
│   ├── auth/                # register/login/logout
│   ├── candidate/           # candidate dashboard, jobs, resume, AI features
│   ├── recruiter/           # job management, pipeline, applicants
│   ├── admin/                # platform admin
│   ├── main/                 # public homepage, search
│   ├── services/
│   │   ├── ai_service.py     # resume matching, scoring, interview Qs, cover letters
│   │   └── resume_parser.py  # PDF/DOCX text extraction
│   ├── utils/decorators.py   # role_required
│   ├── templates/
│   └── static/
├── seed.py
├── run.py
├── config.py
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
└── .env.example
```

---

## Database Schema (high level)

`users` → `candidate_profiles` / `recruiter_profiles` → `companies` → `jobs` → `applications` → `interviews`, plus `saved_jobs`, `notifications`, `audit_logs`. Foreign keys enforce referential integrity; indexes on `jobs.title`, `jobs.status`, `applications.status`, `users.email`.

---

## How the AI Features Work

No API key is required — `app/services/ai_service.py` implements transparent, explainable scoring:

- **Resume matching**: 70% weight on required-skill overlap + 30% weight on job-description keyword overlap. Returns matched skills, missing skills, and concrete suggestions — not a black-box number.
- **Resume analysis**: checks for standard resume sections (experience, education, skills, projects), scores ATS-friendliness and length.
- **Interview questions**: generated from the job's required skills and title across 4 categories.
- **Interview answer scoring**: heuristic scoring across communication, confidence, technical quality, and grammar.

If you want LLM-quality output, set `OPENAI_API_KEY` in `.env` and swap the relevant function body in `ai_service.py` for an API call — the interfaces are already in place.

---

## Deployment

**Render / Railway:**
1. Push this repo to GitHub.
2. Create a new Web Service, connect the repo.
3. Build command: `pip install -r requirements.txt`
4. Start command: `gunicorn run:app`
5. Add environment variables from `.env.example` (set `DATABASE_URL` to a managed MySQL/Postgres instance if not using SQLite).
6. After first deploy, run `python seed.py` once via the platform's shell/console to load demo data.

---

## Roadmap / Ideas for Further Extension

- Real-time chat between recruiter and candidate (Flask-SocketIO)
- OAuth login (Google/GitHub/LinkedIn)
- Coding test module / skill assessments
- Celery + Redis for background resume parsing and email sending
- Swagger/OpenAPI docs, Postman collection
- CI pipeline with GitHub Actions (lint + test + build)

---

## License

MIT — free to use for learning, portfolio, and interview purposes.
