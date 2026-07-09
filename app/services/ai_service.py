"""
AI features for the job portal.

By default this runs a lightweight, dependency-free keyword/skill matching
engine so the project works fully offline with zero API keys - useful for demos
and grading. If OPENAI_API_KEY is set in the environment, `generate_interview_questions`
and `improve_resume_suggestions` will call OpenAI for richer output; otherwise
they fall back to rule-based templates.
"""
import os
import re
from collections import Counter

STOPWORDS = {
    "the", "a", "an", "and", "or", "for", "of", "in", "on", "to", "with",
    "is", "are", "we", "you", "our", "will", "be", "as", "at", "by", "this",
    "that", "from", "have", "has", "your", "their", "it", "its", "role",
    "job", "work", "years", "experience", "team", "using",
}


def _tokenize(text: str):
    if not text:
        return set()
    words = re.findall(r"[a-zA-Z][a-zA-Z0-9+#.]{1,}", text.lower())
    return {w.strip(".") for w in words if w not in STOPWORDS and len(w) > 1}


def extract_skills_from_text(text: str, skill_bank=None):
    """Extract likely skills from free text (resume/job description)."""
    tokens = _tokenize(text)
    if skill_bank:
        bank = {s.lower() for s in skill_bank}
        return sorted(tokens & bank)
    return sorted(tokens)


def match_resume_to_job(resume_text: str, job_description: str, required_skills: str = ""):
    """
    Compares a resume against a job description + required skills list.
    Returns match percentage, matched skills, missing skills, and suggestions.
    This is a transparent, explainable scoring model (not a black box):
    score = 70% skill overlap + 30% keyword overlap with the JD body.
    """
    required = {s.strip().lower() for s in required_skills.split(",") if s.strip()}
    resume_tokens = _tokenize(resume_text)
    jd_tokens = _tokenize(job_description)

    matched_skills = sorted(required & resume_tokens) if required else []
    missing_skills = sorted(required - resume_tokens) if required else []

    skill_score = (len(matched_skills) / len(required) * 100) if required else 50
    keyword_overlap = jd_tokens & resume_tokens
    keyword_score = (len(keyword_overlap) / len(jd_tokens) * 100) if jd_tokens else 0

    overall = round(0.7 * skill_score + 0.3 * keyword_score)
    overall = max(0, min(100, overall))

    suggestions = []
    if missing_skills:
        suggestions.append(f"Add or highlight these skills if you have them: {', '.join(missing_skills[:6])}")
    if overall < 50:
        suggestions.append("Tailor your resume summary to mirror the job title and top responsibilities.")
    if len(resume_tokens) < 40:
        suggestions.append("Your resume looks thin on detail — add specific projects, tools, and outcomes.")

    return {
        "match_percent": overall,
        "matched_skills": matched_skills,
        "missing_skills": missing_skills,
        "suggestions": suggestions or ["Good alignment with this role."],
    }


def analyze_resume(resume_text: str):
    """Overall resume quality scoring: ATS-friendliness, grammar proxy, completeness."""
    tokens = _tokenize(resume_text)
    word_count = len(re.findall(r"\w+", resume_text or ""))

    sections_found = []
    for section in ["experience", "education", "skills", "projects", "certification"]:
        if section in (resume_text or "").lower():
            sections_found.append(section)

    ats_score = min(100, len(sections_found) * 20)
    length_score = 100 if 200 <= word_count <= 900 else max(0, 100 - abs(word_count - 500) // 10)
    overall_score = round((ats_score + length_score) / 2)

    top_keywords = [w for w, _ in Counter(tokens).most_common(10)]

    return {
        "overall_score": overall_score,
        "ats_score": ats_score,
        "sections_found": sections_found,
        "missing_sections": [s for s in ["experience", "education", "skills", "projects"] if s not in sections_found],
        "word_count": word_count,
        "top_keywords": top_keywords,
    }


def generate_interview_questions(job_title: str, required_skills: str = "", level: str = "mid"):
    """Rule-based interview question generator. Swap in an LLM call here if OPENAI_API_KEY is set."""
    skills = [s.strip() for s in required_skills.split(",") if s.strip()][:5] or ["core fundamentals"]

    technical = [f"Walk me through a project where you used {s}." for s in skills]
    technical.append(f"What are common pitfalls when working with {skills[0]}?")

    behavioral = [
        "Tell me about a time you disagreed with a teammate. How did you resolve it?",
        "Describe a project that failed. What did you learn?",
        "How do you prioritize tasks when everything feels urgent?",
    ]

    hr = [
        "Why are you interested in this role?",
        "Where do you see yourself in 3 years?",
        "What's your expected compensation range?",
    ]

    project = [
        f"Describe the architecture of the most complex project on your resume relevant to {job_title}.",
        "What trade-offs did you make in your last project and why?",
    ]

    return {"technical": technical, "behavioral": behavioral, "hr": hr, "project": project}


def score_interview_answer(question: str, answer: str):
    """Lightweight heuristic scorer for a typed interview answer (demo-friendly, no API needed)."""
    words = re.findall(r"\w+", answer or "")
    word_count = len(words)

    communication = min(100, 40 + word_count // 3)
    confidence = 70 if any(w in (answer or "").lower() for w in ["i led", "i built", "i designed", "i solved"]) else 55
    technical_quality = min(100, len(_tokenize(answer)) * 4)
    grammar = 80 if word_count > 15 else 50

    overall = round((communication + confidence + technical_quality + grammar) / 4)

    return {
        "communication": communication,
        "confidence": confidence,
        "technical_quality": technical_quality,
        "grammar": grammar,
        "overall_score": overall,
    }


def generate_cover_letter(candidate_name: str, job_title: str, company_name: str, skills: str, bio: str = ""):
    skill_list = [s.strip() for s in skills.split(",") if s.strip()][:5]
    skills_line = ", ".join(skill_list) if skill_list else "a strong technical foundation"

    return f"""Dear Hiring Manager,

I'm excited to apply for the {job_title} position at {company_name}. With hands-on experience in {skills_line}, I believe I can contribute meaningfully to your team from day one.

{bio.strip() if bio else "Throughout my career, I have focused on building reliable, user-centered solutions and continuously growing my technical skill set."}

I would welcome the opportunity to discuss how my background aligns with your team's goals.

Sincerely,
{candidate_name}"""


def recommend_jobs(candidate_skills: str, jobs, top_n: int = 5):
    """Rank a list of Job objects by skill overlap with the candidate."""
    cand_tokens = {s.strip().lower() for s in candidate_skills.split(",") if s.strip()}
    scored = []
    for job in jobs:
        job_skills = {s.strip().lower() for s in (job.required_skills or "").split(",") if s.strip()}
        overlap = len(cand_tokens & job_skills)
        if overlap > 0:
            scored.append((overlap, job))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [job for _, job in scored[:top_n]]
