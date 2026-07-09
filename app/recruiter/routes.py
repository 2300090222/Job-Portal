from datetime import datetime
from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user

from app.extensions import db
from app.models import Job, Application, Company, Interview, CandidateProfile, Notification
from app.services import ai_service
from app.utils.decorators import role_required

recruiter_bp = Blueprint("recruiter", __name__, template_folder="../templates/recruiter")


def _profile():
    return current_user.recruiter_profile


@recruiter_bp.route("/dashboard")
@login_required
@role_required("recruiter")
def dashboard():
    profile = _profile()
    jobs = Job.query.filter_by(recruiter_id=profile.id).all()
    job_ids = [j.id for j in jobs]
    applications = Application.query.filter(Application.job_id.in_(job_ids)).all() if job_ids else []

    stats = {
        "total_jobs": len(jobs),
        "applications": len(applications),
        "shortlisted": sum(1 for a in applications if a.status == "shortlisted"),
        "interviews": sum(1 for a in applications if a.status == "interview_scheduled"),
        "selected": sum(1 for a in applications if a.status == "selected"),
    }

    recent_applications = sorted(applications, key=lambda a: a.applied_at, reverse=True)[:5]

    return render_template("recruiter/dashboard.html", jobs=jobs, stats=stats, recent_applications=recent_applications)


@recruiter_bp.route("/jobs")
@login_required
@role_required("recruiter")
def job_list():
    profile = _profile()
    jobs = Job.query.filter_by(recruiter_id=profile.id).order_by(Job.created_at.desc()).all()
    return render_template("recruiter/job_list.html", jobs=jobs)


@recruiter_bp.route("/jobs/new", methods=["GET", "POST"])
@login_required
@role_required("recruiter")
def job_create():
    profile = _profile()

    if request.method == "POST":
        deadline_str = request.form.get("deadline")
        deadline = datetime.strptime(deadline_str, "%Y-%m-%d").date() if deadline_str else None

        job = Job(
            recruiter_id=profile.id,
            company_id=profile.company_id,
            title=request.form.get("title"),
            description=request.form.get("description"),
            required_skills=request.form.get("required_skills"),
            location=request.form.get("location"),
            job_type=request.form.get("job_type"),
            work_mode=request.form.get("work_mode"),
            experience_required=request.form.get("experience_required"),
            salary_min=request.form.get("salary_min") or None,
            salary_max=request.form.get("salary_max") or None,
            deadline=deadline,
            status="active",
        )
        db.session.add(job)
        db.session.commit()
        flash("Job posted successfully.", "success")
        return redirect(url_for("recruiter.job_list"))

    return render_template("recruiter/job_form.html", job=None)


@recruiter_bp.route("/jobs/<int:job_id>/edit", methods=["GET", "POST"])
@login_required
@role_required("recruiter")
def job_edit(job_id):
    job = Job.query.get_or_404(job_id)
    if job.recruiter_id != _profile().id:
        flash("You cannot edit a job you did not post.", "danger")
        return redirect(url_for("recruiter.job_list"))

    if request.method == "POST":
        job.title = request.form.get("title")
        job.description = request.form.get("description")
        job.required_skills = request.form.get("required_skills")
        job.location = request.form.get("location")
        job.job_type = request.form.get("job_type")
        job.work_mode = request.form.get("work_mode")
        job.experience_required = request.form.get("experience_required")
        job.salary_min = request.form.get("salary_min") or None
        job.salary_max = request.form.get("salary_max") or None
        deadline_str = request.form.get("deadline")
        job.deadline = datetime.strptime(deadline_str, "%Y-%m-%d").date() if deadline_str else None

        db.session.commit()
        flash("Job updated.", "success")
        return redirect(url_for("recruiter.job_list"))

    return render_template("recruiter/job_form.html", job=job)


@recruiter_bp.route("/jobs/<int:job_id>/status/<string:new_status>", methods=["POST"])
@login_required
@role_required("recruiter")
def job_change_status(job_id, new_status):
    job = Job.query.get_or_404(job_id)
    if job.recruiter_id != _profile().id:
        flash("Not authorized.", "danger")
        return redirect(url_for("recruiter.job_list"))

    if new_status in ("active", "paused", "closed"):
        job.status = new_status
        db.session.commit()
        flash(f"Job marked as {new_status}.", "success")
    return redirect(url_for("recruiter.job_list"))


@recruiter_bp.route("/jobs/<int:job_id>/duplicate", methods=["POST"])
@login_required
@role_required("recruiter")
def job_duplicate(job_id):
    job = Job.query.get_or_404(job_id)
    if job.recruiter_id != _profile().id:
        flash("Not authorized.", "danger")
        return redirect(url_for("recruiter.job_list"))

    clone = Job(
        recruiter_id=job.recruiter_id, company_id=job.company_id, title=f"{job.title} (Copy)",
        description=job.description, required_skills=job.required_skills, location=job.location,
        job_type=job.job_type, work_mode=job.work_mode, experience_required=job.experience_required,
        salary_min=job.salary_min, salary_max=job.salary_max, status="paused",
    )
    db.session.add(clone)
    db.session.commit()
    flash("Job duplicated as a draft (paused).", "success")
    return redirect(url_for("recruiter.job_list"))


@recruiter_bp.route("/jobs/<int:job_id>/delete", methods=["POST"])
@login_required
@role_required("recruiter")
def job_delete(job_id):
    job = Job.query.get_or_404(job_id)
    if job.recruiter_id != _profile().id:
        flash("Not authorized.", "danger")
        return redirect(url_for("recruiter.job_list"))

    db.session.delete(job)
    db.session.commit()
    flash("Job deleted.", "info")
    return redirect(url_for("recruiter.job_list"))


@recruiter_bp.route("/jobs/<int:job_id>/applicants")
@login_required
@role_required("recruiter")
def applicants(job_id):
    job = Job.query.get_or_404(job_id)
    if job.recruiter_id != _profile().id:
        flash("Not authorized.", "danger")
        return redirect(url_for("recruiter.job_list"))

    status_filter = request.args.get("status", "")
    query = Application.query.filter_by(job_id=job.id)
    if status_filter:
        query = query.filter_by(status=status_filter)

    apps = query.order_by(Application.match_score.desc().nullslast()).all()
    return render_template("recruiter/applicants.html", job=job, applications=apps, status_filter=status_filter)


@recruiter_bp.route("/pipeline/<int:job_id>")
@login_required
@role_required("recruiter")
def pipeline(job_id):
    job = Job.query.get_or_404(job_id)
    if job.recruiter_id != _profile().id:
        flash("Not authorized.", "danger")
        return redirect(url_for("recruiter.job_list"))

    stages = ["applied", "under_review", "shortlisted", "interview_scheduled", "selected", "rejected"]
    apps_by_stage = {stage: Application.query.filter_by(job_id=job.id, status=stage).all() for stage in stages}

    return render_template("recruiter/pipeline.html", job=job, apps_by_stage=apps_by_stage, stages=stages)


@recruiter_bp.route("/applications/<int:app_id>/status", methods=["POST"])
@login_required
@role_required("recruiter")
def update_application_status(app_id):
    application = Application.query.get_or_404(app_id)
    if application.job.recruiter_id != _profile().id:
        flash("Not authorized.", "danger")
        return redirect(url_for("recruiter.job_list"))

    new_status = request.form.get("status")
    valid_statuses = ["applied", "under_review", "shortlisted", "interview_scheduled", "selected", "rejected"]
    if new_status in valid_statuses:
        application.status = new_status
        db.session.add(Notification(
            user_id=application.candidate.user_id,
            message=f"Your application for '{application.job.title}' is now: {new_status.replace('_', ' ').title()}",
        ))
        db.session.commit()
        flash("Application status updated.", "success")

    return redirect(request.referrer or url_for("recruiter.applicants", job_id=application.job_id))


@recruiter_bp.route("/applications/<int:app_id>/interview", methods=["GET", "POST"])
@login_required
@role_required("recruiter")
def schedule_interview(app_id):
    application = Application.query.get_or_404(app_id)
    if application.job.recruiter_id != _profile().id:
        flash("Not authorized.", "danger")
        return redirect(url_for("recruiter.job_list"))

    if request.method == "POST":
        scheduled_str = request.form.get("scheduled_at")
        scheduled_at = datetime.strptime(scheduled_str, "%Y-%m-%dT%H:%M") if scheduled_str else None

        interview = application.interview or Interview(application_id=application.id)
        interview.scheduled_at = scheduled_at
        interview.platform = request.form.get("platform")
        interview.meeting_link = request.form.get("meeting_link")
        interview.notes = request.form.get("notes")

        application.status = "interview_scheduled"
        db.session.add(interview)
        db.session.add(Notification(
            user_id=application.candidate.user_id,
            message=f"Interview scheduled for '{application.job.title}'.",
        ))
        db.session.commit()
        flash("Interview scheduled and candidate notified.", "success")
        return redirect(url_for("recruiter.applicants", job_id=application.job_id))

    return render_template("recruiter/schedule_interview.html", application=application)


@recruiter_bp.route("/candidates/<int:candidate_id>")
@login_required
@role_required("recruiter")
def candidate_profile(candidate_id):
    candidate = CandidateProfile.query.get_or_404(candidate_id)
    resume_analysis = ai_service.analyze_resume(candidate.resume_text) if candidate.resume_text else None
    return render_template("recruiter/candidate_profile.html", candidate=candidate, resume_analysis=resume_analysis)


@recruiter_bp.route("/company", methods=["GET", "POST"])
@login_required
@role_required("recruiter")
def company_profile():
    profile = _profile()
    company = profile.company or Company()

    if request.method == "POST":
        company.name = request.form.get("name")
        company.description = request.form.get("description")
        company.website = request.form.get("website")
        company.industry = request.form.get("industry")

        if not company.id:
            db.session.add(company)
            db.session.flush()
            profile.company_id = company.id

        db.session.commit()
        flash("Company profile updated.", "success")
        return redirect(url_for("recruiter.company_profile"))

    return render_template("recruiter/company_profile.html", company=company)


@recruiter_bp.route("/analytics")
@login_required
@role_required("recruiter")
def analytics():
    profile = _profile()
    jobs = Job.query.filter_by(recruiter_id=profile.id).all()
    job_ids = [j.id for j in jobs]
    applications = Application.query.filter(Application.job_id.in_(job_ids)).all() if job_ids else []

    by_status = {}
    for a in applications:
        by_status[a.status] = by_status.get(a.status, 0) + 1

    return render_template("recruiter/analytics.html", jobs=jobs, applications=applications, by_status=by_status)
