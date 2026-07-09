from flask import Blueprint, render_template, request
from app.models import Job, Company

main_bp = Blueprint("main", __name__, template_folder="../templates/main")


@main_bp.route("/")
def index():
    featured_jobs = Job.query.filter_by(status="active").order_by(Job.created_at.desc()).limit(6).all()
    stats = {
        "jobs": Job.query.filter_by(status="active").count(),
        "companies": Company.query.count(),
    }
    return render_template("main/index.html", featured_jobs=featured_jobs, stats=stats)


@main_bp.route("/search")
def global_search():
    q = request.args.get("q", "").strip()
    jobs, companies = [], []
    if q:
        jobs = Job.query.filter(Job.title.ilike(f"%{q}%"), Job.status == "active").limit(10).all()
        companies = Company.query.filter(Company.name.ilike(f"%{q}%")).limit(10).all()
    return render_template("main/search_results.html", q=q, jobs=jobs, companies=companies)


@main_bp.route("/about")
def about():
    return render_template("main/about.html")
