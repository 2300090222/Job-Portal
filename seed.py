"""
Populate the database with realistic demo data so the app is immediately
explorable — recruiters, candidates, companies, jobs, and a few applications
at different pipeline stages.

Usage:
    python seed.py
"""
import random
from datetime import date, timedelta

from app import create_app
from app.extensions import db, bcrypt
from app.models import User, CandidateProfile, RecruiterProfile, Company, Job, Application, Notification

app = create_app()

SKILL_POOL = [
    "python", "flask", "django", "javascript", "react", "sql", "mysql",
    "docker", "aws", "git", "html", "css", "rest api", "node", "postgresql",
    "machine learning", "data analysis", "java", "spring", "kubernetes",
]

COMPANIES = [
    ("TechNova Solutions", "Software", "https://technova.example.com"),
    ("BrightPath Analytics", "Data & AI", "https://brightpath.example.com"),
    ("Skyline Financial", "FinTech", "https://skyline.example.com"),
]

JOB_TITLES = [
    ("Backend Developer", "python, flask, sql, docker"),
    ("Frontend Developer", "javascript, react, html, css"),
    ("Data Analyst", "sql, python, data analysis"),
    ("Full Stack Developer", "python, javascript, react, flask, sql"),
    ("DevOps Engineer", "docker, aws, kubernetes, git"),
]

CANDIDATE_NAMES = [
    "Aarav Sharma", "Priya Verma", "Rohan Gupta", "Sneha Patel",
    "Vikram Singh", "Ananya Iyer", "Karan Mehta", "Divya Nair",
]


def pw(plain):
    return bcrypt.generate_password_hash(plain).decode("utf-8")


def run():
    with app.app_context():
        db.drop_all()
        db.create_all()

        # Admin
        admin = User(email="admin@jobportal.com", password_hash=pw("Admin@123"), role="admin",
                     full_name="Platform Admin", is_verified=True)
        db.session.add(admin)

        # Companies + recruiters
        companies = []
        for name, industry, website in COMPANIES:
            c = Company(name=name, industry=industry, website=website,
                        description=f"{name} is a leading company in {industry}.")
            db.session.add(c)
            companies.append(c)
        db.session.flush()

        recruiters = []
        for i, c in enumerate(companies):
            u = User(email=f"recruiter{i+1}@jobportal.com", password_hash=pw("Recruiter@123"),
                     role="recruiter", full_name=f"Recruiter {i+1} at {c.name}", is_verified=True)
            db.session.add(u)
            db.session.flush()
            rp = RecruiterProfile(user_id=u.id, company_id=c.id, designation="Talent Acquisition")
            db.session.add(rp)
            recruiters.append(rp)
        db.session.flush()

        # Jobs
        jobs = []
        for rp in recruiters:
            for title, skills in random.sample(JOB_TITLES, 3):
                job = Job(
                    recruiter_id=rp.id, company_id=rp.company_id, title=title,
                    description=f"We are looking for a {title} to join our growing team. "
                                f"You'll work on real products used by thousands of users, "
                                f"collaborate with cross-functional teams, and grow your skills in {skills}.",
                    required_skills=skills, location=random.choice(["Bangalore", "Remote", "Hyderabad", "Pune"]),
                    job_type=random.choice(["full-time", "internship", "contract"]),
                    work_mode=random.choice(["remote", "hybrid", "onsite"]),
                    experience_required=random.choice(["0-1 years", "2-4 years", "4+ years"]),
                    salary_min=random.choice([40000, 60000, 80000]),
                    salary_max=random.choice([90000, 120000, 150000]),
                    status="active", deadline=date.today() + timedelta(days=30),
                )
                db.session.add(job)
                jobs.append(job)
        db.session.flush()

        # Candidates
        candidates = []
        for i, name in enumerate(CANDIDATE_NAMES):
            u = User(email=f"candidate{i+1}@jobportal.com", password_hash=pw("Candidate@123"),
                     role="candidate", full_name=name, is_verified=True)
            db.session.add(u)
            db.session.flush()
            skills = ", ".join(random.sample(SKILL_POOL, 6))
            cp = CandidateProfile(
                user_id=u.id, phone=f"9000000{i:03d}", location=random.choice(["Bangalore", "Hyderabad", "Remote"]),
                skills=skills, experience_years=random.choice([0, 1, 2, 3, 5]),
                education="B.Tech in Computer Science", bio=f"{name} is a motivated professional skilled in {skills}.",
                github_url="https://github.com/example", profile_completion=80,
            )
            db.session.add(cp)
            candidates.append(cp)
        db.session.flush()

        # Applications
        statuses = ["applied", "under_review", "shortlisted", "interview_scheduled", "selected", "rejected"]
        for cp in candidates:
            for job in random.sample(jobs, 3):
                app_obj = Application(
                    job_id=job.id, candidate_id=cp.id, status=random.choice(statuses),
                    match_score=random.randint(45, 98),
                    cover_letter="I'm excited to apply for this role and believe my background is a strong fit.",
                )
                db.session.add(app_obj)
                db.session.add(Notification(user_id=cp.user_id, message=f"Your application for '{job.title}' was received."))

        db.session.commit()
        print("Database seeded successfully.")
        print("\nDemo logins:")
        print("  Admin:     admin@jobportal.com / Admin@123")
        print("  Recruiter: recruiter1@jobportal.com / Recruiter@123")
        print("  Candidate: candidate1@jobportal.com / Candidate@123")


if __name__ == "__main__":
    run()
