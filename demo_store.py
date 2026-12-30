import copy
import json
from pathlib import Path

ROOT = Path(__file__).parent
DATA = ROOT / "data"

def load_data():
    jobs = json.loads((DATA / "jobs.json").read_text(encoding="utf-8"))
    profiles = json.loads((DATA / "profiles.json").read_text(encoding="utf-8"))
    return copy.deepcopy(jobs), copy.deepcopy(profiles)

def field_report(items):
    counts = {}
    for item in items:
        for key in item:
            if not key.startswith("_"):
                counts[key] = counts.get(key, 0) + 1
    return [{"field": k, "in_documents": v, "of": len(items)}
            for k, v in sorted(counts.items(), key=lambda x: (-x[1], x[0]))]

def point_read(jobs, item_id, city):
    item = next((j for j in jobs if j["id"] == item_id and j["city"] == city), None)
    return copy.deepcopy(item), 1.0 if item else 1.0

def jobs_in_city(jobs, city, skill):
    found = [copy.deepcopy(j) for j in jobs if j["city"] == city and skill in j.get("skills", [])]
    return found, round(2.0 + len(found) * 0.35, 2)

def jobs_anywhere(jobs, skill):
    found = [copy.deepcopy(j) for j in jobs if skill in j.get("skills", [])]
    return found, round(5.0 + len(found) * 0.35, 2)

def count_by_type(jobs, job_type):
    return sum(1 for j in jobs if j.get("type") == job_type), 2.5

def matches_for(jobs, profiles, profile_id):
    profile = next((p for p in profiles if p["id"] == profile_id), None)
    if not profile:
        return [], 1.0
    result = []
    for job in jobs:
        if (job.get("city") in profile.get("preferred_cities", [])
            and job.get("type") in profile.get("looking_for", [])
            and any(s in profile.get("skills", []) for s in job.get("skills", []))):
            common = [s for s in job.get("skills", []) if s in profile.get("skills", [])]
            row = copy.deepcopy(job)
            row["match"] = f"{len(common)}/{len(job['skills'])} skills"
            row["score"] = len(common) / max(1, len(job["skills"]))
            result.append(row)
    result.sort(key=lambda j: (-j["score"], j["id"]))
    return result, 3.0 + len(result) * 0.2

def apply(jobs, profiles, profile_id, job_id):
    job = next(j for j in jobs if j["id"] == job_id)
    profile = next(p for p in profiles if p["id"] == profile_id)
    already = profile_id in job.setdefault("applicants", []) or job_id in profile.setdefault("applied", [])
    if already:
        return False
    if profile_id not in job["applicants"]:
        job["applicants"].append(profile_id)
    if job_id not in profile["applied"]:
        profile["applied"].append(job_id)
    return True
