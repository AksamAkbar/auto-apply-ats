import argparse
import json
import shutil
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, List

SCRIPT_DIR = Path(__file__).resolve().parent
ATS_DIR = SCRIPT_DIR.parent.parent
PROJECT_ROOT = ATS_DIR.parent
sys.path.insert(0, str(PROJECT_ROOT))

from ats.backend.config import DAILY_APPLICATION_CAP, RESUMES_DIR, STORAGE_DIR
from ats.backend.database import get_all_jobs, get_daily_application_count, init_db
from ats.backend.modules.applicator import (
    check_can_apply_today,
    confirm_application_submission,
    generate_cover_message,
)
from ats.backend.modules.searcher import search_and_process_jobs

APP_PROFILE_PATH = ATS_DIR / "backend" / "profile" / "application_profile.json"
RUN_LOGS_DIR = STORAGE_DIR / "apply_runs"
RUN_LOGS_DIR.mkdir(parents=True, exist_ok=True)

NON_INDIA_TOKENS = (
    "dubai",
    "uae",
    "united arab emirates",
    "abu dhabi",
    "sharjah",
    "saudi",
    "riyadh",
    "jeddah",
    "qatar",
    "doha",
    "oman",
    "kuwait",
    "bahrain",
)


def is_india_opening(job: Dict[str, Any]) -> bool:
    loc = (job.get("location") or "").lower()
    if any(tok in loc for tok in NON_INDIA_TOKENS):
        return False
    return True


def is_linkedin_or_indeed(job: Dict[str, Any]) -> bool:
    src = (job.get("source") or "").lower()
    return "linkedin" in src or "indeed" in src


def load_application_profile() -> Dict[str, Any]:
    if not APP_PROFILE_PATH.exists():
        return {}
    with open(APP_PROFILE_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def get_missing_required_profile_fields(profile: Dict[str, Any]) -> List[str]:
    missing: List[str] = []
    comp = profile.get("compensation_and_availability", {})
    if comp.get("current_ctc_inr") is None:
        missing.append("current_ctc_inr (exact current annual CTC in INR, e.g. 360000 or 0 if fresher)")
    if comp.get("expected_ctc_inr") is None:
        missing.append("expected_ctc_inr")
    if comp.get("notice_period_days") is None:
        missing.append("notice_period_days")
    if comp.get("total_experience_years") is None:
        missing.append("total_experience_years")
    return missing


def load_or_init_run_log() -> Path:
    log_path = RUN_LOGS_DIR / f"{date.today().isoformat()}.json"
    if not log_path.exists():
        initial = {
            "date": date.today().isoformat(),
            "applied": [],
            "stuck": [],
            "skipped": [],
            "updated_at": datetime.now().isoformat(),
        }
        with open(log_path, "w", encoding="utf-8") as f:
            json.dump(initial, f, indent=2)
    return log_path


def record_run_event(bucket: str, job_id: str, title: str, company: str, url: str, reason: str = "") -> None:
    log_path = load_or_init_run_log()
    with open(log_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    entry = {
        "job_id": job_id,
        "title": title,
        "company": company,
        "url": url,
        "reason": reason,
        "timestamp": datetime.now().isoformat(),
    }
    data.setdefault(bucket, [])
    data[bucket] = [item for item in data[bucket] if item.get("job_id") != job_id]
    data[bucket].append(entry)
    data["updated_at"] = datetime.now().isoformat()
    with open(log_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def cmd_prepare(refresh: bool = False) -> None:
    init_db()
    if refresh:
        search_and_process_jobs(max_results=80)

    profile = load_application_profile()
    missing_fields = get_missing_required_profile_fields(profile)
    quota = check_can_apply_today()
    remaining = quota.get("remaining", 0)

    all_jobs = get_all_jobs(status_filter="ready_for_review")
    india_jobs = [j for j in all_jobs if is_india_opening(j) and is_linkedin_or_indeed(j)]
    queue = india_jobs[:remaining] if remaining > 0 else []

    formatted_queue = []
    for j in queue:
        pdf_name = j.get("tailored_pdf_path") or "Aksam_Akbar_Resume.pdf"
        pdf_full = (RESUMES_DIR / pdf_name).resolve()
        if not pdf_full.exists():
            pdf_full = (RESUMES_DIR / "Aksam_Akbar_Resume.pdf").resolve()
        formatted_queue.append({
            "id": j["id"],
            "title": j["title"],
            "company": j["company"],
            "location": j["location"],
            "url": j["url"],
            "source": j["source"],
            "experience_req": j.get("experience_req"),
            "tailored_score": j.get("tailored_score"),
            "resume_pdf_path": str(pdf_full),
            "cover_letter": generate_cover_message(j),
        })

    payload = {
        "date": date.today().isoformat(),
        "quota": quota,
        "missing_profile_fields": missing_fields,
        "profile": profile,
        "india_ready_count": len(india_jobs),
        "queue_count": len(formatted_queue),
        "queue": formatted_queue,
        "run_log_path": str(load_or_init_run_log()),
    }
    print(json.dumps(payload, indent=2, ensure_ascii=False))


def cmd_mark_applied(job_id: str, notes: str) -> None:
    init_db()
    res = confirm_application_submission(job_id, notes=notes)
    all_jobs = {j["id"]: j for j in get_all_jobs()}
    job = all_jobs.get(job_id, {})
    record_run_event(
        "applied",
        job_id,
        job.get("title", ""),
        job.get("company", ""),
        job.get("url", ""),
        reason=notes,
    )
    print(json.dumps(res, indent=2))


def cmd_mark_stuck(job_id: str, reason: str, bucket: str = "stuck") -> None:
    init_db()
    all_jobs = {j["id"]: j for j in get_all_jobs()}
    job = all_jobs.get(job_id, {})
    record_run_event(
        bucket,
        job_id,
        job.get("title", ""),
        job.get("company", ""),
        job.get("url", ""),
        reason=reason,
    )
    print(json.dumps({"recorded": bucket, "job_id": job_id, "reason": reason}, indent=2))


def cmd_stage_resume(job_id: str, dest_dir: str) -> None:
    init_db()
    all_jobs = {j["id"]: j for j in get_all_jobs()}
    job = all_jobs.get(job_id, {})
    pdf_name = job.get("tailored_pdf_path") or "Aksam_Akbar_Resume.pdf"
    src = (RESUMES_DIR / pdf_name).resolve()
    if not src.exists():
        src = (RESUMES_DIR / "Aksam_Akbar_Resume.pdf").resolve()
    target_dir = Path(dest_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    dst = target_dir / src.name
    shutil.copy2(src, dst)
    print(json.dumps({"staged": str(dst), "filename": src.name}, indent=2))


def cmd_save_answer(question_key: str, answer: str) -> None:
    profile = load_application_profile()
    profile.setdefault("custom_qa_memory", {})
    profile["custom_qa_memory"][question_key] = answer
    with open(APP_PROFILE_PATH, "w", encoding="utf-8") as f:
        json.dump(profile, f, indent=2, ensure_ascii=False)
    print(json.dumps({"saved_key": question_key, "answer": answer}, indent=2))


def main() -> None:
    parser = argparse.ArgumentParser(description="Prepare and track daily India job applications.")
    sub = parser.add_subparsers(dest="command", required=True)

    prep = sub.add_parser("prepare", help="Print today's India apply queue and profile status.")
    prep.add_argument("--refresh", action="store_true", help="Run live job search before building queue.")

    applied = sub.add_parser("mark-applied", help="Record an application as submitted.")
    applied.add_argument("--job-id", required=True)
    applied.add_argument("--notes", default="Submitted via Daily Apply Automation")

    stuck = sub.add_parser("mark-stuck", help="Record a job stuck waiting on info/login/CAPTCHA.")
    stuck.add_argument("--job-id", required=True)
    stuck.add_argument("--reason", required=True)
    stuck.add_argument("--bucket", choices=["stuck", "skipped"], default="stuck")

    stage = sub.add_parser("stage-resume", help="Stage tailored resume PDF into browser uploads directory.")
    stage.add_argument("--job-id", required=True)
    stage.add_argument("--dest-dir", required=True)

    save_ans = sub.add_parser("save-answer", help="Save a user-provided screening answer into custom_qa_memory.")
    save_ans.add_argument("--key", required=True)
    save_ans.add_argument("--answer", required=True)

    args = parser.parse_args()
    if args.command == "prepare":
        cmd_prepare(refresh=args.refresh)
    elif args.command == "mark-applied":
        cmd_mark_applied(args.job_id, args.notes)
    elif args.command == "mark-stuck":
        cmd_mark_stuck(args.job_id, args.reason, bucket=args.bucket)
    elif args.command == "stage-resume":
        cmd_stage_resume(args.job_id, args.dest_dir)
    elif args.command == "save-answer":
        cmd_save_answer(args.key, args.answer)


if __name__ == "__main__":
    main()
