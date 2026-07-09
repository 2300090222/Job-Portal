from datetime import datetime
from flask_login import UserMixin
from app.extensions import db, login_manager


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


class User(db.Model, UserMixin):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="candidate")  # candidate, recruiter, admin
    full_name = db.Column(db.String(120), nullable=False)
    is_verified = db.Column(db.Boolean, default=False)
    is_active_flag = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    deleted_at = db.Column(db.DateTime, nullable=True)

    candidate_profile = db.relationship("CandidateProfile", backref="user", uselist=False, cascade="all, delete-orphan")
    recruiter_profile = db.relationship("RecruiterProfile", backref="user", uselist=False, cascade="all, delete-orphan")
    notifications = db.relationship("Notification", backref="user", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<User {self.email} ({self.role})>"


class CandidateProfile(db.Model):
    __tablename__ = "candidate_profiles"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, unique=True)
    phone = db.Column(db.String(20))
    location = db.Column(db.String(120))
    skills = db.Column(db.Text)  # comma-separated, simple & queryable enough for a portfolio project
    experience_years = db.Column(db.Float, default=0)
    education = db.Column(db.Text)
    bio = db.Column(db.Text)
    resume_filename = db.Column(db.String(255))
    resume_text = db.Column(db.Text)  # extracted text, used for AI matching
    profile_picture = db.Column(db.String(255))
    github_url = db.Column(db.String(255))
    linkedin_url = db.Column(db.String(255))
    portfolio_url = db.Column(db.String(255))
    profile_completion = db.Column(db.Integer, default=0)

    applications = db.relationship("Application", backref="candidate", cascade="all, delete-orphan")
    saved_jobs = db.relationship("SavedJob", backref="candidate", cascade="all, delete-orphan")


class RecruiterProfile(db.Model):
    __tablename__ = "recruiter_profiles"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, unique=True)
    company_id = db.Column(db.Integer, db.ForeignKey("companies.id"))
    designation = db.Column(db.String(120))

    jobs = db.relationship("Job", backref="recruiter", cascade="all, delete-orphan")


class Company(db.Model):
    __tablename__ = "companies"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(160), nullable=False)
    logo = db.Column(db.String(255))
    description = db.Column(db.Text)
    website = db.Column(db.String(255))
    industry = db.Column(db.String(120))

    recruiters = db.relationship("RecruiterProfile", backref="company")
    jobs = db.relationship("Job", backref="company")


class Job(db.Model):
    __tablename__ = "jobs"

    id = db.Column(db.Integer, primary_key=True)
    recruiter_id = db.Column(db.Integer, db.ForeignKey("recruiter_profiles.id"), nullable=False)
    company_id = db.Column(db.Integer, db.ForeignKey("companies.id"))
    title = db.Column(db.String(160), nullable=False, index=True)
    description = db.Column(db.Text, nullable=False)
    required_skills = db.Column(db.Text)  # comma-separated
    location = db.Column(db.String(120))
    job_type = db.Column(db.String(40))  # full-time, part-time, contract, internship
    work_mode = db.Column(db.String(20))  # remote, hybrid, onsite
    experience_required = db.Column(db.String(40))
    salary_min = db.Column(db.Integer)
    salary_max = db.Column(db.Integer)
    status = db.Column(db.String(20), default="active", index=True)  # active, paused, closed
    deadline = db.Column(db.Date)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    deleted_at = db.Column(db.DateTime, nullable=True)

    applications = db.relationship("Application", backref="job", cascade="all, delete-orphan")
    saved_by = db.relationship("SavedJob", backref="job", cascade="all, delete-orphan")

    __table_args__ = (db.Index("ix_job_title_status", "title", "status"),)


class Application(db.Model):
    __tablename__ = "applications"

    id = db.Column(db.Integer, primary_key=True)
    job_id = db.Column(db.Integer, db.ForeignKey("jobs.id"), nullable=False)
    candidate_id = db.Column(db.Integer, db.ForeignKey("candidate_profiles.id"), nullable=False)
    cover_letter = db.Column(db.Text)
    status = db.Column(db.String(30), default="applied", index=True)
    # applied -> under_review -> shortlisted -> interview_scheduled -> selected/rejected
    match_score = db.Column(db.Integer)  # AI-generated match %
    match_missing_skills = db.Column(db.Text)
    applied_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    interview = db.relationship("Interview", backref="application", uselist=False, cascade="all, delete-orphan")

    __table_args__ = (db.UniqueConstraint("job_id", "candidate_id", name="uq_job_candidate"),)


class SavedJob(db.Model):
    __tablename__ = "saved_jobs"

    id = db.Column(db.Integer, primary_key=True)
    job_id = db.Column(db.Integer, db.ForeignKey("jobs.id"), nullable=False)
    candidate_id = db.Column(db.Integer, db.ForeignKey("candidate_profiles.id"), nullable=False)
    saved_at = db.Column(db.DateTime, default=datetime.utcnow)

    __table_args__ = (db.UniqueConstraint("job_id", "candidate_id", name="uq_saved_job_candidate"),)


class Interview(db.Model):
    __tablename__ = "interviews"

    id = db.Column(db.Integer, primary_key=True)
    application_id = db.Column(db.Integer, db.ForeignKey("applications.id"), nullable=False, unique=True)
    scheduled_at = db.Column(db.DateTime)
    platform = db.Column(db.String(80))
    meeting_link = db.Column(db.String(255))
    notes = db.Column(db.Text)
    feedback_score = db.Column(db.Integer)


class Notification(db.Model):
    __tablename__ = "notifications"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    message = db.Column(db.String(255), nullable=False)
    is_read = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class AuditLog(db.Model):
    __tablename__ = "audit_logs"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    action = db.Column(db.String(120), nullable=False)
    details = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
