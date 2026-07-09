from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user

from app.extensions import db
from app.models import User, Job, Company, Application, AuditLog
from app.utils.decorators import role_required

admin_bp = Blueprint("admin", __name__, template_folder="../templates/admin")


@admin_bp.route("/dashboard")
@login_required
@role_required("admin")
def dashboard():
    stats = {
        "users": User.query.count(),
        "candidates": User.query.filter_by(role="candidate").count(),
        "recruiters": User.query.filter_by(role="recruiter").count(),
        "jobs": Job.query.count(),
        "companies": Company.query.count(),
        "applications": Application.query.count(),
    }
    recent_logs = AuditLog.query.order_by(AuditLog.created_at.desc()).limit(10).all()
    return render_template("admin/dashboard.html", stats=stats, recent_logs=recent_logs)


@admin_bp.route("/users")
@login_required
@role_required("admin")
def users():
    role_filter = request.args.get("role", "")
    query = User.query
    if role_filter:
        query = query.filter_by(role=role_filter)
    all_users = query.order_by(User.created_at.desc()).all()
    return render_template("admin/users.html", users=all_users, role_filter=role_filter)


@admin_bp.route("/users/<int:user_id>/toggle-active", methods=["POST"])
@login_required
@role_required("admin")
def toggle_user_active(user_id):
    user = User.query.get_or_404(user_id)
    user.is_active_flag = not user.is_active_flag
    db.session.add(AuditLog(user_id=current_user.id, action="toggle_user_active", details=f"target_user={user.id}"))
    db.session.commit()
    flash(f"User {'activated' if user.is_active_flag else 'deactivated'}.", "success")
    return redirect(url_for("admin.users"))


@admin_bp.route("/jobs")
@login_required
@role_required("admin")
def jobs():
    all_jobs = Job.query.order_by(Job.created_at.desc()).all()
    return render_template("admin/jobs.html", jobs=all_jobs)


@admin_bp.route("/jobs/<int:job_id>/remove", methods=["POST"])
@login_required
@role_required("admin")
def remove_job(job_id):
    job = Job.query.get_or_404(job_id)
    job.status = "closed"
    db.session.add(AuditLog(user_id=current_user.id, action="admin_close_job", details=f"job={job.id}"))
    db.session.commit()
    flash("Job closed by admin.", "success")
    return redirect(url_for("admin.jobs"))


@admin_bp.route("/companies")
@login_required
@role_required("admin")
def companies():
    all_companies = Company.query.all()
    return render_template("admin/companies.html", companies=all_companies)


@admin_bp.route("/reports")
@login_required
@role_required("admin")
def reports():
    applications = Application.query.all()
    by_status = {}
    for a in applications:
        by_status[a.status] = by_status.get(a.status, 0) + 1

    jobs_by_type = {}
    for j in Job.query.all():
        jobs_by_type[j.job_type or "unspecified"] = jobs_by_type.get(j.job_type or "unspecified", 0) + 1

    return render_template("admin/reports.html", by_status=by_status, jobs_by_type=jobs_by_type)


@admin_bp.route("/audit-logs")
@login_required
@role_required("admin")
def audit_logs():
    logs = AuditLog.query.order_by(AuditLog.created_at.desc()).limit(200).all()
    return render_template("admin/audit_logs.html", logs=logs)
