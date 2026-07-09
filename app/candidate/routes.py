import os
from datetime import datetime
from flask import Blueprint, render_template, redirect, url_for, flash, request, current_app, abort
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename

from app.extensions import db
from app.models import Job, Application, SavedJob, CandidateProfile, Notification
from app.services import ai_service, resume_parser
from app.utils.decorators import role_required

candidate_bp = Blueprint("candidate", __name__, template_folder="../templates/candidate")


def _allowed_file(filename):
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    return ext in current_app.config["ALLOWED_EXTENSIONS"]


def _profile():
    return current_user.candidate_profile


@candidate_bp.route("/dashboard")
@login_required
@role_required("candidate")
def dashboard():
    profile = _profile()
    applications = Application.query.filter_by(candidate_id=profile.id).order_by(Application.applied_at.desc()).all()
    saved_count = SavedJob.query.filter_by(candidate_id=profile.id).count()
    notifications = Notification.query.filter_by(user_id=current_user.id).order_by(Notification.created_at.desc()).limit(5).all()

    stats = {
        "applied": len(applications),
        "shortlisted": sum(1 for a in applications if a.status == "shortlisted"),
        "interviews": sum(1 for a in applications if a.status == "interview_scheduled"),
        "selected": sum(1 for a in applications if a.status == "selected"),
        "saved": saved_count,
    }

    recommended = []
    if profile.skills:
        candidate_jobs = Job.query.filter_by(status="active").all()
        recommended = ai_service.recommend_jobs(profile.skills, candidate_jobs, top_n=5)

    return render_template(
        "candidate/dashboard.html",
        applications=applications[:5],
        stats=stats,
        notifications=notifications,
        recommended=recommended,
        profile=profile,
    )


@candidate_bp.route("/profile", methods=["GET", "POST"])
@login_required
@role_required("candidate")
def profile():
    profile = _profile()

    if request.method == "POST":
        current_user.full_name = request.form.get("full_name", current_user.full_name)
        profile.phone = request.form.get("phone")
        profile.location = request.form.get("location")
        profile.skills = request.form.get("skills")
        profile.experience_years = request.form.get("experience_years") or 0
        profile.education = request.form.get("education")
        profile.bio = request.form.get("bio")
        profile.github_url = request.form.get("github_url")
        profile.linkedin_url = request.form.get("linkedin_url")
        profile.portfolio_url = request.form.get("portfolio_url")

        filled = sum(1 for v in [
            profile.phone, profile.location, profile.skills, profile.education,
            profile.bio, profile.resume_filename, profile.github_url
        ] if v)
        profile.profile_completion = round(filled / 7 * 100)

        db.session.commit()
        flash("Profile updated.", "success")
        return redirect(url_for("candidate.profile"))

    return render_template("candidate/profile.html", profile=profile)


@candidate_bp.route("/resume/upload", methods=["POST"])
@login_required
@role_required("candidate")
def upload_resume():
    profile = _profile()
    file = request.files.get("resume")

    if not file or file.filename == "":
        flash("Please choose a file to upload.", "danger")
        return redirect(url_for("candidate.profile"))

    if not _allowed_file(file.filename):
        flash("Only PDF and DOCX files are allowed.", "danger")
        return redirect(url_for("candidate.profile"))

    filename = secure_filename(f"user_{current_user.id}_{datetime.utcnow().timestamp():.0f}_{file.filename}")
    filepath = os.path.join(current_app.config["UPLOAD_FOLDER"], filename)
    file.save(filepath)

    profile.resume_filename = filename
    profile.resume_text = resume_parser.extract_text(filepath)
    db.session.commit()

    flash("Resume uploaded and parsed successfully.", "success")
    return redirect(url_for("candidate.resume_analysis"))


@candidate_bp.route("/resume/analysis")
@login_required
@role_required("candidate")
def resume_analysis():
    profile = _profile()
    if not profile.resume_text:
        flash("Upload a resume first to see AI analysis.", "info")
        return redirect(url_for("candidate.profile"))

    analysis = ai_service.analyze_resume(profile.resume_text)
    return render_template("candidate/resume_analysis.html", analysis=analysis, profile=profile)


@candidate_bp.route("/jobs")
@login_required
@role_required("candidate")
def job_search():
    query = Job.query.filter_by(status="active")

    title = request.args.get("title", "").strip()
    location = request.args.get("location", "").strip()
    job_type = request.args.get("job_type", "").strip()
    work_mode = request.args.get("work_mode", "").strip()

    if title:
        query = query.filter(Job.title.ilike(f"%{title}%"))
    if location:
        query = query.filter(Job.location.ilike(f"%{location}%"))
    if job_type:
        query = query.filter_by(job_type=job_type)
    if work_mode:
        query = query.filter_by(work_mode=work_mode)

    page = request.args.get("page", 1, type=int)
    pagination = query.order_by(Job.created_at.desc()).paginate(page=page, per_page=10, error_out=False)

    saved_ids = {sj.job_id for sj in _profile().saved_jobs}

    return render_template("candidate/job_search.html", pagination=pagination, jobs=pagination.items, saved_ids=saved_ids)


@candidate_bp.route("/jobs/<int:job_id>", methods=["GET", "POST"])
@login_required
@role_required("candidate")
def job_detail(job_id):
    job = Job.query.get_or_404(job_id)
    profile = _profile()
    existing = Application.query.filter_by(job_id=job.id, candidate_id=profile.id).first()

    match_result = None
    if profile.resume_text:
        match_result = ai_service.match_resume_to_job(profile.resume_text, job.description, job.required_skills or "")

    if request.method == "POST":
        if existing:
            flash("You already applied to this job.", "info")
            return redirect(url_for("candidate.job_detail", job_id=job.id))

        cover_letter = request.form.get("cover_letter", "")
        application = Application(
            job_id=job.id,
            candidate_id=profile.id,
            cover_letter=cover_letter,
            match_score=match_result["match_percent"] if match_result else None,
            match_missing_skills=", ".join(match_result["missing_skills"]) if match_result else None,
        )
        db.session.add(application)
        db.session.commit()
        flash("Application submitted successfully!", "success")
        return redirect(url_for("candidate.dashboard"))

    return render_template("candidate/job_detail.html", job=job, existing=existing, match_result=match_result)


@candidate_bp.route("/jobs/<int:job_id>/cover-letter")
@login_required
@role_required("candidate")
def generate_cover_letter(job_id):
    job = Job.query.get_or_404(job_id)
    profile = _profile()
    letter = ai_service.generate_cover_letter(
        current_user.full_name, job.title, job.company.name if job.company else "the company",
        profile.skills or "", profile.bio or ""
    )
    return render_template("candidate/cover_letter.html", job=job, letter=letter)


@candidate_bp.route("/jobs/<int:job_id>/save", methods=["POST"])
@login_required
@role_required("candidate")
def save_job(job_id):
    profile = _profile()
    if not SavedJob.query.filter_by(job_id=job_id, candidate_id=profile.id).first():
        db.session.add(SavedJob(job_id=job_id, candidate_id=profile.id))
        db.session.commit()
        flash("Job saved.", "success")
    return redirect(request.referrer or url_for("candidate.job_search"))


@candidate_bp.route("/jobs/<int:job_id>/unsave", methods=["POST"])
@login_required
@role_required("candidate")
def unsave_job(job_id):
    profile = _profile()
    SavedJob.query.filter_by(job_id=job_id, candidate_id=profile.id).delete()
    db.session.commit()
    flash("Job removed from saved list.", "info")
    return redirect(request.referrer or url_for("candidate.saved_jobs"))


@candidate_bp.route("/saved-jobs")
@login_required
@role_required("candidate")
def saved_jobs():
    profile = _profile()
    saved = SavedJob.query.filter_by(candidate_id=profile.id).all()
    return render_template("candidate/saved_jobs.html", saved=saved)


@candidate_bp.route("/applications")
@login_required
@role_required("candidate")
def applications():
    profile = _profile()
    apps = Application.query.filter_by(candidate_id=profile.id).order_by(Application.applied_at.desc()).all()
    return render_template("candidate/applications.html", applications=apps)


@candidate_bp.route("/interview-prep/<int:job_id>")
@login_required
@role_required("candidate")
def interview_prep(job_id):
    job = Job.query.get_or_404(job_id)
    questions = ai_service.generate_interview_questions(job.title, job.required_skills or "")
    return render_template("candidate/interview_prep.html", job=job, questions=questions)


@candidate_bp.route("/interview-prep/<int:job_id>/practice", methods=["POST"])
@login_required
@role_required("candidate")
def interview_practice(job_id):
    question = request.form.get("question", "")
    answer = request.form.get("answer", "")
    feedback = ai_service.score_interview_answer(question, answer)
    job = Job.query.get_or_404(job_id)
    return render_template("candidate/interview_feedback.html", job=job, question=question, answer=answer, feedback=feedback)
